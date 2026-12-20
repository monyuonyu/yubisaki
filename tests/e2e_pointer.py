"""押したあと、マウスがご本人の場所に戻るか（試験の窓の「押す」を本物のマウスで押す）。"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mcpclient import check, results  # noqa: E402
from yubisaki import winapi as w, uia  # noqa: E402
w.set_dpi_aware()
t = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                      os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000)
try:
    hwnd = None
    for _ in range(20):
        time.sleep(0.5)
        hwnd = next((i.hwnd for i in w.list_windows() if i.title == "試験の窓"), None)
        if hwnd: break
    w.bring_to_front(hwnd); time.sleep(0.5)
    snap = uia.Snapshot(hwnd, uia.Registry()).build()
    b = next(n for n in snap.nodes if n.name == "押す")
    before = w._cursor_pos()
    w.mouse_click(*b.center); time.sleep(0.5)
    after = w._cursor_pos()
    snap = uia.Snapshot(hwnd, uia.Registry()).build()
    check("本物のマウスで押せた", any((n.name or "").startswith("押されました") for n in snap.nodes))
    check("押したあとマウスが元の場所に戻る", before == after, f"{before} → {after}")
finally:
    t.kill()
print(f"結果: {sum(results)}/{len(results)} 通過")
