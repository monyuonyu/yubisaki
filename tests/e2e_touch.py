"""ご本人が同時に触っても、止まらずにやり遂げるかの試験（2026-12-20 作者「意地悪で場所をずらしてもやり遂げてほしい」）。

人の代わりに、印の無い入力（＝人の入力に見える）でマウスを動かし、じゃまの窓をクリックして前に出す。
押すのは試験の窓とじゃまの窓の上だけ（押す前に、その点の窓を確かめる）。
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
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
sys.coinit_flags = 0
from mcpclient import Client, check, ref_of, results  # noqa: E402
from yubisaki import winapi as w  # noqa: E402

JAMA = ('Add-Type -AssemblyName System.Windows.Forms; $f = New-Object Windows.Forms.Form; '
        '$f.Text = "じゃまの窓"; $f.Width = 320; $f.Height = 220; $f.StartPosition = "CenterScreen"; '
        '[Windows.Forms.Application]::Run($f)')


def human_mouse(x, y, click=False):
    """印の無いマウスの入力（見張りには人の入力に見える）。"""
    ax, ay = w._abs(x, y)
    seq = [w.MOUSEINPUT(dx=ax, dy=ay, mouseData=0, dwFlags=0x1 | 0x8000 | 0x4000, time=0, dwExtraInfo=0)]
    if click:
        seq += [w.MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=f, time=0, dwExtraInfo=0) for f in (0x2, 0x4)]
    arr = (w.INPUT * len(seq))()
    for i, m in enumerate(seq):
        arr[i].type = 0
        arr[i].u.mi = m
    w.user32.SendInput(len(seq), arr, ctypes.sizeof(w.INPUT))


def find(title):
    for i in w.list_windows():
        if i.title == title:
            return i
    return None


def jama_front():
    """じゃまの窓の真ん中を、人のようにクリックして前に出す（その点がじゃまの窓のときだけ）。"""
    j = find("じゃまの窓")
    if not j:
        return False
    l, t, r, b = w.window_rect(j.hwnd)
    x, y = (l + r) // 2, (t + b) // 2
    hit = w.top_level_of(w.user32.WindowFromPoint(w.wt.POINT(x, y)))
    if hit != j.hwnd and w.window_text(hit) not in ("試験の窓", "じゃまの窓"):
        return False  # 試験の窓でもじゃまの窓でもない（ご本人の窓）なら押さない
    human_mouse(x, y, click=True)
    time.sleep(0.05)
    # 打っている最中なら、yubisaki がすぐ試験の窓を前に戻すので、押した直後に見る
    return w.foreground() == j.hwnd or w.window_text(w.foreground()) == "試験の窓"


def main():
    target = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000)
    jama = None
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
        check("試験の窓が出る", wid is not None)
        if not wid:
            return
        tree, _, _, _ = c.tool("observe", window=wid, quiet=True)
        r_memo, r_push = ref_of(tree, "edit", "メモ"), ref_of(tree, "button", "押す")
        jama = subprocess.Popen(["powershell.exe", "-NoProfile", "-Command", JAMA], creationflags=0x08000000)
        for _ in range(20):
            time.sleep(0.3)
            if find("じゃまの窓"):
                break
        check("じゃまの窓が出る", find("じゃまの窓") is not None)

        # 1) 打っている途中で、マウスを動かし、じゃまの窓を前に出す
        text = "ご本人が触っても最後まで打ちます。" * 20
        log = {}

        def disturb():
            time.sleep(0.15)
            p = w.wt.POINT()
            w.user32.GetCursorPos(ctypes.byref(p))
            for k in range(8):
                human_mouse(p.x + 40 * (k % 2), p.y + 30)
                time.sleep(0.03)
            log["front"] = jama_front()

        th = threading.Thread(target=disturb)
        th.start()
        out, _, _, _ = c.call("act", {"window": wid, "live": True,
                                      "steps": [{"op": "type", "ref": r_memo, "text": text}]})
        th.join()
        tree2, _, _, _ = c.tool("observe", window=wid, find="メモ", quiet=True)
        check("じゃまの窓を押せた（人の代わり）", log.get("front"), str(log))
        # observe は長い値を省くので、頭と字数で見る（本体は打った後に欄の中身を全文で確かめている）
        flat = tree2.replace("\r", "").replace("\n", "")
        check("触られても最後まで打てた", text[:60] in flat and f"全 {len(text)} 字" in flat
              and "欄に入ったのを確かめました" in out, out + "\n" + tree2[-300:])
        check("触られたことが結果に出る", "途中でご本人の" in out, out)

        # 2) 画面全体: 撮ったあとでじゃまの窓が上に来ても、試験の窓を前に戻して押す
        c.tool("observe", window="screen", quiet=True)
        jama_front()
        tree, _, _, _ = c.tool("observe", window=wid, bounds=True, quiet=True)
        m = re.search(r"\[button\] 押す.*?@(-?\d+),(-?\d+) (\d+)x(\d+)", tree)
        check("押すボタンの画面の位置が取れる", m is not None)
        if not m:
            return
        sx, sy = int(m.group(1)) + int(m.group(3)) // 2, int(m.group(2)) + int(m.group(4)) // 2
        c.tool("observe", window="screen", quiet=True)  # 撮り直す（このときは試験の窓が上）
        jama_front()
        out2, _, _, _ = c.call("act", {"window": "screen", "live": True,
                                       "steps": [{"op": "click", "x": sx, "y": sy, "coords": "screen"}]})
        time.sleep(0.4)
        tree3, _, _, _ = c.tool("observe", window=wid, quiet=True)
        check("画面全体でも、前に戻して押せた", "押されました" in tree3, out2)
    finally:
        c.close()
        for p in (target, jama):
            if p:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    print(f"結果: {sum(results)}/{len(results)} 通過")


if __name__ == "__main__":
    main()
