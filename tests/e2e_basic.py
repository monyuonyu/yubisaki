"""通しの試験: 試験の窓を開き、MCP の道具を本物のやり取りで呼んで確かめる。

Windows の画面のセッションで走らせる（tools/wrun.sh tests/e2e_basic.py）。
撮るのは試験の窓だけ。終わったら試験の窓を閉じる。
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "out")
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f" ― {detail}" if detail and not ok else ""))


class Client:
    def __init__(self):
        self.p = subprocess.Popen([sys.executable, "-X", "utf8", "-I", os.path.join(REPO, "yubisaki", "__main__.py")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
        self.n = 0

    def rpc(self, method, params=None):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}},
                                      ensure_ascii=False) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def tool(self, name, quiet=False, **args):
        t0 = time.perf_counter()
        r = self.rpc("tools/call", {"name": name, "arguments": args})["result"]
        ms = (time.perf_counter() - t0) * 1000
        text = "\n".join(c["text"] for c in r["content"] if c["type"] == "text")
        imgs = [c for c in r["content"] if c["type"] == "image"]
        if not quiet:
            print(f"--- {name} {json.dumps(args, ensure_ascii=False)[:160]}  [{ms:.0f}ms]{' ERROR' if r.get('isError') else ''}")
            print(text)
        return text, imgs, r.get("isError", False), ms

    def close(self):
        self.p.stdin.close()
        self.p.wait(5)


def ref_of(tree, kind, name):
    m = re.search(rf"^[ +~]\s*(\d+) \[{kind}\] {re.escape(name)}", tree, re.M)
    return int(m.group(1)) if m else None


def main():
    os.makedirs(OUT, exist_ok=True)
    target = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               os.path.join(HERE, "試験", "target.ps1")], creationflags=0x08000000)  # 黒い窓なし
    c = Client()
    try:
        init = c.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                    "clientInfo": {"name": "e2e", "version": "0"}})
        check("initialize", init["result"]["serverInfo"]["name"] == "yubisaki")
        tools = c.rpc("tools/list")["result"]["tools"]
        check("道具が8つ", len(tools) == 8, str(len(tools)))

        wid = None
        for _ in range(10):
            time.sleep(1)
            text, _, _, _ = c.tool("windows", quiet=True)
            m = re.search(r"^(w\d+) 「試験の窓」.*$", text, re.M)
            if m:
                print("--- windows（試験の窓の行だけ）\n" + m.group(0))
                wid = m.group(1)
                break
        check("試験の窓が一覧に出る", wid is not None)
        if not wid:
            return

        tree, _, err, ms_tree = c.tool("observe", window=wid)
        check("observe が通る", not err)
        check("パスワードの値が出ない", "ひみつ123" not in tree)
        check("パスワード欄に印", "パスワード" in tree)
        r_name, r_push, r_send = ref_of(tree, "edit", "お名前"), ref_of(tree, "button", "押す"), ref_of(tree, "button", "送信する")
        r_memo, r_chk = ref_of(tree, "edit", "メモ"), ref_of(tree, "checkbox", "お知らせを受け取る")
        r_pw = ref_of(tree, "edit", "パスワード")
        check("部品の番号が取れる", None not in (r_name, r_push, r_send, r_memo, r_chk, r_pw),
              str((r_name, r_push, r_send, r_memo, r_chk, r_pw)))

        dry, _, err, _ = c.tool("act", window=wid, steps=[
            {"op": "set_value", "ref": r_name, "text": "山田 太郎"},
            {"op": "click", "ref": r_push}, {"op": "click", "ref": r_send}])
        check("試しでは動かさない", "本番" not in dry.splitlines()[0] and "まだ押されていません" in c.tool("observe", window=wid)[0])
        check("送信は確認が要ると出る", re.search(r"3\. .*送信する.*確認が出ます", dry) is not None)

        live, _, err, ms_act = c.tool("act", window=wid, live=True, steps=[
            {"op": "set_value", "ref": r_name, "text": "山田 太郎"},
            {"op": "click", "ref": r_push, "expect": {"text": "押されました: 山田 太郎"}}])
        check("UIA で入れて押せる", "期待どおり" in live and not err)
        check("ポインタを動かさずに押す", "ポインタは動かしていません" in live)

        live, _, err, _ = c.tool("act", window=wid, live=True, steps=[
            {"op": "type", "ref": r_memo, "text": "日本語の入力テスト、漢字とカナ。"}])
        tree2, _, _, _ = c.tool("observe", window=wid)
        check("日本語をキーボードとして打てる", "日本語の入力テスト、漢字とカナ。" in tree2, live)
        check("act の結果に差分の印が付く", re.search(r"^~.*メモ", live, re.M) is not None, live)

        deny, _, _, _ = c.tool("act", window=wid, live=True, steps=[{"op": "set_value", "ref": r_pw, "text": "x"}])
        check("パスワード欄には入れない", "やめました" in deny)

        bad, _, _, _ = c.tool("act", window=wid, steps=[{"op": "type", "ref": r_memo, "text": "Remove-Item C:\\ -Recurse"}])
        check("危ないコマンドの文字は打たない", "やめました" in bad)

        keyask, _, _, _ = c.tool("act", window=wid, steps=[{"op": "key", "key": "alt+f4"}])
        check("Alt+F4 は確認が要る", "確認が出ます" in keyask)

        live, _, err, _ = c.tool("act", window=wid, live=True, steps=[
            {"op": "click", "ref": r_chk, "mouse": True, "expect": {"text": "お知らせを受け取る"}}])
        tree3, _, _, _ = c.tool("observe", window=wid)
        check("マウスで本当にクリックできる", "マウスで" in live and re.search(r"お知らせを受け取る \(.*オン", tree3) is not None, live)

        _, imgs, err, ms_img = c.tool("observe", window=wid, tree=False, image=True)
        check("窓だけの画像が撮れる", len(imgs) == 1 and not err)
        if imgs:
            import base64
            with open(os.path.join(OUT, "e2e_window.png"), "wb") as f:
                f.write(base64.b64decode(imgs[0]["data"]))

        st, _, _, _ = c.tool("status")
        check("見張りが生きている", '"見張り": true' in st)

        closed, _, _, _ = c.tool("close_app", window=wid)
        check("閉じられる", "閉じました" in closed)
        print(f"時間: observe(木) {ms_tree:.0f}ms / act 2手 {ms_act:.0f}ms / 画像 {ms_img:.0f}ms")
    finally:
        c.close()
        if target.poll() is None:
            target.kill()
    print(f"結果: {sum(results)}/{len(results)} 通過")


if __name__ == "__main__":
    main()
    sys.exit(0 if all(results) else 1)
