"""AI との口: Rust 版（out/yubisaki.exe）と、いまの Python 版に同じことを頼み、返事を比べる。何も動かさない（一覧・読み取り・試し・失敗だけ）。試験の窓を 1 つ出す。窓の中身は表示しない"""
import json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from mcpclient import Client, check, results  # noqa: E402
T = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000); time.sleep(5)  # 読み比べる窓
P, R = Client(rust=False), Client(rust=True)
norm = lambda s: re.sub(r"（\d+ms）", "（ms）", s)
def both(name, args, n=6):
    """Python → Rust → Python。前後の Python が同じときだけ比べる"""
    for _ in range(n):
        a, b, c = (x.call(name, args, quiet=True) for x in (P, R, P)); f = lambda r: (norm(r[0]), len(r[1]), bool(r[2]), [i["mimeType"] for i in r[1]])
        if f(a) == f(c): return f(a), f(b)
        time.sleep(.3)
    return None, f(b)
hide = lambda s: re.sub(r"[^\W\d_]", "x", s)[:160]
def same(label, name, args):
    a, b = both(name, args)
    if a is None: print("  動いていて比べられない:", label); return
    d = "" if a == b else str([(hide(p), hide(q)) for p, q in zip(a[0].split("\n"), b[0].split("\n")) if p != q][:3]) + str((a[1:], b[1:])); check(label, a == b, d)
i = [x.rpc("initialize", {"protocolVersion": "2025-03-26"})["result"] for x in (P, R)]; [x["serverInfo"].pop("version") for x in i]; check("始めの挨拶（説明の文も）", i[0] == i[1]); check("道具の一覧と説明", P.rpc("tools/list")["result"] == R.rpc("tools/list")["result"]); check("知らない頼み", P.rpc("nazo")["error"] == R.rpc("nazo")["error"]); check("ping", R.rpc("ping")["result"] == {})
R.p.stdin.write('こわれた行\n{"jsonrpc":"2.0","method":"notifications/initialized"}\n\n'); same("こわれた行や知らせの後も、返事がずれない", "windows", {})
w, _, _, _ = P.call("windows", {}, quiet=True); ids = re.findall(r"^(w\d+) 「.*?」 (\S+) \d+x", w, re.M); lazy = ("chrome.exe", "claude.exe", "msedge.exe"); plain = [k for k, e in ids if e.lower() not in lazy]; print("  窓", len(ids), "読み比べる窓", len(plain))
for k in plain[:5]:
    for a in ({}, {"interactive": True}, {"find": "あ"}, {"under": 99999}, {"bounds": True}, {"tree": False, "image": True}, {"image": True, "bounds": True, "max_edge": 700}): same(f"読み取り {k} {json.dumps(a, ensure_ascii=False)}", "observe", {"window": k, **a})
same("画面全体の一覧", "observe", {"window": "screen", "image": False}); same("画面全体（日本語の名前・小さめ）", "observe", {"window": "画面", "image": False, "max_edge": 900})
W = "screen"; S = lambda *s: {"window": W, "steps": list(s)}
for label, a in [("手が空", {"window": W, "steps": []}), ("手が多すぎる", S(*[{"op": "wait"}] * 13)), ("無い窓", {"window": "そんな窓は無い", "steps": [{"op": "wait"}]}), ("窓の指定が空", {"window": "", "steps": [{"op": "wait"}]}), ("画面で ref", S({"op": "click", "ref": 3})), ("x,y が無い", S({"op": "click"})), ("x が数でない", S({"op": "click", "x": "あ", "y": 1})), ("画面の外", S({"op": "click", "x": 99999, "y": 5})), ("試し: 打つ", S({"op": "type", "text": "あ" * 50}, {"op": "key", "key": "ctrl+enter"}, {"op": "key", "key": "a"})), ("試し: 危ない文字", S({"op": "type", "text": "rm -rf /"}, {"op": "type", "text": "x"})), ("試し: お金の説明", {**S({"op": "key", "key": "enter"}), "note": "注文を確定する"})]: same(label, "act", a)
for k in plain[:3]:
    t = P.call("observe", {"window": k}, quiet=True)[0]; R.call("observe", {"window": k}, quiet=True); n = [int(x) for x in re.findall(r"^[ +~]\s*(\d+) \[", t, re.M)][:4]
    same(f"試し: 部品を押す {k}", "act", {"window": k, "steps": [{"op": "click", "ref": x} for x in n] + [{"op": "set_value", "ref": n[0], "text": "長い" * 40}, {"op": "scroll", "ref": n[0], "amount": -2}, {"op": "wait", "ms": 9}]} if n else {"window": k, "steps": [{"op": "wait"}]}); same(f"知らない部品 {k}", "act", {"window": k, "steps": [{"op": "click", "ref": 88888}]}); same(f"部品の番号が数でない {k}", "act", {"window": k, "steps": [{"op": "click", "ref": "あ"}]})
if len(plain) > 1: x = re.search(r"^[ +~]\s*(\d+) \[", P.call("observe", {"window": plain[1]}, quiet=True)[0], re.M); R.call("observe", {"window": plain[1]}, quiet=True); x and same("別の窓の部品", "act", {"window": plain[0], "steps": [{"op": "click", "ref": int(x[1])}]})
for label, n, a in [("起こさないアプリ", "open_app", {"name": "PowerShell"}), ("知らないアプリ", "open_app", {"name": "そんなアプリは無い"}), ("保存先がおかしい", "save_as", {"window": plain[0] if plain else ids[0][0], "path": "a.txt"}), ("保存先のフォルダが無い", "save_as", {"window": plain[0] if plain else ids[0][0], "path": "C:\\nai\\a.txt"}), ("閉じる窓が無い", "close_app", {"window": "そんな窓は無い"}), ("止まっていないのに再開", "resume", {}), ("引数が足りない", "observe", {}), ("知らない道具", "nazo", {})]: same(label, n, a)
a, b = (json.loads(x.call("status", {}, quiet=True)[0]) for x in (P, R)); check("様子", a == b, (a, b)); same("止める", "stop", {}); same("止めたあとの一覧", "windows", {})
P.p.kill(); R.p.kill(); T.kill(); print(f"結果: {sum(results)}/{len(results)} 通過")
