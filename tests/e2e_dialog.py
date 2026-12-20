"""保存の窓（Windows 共通のダイアログ）を通す: メモを書き、保存…を押し、出た窓で日本語の名前を入れて保存する。"""
import os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcpclient import Client, check, ref_of, wait_window, results, HERE

dest = os.path.join(HERE, "試験", "保存先")
os.makedirs(dest, exist_ok=True)
target_file = os.path.join(dest, "買い物メモ.txt")
if os.path.exists(target_file):
    os.remove(target_file)
tp = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "試験", "target.ps1")],
                      creationflags=0x08000000)
c = Client()
try:
    wid = wait_window(c, "試験の窓")
    tree, _, _, _ = c.tool("observe", window=wid)
    r_memo, r_save = ref_of(tree, "edit", "メモ"), ref_of(tree, "button", "保存…")
    t0 = time.perf_counter()
    out, _, err, ms = c.tool("act", window=wid, live=True, steps=[
        {"op": "set_value", "ref": r_memo, "text": "牛乳、卵、食パン"}, {"op": "click", "ref": r_save}])
    check("保存…を押すと新しい窓で止まる（固まらない）", "新しい窓" in out and ms < 8000, f"{ms:.0f}ms {out}")
    m = re.search(r"新しい窓 (w\d+)「([^」]*)」", out)
    did = m.group(1) if m else None
    dtree, _, _, _ = c.tool("observe", window=did or "名前を付けて保存", interactive=True)
    r_fn = None
    for kind in ("edit", "combobox"):
        r_fn = r_fn or ref_of(dtree, kind, "ファイル名:")
    r_ok = ref_of(dtree, "button", "保存(S)")
    check("保存の窓の部品が読める", r_fn is not None and r_ok is not None, dtree[:600])
    out2, _, _, _ = c.tool("act", window=did or "名前を付けて保存", live=True, steps=[
        {"op": "set_value", "ref": r_fn, "text": target_file}, {"op": "click", "ref": r_ok}])
    time.sleep(1)
    tree2, _, _, _ = c.tool("observe", window=wid, find="保存しました")
    ok = os.path.exists(target_file) and open(target_file, encoding="utf-8-sig").read() == "牛乳、卵、食パン"
    check("日本語のパスに日本語の中身で保存できた", ok, out2)
    check("元の窓に結果が出た", "保存しました: 買い物メモ.txt" in tree2, tree2)
finally:
    c.tool("close_app", window="試験の窓")
    c.close()
    if tp.poll() is None:
        tp.kill()
print(f"結果: {sum(results)}/{len(results)} 通過")
sys.exit(0 if all(results) else 1)
