import os, sys, time, subprocess
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w, uia
w.set_dpi_aware()
t = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "試験", "target.ps1")], creationflags=0x08000000)
try:
    hwnd = None
    for _ in range(20):
        time.sleep(0.5)
        hs = [i for i in w.list_windows() if i.title == "試験の窓"]
        if hs: hwnd = hs[0].hwnd; break
    print("hwnd", hwnd)
    u = uia.automation()
    cr = uia._cache_request()
    print("cr scope", cr.TreeScope)
    el = u.ElementFromHandle(hwnd)
    print("el name", el.CurrentName)
    c = el.BuildUpdatedCache(cr)
    kids = c.GetCachedChildren()
    print("kids", repr(kids), bool(kids))
    try: print("len", kids.Length)
    except Exception as e: print("len err", e)
    arr = el.FindAllBuildCache(4, u.CreateTrueCondition(), cr)
    print("FindAllBuildCache", arr.Length)
    for i in range(min(arr.Length, 20)):
        e = arr.GetElement(i)
        print("  ", e.CachedControlType, repr(e.CachedName), e.CachedIsPassword)
    walker = u.ControlViewWalker
    ch = walker.GetFirstChildElementBuildCache(el, cr)
    print("walker first child", ch and ch.CachedName)
finally:
    t.kill()
