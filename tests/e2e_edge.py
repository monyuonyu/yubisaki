"""Edge（試験専用のプロファイル）の日本語のフォームを、MCP で操作する。作者の Edge には触らない。"""
import os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcpclient import Client, check, ref_of, wait_window, results, HERE

edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
prof = os.path.join(os.environ["LOCALAPPDATA"], "yubisaki-test-edge")
subprocess.Popen([edge, "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check", "--new-window",
                  # 作者が別の窓を使っていて試験の窓が隠れても、ページを描き続けさせる
                  "--disable-features=CalculateNativeWinOcclusion",
                  "file:///" + os.path.join(HERE, "試験", "page.html").replace("\\", "/")])
c = Client()
c.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "e2e", "version": "0"}})
wid = None
try:
    wid = wait_window(c, r"試験のページ[^」]*")
    check("Edge の窓が出る", wid is not None)
    tree, _, err, ms = c.tool("observe", window=wid, interactive=True)
    check("ページの部品が読める（最初の observe から）", "確認する" in tree and "お名前" in tree, tree[:300])
    check("パスワードの値が出ない", "ひみつ" not in tree)
    r_name, r_kind = ref_of(tree, "edit", "お名前"), ref_of(tree, "combobox", "ご用件")
    r_chk, r_body = ref_of(tree, "checkbox", "控えをメールで受け取る"), ref_of(tree, "edit", "本文")
    r_ok, r_send = ref_of(tree, "button", "確認する"), ref_of(tree, "button", "送信する")
    check("番号が取れる", None not in (r_name, r_kind, r_chk, r_body, r_ok, r_send), str((r_name, r_kind, r_chk, r_body, r_ok, r_send)))
    found, _, _, _ = c.tool("observe", window=wid, find="項目 199")
    check("find で探せる", "項目 199" in found and len(found.splitlines()) <= 4, found)
    out, _, err, ms_act = c.tool("act", window=wid, live=True, steps=[
        {"op": "set_value", "ref": r_name, "text": "鈴木 花子"},
        {"op": "toggle", "ref": r_chk},
        {"op": "type", "ref": r_body, "text": "日本語で本文を書きました。"},
        {"op": "click", "ref": r_ok, "expect": {"text": "確認しました: 鈴木 花子"}}])
    check("フォームに入れて確認を押せる", "期待どおり" in out, out)
    tree2, _, _, _ = c.tool("observe", window=wid, find="本文")
    check("本文に日本語が入った", "日本語で本文を書きました。" in tree2, tree2)
    dry, _, _, _ = c.tool("act", window=wid, steps=[{"op": "click", "ref": r_send}])
    check("送信は確認が要る", "確認が出ます" in dry)
    _, imgs, err, _ = c.tool("observe", window=wid, tree=False, image=True)
    check("Edge の窓の画像が撮れる", len(imgs) == 1 and not err)
    if imgs:
        import base64
        os.makedirs(os.path.join(os.path.dirname(HERE), "out"), exist_ok=True)
        open(os.path.join(os.path.dirname(HERE), "out", "e2e_edge.png"), "wb").write(base64.b64decode(imgs[0]["data"]))
finally:
    if wid:
        c.tool("close_app", window=wid)
    c.close()
print(f"結果: {sum(results)}/{len(results)} 通過")
sys.exit(0 if all(results) else 1)
