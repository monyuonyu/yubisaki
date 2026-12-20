import os, sys, time, faulthandler, threading
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
faulthandler.dump_traceback_later(25, exit=False)
from yubisaki.session import Session
s = Session()
t0 = time.perf_counter()
def lap(m): print(f"{(time.perf_counter()-t0)*1000:7.0f}ms {m}", flush=True)
lap("session"); print(s.open_app("電卓")); lap("open")
wid = [r for r in s.refs][-1]
for ln in s.windows().splitlines():
    if "電卓" in ln: wid = ln.split()[0]
text, _ = s.observe(wid, interactive=True); lap("observe")
import re
ref = lambda name: int(re.search(rf"^ (\d+) \[button\] {name}$", text, re.M).group(1))
lap(f"alive={s.guard.alive()}")
out = s.act(wid, [{"op": "click", "ref": ref("1")}, {"op": "click", "ref": ref("乗算")}, {"op": "click", "ref": ref("2")},
                  {"op": "click", "ref": ref("等号"), "expect": {"text": "表示は 2 です"}}], live=True)
lap("act"); print(out)
print(s.close_app(wid)); lap("close")
faulthandler.cancel_dump_traceback_later()
