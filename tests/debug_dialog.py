import os, sys, time, subprocess
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w
w.set_dpi_aware()
HERE = os.path.dirname(os.path.abspath(__file__))
tp = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000)
time.sleep(3)
main = [i for i in w.list_windows() if i.title == "試験の窓"][0]
print("main pid", main.pid, "hwnd", main.hwnd)
before = {i.hwnd for i in w.list_windows()}
import ctypes
btn = w.user32.FindWindowExW
btn.argtypes = [w.wt.HWND, w.wt.HWND, w.wt.LPCWSTR, w.wt.LPCWSTR]; btn.restype = w.wt.HWND
h = btn(main.hwnd, None, None, "保存…"); print("button", h)
w.user32.PostMessageW(h, 0xF5, 0, 0)
for k in range(30):
    time.sleep(0.1)
    new = [i for i in w.list_windows() if i.hwnd not in before]
    if new:
        print(f"{k*100}ms", [(i.title, i.pid, i.cls, i.owner) for i in new]); break
else:
    # list_windows に出ない？全部の窓から探す
    print("list_windows に出ない")
    hs = []
    @w.WNDENUMPROC
    def cb(hh, _):
        if w.window_pid(hh) == main.pid: hs.append((w.window_text(hh), w.class_name(hh), bool(w.user32.IsWindowVisible(hh)), w.user32.GetWindowLongPtrW(hh, -20)))
        return True
    w.user32.EnumWindows(cb, 0); print(hs)
tp.kill()
