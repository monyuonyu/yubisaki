"""往復を減らす道具の試験: open_app の steps と save_as。

メモ帳で試す。メモ帳は前回のタブ（ご本人のもの）を復元して開くことがあるので、窓ごとは閉じない。
試験で作ったタブだけ Ctrl+W で閉じる。
"""
import os
import re
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
sys.coinit_flags = 0
from mcpclient import Client, check, results  # noqa: E402
from yubisaki import winapi as w  # noqa: E402

LAYOUT = os.path.join(os.environ.get("TEMP", "."), "yubisaki-confirm-layout.json")
os.environ["YUBISAKI_CONFIRM_LAYOUT"] = LAYOUT  # 確認の窓がボタンの場所を書き出す（試験だけ）


def confirm_button(name, wait=5.0):
    """確認の窓のボタンの場所（画面の物理 px）。窓が書き出すのを待つ。"""
    import json as _json
    end = time.time() + wait
    while time.time() < end:
        try:
            pos = _json.load(open(LAYOUT, encoding="utf-8"))
            if name in pos:
                return pos[name]
        except (OSError, ValueError):
            pass
        time.sleep(0.1)
    return None


DIR = os.path.join(REPO, "out", "試験の保存")
PATH = os.path.join(DIR, "まとめて保存.txt")


def press_confirm(answer):
    """確認の窓が出たら、指定のボタンをマウスで押す（人の代わり）。"""
    if os.path.exists(LAYOUT):
        os.remove(LAYOUT)
    t0 = time.time()
    while time.time() - t0 < 20:
        for i in w.find_windows("yubisaki の確認"):
            if True:
                time.sleep(0.8)
                x, y = confirm_button(answer)
                w.mouse_click(x, y)
                return
        time.sleep(0.2)


def main():
    w.set_dpi_aware()  # 確認の窓はボタンの場所を物理 px で書き出す
    os.makedirs(DIR, exist_ok=True)
    if os.path.exists(PATH):
        os.remove(PATH)
    c = Client()
    try:
        c.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                             "clientInfo": {"name": "e2e", "version": "0"}})
        t0 = time.perf_counter()
        out, _, err, _ = c.call("open_app", {"name": "メモ帳", "steps": [
            {"op": "key", "key": "ctrl+n"}, {"op": "type", "text": "まとめて打った文\n2行目"}]})
        print(f"[open_app+steps {time.perf_counter() - t0:.1f}秒]")
        check("open_app の steps で開いてすぐ打てる", "続けて打った手" in out and "失敗" not in out.split("続けて打った手")[-1], out[-600:])
        m = re.search(r"起動しました: (w\d+)", out)
        wid = m.group(1) if m else None
        check("開いた窓の id が返る", wid is not None)
        if not wid:
            return
        t0 = time.perf_counter()
        out, _, err, _ = c.tool("save_as", window=wid, path=PATH)
        print(f"[save_as {time.perf_counter() - t0:.1f}秒]")
        check("save_as で保存できる", "保存しました" in out, out)
        body = open(PATH, encoding="utf-8").read() if os.path.exists(PATH) else ""
        check("中身が正しい", body.replace("\r\n", "\n") == "まとめて打った文\n2行目", repr(body))

        c.call("act", {"window": wid, "live": True, "steps": [{"op": "type", "text": "\n3行目"}]}, quiet=True)
        out, _, _, _ = c.tool("save_as", window=wid, path=PATH)
        body = open(PATH, encoding="utf-8").read().replace("\r\n", "\n") if os.path.exists(PATH) else ""
        check("同じ名前でも聞かずに上書きする", "保存しました" in out and body.endswith("3行目"), out + repr(body))

        out, _, _, _ = c.tool("save_as", window=wid, path="相対パス.txt")
        check("完全なパスでないと断る", "完全なパス" in out, out)
        c.tool("act", window=wid, live=True, steps=[{"op": "key", "key": "ctrl+w"}], quiet=True)  # 試験のタブだけ閉じる
        # 残ったのが空のタブ1枚だけなら窓ごと閉じる（ご本人のタブが復元されていたら残す）
        time.sleep(0.5)
        tree, _, _, _ = c.tool("observe", window=wid, quiet=True)
        if tree.count("[tabitem]") == 1 and "未変更" in tree:
            c.tool("close_app", window=wid, quiet=True)
    finally:
        c.close()
    print(f"結果: {sum(results)}/{len(results)} 通過")


if __name__ == "__main__":
    main()
