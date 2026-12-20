import os, sys, time, subprocess, ctypes
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w
w.set_dpi_aware()
t = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "試験", "target.ps1")], creationflags=0x08000000)
def fgname():
    f = w.foreground(); return f"{w.window_text(f)!r}/{w.class_name(f)}" if f else "None"
try:
    hwnd = None
    for _ in range(20):
        time.sleep(0.5)
        hs = [i for i in w.list_windows() if i.title == "試験の窓"]
        if hs: hwnd = hs[0].hwnd; break
    print("起動直後の前面:", fgname())
    # 通知を前面にした状態を作る: 試験の窓が前面なら、ここでは何もしない
    r = w.user32.SetForegroundWindow(hwnd); print("SetForegroundWindow:", r, ctypes.get_last_error(), "→", fgname())
    time.sleep(0.5); print("0.5秒後:", fgname())
    w.send_keys([(0x12, False)]); r = w.user32.SetForegroundWindow(hwnd); w.send_keys([(0x88, False), (0x88, True), (0x12, True)])
    print("Alt付き:", r, "→", fgname()); time.sleep(0.5); print("0.5秒後:", fgname())
    w.user32.SwitchToThisWindow(hwnd, True); time.sleep(0.3); print("SwitchToThisWindow →", fgname())
    print("LockSetForeground timeout:", end=" "); v = ctypes.c_uint(); w.user32.SystemParametersInfoW(0x2000, 0, ctypes.byref(v), 0); print(v.value)
finally:
    t.kill()
