import sys, time, subprocess, ctypes
sys.stdout.reconfigure(encoding="utf-8")
import comtypes.client
UIA = comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen.UIAutomationClient import CUIAutomation8, IUIAutomation
uia = comtypes.client.CreateObject(CUIAutomation8, interface=IUIAutomation)
p = subprocess.Popen([r"C:\Windows\System32\charmap.exe"])
time.sleep(2)
user32 = ctypes.windll.user32
found = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
def cb(h, _):
    pid = ctypes.c_ulong(); user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    if pid.value == p.pid and user32.IsWindowVisible(h): found.append(h)
    return True
user32.EnumWindows(cb, 0)
print("hwnds", found)
if found:
    t0 = time.perf_counter()
    cr = uia.CreateCacheRequest()
    for pid_ in (30005, 30003, 30012):  # Name, ControlType, ClassName
        cr.AddProperty(pid_)
    cr.TreeScope = 7  # Element|Children|Descendants
    el = uia.ElementFromHandleBuildCache(found[0], cr)
    arr = el.FindAllBuildCache(4, uia.CreateTrueCondition(), cr)
    print(f"{arr.Length} 個 {1000*(time.perf_counter()-t0):.0f}ms 窓の名前={el.CachedName}")
    for i in range(min(arr.Length, 15)):
        e = arr.GetElement(i); print(" ", e.CachedControlType, e.CachedClassName, e.CachedName)
p.kill()
