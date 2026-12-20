"""ブラウザで入力欄の外へ打たない試験（Gmail のショートカットで既読・スターが付いた件）。

Chrome で試験のページを開く。ページはキーを受けると題名に記録する（ショートカットが働いたかの代わり）。
"""
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
sys.coinit_flags = 0
from mcpclient import Client, check, results  # noqa: E402
from yubisaki import winapi as w, uia  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PAGE = """<!doctype html><meta charset=utf-8><title>打鍵の試験</title>
<input placeholder=普通の欄 style='width:300px'>
<div contenteditable style='border:1px solid;height:40px;width:300px'>編集できる</div>
<p style='height:300px'>ただの文</p>
<script>
let keys = 0;
document.addEventListener('keydown', e => {
  const t = e.target;
  if (!(t.tagName === 'INPUT' || t.isContentEditable)) { keys++; document.title = '打鍵の試験 外へ' + keys; }
});
</script>"""


def main():
    w.set_dpi_aware()  # 本体と同じ物理 px で位置を読む（しないと 125% で割った値になる）
    path = os.path.join(REPO, "out", "打鍵の試験.html")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(PAGE)
    if not os.path.exists(CHROME):
        print("Chrome が無いので飛ばします\n結果: 0/0 通過")
        return
    subprocess.Popen([CHROME, "--new-window", "file:///" + path.replace("\\", "/")])
    c = Client()
    hw = None
    try:
        c.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                             "clientInfo": {"name": "e2e", "version": "0"}})
        wid = None
        for _ in range(20):
            time.sleep(0.5)
            text, _, _, _ = c.tool("windows", quiet=True)
            m = re.search(r"^(w\d+) 「打鍵の試験", text, re.M)
            if m:
                wid = m.group(1)
                hw = next(i.hwnd for i in w.list_windows() if i.title.startswith("打鍵の試験"))
                break
        check("試験のページが開く", wid is not None)
        if not wid:
            return
        # Chrome は最初に読まれてから部品の木を作るので、位置が落ち着くまで読み直す
        prev = None
        for _ in range(25):  # Chrome は部品の木を作るのに時間がかかることがある
            time.sleep(0.6)
            snap = uia.Snapshot(hw, uia.Registry()).build()
            got = {}
            for n in snap.nodes:
                if n.name == "ただの文":
                    got["text"] = n.center
                elif n.kind == "edit" and n.name == "普通の欄":
                    got["input"] = n.center
                elif n.name == "編集できる":
                    got["ce"] = n.center
            if len(got) == 3 and got == prev:
                break
            prev = got
        check("ページの部品が読める", len(got) == 3, str(got))
        p_text, p_input, p_ce = got["text"], got["input"], got["ce"]

        # 1) ページ本体をクリックしてから打つ → 打たずに返す
        # 新しい窓は焦点がアドレスバー（入力欄）にあり、ページを押しても移るのが遅れることがある。
        # 焦点がページ本体へ移ったのを確かめてから打たせる（アドレスバーへ打つのは正しい動き）
        for _ in range(10):
            w.mouse_click(*p_text)
            time.sleep(0.4)
            if not uia.focus_editable()[0]:
                break
        out, _, _, _ = c.tool("act", window="screen", live=True,
                              steps=[{"op": "type", "text": "os"}])
        check("入力欄の外には打たない", "入力欄にカーソルがありません" in out, out)
        time.sleep(0.3)
        check("ページにキーが届いていない", "外へ" not in w.window_text(hw), w.window_text(hw))

        # 2) 窓の act で ref を付けずに打つ（焦点はページ本体のまま）→ 打たない
        w.mouse_click(*p_text)  # 焦点をページ本体へ（人の代わり）
        time.sleep(0.3)
        out, _, _, _ = c.tool("act", window=wid, live=True, steps=[{"op": "type", "text": "x"}])
        check("窓の act でも入力欄の外には打たない", "入力欄にカーソルがありません" in out, out)

        # 3) 入力欄・contenteditable を指して打つ → 打てる
        out, _, _, _ = c.tool("act", window="screen", live=True,
                              steps=[{"op": "type", "text": "普通の欄に打つ", "x": p_input[0], "y": p_input[1], "coords": "screen"}])
        check("普通の欄には打てる", "打ちました" in out and "失敗" not in out, out)
        out, _, _, _ = c.tool("act", window="screen", live=True,
                              steps=[{"op": "type", "text": "編集欄に打つ", "x": p_ce[0], "y": p_ce[1], "coords": "screen"}])
        check("contenteditable にも打てる", "打ちました" in out and "失敗" not in out, out)
        time.sleep(0.3)
        check("どの手でもページにキーが届いていない", "外へ" not in w.window_text(hw), w.window_text(hw))

        # 4) Chrome を開くと、開いている窓を使い、窓が増えない（毎回新しい窓が開くのを嫌われた）
        n_before = sum(1 for i in w.list_windows() if i.exe.lower() == "chrome.exe")
        out, _, _, _ = c.call("open_app", {"name": "Google Chrome"})
        time.sleep(1.0)
        n_after = sum(1 for i in w.list_windows() if i.exe.lower() == "chrome.exe")
        check("Chrome は開いている窓を使う", "開いている" in out and n_after == n_before, f"{n_before}→{n_after} {out[:200]}")
    finally:
        if hw and w.user32.IsWindow(hw):
            w.post_close(hw)
        c.close()
    print(f"結果: {sum(results)}/{len(results)} 通過")


if __name__ == "__main__":
    main()
