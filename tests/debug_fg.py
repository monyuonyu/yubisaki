import os, sys
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w
w.set_dpi_aware()
fg = w.foreground()
i = w.window_info(fg)
print("前面:", repr(i.title), i.cls, i.exe, i.rect, "見える", bool(w.user32.IsWindowVisible(fg)), "隠れ", w.is_cloaked(fg))
