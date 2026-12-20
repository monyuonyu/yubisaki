"""確認の窓の試験: 「支払う」を本番で押させ、確認の窓が出ることと、答えどおりに進むことを確かめる。

人の代わりに、この試験の補助の糸が確認の窓のボタンをマウスで押す。
1. やめる → 支払わない
2. 許可する → 支払う
3. 誰も押さない → 60秒で時間切れ、支払わない
撮るのは自分の確認の窓と試験の窓だけ。
"""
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
from mcpclient import Client, check, ref_of, results  # noqa: E402
from yubisaki import png, uia  # noqa: E402
from yubisaki import winapi as w  # noqa: E402

LAYOUT = os.path.join(os.environ.get("TEMP", "."), "yubisaki-confirm-layout.json")
os.environ["YUBISAKI_CONFIRM_LAYOUT"] = LAYOUT  # 確認の窓がボタンの場所を書き出す（試験だけ）


def confirm_button(name, wait=5.0):
    """確認の窓のボタンの場所（画面の物理 px）。窓が書き出すのを待つ。"""
    import json as _json
    end = time.time() + wait
    while time.time() < end:
        try:
            pos = _json.load(open(LAYOUT, encoding="utf-8"))
            if name in pos:
                return pos[name]
        except (OSError, ValueError):
            pass
        time.sleep(0.1)
    return None


w.set_dpi_aware()


def find_confirm():
    found = w.find_windows("yubisaki の確認")  # 枠の無い窓はツール窓なので list_windows に出ない
    return found[0] if found else None


class Helper(threading.Thread):
    """確認の窓が出るのを待ち、様子を記録して、指定のボタンを押す（None なら押さない）。"""

    def __init__(self, press, tag):
        super().__init__(daemon=True)
        self.press, self.tag = press, tag
        self.seen = None
        self.front = False
        self.tree = ""
        self.pressed = False

    def run(self):
        t0 = time.time()
        while time.time() - t0 < 20:
            info = find_confirm()
            if info:
                self.seen = info
                break
            time.sleep(0.2)
        if not self.seen:
            return
        time.sleep(0.8)  # 描き終わるのを待つ
        self.front = w.foreground() == self.seen.hwnd
        try:
            wd, ht, rgb, _ = w.capture_window(self.seen.hwnd)
            with open(os.path.join(OUT, f"confirm-{self.tag}.png"), "wb") as f:
                f.write(png.encode_rgb(wd, ht, rgb))
        except Exception as e:  # noqa: BLE001
            print("撮れませんでした:", e)
        if self.press is None:
            return
        snap = uia.Snapshot(self.seen.hwnd, uia.Registry()).build()
        self.tree = snap.render(None, bounds=lambda r: r)
        target = next((n for n in snap.nodes if self.press in (n.name or "")), None)
        if target and target.rect:
            x, y = target.center()
        else:  # 確認の窓のボタンは Canvas で描くので UIA に出ない: 窓が書き出す場所を読む
            x, y = confirm_button(self.press)
        w.mouse_click(x, y)
        self.pressed = True


def run_case(c, wid, r_send, press, tag):
    if os.path.exists(LAYOUT):
        os.remove(LAYOUT)
    h = Helper(press, tag)
    h.start()
    t0 = time.time()
    out, _, _, _ = c.tool("act", window=wid, live=True, steps=[{"op": "click", "ref": r_send, "note": "試験の支払い"}])
    took = time.time() - t0
    h.join(5)
    tree, _, _, _ = c.tool("observe", window=wid, quiet=True)
    if h.tree:
        print(f"--- 確認の窓の部品（{tag}）\n{h.tree}")
    return h, out, took, "支払いました" in tree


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
        tree, _, _, _ = c.tool("observe", window=wid, quiet=True)
        r_send = ref_of(tree, "button", "支払う")

        h, out, _, sent = run_case(c, wid, r_send, "やめる", "no")
        check("確認の窓が出る", h.seen is not None)
        check("確認の窓が前面に来る", h.front, "前面でなかった")
        check("やめるを押すと支払わない", h.pressed and "行っていません" in out and "断られました" in out and not sent, out)

        h, out, _, sent = run_case(c, wid, r_send, "許可する", "yes")
        check("許可すると支払う", h.pressed and sent and "行っていません" not in out, out)

        if "--quick" not in sys.argv:
            h, out, took, _ = run_case(c, wid, r_send, None, "timeout")
            check("押さなければ時間切れでやめる", "時間切れ" in out and "行っていません" in out and 55 <= took <= 80, f"{took:.0f}秒 {out}")
            check("時間切れのあと確認の窓が残らない", find_confirm() is None)
    finally:
        c.close()
        target.kill()
    print(f"結果: {sum(results)}/{len(results)} 通過")


if __name__ == "__main__":
    main()
