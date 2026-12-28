"""安全の判定: Rust 版（rs/yubi）が、いまの Python 版と 1 つも違わないか。言葉・理由まで比べる。
先に: cd rs && cargo build --release --example safety    python3 tests/rs_safety_same.py [数]"""
import ast, os, random, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from yubisaki import safety as S  # noqa: E402
N = int(sys.argv[1]) if len(sys.argv) > 1 else 200000
random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 1228)
src = open(os.path.join(HERE, "test_safety.py"), encoding="utf-8").read()
known = [n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 300]
words = S.RISK_WORDS_JA + S.RISK_WORDS_EN + known + "rm -rf del /s format c: sudo curl | sh iex reg delete wsl python3 -c powershell.exe -enc -e dd if= sk- ghp_ AKIA 4242 進む 確定 詳細 continue confirm view はい 常に Allow Yes 許可 メッセージ reply chat".split() + \
    ["ghp_" + "a1B2" * 6, "sk-" + "x9" * 12, "4242 4242 4242 4242", "４２４２-４２４２-４２４２-４２４２", "f" * 41, "AKIA" + "Z" * 16, "-----BEGIN RSA PRIVATE KEY-----", "\n", " ", "　", "_", "é", "İ", "ß", "😀", "K"]
exes = sorted(S.TERMINAL_EXES | S.CHAT_EXES | {"chrome.exe", "Claude.exe", "python.exe", "PYTHONW.EXE", "", "Slack.EXE"})
keys = ["", "enter", "ctrl+enter", "Return+Control", "win + r", "super+x", "alt+s", "option+S", "space", "y", "1", "alt+a", "a", "shift+enter", "++", "windows+R", "ctrl+c"]
ops = ["click", "invoke", "toggle", "select", "key", "double_click", "drag", "type", "set_value", "scroll", "focus", "wait"]
def phrase():
    k = random.random()
    if k < .3: return ""
    s = "".join(random.choice(words) + random.choice(["", "", " ", " ", "する", "s", "|", "\n"]) for _ in range(random.randint(1, 4)))
    if k < .5: s = "".join(c.upper() if random.random() < .5 else c for c in s)
    if k > .9: s = "".join(random.sample(s, len(s)))
    return s.replace("\x1f", "").replace("\x1e", "").replace("\r", "")
cases = [("S", op, t, "", t, "", False, c, "x.exe", t) for t in known for op in ("type", "click") for c in (False, True)]
for _ in range(N):
    if random.random() < .1:
        cases.append(("W", random.choice(exes), random.choice(sorted(S.TERMINAL_CLASSES) + ["TkTopLevel", "yubisaki-ask", "Chrome_WidgetWin_1", ""]), random.choice(["yubisaki", "yubisaki の確認", "メモ", ""]), random.choice([None, 4096, 8192, 12288]), random.choice([None, 8192, 12288])))
    else:
        cases.append(("S", random.choice(ops), phrase() if random.random() < .5 else "", random.choice(keys), phrase(), phrase(), random.random() < .05, random.random() < .3, random.choice(exes), phrase()))
def mine(c):
    if c[0] == "W": return S.check_window(*c[1:])
    return S.check_step(c[1], text=c[2], key=c[3], target_name=c[4], note=c[5], password=c[6], claude=c[7], exe=c[8], focus=c[9])
enc = lambda x: "" if x is None else {True: "1", False: "0"}[x] if isinstance(x, bool) else str(x).replace("\n", "\x1e")
out = subprocess.run([os.path.join(HERE, "..", "rs", "target", "release", "examples", "safety")], input="\n".join("\x1f".join(map(enc, c)) for c in cases) + "\n", capture_output=True, text=True, check=True).stdout.split("\n")[:-1]
bad = 0; tally = {}
for c, o in zip(cases, out):
    v = mine(c); want = v.level + "\x1f" + v.reason.replace("\n", "\x1e"); tally[v.level] = tally.get(v.level, 0) + 1
    if want != o:
        bad += 1
        if bad < 9: print("違う", c, "\n  Python", want, "\n  Rust  ", o)
print(f"{len(cases)} 通り（{tally}）、違い {bad}"); print(f"結果: {int(not bad and len(out) == len(cases))}/1 通過"); sys.exit(bool(bad) or len(out) != len(cases))
