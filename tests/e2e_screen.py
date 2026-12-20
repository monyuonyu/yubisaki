"""画面全体の見方の試験: observe(window="screen") で撮り、act(window="screen") で座標で操作する。

撮るのは画面全体（2026-12-20 作者の希望で画面全体を見てよいことにした）。画像は保存しない。
"""
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mcpclient import Client, check, ref_of, results  # noqa: E402


def phys_of(tree, kind, name):
    """bounds 付きの木（物理 px）から部品の中心。"""
    m = re.search(rf"\[{kind}\] {re.escape(name)}.*?@(-?\d+),(-?\d+) (\d+)x(\d+)", tree)
    return (int(m.group(1)) + int(m.group(3)) // 2, int(m.group(2)) + int(m.group(4)) // 2) if m else None


def main():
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
        check("試験の窓が出る", wid is not None)
        if not wid:
            return
        # 試験の窓を前に出す（隠れていると座標の先が別の窓になる）
        tree, _, _, _ = c.tool("observe", window=wid, bounds=True, quiet=True)
        name_xy = phys_of(tree, "edit", "お名前")
        push_xy = phys_of(tree, "button", "押す")
        send_xy = phys_of(tree, "button", "支払う")
        check("部品の画面の位置が取れる", None not in (name_xy, push_xy, send_xy), tree[:400])
        c.tool("act", window=wid, live=True, steps=[{"op": "focus", "ref": ref_of(tree, "edit", "お名前")}], quiet=True)
        # 部品に入るだけでは窓が前に出ないことがある（12/20、Claude の窓が上に残った）ので、前面にも出す
        sys.path.insert(0, os.path.dirname(HERE))
        from yubisaki import winapi as w
        for i in w.list_windows():
            if i.title == "試験の窓":
                w.bring_to_front(i.hwnd)
        time.sleep(0.3)

        text, imgs, err, ms = c.tool("observe", window="screen", quiet=True)
        print(text.splitlines()[0], f"[{ms:.0f}ms]")
        check("画面全体の画像が返る", len(imgs) == 1 and not err, text[:300])
        check("窓の一覧に試験の窓と位置が出る", re.search(r"「試験の窓」.*@\d+,\d+ \d+x\d+", text) is not None, text)
        check("常駐アプリの小窓は一覧に出ない", "「yubisaki」" not in text)
        m = re.search(r"画像 (\d+)x(\d+)", text)
        iw = int(m.group(1))

        # 画像の座標に直す（物理 px → 画像 px）。全部のモニタの左上と幅から
        import ctypes
        u = ctypes.windll.user32
        u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        left, top, vw = u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78)
        sc = iw / vw
        to_img = lambda p: (round((p[0] - left) * sc), round((p[1] - top) * sc))

        dry, _, _, _ = c.tool("act", window="screen", steps=[
            {"op": "click", "x": to_img(send_xy)[0], "y": to_img(send_xy)[1]}])
        check("座標で押しても、支払いは確認が要ると出る", "支払う" in dry and "確認が出ます" in dry, dry)

        # 本番の手は、押す点が本当に試験の窓のときだけ（2026-12-20、試験の窓が Chrome の後ろにあり、
        # ご本人の Chrome に文字を打ってクリックしてしまった）
        def owner_title(p):
            h = u.GetAncestor(u.WindowFromPoint(ctypes.wintypes.POINT(*p)), 2)
            buf = ctypes.create_unicode_buffer(256)
            u.GetWindowTextW(h, buf, 256)
            return buf.value
        import ctypes.wintypes
        u.WindowFromPoint.argtypes = [ctypes.wintypes.POINT]
        u.WindowFromPoint.restype = ctypes.wintypes.HWND
        u.GetAncestor.argtypes = [ctypes.wintypes.HWND, ctypes.c_uint]
        u.GetAncestor.restype = ctypes.wintypes.HWND
        hits = {owner_title(name_xy), owner_title(push_xy)}
        if hits != {"試験の窓"}:
            check("押す点が試験の窓（違えば本番の手は試さない）", False, f"点の先: {hits}")
            return
        out, _, _, _ = c.tool("act", window="screen", live=True, steps=[
            {"op": "type", "x": to_img(name_xy)[0], "y": to_img(name_xy)[1], "text": "画面から"},
            {"op": "click", "x": push_xy[0], "y": push_xy[1], "coords": "screen"}])
        print(out)
        tree2, _, _, _ = c.tool("observe", window=wid, quiet=True)
        check("画面全体の座標で打てる", "画面から" in tree2, tree2[:400])
        check("画面の物理座標で押せる", "押されました:" in tree2, tree2[:400])

        deny, _, _, _ = c.tool("act", window="screen", steps=[{"op": "click", "ref": 1}])
        check("画面全体では ref を使わない", "ref は使えません" in deny, deny)
    finally:
        c.close()
        target.kill()
    print(f"結果: {sum(results)}/{len(results)} 通過")


if __name__ == "__main__":
    main()
