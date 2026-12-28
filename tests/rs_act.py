"""Rust 版の「押す・入れる」（rs/yubi の uia::act）を、試験の窓で確かめる。先に hand.exe を C:\\skydive-lab\\yubisaki-repo\\out へ。押すのは試験の窓とその中の窓だけ"""
import os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mcpclient import check, results  # noqa: E402
from yubisaki import winapi as w  # noqa: E402
w.set_dpi_aware()
t = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000)
p = subprocess.Popen([os.path.join(os.path.dirname(HERE), "out", "hand.exe")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=0x08000000)
def ask(*a):
    p.stdin.write(("\x1f".join(map(str, a)) + "\n").encode()); p.stdin.flush(); o = bytearray()
    while (c := p.stdout.read(1)) and c != b"\x1e": o += c
    return o.decode("utf-8")
def win(title, s=12):
    for _ in range(s * 5):
        h = next((i.hwnd for i in w.list_windows() if i.title == title), None)
        if h: return h
        time.sleep(.2)
ref = lambda tree, kind, name: (m := re.search(rf"^.\s*(\d+) \[{kind}\] {re.escape(name)}(?: |$)", tree, re.M)) and int(m[1])
try:
    h = win("試験の窓"); check("試験の窓が出た", bool(h)); a = ask("read", h); check("パスワードの値が出ない・印は出る", "ひみつ" not in a and re.search(r"\[edit\] パスワード .*パスワード", a) is not None, a)
    name, push, chk, memo, pw, save = (ref(a, *x) for x in [("edit", "お名前"), ("button", "押す"), ("checkbox", "お知らせを受け取る"), ("edit", "メモ"), ("edit", "パスワード"), ("button", "保存…")]); check("部品の番号が取れる", None not in (name, push, chk, memo, pw, save))
    r = [ask("do", name, "set_value", "髙﨑 😀 太郎"), ask("do", push, "invoke", "")]; time.sleep(.4); b = ask("read", h); check("文字を入れて押すと、届く", "押されました: 髙﨑 😀 太郎" in b, (r, b)); check("番号は変わらず、変わった部品に印", ref(b, "edit", "お名前") == name and re.search(rf"^~\s*{name} ", b, re.M) is not None, b)
    w.bring_to_front(h); time.sleep(.4)  # ほかの窓の下にあると、その窓の部品を答える
    x, y = map(int, re.search(rf"^.\s*{push} .*@(-?\d+),(-?\d+)", b, re.M).groups()); check("画面の点から、押す部品の名前が分かる", ask("at", x + 8, y + 8) == '("押す", "button")', ask("at", x + 8, y + 8))
    ask("do", chk, "toggle", ""); time.sleep(.3); c = ask("read", h); check("チェックが入る", re.search(rf"{chk} \[checkbox\] .*オン", c) is not None, c)
    q = ask("do", pw, "set_value", "x"); check("パスワードの欄には入れない", "Err" in q and "ご本人" in q, q); check("使えない働きは、訳を返す", "Err" in ask("do", name, "toggle", "")); check("知らない部品", ask("do", 99999, "invoke", "") == "無い部品")
    w.bring_to_front(h); time.sleep(.3); ask("do", memo, "focus", ""); time.sleep(.3); f = ask("focus"); check("焦点が欄にあると分かる", f.startswith("(true") and "メモ" in f, f)
    s0 = time.time(); q = ask("do", save, "invoke", ""); took = time.time() - s0; d = win("名前を付けて保存", 10); check("閉じるまで戻らない窓を開いても、待たされない", took < 6 and bool(d), (took, q))
    if d:
        old = ask("read", h); g = ask("read", d); combo = re.findall(r"(\d+) \[combobox\] [^\n]*閉", g); check("保存の窓も読める", len(combo) >= 1, g[:300]); k = combo[-1]; ask("do", k, "expand", ""); time.sleep(.5); g2 = ask("read", d); check("一覧を開ける", re.search(rf"{k} \[combobox\] .*開", g2) is not None); ask("do", k, "expand", ""); time.sleep(.5); check("もう一度で閉じる", re.search(rf"{k} \[combobox\] .*閉", ask("read", d)) is not None)
        no = ref(ask("read", d), "button", "キャンセル"); q = ask("do", no, "invoke", ""); time.sleep(1); check("キャンセルで閉じる", win("名前を付けて保存", 1) is None, q)
finally:
    p.kill(); t.kill()
print(f"結果: {sum(results)}/{len(results)} 通過")
