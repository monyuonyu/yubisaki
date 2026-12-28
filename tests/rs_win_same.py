"""窓の一覧・入力の組み立て・撮影: Rust 版（rs/yubi の win.rs・keys.rs・shot.rs）が、いまの winapi.py と同じか。
窓は出さず、入力は組み立てるだけで送らない。撮った絵は比べたらすぐ消し、中身は表示しない。先に hand.exe を C:\\skydive-lab\\yubisaki-repo\\out へ"""
import os, random, sys, tempfile, time, zlib, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE); random.seed(3)
from mcpclient import check, results  # noqa: E402
from rsclient import Hand  # noqa: E402
from yubisaki import winapi as w  # noqa: E402
from yubisaki.session import Session, ToolError, VK  # noqa: E402
w.set_dpi_aware(); ask = Hand(HERE); T = tempfile.mkdtemp()
b = lambda x: "true" if x else "false"
def lst(v): return "\n".join(f"{i.hwnd} {i.pid} {-1 if i.start is None else i.start} {-1 if i.integrity is None else i.integrity} {list(i.rect)} {i.owner} {b(w.belongs_to(i.hwnd, i.hwnd))}\x1d{i.title}\x1d{i.cls}\x1d{i.exe}" for i in v)
def steady(py, rs, n=8):  # 前後の Python が同じだったときだけ比べる
    for _ in range(n):
        a = py(); r = rs(); c = py()
        if a == c: return a, r
        time.sleep(.3)
    return None, None
a, r = steady(lambda: lst(w.list_windows()), lambda: ask("list")); check("窓の一覧が同じ（題名・種類・プログラム・場所・権限・起動の時刻）", a is not None and a == r, "違う行 " + str([i for i, (p, q) in enumerate(zip((a or "").split("\n"), (r or "").split("\n"))) if p != q])); print("  窓", len((a or "").split("\n")))
hs = []
cb = w.WNDENUMPROC(lambda h, _: hs.append(h) or True); w.user32.EnumWindows(cb, 0); hs = [h for h in hs if h][:400]; random.shuffle(hs); hs = hs[:120]
a, r = steady(lambda: "".join("1" if w.belongs_to(p, q) else "0" for p in hs for q in hs), lambda: ask("belongs", ",".join(map(str, hs)))); check("どの窓がどの窓の物か（隠れた窓も含めて総当たり）", a is not None and a == r); print("  組", len(hs) ** 2, "そうだった", (a or "").count("1"))
got = []
def rec(inputs):
    for i in inputs: got.append(f"k {i.u.ki.wVk} {i.u.ki.wScan} {i.u.ki.dwFlags}" if i.type == 1 else f"m {i.u.mi.dx} {i.u.mi.dy} {i.u.mi.mouseData} {i.u.mi.dwFlags}")
w._send = rec; w.time.sleep = lambda s: None
def made(f): got.clear(); f(); return ";".join(got)
def chord(k):
    try: seq, bare = Session._parse_key(None, k)
    except ToolError as e: return str(e)
    return made(lambda: w.send_keys(seq)) + " " + b(bare)
ks = list(VK) + ["Ctrl + S", "ctrl+shift+t", "+", "", "あ", "ctrl+/", "@", "!", "win+r", "知らない", "f25", "a", "Z", "9", "ctrl++", "alt+f4", "é", "\\", "~"]; bad = [k for k in ks if chord(k) != ask("chord", k)]; check(f"キーの読み方 {len(ks)} 通り", not bad, bad)
ts = ["abc", "日本語の入力、髙﨑😀", "1 行目\r\n2\n3\r4", "", "\t"]; bad = [t for t in ts if made(lambda: w.send_unicode(t)) != ask("text", t.replace("\n", "\\n").replace("\r", "\\r"))]; check("文字の送り方（絵文字・改行）", not bad, len(bad))
n = 0
for _ in range(1500):
    x, y, x2, y2, bx, by = [random.randint(-3000, 6000) for _ in range(6)]; k = random.randint(0, 2); c = random.randint(1, 2); back = random.random() < .7; w._cursor_pos = lambda: (bx, by); f = (bx, by) if back else ("", ""); no = random.randint(-9, 9); side = random.random() < .5
    n += made(lambda: w.mouse_click(x, y, ["left", "right", "middle"][k], c, back)) != ask("click", x, y, k, c, *f); n += made(lambda: w.mouse_wheel(x, y, no, side, back)) != ask("wheel", x, y, no, int(side), *f)
    p = made(lambda: w.mouse_drag(x, y, x2, y2)).split(";"); n += ";".join(p[2:-1]) != ask("path", x, y, x2, y2)
check("マウスの組み立て（押す・回す・引く）4,500 通り", n == 0, n)
def pic(f, *a):
    try: r = f(*a)
    except RuntimeError as e: return "だめ " + str(e), b""
    return (f"{r[0]} {r[1]} {r[3]:.9f}", r[2])
def rust(k, h, edge):
    f, g = os.path.join(T, "a"), os.path.join(T, "p"); r = ask(k, h, edge, f, g)
    if r.startswith("だめ"): return r, b"", b""
    d, p = open(f, "rb").read(), open(g, "rb").read(); os.remove(f); os.remove(g); return " ".join(r.split(" ")[:3]), d, p
def unpng(p):  # 自作の PNG を、Python の zlib で開き直す
    z = b""; i = 8
    while i < len(p):
        n, k = struct.unpack(">I4s", p[i:i + 8]); d = p[i + 8:i + 8 + n]; assert zlib.crc32(k + d) == struct.unpack(">I", p[i + 8 + n:i + 12 + n])[0]
        if k == b"IHDR": W, H = struct.unpack(">II", d[:8])
        if k == b"IDAT": z += d
        i += 12 + n
    r = zlib.decompress(z); s = W * 3; o = bytearray(); prev = bytes(s)
    for y in range(H):
        t = r[y * (s + 1)]; l = bytearray(r[y * (s + 1) + 1:(y + 1) * (s + 1)])
        if t == 1:
            for x in range(3, s): l[x] = (l[x] + l[x - 3]) & 255
        elif t == 2: l = bytearray((p + q) & 255 for p, q in zip(l, prev))
        o += l; prev = bytes(l)
    return bytes(o)
same = tried = 0; png = True; ms = []
for i in w.list_windows()[:8]:
    for edge in (1280, 333):
        t0 = time.perf_counter(); (a, r) = steady(lambda: pic(w.capture_window, i.hwnd, edge), lambda: rust("shot", i.hwnd, edge), 5)
        if a is None: continue
        tried += 1; same += a == r[:2]
        if a != r[:2]: print("  違う絵", a[0], "／", r[0], "違う点の割合 %.3f" % (sum(p != q for p, q in zip(a[1], r[1])) / max(1, len(a[1]))))
        elif r[2]: png &= unpng(r[2]) == r[1]
check("窓の撮影が 1 点も違わない（動かない窓）", tried >= 2 and same == tried, (same, tried)); check("PNG を開き直しても同じ", png)
a, r = steady(lambda: pic(w.capture_screen, 1600), lambda: rust("screen", 0, 1600), 10); print("  画面全体", "動いていて比べられない" if a is None else a[0]); a is None or check("画面全体の撮影も同じ", a == r[:2], (a[0], r[0]))
me = ask("me").split(" ")[:3]; check("セッション・画面に触れるか・自分の権限", me == [str(w.session_id()), b(w.has_input_desktop()), f"Some({w.own_integrity()})"], me)
ask.p.kill(); print(f"結果: {sum(results)}/{len(results)} 通過")
