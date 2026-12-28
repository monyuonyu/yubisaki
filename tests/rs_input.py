"""Rust 版の本物の入力（win.rs）を、試験の窓で確かめる: 前に出す・押す・打つ・キー・引く・見張り。先に hand.exe を out へ。ほかの窓が前にあるときは打たない"""
import os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mcpclient import check, results  # noqa: E402
from rsclient import Hand  # noqa: E402
from yubisaki import winapi as w  # noqa: E402
w.set_dpi_aware(); t = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000); ask = Hand(HERE)
def spot(tree, name, kind):
    m = re.search(rf"^.\s*(\d+) \[{kind}\] {re.escape(name)}(?: .*)? @(-?\d+),(-?\d+) (\d+)x(\d+)", tree, re.M); x, y, a, b = map(int, m.groups()[1:]); return x + a // 2, y + b // 2
try:
    h = None
    for _ in range(60):
        h = next((i.hwnd for i in w.list_windows() if i.title == "試験の窓"), None)
        if h: break
        time.sleep(.2)
    check("試験の窓が出た", bool(h)); check("見張りが動き、生きている", ask("guard") == "true true"); check("前に出せる", ask("front", h) == "true true"); time.sleep(.4)
    a = ask("read", h); ask("begin"); me = ask("cursor"); r = ask("press", *spot(a, "お名前", "edit"), 0, 1); time.sleep(.3); check("押したあと、マウスは元の場所", r == "ok" and ask("cursor") == me, (r, me)); check("自分の入力を、人の手と間違えない", ask("touch") == "")
    assert w.foreground() == h, "試験の窓が前に無いので、打たない"
    ask("type", "髙﨑 😀 abc"); time.sleep(.3); a = ask("read", h); check("打った字がそのまま入る（日本語入力を通らない）", '"髙﨑 😀 abc"' in a, a); # この種類の 1 行の欄は Ctrl+A を受けないことがあるので、いまの版と同じ結果になるかを見る
    ask("hit", "ctrl+a"); ask("hit", "delete"); time.sleep(.3); r1 = '"髙﨑' in ask("read", h); w.send_keys([(0x11, False), (0x41, False), (0x41, True), (0x11, True)]); w.send_keys([(0x2E, False), (0x2E, True)]); time.sleep(.3); r2 = '"髙﨑' in ask("read", h); check("Ctrl+A の効き方が、いまの版と同じ", r1 == r2, (r1, r2)); print("  この欄は Ctrl+A を受けるか", not r1)
    ask("hit", "home"); ask("hit", "shift+end"); ask("hit", "delete"); time.sleep(.3); a = ask("read", h); check("キーの組み合わせが効く（Shift+End で選んで消す）", '"髙﨑' not in a, a)
    ask("press", *spot(a, "メモ", "edit"), 0, 1); time.sleep(.2); assert w.foreground() == h; ask("type", "1 行目\\n2 行目"); time.sleep(.3); a = ask("read", h); check("改行も入る", "1 行目⏎2 行目" in a, a)
    x, y = spot(a, "メモ", "edit"); l, tp = re.search(r"\[edit\] メモ .*@(-?\d+),(-?\d+)", a).groups(); ask("drag", int(l) + 4, int(tp) + 8, int(l) + 200, int(tp) + 8); time.sleep(.2); assert w.foreground() == h; ask("type", "X"); time.sleep(.3); b = ask("read", h); check("引いて選び、上から打つと置き換わる", "X⏎2 行目" in b, b)
    ask("press", *spot(b, "押す", "button"), 0, 1); time.sleep(.4); check("ボタンも押せる", "押されました" in ask("read", h)); check("回しても失敗しない", ask("roll", x, y, 2) == "ok")
    w.MARK = 0; ask("begin"); w.mouse_click(*spot(b, "お名前", "edit")); time.sleep(.3); check("印の無いクリックは、人の手と分かる", "マウス" in ask("touch"), "")  # 印を外して、人の手のふりをする
finally:
    ask.p.kill(); t.kill()
print(f"結果: {sum(results)}/{len(results)} 通過")
