"""確認の窓（別のプロセスで出す。MCP の糸を止めないため）。

お金が動く操作・外へ出ていく操作の前に、ご本人に「よいですか」と聞く。
見た目は常駐の小窓とそろえる（白い面・角の丸み・青い主ボタン・残り時間の細い帯）。
既定は「やめる」：時間切れ・Esc・閉じるはどれも「やめる」。Enter では許可しない（うっかり許可を防ぐ）。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

TIMEOUT_S = 60


def ask(title: str, message: str, detail: str = "", timeout: int = TIMEOUT_S, *, yes_label: str = "許可する",
        no_label: str = "やめる", heading: str = "よいですか？", kind: str = "warn") -> str:
    """'yes' | 'no' | 'timeout' | 'error'。kind は印の形（warn: 「!」、pause: 一時停止の印）。"""
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(exe):
        exe = sys.executable
    payload = json.dumps({"title": title, "message": message, "detail": detail, "timeout": timeout,
                          "yes": yes_label, "no": no_label, "heading": heading, "kind": kind}, ensure_ascii=False)
    p = subprocess.Popen([exe, "-I", os.path.abspath(__file__), payload])
    _tie_to_me(p)
    try:
        code = p.wait(timeout=timeout + 10)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
        return "timeout"
    return {0: "yes", 1: "no", 2: "timeout"}.get(code, "error")


_job = None


def _tie_to_me(p: subprocess.Popen) -> None:
    """確認の窓を、呼んだプロセスと一蓮托生にする（Windows の Job）。
    呼んだ側が落ちても窓だけが画面に残る、ということを起こさない（試験の残骸で実際に起きた）。"""
    global _job
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes as wt
    k = ctypes.windll.kernel32
    try:
        if _job is None:
            k.CreateJobObjectW.restype = wt.HANDLE

            class BASIC(ctypes.Structure):
                _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wt.DWORD),
                            ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", wt.DWORD),
                            ("f", ctypes.c_size_t), ("g", wt.DWORD), ("h", wt.DWORD)]

            class EXT(ctypes.Structure):
                _fields_ = [("basic", BASIC), ("io", ctypes.c_uint64 * 6), ("p1", ctypes.c_size_t),
                            ("p2", ctypes.c_size_t), ("p3", ctypes.c_size_t), ("p4", ctypes.c_size_t)]
            job = k.CreateJobObjectW(None, None)
            info = EXT()
            info.basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not k.SetInformationJobObject(wt.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
                return
            _job = job
        k.AssignProcessToJobObject(wt.HANDLE(_job), wt.HANDLE(int(p._handle)))
    except Exception:
        pass


C = {"bg": "#ffffff", "ink": "#1b1f24", "sub": "#4b5563", "faint": "#9aa1ab", "line": "#e6e8ec",
     "card": "#f6f7f9", "accent": "#2f6feb", "accent_d": "#2559c4", "warn": "#f59e0b", "warn_bg": "#fff7e6",
     "btn2": "#eef0f3", "btn2_d": "#e2e5ea"}
FONT = "Yu Gothic UI"


def _dpi_aware() -> None:
    """字をにじませない（DPI を知らないと Windows が引き伸ばしてぼやける）。"""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


def _round(cv, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


def _main() -> int:
    _dpi_aware()
    import tkinter as tk
    import tkinter.font as tkfont

    a = json.loads(sys.argv[1])
    result = {"code": 2}
    root = tk.Tk()
    root.withdraw()
    s = root.winfo_fpixels("1i") / 96.0

    def px(v: float) -> int:
        return round(v * s)

    def f(size, weight="normal"):
        return tkfont.Font(root=root, family=FONT, size=size, weight=weight)

    root.title("yubisaki の確認 ― " + a["title"])
    root.overrideredirect(True)  # 上のバーを出さない（角の丸みと影は DWM で付ける）
    root.configure(bg=C["bg"])
    root.attributes("-topmost", True)
    root.resizable(False, False)
    W = px(460)
    pad = px(22)

    body = tk.Frame(root, bg=C["bg"])
    body.pack(fill="both", expand=True, padx=pad, pady=(px(20), px(16)))

    # 上: 丸い印と見出し
    head = tk.Frame(body, bg=C["bg"])
    head.pack(fill="x")
    ic = tk.Canvas(head, width=px(36), height=px(36), bg=C["bg"], highlightthickness=0)
    ic.pack(side="left", anchor="n")
    yes_l, no_l = a.get("yes", "許可する"), a.get("no", "やめる")
    if a.get("kind") == "pause":  # 一時停止の印（青い丸に縦の2本）
        ic.create_oval(0, 0, px(36), px(36), fill="#e8f0fe", outline="")
        for dx in (-4, 4):
            ic.create_rectangle(px(18 + dx) - px(2), px(11), px(18 + dx) + px(2), px(25), fill=C["accent"], outline="")
    else:
        ic.create_oval(0, 0, px(36), px(36), fill=C["warn_bg"], outline="")
        ic.create_text(px(18), px(18), text="!", fill=C["warn"], font=f(15, "bold"))
    htxt = tk.Frame(head, bg=C["bg"])
    htxt.pack(side="left", fill="x", expand=True, padx=(px(12), 0))
    tk.Label(htxt, text=a.get("heading", "よいですか？"), font=f(9), fg=C["faint"], bg=C["bg"]).pack(anchor="w")
    tk.Label(htxt, text=a["message"], font=f(12, "bold"), fg=C["ink"], bg=C["bg"], justify="left",
             wraplength=W - px(36) - px(12) - 2 * pad).pack(anchor="w", pady=(px(2), 0))

    # 中: 理由やくわしい中身を淡い面に
    if a.get("detail"):
        card = tk.Frame(body, bg=C["card"])
        card.pack(fill="x", pady=(px(14), 0))
        tk.Label(card, text=a["detail"], font=f(10), fg=C["sub"], bg=C["card"], justify="left",
                 wraplength=W - 2 * pad - px(24)).pack(anchor="w", padx=px(12), pady=px(10))
    if a.get("kind") != "pause" and "窓:" not in a.get("detail", ""):  # 詳細に書いてあれば二重に出さない
        tk.Label(body, text=f"窓: {a['title']}", font=f(9), fg=C["faint"], bg=C["bg"], justify="left",
                 wraplength=W - 2 * pad).pack(anchor="w", pady=(px(10), 0))

    # 残り時間の細い帯と文
    total = max(1, int(a.get("timeout", TIMEOUT_S)))
    left = {"s": total}
    bar = tk.Canvas(body, height=px(4), bg=C["bg"], highlightthickness=0)
    bar.pack(fill="x", pady=(px(14), px(4)))
    timer = tk.Label(body, font=f(9), fg=C["faint"], bg=C["bg"])
    timer.pack(anchor="w")

    # 下: 丸いボタン（右に主ボタン）
    BW, BH = px(120), px(38)
    row = tk.Canvas(body, height=BH, bg=C["bg"], highlightthickness=0)
    row.pack(fill="x", pady=(px(14), 0))
    buttons = {}
    laid = {}

    def done(code):
        # ここで窓を壊すと、押した部品の処理の最中に壊すことになり Tcl が落ちた。抜けるだけにする
        if "set" not in result:
            result["code"], result["set"] = code, True
            root.quit()

    def draw_btn(name, x1, primary):
        # ボタンは描くのは一度だけ。乗った・離れたは色を変えるだけにする
        # （描き直すと「離れた」「乗った」が交互に無限に起き、窓が固まった）
        tag = "b_" + name
        row.delete(tag)
        fill, fill_h = (C["accent"], C["accent_d"]) if primary else (C["btn2"], C["btn2_d"])
        shape = _round(row, x1, 0, x1 + BW, BH, px(10), fill=fill, outline="", tags=tag)
        row.create_text(x1 + BW // 2, BH // 2, text=name, font=f(11, "bold" if primary else "normal"),
                        fill="white" if primary else C["ink"], tags=tag)
        row.tag_bind(tag, "<Button-1>", lambda e: done(0 if primary else 1))
        row.tag_bind(tag, "<Enter>", lambda e: (row.itemconfigure(shape, fill=fill_h), row.configure(cursor="hand2")))
        row.tag_bind(tag, "<Leave>", lambda e: (row.itemconfigure(shape, fill=fill), row.configure(cursor="")))
        buttons[name] = (x1, BW)

    def layout(_e=None):
        wd = row.winfo_width()
        if laid.get("w") == wd:
            return
        laid["w"] = wd
        draw_btn(yes_l, wd - BW, True)
        draw_btn(no_l, wd - 2 * BW - px(10), False)

    row.bind("<Configure>", layout)
    root.bind("<Escape>", lambda e: done(1))
    root.protocol("WM_DELETE_WINDOW", lambda: done(1))

    def draw_bar(_e=None):
        # 幅が決まってから描く（決まる前の幅 1 で描くと点になった）。窓の幅が変われば描き直す
        bar.delete("all")
        wd = bar.winfo_width()
        if wd <= 1:
            return
        _round(bar, 0, 0, wd, px(4), px(2), fill=C["line"], outline="")
        frac = left["s"] / total
        if frac > 0:
            _round(bar, 0, 0, max(px(4), int(wd * frac)), px(4), px(2), fill=C["accent"], outline="")

    bar.bind("<Configure>", draw_bar)

    def tick():
        if "set" in result:
            return
        if left["s"] <= 0:
            done(2)
            return
        draw_bar()
        n = left["s"]
        t = f"{n} 秒" if n < 120 else f"{n // 60}:{n % 60:02d}"
        timer.config(text=f"あと {t} で「{no_l}」になります（Esc でも{no_l}）")
        left["s"] -= 1
        root.after(1000, tick)

    root.geometry(f"{W}x1")
    root.update_idletasks()
    hgt = body.winfo_reqheight() + px(36)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{W}x{hgt}+{(sw - W) // 2}+{(sh - hgt) // 3}")
    root.deiconify()
    if sys.platform == "win32":  # Windows 11 の角の丸みと影（枠の無い窓にも影を付ける）
        try:
            import ctypes
            root.update_idletasks()
            hwnd = int(root.wm_frame(), 16)
            v = ctypes.c_int(2)  # DWMWCP_ROUND
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(v), 4)

            class MARGINS(ctypes.Structure):
                _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]
            ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(MARGINS(1, 1, 1, 1)))
        except Exception:
            pass

    # ボタン以外のどこをつかんでもドラッグで動かせる
    drag = {}

    def drag_start(e):
        drag["off"] = (e.x_root - root.winfo_x(), e.y_root - root.winfo_y())

    def drag_move(e):
        if "off" in drag:
            root.geometry(f"+{e.x_root - drag['off'][0]}+{e.y_root - drag['off'][1]}")

    def bind_drag(wdg):
        if wdg is not row:
            wdg.bind("<ButtonPress-1>", drag_start, add="+")
            wdg.bind("<B1-Motion>", drag_move, add="+")
        for c in wdg.winfo_children():
            bind_drag(c)
    bind_drag(root)
    tick()
    root.lift()
    root.focus_force()

    # 試験用: ボタンの場所（画面の物理 px）を書き出す。人は使わない
    out = os.environ.get("YUBISAKI_CONFIRM_LAYOUT")
    if out:
        def dump():
            root.update_idletasks()
            ox, oy = row.winfo_rootx(), row.winfo_rooty()
            pos = {k: [ox + x + bw // 2, oy + BH // 2] for k, (x, bw) in buttons.items()}
            with open(out, "w", encoding="utf-8") as fp:
                json.dump(pos, fp, ensure_ascii=False)
        root.after(300, dump)
    root.mainloop()
    try:
        root.destroy()
    except Exception:
        pass
    return result["code"]


if __name__ == "__main__":
    sys.exit(_main())
