import os, sys, time
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w
from yubisaki.guard import Guard
w.set_dpi_aware()
g = Guard()
print("start ->", g.start(), "ok", g._ok)
before = g._last_marked
w.mouse_nudge(); time.sleep(0.3)
print("nudge 0,0 seen:", g._last_marked > before)
before = g._last_marked
w.send_keys([(0x88, False), (0x88, True)]); time.sleep(0.3)
print("key 0x88 seen:", g._last_marked > before)
pt = w.wt.POINT(); w.user32.GetCursorPos(w.ctypes.byref(pt))
before = g._last_marked
w.mouse_move(pt.x, pt.y); time.sleep(0.3)
print("abs move same point seen:", g._last_marked > before)
