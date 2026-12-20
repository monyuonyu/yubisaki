"""画像の座標で押す・キーの組み合わせ・ドラッグ・Edge のスクロール。"""
import os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcpclient import Client, check, ref_of, wait_window, results, HERE

tp = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "試験", "target.ps1")],
                      creationflags=0x08000000)
edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
c = Client()
wid = eid = None
try:
    wid = wait_window(c, "試験の窓")
    tree, imgs, _, _ = c.tool("observe", window=wid, image=True, bounds=True)
    m = re.search(r"\[button\] 押す @(\d+),(\d+) (\d+)x(\d+)", tree)
    check("画像の座標で部品の位置が出る", m is not None and len(imgs) == 1, tree)
    if m:
        x, y, bw, bh = map(int, m.groups())
        r_name = ref_of(tree, "edit", "お名前")
        out, _, _, _ = c.tool("act", window=wid, live=True, steps=[
            {"op": "set_value", "ref": r_name, "text": "座標"},
            {"op": "click", "x": x + bw // 2, "y": y + bh // 2, "coords": "image", "expect": {"text": "押されました: 座標"}}])
        check("画像の座標でマウスで押せる", "マウスで" in out and "期待どおり" in out, out)
    r_memo = ref_of(tree, "edit", "メモ")
    out, _, _, _ = c.tool("act", window=wid, live=True, steps=[{"op": "drag", "ref": r_memo, "to_x": 10, "to_y": 10, "coords": "image"}])
    check("ドラッグできる", "ドラッグしました" in out, out)
    c.tool("close_app", window=wid); wid = None

    subprocess.Popen([edge, "--user-data-dir=" + os.path.join(os.environ["LOCALAPPDATA"], "yubisaki-test-edge"), "--no-first-run",
                      "--no-default-browser-check", "--new-window", "--disable-features=CalculateNativeWinOcclusion",
                      "file:///" + os.path.join(HERE, "試験", "page.html").replace("\\", "/")])
    eid = wait_window(c, r"試験のページ[^」]*")
    # Ctrl+A（試験の窓の古い部品は Ctrl+A に対応していないので、Edge の本文の欄で）
    t, _, _, _ = c.tool("observe", window=eid, find="本文")
    r_body = ref_of(t, "edit", "本文")
    out, _, _, _ = c.tool("act", window=eid, live=True, steps=[
        {"op": "type", "ref": r_body, "text": "古い文"}, {"op": "key", "key": "ctrl+a"}, {"op": "type", "text": "新しい文"}])
    t2, _, _, _ = c.tool("observe", window=eid, find="本文")
    check("Ctrl+A で選んで打ち直せる", '本文 = "新しい文"' in t2, t2 + out)
    t, _, _, _ = c.tool("observe", window=eid, find="項目 1", interactive=True)
    r1 = ref_of(t, "link", "項目 1")
    check("最初は項目 1 が画面内", r1 is not None and re.search(r"\[link\] 項目 1 (?!\d).*画面外", t) is None, t)
    out, _, _, _ = c.tool("act", window=eid, live=True, steps=[{"op": "scroll", "ref": r1, "amount": 15}, {"op": "wait", "ms": 400}])
    t, _, _, _ = c.tool("observe", window=eid, find="項目 1", interactive=True)
    check("スクロールすると項目 1 が画面外へ", re.search(r"\[link\] 項目 1 \(画面外", t) is not None, t + out)
finally:
    for x in (wid, eid):
        if x:
            c.tool("close_app", window=x)
    c.close()
    if tp.poll() is None:
        tp.kill()
print(f"結果: {sum(results)}/{len(results)} 通過")
sys.exit(0 if all(results) else 1)
