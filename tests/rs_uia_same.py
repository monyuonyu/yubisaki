"""部品の読み取り: Rust 版（rs/yubi）が、いまの Python 版と同じ文字を返すか。いま開いている窓を、Python → Rust → Python と読み、前後の Python が同じだった窓だけを比べる。
窓は出さず、何も押さない。窓の中身は表示しない（違った行は、字を伏せて出す）。先に uia.exe を C:\\skydive-lab\\yubisaki-repo\\out へ"""
import os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mcpclient import check, results  # noqa: E402
from yubisaki import uia, winapi as w  # noqa: E402
w.set_dpi_aware(); EXE = os.path.join(os.path.dirname(HERE), "out", "uia.exe")
def py(h):
    t = time.perf_counter(); s = uia.Snapshot(h, uia.Registry()).build(); ms = (time.perf_counter() - t) * 1000
    u = s.nodes[2].num if len(s.nodes) > 2 else 9999
    return [s.render(None), s.render(None, find="a"), s.render(None, interactive=True), s.render(None, under=u), s.render(None, bounds=lambda r: r)], ms, s
hide = lambda l: re.sub(r"[^\W\d_]", "x", l)[:150]
wins = [i.hwnd for i in w.list_windows()]
for cls in ("Shell_TrayWnd", "Progman"):  # タスクバーと机（題名の無い、いつもある窓）
    h = w.user32.FindWindowW(cls, None)
    if h: wins.append(h)
same = moved = 0; kinds = set(); acts = set(); parts = 0; times = []
for h in wins:
    for _ in range(6):
        try: a, ms, s = py(h)
        except Exception as e: a = None; print("Python で読めない窓", type(e).__name__); break
        o = subprocess.run([EXE, str(h)], capture_output=True, creationflags=0x08000000).stdout.decode("utf-8").split("\x1e"); b, _, _ = py(h)
        if a == b: break
        a = None; time.sleep(.3)
    if a is None: moved += 1; continue
    parts += len(s.nodes); kinds |= {n.kind for n in s.nodes}; acts |= {x for n in s.nodes for x in n.actions}; times.append((len(s.nodes), round(ms), o[-1]))
    if o[:-1] == a: same += 1; continue
    for i, (x, y) in enumerate(zip(a, o)):
        if x != y:
            x, y = x.split("\n"), y.split("\n"); d = [(p, q) for p, q in zip(x, y) if p != q][:4]; print("違う", "全部 探す 操作 下 場所".split()[i], len(x), len(y)); [print("   P", hide(p), "\n   R", hide(q)) for p, q in d]
    results.append(False)
print(f"窓 {len(wins)}（動いていて比べられない {moved}）、部品 {parts}、種類 {len(kinds)}、働き {sorted(acts)}"); print("部品の数・Python・Rust（ミリ秒）", times)
check("比べられた窓が 2 つ以上ある", len(times) >= 2); check("全部同じ", same == len(times), (same, len(times)))
print(f"結果: {sum(results)}/{len(results)} 通過")
