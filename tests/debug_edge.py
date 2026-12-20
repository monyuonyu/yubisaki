import os, sys, time, subprocess
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w, uia
w.set_dpi_aware()
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "試験")
edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
before = {i.hwnd for i in w.list_windows()}
subprocess.Popen([edge, "--user-data-dir=" + os.path.join(os.environ["LOCALAPPDATA"], "yubisaki-test-edge"), "--no-first-run",
                  "--new-window", "file:///" + os.path.join(T, "page.html").replace("\\", "/")])
win = None
for _ in range(40):
    time.sleep(0.25)
    new = [i for i in w.list_windows() if i.hwnd not in before]
    if new: win = new[0]; break
reg = uia.Registry()
for k in range(8):
    t0 = time.perf_counter(); s = uia.Snapshot(win.hwnd, reg).build(); ms = (time.perf_counter()-t0)*1000
    print(f"{k}: {len(s.nodes)} 個 {ms:.0f}ms truncated={s.truncated}")
    time.sleep(0.7)
lines = s.render(None).splitlines()
for l in lines[:45]: print(l)
print("...", len(lines))
w.post_close(win.hwnd)
