"""一時停止の試験: 手の途中で人が Esc を2回押すと一時停止し、「再開する」で続き、「やめる」で止まる。

1. 待ちの途中で Esc 2回 → 一時停止の窓 → 再開する → 最後の「押す」まで届く
2. 待ちの途中で Esc 2回 → 一時停止の窓 → やめる → 「押す」は押さない
3. 何もしていないとき（手が終わって30秒より後）の Esc 2回では、次の手で窓が出ない（時間がかかるので --quick で省く）
Esc は試験の窓が前面のときだけ送る（ご本人の窓には送らない）。
"""
import ctypes
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "out")
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
sys.coinit_flags = 0
from e2e_confirm import LAYOUT, confirm_button, find_confirm  # noqa: E402
from mcpclient import Client, check, ref_of, results  # noqa: E402
from yubisaki import png  # noqa: E402
from yubisaki import winapi as w  # noqa: E402


def human_esc_twice(target_title="試験の窓"):
    """印の無い Esc を2回（見張りには人の入力に見える）。前面が試験の窓のときだけ。"""
    if w.window_text(w.foreground()) != target_title:
        return False
    for _ in range(2):
        seq = [w.KEYBDINPUT(wVk=0x1B, wScan=0, dwFlags=f, time=0, dwExtraInfo=0) for f in (0, 2)]
        arr = (w.INPUT * 2)()
        for i, k in enumerate(seq):
            arr[i].type = 1
            arr[i].u.ki = k
        w.user32.SendInput(2, arr, ctypes.sizeof(w.INPUT))
        time.sleep(0.15)
    return True


class Helper(threading.Thread):
    def __init__(self, hwnd, press, tag, esc_after=1.0):
        super().__init__(daemon=True)
        self.hwnd, self.press, self.tag, self.esc_after = hwnd, press, tag, esc_after
        self.sent = False
        self.seen = None
        self.pressed = False

    def run(self):
        time.sleep(self.esc_after)
        w.bring_to_front(self.hwnd)
        time.sleep(0.3)
        self.sent = human_esc_twice()
        if not self.sent or self.press is None:
            return
        t0 = time.time()
        while time.time() - t0 < 15:
            self.seen = find_confirm()
            if self.seen:
                break
            time.sleep(0.2)
        if not self.seen:
            return
        time.sleep(0.8)
        try:
            wd, ht, rgb, _ = w.capture_window(self.seen.hwnd)
            with open(os.path.join(OUT, f"pause-{self.tag}.png"), "wb") as f:
                f.write(png.encode_rgb(wd, ht, rgb))
        except Exception as e:  # noqa: BLE001
            print("撮れませんでした:", e)
        pos = confirm_button(self.press)
        if pos:
            w.mouse_click(*pos)
            self.pressed = True


def main():
    os.makedirs(OUT, exist_ok=True)
    target = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000)
    c = Client()
    try:
        c.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                             "clientInfo": {"name": "e2e", "version": "0"}})
        wid = None
        for _ in range(10):
            time.sleep(1)
            text, _, _, _ = c.tool("windows", quiet=True)
            m = re.search(r"^(w\d+) 「試験の窓」", text, re.M)
            if m:
                wid = m.group(1)
                break
        check("試験の窓が一覧に出る", wid is not None)
        if not wid:
            return
        hwnd = next(i.hwnd for i in w.list_windows() if i.title == "試験の窓")
        tree, _, _, _ = c.tool("observe", window=wid, quiet=True)
        r_name, r_push = ref_of(tree, "edit", "お名前"), ref_of(tree, "button", "押す")
        steps = lambda word: [{"op": "set_value", "ref": r_name, "text": word}, {"op": "wait", "ms": 3000},
                              {"op": "wait", "ms": 3000}, {"op": "click", "ref": r_push}]

        for press, word, tag in (("再開する", "再開の試験", "resume"), ("やめる", "やめる試験", "stop")):
            if os.path.exists(LAYOUT):
                os.remove(LAYOUT)
            h = Helper(hwnd, press, tag)
            h.start()
            out, _, _, _ = c.tool("act", window=wid, live=True, steps=steps(word))
            h.join(20)
            tree, _, _, _ = c.tool("observe", window=wid, quiet=True)
            check(f"Esc 2回を送れた（{tag}）", h.sent, "試験の窓が前面でなかった")
            check(f"一時停止の窓が出る（{tag}）", h.seen is not None)
            if tag == "resume":
                check("再開すると最後まで続く", h.pressed and "押されました: 再開の試験" in tree, out)
            else:
                check("やめると押さない", h.pressed and "押されました: やめる試験" not in tree and "やめました" in out, out)
                check("やめたあと窓が残らない", find_confirm() is None)
                if os.path.exists(LAYOUT):
                    os.remove(LAYOUT)
                ok = threading.Thread(target=lambda: (time.sleep(1.5), w.mouse_click(*(confirm_button("許可する") or (0, 0)))),
                                      daemon=True)
                ok.start()
                out, _, _, _ = c.tool("resume", quiet=True)
                check("やめたあと resume で戻れる", "再開しました" in out, out)

        if "--quick" not in sys.argv:
            time.sleep(32)  # 手が終わってから 30 秒より後
            w.bring_to_front(hwnd)
            time.sleep(0.3)
            sent = human_esc_twice()
            t0 = time.time()
            out, _, _, _ = c.tool("act", window=wid, live=True, steps=[{"op": "wait", "ms": 500}])
            check("何もしていないときの Esc 2回では一時停止しない",
                  sent and time.time() - t0 < 10 and find_confirm() is None and "止め" not in out, out)
    finally:
        c.close()
        target.kill()
    print(f"結果: {sum(results)}/{len(results)} 通過")


if __name__ == "__main__":
    main()
