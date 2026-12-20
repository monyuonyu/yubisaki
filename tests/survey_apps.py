"""普段使うアプリで、部品の木の読み取りの速さと中身を確かめる。
作者の窓は読まない: Edge は試験専用のプロファイル、メモ帳は試験のファイルだけ。"""
import os, sys, time, subprocess, collections
sys.coinit_flags = 0
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import winapi as w, uia
w.set_dpi_aware()
HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "試験")
memo = os.path.join(T, "メモ.txt")
open(memo, "w", encoding="utf-8").write("yubisaki の試験です。\n")
edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
APPS = [
    ("電卓", ["calc.exe"], None),
    ("エクスプローラー", ["explorer.exe", T], None),
    ("メモ帳", ["notepad.exe", memo], "メモ"),
    ("設定", ["cmd", "/c", "start", "ms-settings:dateandtime"], None),
    ("Edge", [edge, "--user-data-dir=" + os.path.join(os.environ["LOCALAPPDATA"], "yubisaki-test-edge"),
              "--no-first-run", "--no-default-browser-check", "--new-window", "file:///" + os.path.join(T, "page.html").replace("\\", "/")], None),
]
reg = uia.Registry()
for name, cmd, only in APPS:
    before = {i.hwnd for i in w.list_windows()}
    subprocess.Popen(cmd, creationflags=0x08000000)
    win = None
    for _ in range(40):
        time.sleep(0.25)
        new = [i for i in w.list_windows() if i.hwnd not in before]
        if new: win = new[0]; break
    if not win:
        print(f"== {name}: 新しい窓が出ませんでした"); continue
    time.sleep(1.5)
    times = []
    for _ in range(3):
        t0 = time.perf_counter(); snap = uia.Snapshot(win.hwnd, reg).build(); times.append((time.perf_counter()-t0)*1000)
    kinds = collections.Counter(n.kind for n in snap.nodes)
    act = sum(1 for n in snap.nodes if n.actions)
    print(f"== {name}「{win.title}」 {win.exe}  部品 {len(snap.nodes)}{'（打ち切り）' if snap.truncated else ''} 操作可 {act}  読み取り {' / '.join(f'{t:.0f}' for t in times)}ms")
    print("   種類:", dict(kinds.most_common(8)))
    lines = snap.render(None).splitlines()
    if only:
        lines = [l for l in lines if only in l or "yubisaki" in l]
    for l in lines[:25]:
        print("   " + l)
    w.post_close(win.hwnd)
    time.sleep(1)
