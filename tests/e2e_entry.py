"""本来の入力欄（winedit.NativeEntry）で、Esc と Enter が窓に届くか。試験用の自分の窓だけで確かめる。"""
import ctypes, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mcpclient import check, results  # noqa: E402
from yubisaki import winapi as w  # noqa: E402
from yubisaki.winedit import NativeEntry  # noqa: E402
import tkinter as tk  # noqa: E402

w.set_dpi_aware()
got = []
root = tk.Tk(); root.title("試験の入力欄"); root.geometry("360x80+200+200")
holder = tk.Frame(root, height=30, width=300); holder.pack(padx=20, pady=20, fill="x")
e = NativeEntry(holder, font_name="Yu Gothic UI", font_px=18, bg="#ffffff", fg="#000000")
e.bind("<Return>", lambda ev: got.append(("enter", e.get())))
e.bind("<Escape>", lambda ev: got.append(("esc",)))


def key(vk):
    arr = (w.INPUT * 2)()
    for i, f in enumerate((0, 2)):
        arr[i].type = 1
        arr[i].u.ki = w.KEYBDINPUT(wVk=vk, wScan=0, dwFlags=f, time=0, dwExtraInfo=w.MARK)
    w.user32.SendInput(2, arr, ctypes.sizeof(w.INPUT))


def run():
    hwnd = int(root.wm_frame(), 16)
    w.bring_to_front(hwnd); e.focus_set(); root.update()
    if w.top_level_of(w.foreground()) != hwnd:
        print("前面になれなかったので打たない"); root.quit(); return
    e.insert(0, "あいう")
    key(0x0D); root.after(300, lambda: (key(0x1B), root.after(500, root.quit)))


root.after(800, run)
root.after(8000, root.quit)
root.mainloop()
check("Enter で中身を受け取る", ("enter", "あいう") in got, got)
check("Esc が窓に届く", ("esc",) in got, got)
root.destroy()
print(f"結果: {sum(results)}/{len(results)} 通過")
