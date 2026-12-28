"""確認の窓の見た目: いまの版と Rust 版を順に出し、窓だけを撮って out に置く（人が見比べるため）。何も押さず、すぐ閉じる"""
import json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(HERE); sys.path.insert(0, REPO); sys.path.insert(0, HERE)
from mcpclient import check, results  # noqa: E402
from yubisaki import png, winapi as w  # noqa: E402
w.set_dpi_aware(); OUT = os.path.join(REPO, "out"); fg = w.foreground()
A = {"ask": {"title": "お買い物 - Chrome", "message": "次の操作をしてよいですか？\n「注文を確定する」ボタンを押す", "detail": "窓: お買い物 - Chrome\n理由: 押す部品に「注文」とあります: 注文を確定する\n説明: 頼まれた牛乳を 2 本買う（合計 498 円）", "timeout": 60}, "pause": {"title": "一時停止", "message": "一時停止しています", "detail": "Escキーが2回押されたので、手を止めて待っています。そのあいだは自由に操作してかまいません。続けるときは「再開する」を押してください。", "timeout": 840, "yes": "再開する", "no": "やめる", "heading": "YUBISAKI は待っています", "kind": "pause"}}
for k, a in A.items():
    for v, cmd in (("py", [sys.executable, "-I", os.path.join(REPO, "yubisaki", "confirm.py")]), ("rs", [os.path.join(OUT, "yubisaki.exe"), "--ask"])):
        p = subprocess.Popen(cmd + [json.dumps(a, ensure_ascii=False)], creationflags=0x08000000); h = None; t = time.time()
        while not h and time.time() - t < 8: time.sleep(.1); h = next((i for i in w.find_windows("yubisaki の確認") if i.pid == p.pid or v == "py"), None)
        took = time.time() - t; time.sleep(1.2); check(f"{k} {v} が前に出た", bool(h) and w.foreground() == h.hwnd); print(f"  出るまで {took:.1f} 秒")
        if h: wd, ht, rgb, _ = w.capture_window(h.hwnd, 2000); open(os.path.join(OUT, f"ask-{k}-{v}.png"), "wb").write(png.encode_rgb(wd, ht, rgb)); w.post_close(h.hwnd)
        try: code = p.wait(5)
        except subprocess.TimeoutExpired: code = None; p.kill()
        check(f"{k} {v} は、閉じると「やめる」", code == 1, code)
w.bring_to_front(fg); print(f"結果: {sum(results)}/{len(results)} 通過")
