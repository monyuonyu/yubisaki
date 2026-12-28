"""見張りの判断: Rust 版（rs/yubi の watch.rs）が、いまの guard.py と同じか。Windows の関数だけを偽物に替えて、でたらめな出来事を流す。どの機械でも動く
先に: cd rs && cargo build --release --example watch    python3 tests/rs_watch_same.py"""
import ctypes, os, random, subprocess, sys, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); random.seed(7)
import ctypes.wintypes as wt  # noqa: E402
w = types.ModuleType("yubisaki.winapi"); w.MARK = 0x59554249
class K(ctypes.Structure): _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]
class M(ctypes.Structure): _fields_ = [("pt", wt.POINT), ("mouseData", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]
w.KBDLLHOOKSTRUCT, w.MSLLHOOKSTRUCT = K, M; w.user32 = types.SimpleNamespace(CallNextHookEx=lambda *a: 0); sys.modules["yubisaki.winapi"] = w
import yubisaki  # noqa: E402
yubisaki.winapi = w
from yubisaki import guard  # noqa: E402
now = [1000.0]; guard.time = types.SimpleNamespace(monotonic=lambda: now[0], sleep=lambda s: None)
ev, want = [], []; g = guard.Guard(); b = lambda x: "true" if x else "false"
KEYS = [0x1B] * 6 + [0x41, 0x0D, 0x10, 0x88, 0xB9, 0x3A, 0x40, 0x41, 0x97, 0x9F, 0xA0, 0xC1, 0xDA, 0xDB, 0xE0, 0xFF, 0x07, 0x5B, 0x5E]
for i in range(300000):
    now[0] = round(now[0] + random.choice([0.0, .01, .2, .5, .99, 1.0, 1.01, 5, 29, 31]), 3); t = f"{now[0]:.3f}"; r = random.random(); mine = random.random() < .3; touch = ""
    if i % 500 == 0: g = guard.Guard(); ev.append("new"); want.append("new"); continue
    if r < .4:
        vk, msg, soft = random.choice(KEYS), random.choice([0x100, 0x100, 0x104, 0x101, 0x105]), random.random() < .4; s = K(vk, 0, 0x10 if soft else 0, 0, w.MARK if mine else 0); g._on_key(0, msg, ctypes.addressof(s)); ev.append(f"key {t} {vk} {int(msg in (0x100, 0x104))} {int(soft)} {int(mine)}")
    elif r < .75:
        msg = random.choice([0x200] * 5 + [0x201, 0x204, 0x207, 0x20A, 0x20B, 0x20E, 0x202, 0x205]); x, y = random.randint(-9, 9), random.randint(-9, 9); s = M(wt.POINT(x, y), 0, 0, 0, w.MARK if mine else 0); g._on_mouse(0, msg, ctypes.addressof(s)); ev.append(f"mouse {t} {'move' if msg == 0x200 else 'other' if msg in (0x202, 0x205) else 'press'} {x} {y} {int(mine)}")
    elif r < .83: g.begin(); ev.append("begin")
    elif r < .9: g.end(); ev.append(f"end {t}")
    elif r < .95: touch = g.take_touch(); ev.append("touch")
    elif r < .965: g.request_stop("止めて"); ev.append("stop")
    elif r < .985: g.resume(); ev.append("resume")
    else: g.paused = False; ev.append("unpause")
    want.append(f"{b(g.stopped)} {b(g.paused)} {g._last_human:.3f} {g._last_marked:.3f} [{g.interrupted()}] [{touch}]")
out = subprocess.run([os.path.join(HERE, "..", "rs", "target", "release", "examples", "watch")], input="\n".join(ev) + "\n", capture_output=True, text=True, check=True).stdout.split("\n")[:-1]
bad = [i for i, (p, q) in enumerate(zip(want, out)) if p != q]
for i in bad[:5]: print("違う", ev[max(0, i - 3):i + 1], "\n  Python", want[i], "\n  Rust  ", out[i])
print(f"出来事 {len(ev)}、違い {len(bad)}、一時停止 {sum(' true ' in x[4:] for x in want)}"); print(f"結果: {int(not bad and len(out) == len(want))}/1 通過"); sys.exit(bool(bad) or len(out) != len(want))
