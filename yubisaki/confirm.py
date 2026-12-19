"""確認の窓。別のプロセス（pythonw）で出し、終了コードで答えを返す。

0 = 許可する、1 = やめる、2 = 時間切れ（やめる扱い）。
既定のボタンは「やめる」（Enter やうっかりで許可にならないように）。
題名は「yubisaki の確認」で始める（safety がこの窓への入力を止める）。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

TIMEOUT_S = 60


def ask(title: str, message: str, detail: str = "", timeout: int = TIMEOUT_S) -> str:
    """'yes' | 'no' | 'timeout' | 'error'"""
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(exe):
        exe = sys.executable
    payload = json.dumps({"title": title, "message": message, "detail": detail, "timeout": timeout}, ensure_ascii=False)
    try:
        r = subprocess.run([exe, "-I", os.path.abspath(__file__), payload], timeout=timeout + 10)
    except subprocess.TimeoutExpired:
        return "timeout"
    return {0: "yes", 1: "no", 2: "timeout"}.get(r.returncode, "error")


def _main() -> int:
    import tkinter as tk

    a = json.loads(sys.argv[1])
    result = {"code": 2}
    root = tk.Tk()
    root.title("yubisaki の確認 ― " + a["title"])
    root.attributes("-topmost", True)
    root.resizable(False, False)
    font = ("Yu Gothic UI", 11)
    tk.Label(root, text=a["message"], font=("Yu Gothic UI", 12, "bold"), wraplength=460, justify="left").pack(
        padx=18, pady=(16, 6), anchor="w")
    if a.get("detail"):
        tk.Label(root, text=a["detail"], font=font, wraplength=460, justify="left", fg="#333").pack(
            padx=18, pady=(0, 8), anchor="w")
    left = {"s": int(a.get("timeout", TIMEOUT_S))}
    timer = tk.Label(root, font=("Yu Gothic UI", 9), fg="#666")
    timer.pack(padx=18, anchor="w")
    row = tk.Frame(root)
    row.pack(padx=18, pady=14, anchor="e")

    def done(code):
        result["code"] = code
        root.destroy()

    no = tk.Button(row, text="やめる", width=12, font=font, command=lambda: done(1))
    yes = tk.Button(row, text="許可する", width=12, font=font, command=lambda: done(0))
    yes.pack(side="right", padx=(8, 0))
    no.pack(side="right")
    no.focus_set()
    root.bind("<Escape>", lambda e: done(1))
    root.protocol("WM_DELETE_WINDOW", lambda: done(1))

    def tick():
        if left["s"] <= 0:
            done(2)
            return
        timer.config(text=f"{left['s']} 秒たつと「やめる」になります")
        left["s"] -= 1
        root.after(1000, tick)

    tick()
    root.update_idletasks()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"+{(sw - root.winfo_width()) // 2}+{(sh - root.winfo_height()) // 3}")
    root.lift()
    root.focus_force()
    root.mainloop()
    return result["code"]


if __name__ == "__main__":
    sys.exit(_main())
