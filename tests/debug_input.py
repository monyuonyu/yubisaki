import os, sys, time, ctypes
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w
import yubisaki.guard as gm
w.set_dpi_aware()
log = []
orig_key = gm.Guard._on_key
def spy_key(self, code, wparam, lparam):
    if code >= 0:
        k = ctypes.cast(lparam, ctypes.POINTER(w.KBDLLHOOKSTRUCT))[0]
        log.append((round(time.monotonic(), 3), "key", hex(k.vkCode), hex(k.flags), hex(k.dwExtraInfo), hex(wparam)))
    return orig_key(self, code, wparam, lparam)
orig_mouse = gm.Guard._on_mouse
def spy_mouse(self, code, wparam, lparam):
    if code >= 0 and wparam != 0x200:
        m = ctypes.cast(lparam, ctypes.POINTER(w.MSLLHOOKSTRUCT))[0]
        log.append((round(time.monotonic(), 3), "mouse", hex(wparam), hex(m.flags), hex(m.dwExtraInfo)))
    return orig_mouse(self, code, wparam, lparam)
gm.Guard._on_key = spy_key; gm.Guard._on_mouse = spy_mouse
g = gm.Guard(); print("hook", g.start())
fg = w.foreground(); print("foreground:", w.window_text(fg), w.class_name(fg), os.path.basename(w.process_image(w.window_pid(fg))))
print("LastInputInfo idle ms:", end=" ")
class LII(ctypes.Structure): _fields_=[("cbSize",ctypes.c_uint),("dwTime",ctypes.c_uint)]
l = LII(8); w.user32.GetLastInputInfo(ctypes.byref(l)); print(ctypes.windll.kernel32.GetTickCount() - l.dwTime)
g.begin(); time.sleep(5); g.end()
print("interrupted:", g.interrupted())
for e in log[:30]: print(e)
print("events", len(log))
