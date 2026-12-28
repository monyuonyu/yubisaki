"""常駐アプリの Rust 版（yubisaki-app.exe）: 見た目・青い印・入力欄・本物の頼みごと。いまの常駐アプリは止めず、別の置き場と番号で動かす。
絵は小窓だけを撮って out に置く。頼みごとは電卓 1 回（本人の Claude Code を使う）。 先に out へ yubisaki.exe と yubisaki-app.exe を"""
import json, os, re, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE); OUT = os.path.join(REPO, "out"); sys.path.insert(0, REPO); sys.path.insert(0, HERE)
os.environ["YUBISAKI_PORT"] = "47199"; os.environ["YUBISAKI_HOME"] = H = tempfile.mkdtemp(prefix="yb-"); os.environ["YUBISAKI_NO_APP"] = "1"
from mcpclient import check, results  # noqa: E402
from yubisaki import png, uia, winapi as w  # noqa: E402
w.set_dpi_aware(); APP = os.path.join(OUT, "yubisaki-app.exe"); procs = []
def run(*a): p = subprocess.Popen([APP, *a], creationflags=0x08000000); procs.append(p); return p
def panel(p, s=10):
    t = time.time()
    while time.time() - t < s:
        h = next((i for i in w.find_windows("yubisaki") if i.pid == p.pid and i.cls == "yubisaki-app"), None)
        if h: return h
        time.sleep(.2)
def pic(h, n): wd, ht, rgb, _ = w.capture_window(h, 2000); open(os.path.join(OUT, n), "wb").write(png.encode_rgb(wd, ht, rgb))
def end(p): subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=0x08000000); time.sleep(.5)
fg = w.foreground()
try:
    p = run("--demo"); h = panel(p); check("小窓が出る", bool(h)); time.sleep(1.5); pic(h.hwnd, "app-busy.png"); check("前に出て、入力欄に焦点がある", w.foreground() == h.hwnd and uia.focus_editable()[0], w.window_text(w.foreground())); s = uia.Snapshot(h.hwnd, uia.Registry()).build(); check("入力欄が、Windows から文字の欄に見える", any(n.kind == "edit" for n in s.nodes))
    q = run(); time.sleep(1.5); check("2 つ目は動かない（二重に起きない）", q.poll() == 0, q.poll())
    j = json.load(open(os.path.join(H, "app.json"))); check("自分の番号を書いている", j["pid"] == p.pid and j["start"] == w.process_start_time(p.pid))
    r = subprocess.run([sys.executable, "-X", "utf8", "-I", os.path.join(HERE, "e2e_cursor.py")], capture_output=True, encoding="utf-8", timeout=60, creationflags=0x08000000).stdout; print(r); check("青い印の試験が全部通る", re.search(r"結果: (\d+)/\1 通過", r) is not None)
    call = lambda *m: (lambda r: ([json.loads(l) for l in r.stdout.splitlines()], r.returncode, r.stderr))(subprocess.run([os.path.join(OUT, "yubisaki.exe"), "--call"], input="\n".join(json.dumps(x, ensure_ascii=False) for x in m) + "\n", capture_output=True, encoding="utf-8", timeout=30, creationflags=0x08000000)); T = lambda n, k, **a: {"jsonrpc": "2.0", "id": n, "method": "tools/call", "params": {"name": k, "arguments": a}}
    t = time.time(); a, c, e = call(T(1, "windows"), T(2, "observe", window="screen")); took = time.time() - t; check("離れた所からの口: 一覧と画面の絵", c == 0 and [x["id"] for x in a] == [1, 2] and "result" in a[0] and a[1]["result"]["content"][1]["type"] == "image", (c, e, str(a)[:200])); print(f"  {took:.2f} 秒"); k = re.search(r"^(w\d+) ", a[0]["result"]["content"][0]["text"], re.M)[1]
    b, _, _ = call(T(3, "act", window=k, steps=[{"op": "wait"}])); check("呼び直しても、窓の番号を覚えている", "試し" in b[0]["result"]["content"][0]["text"], b); d, _, _ = call({"x": 1}); check("おかしな頼みは、訳を返す", "error" in d[0]); s = json.loads(call(T(4, "status"))[0][0]["result"]["content"][0]["text"]); check("ご本人の画面で動いている", s["セッション"] == w.session_id() and s["画面"] and s["見張り"], s)
    w.bring_to_front(h.hwnd); time.sleep(.3)
    if w.foreground() == h.hwnd: w.send_keys([(0x1B, False), (0x1B, True)]); time.sleep(.4); check("Esc で隠れる", not w.user32.IsWindowVisible(h.hwnd))
    end(p); os.path.exists(os.path.join(H, "app.json")) and os.remove(os.path.join(H, "app.json"))
    T = os.path.join(H, "said.txt"); p = run("--ask", "電卓で 123×45 を計算して、答えを教えて。終わったら電卓は閉じて", "--exit-when-done", "--transcript", T); t = time.time(); mid = False
    while p.poll() is None and time.time() - t < 150:
        time.sleep(1); h = panel(p, 1)
        if h and not mid and time.time() - t > 12: pic(h.hwnd, "app-work.png"); mid = True
    took = time.time() - t; said = open(T, encoding="utf-8").read() if os.path.exists(T) else ""; print(said); print(f"  {took:.0f} 秒"); check("本物の頼みごとが最後まで通る（123×45 = 5,535）", re.search(r"\[answer\].*5,?535", said, re.S) is not None and p.poll() == 0, (p.poll(), said[-300:])); check("途中の手が出る", "[step]" in said); check("終わると、残り物が無い", not os.path.exists(os.path.join(H, "app.json")) and not [i for i in w.list_windows() if i.title == "電卓"])
finally:
    [end(p) for p in procs if p.poll() is None]; w.bring_to_front(fg); L = os.path.join(H, "log")
    for f in sorted(os.listdir(L)) if os.path.isdir(L) else []:
        if f.startswith("app-"): print(open(os.path.join(L, f), encoding="utf-8").read())
    subprocess.run(["cmd", "/c", "rmdir", "/s", "/q", H], creationflags=0x08000000)
print(f"結果: {sum(results)}/{len(results)} 通過")
