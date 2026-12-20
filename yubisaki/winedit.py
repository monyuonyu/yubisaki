"""小窓の入力欄を、Windows 本来の入力欄（EDIT）にする。

tkinter の Entry は UIA から中身の無い pane に見え、値や文字を読む口（ValuePattern・TextPattern）が無い。
そのため Claude Desktop の「どこでも音声入力」に「入力できない」と弾かれた（2026-12-20）。
EDIT なら UIA で「編集」の欄に見え、音声入力・IME・読み上げがそのまま働く。

tk.Entry と同じ使い方の一部（get・delete・insert・focus_set・Enter・焦点の出入り）だけを持つ。
"""
from __future__ import annotations

import collections
import ctypes
import ctypes.wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32")

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
user32.CreateWindowExW.restype = wt.HWND
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
user32.SetWindowLongPtrW.restype = ctypes.c_void_p
user32.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_void_p]
user32.CallWindowProcW.restype = LRESULT
user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.SendMessageW.restype = LRESULT
user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.MoveWindow.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.BOOL]
user32.SetFocus.argtypes = [wt.HWND]
user32.GetFocus.restype = wt.HWND
gdi32.CreateFontW.restype = wt.HFONT
gdi32.CreateSolidBrush.restype = wt.HBRUSH
gdi32.SetBkColor.argtypes = [wt.HDC, wt.COLORREF]
gdi32.SetTextColor.argtypes = [wt.HDC, wt.COLORREF]

WS_CHILD, WS_VISIBLE, ES_AUTOHSCROLL = 0x40000000, 0x10000000, 0x0080
WM_SETFONT, WM_KEYDOWN, WM_CHAR, WM_SETFOCUS, WM_KILLFOCUS = 0x0030, 0x0100, 0x0102, 0x0007, 0x0008
WM_CTLCOLOREDIT, WM_GETTEXTLENGTH, WM_GETTEXT, WM_SETTEXT = 0x0133, 0x000E, 0x000D, 0x000C
EM_SETSEL, EM_REPLACESEL, EM_SETCUEBANNER, EM_SETMARGINS = 0x00B1, 0x00C2, 0x1501, 0x00D3
GWLP_WNDPROC = -4
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B


def _rgb(hexcolor: str) -> int:
    h = hexcolor.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return r | (g << 8) | (b << 16)


class NativeEntry:
    """tk の枠（Frame）の中に EDIT を作る。枠は canvas の create_window に載せて使う。"""

    def __init__(self, frame, *, font_name: str, font_px: int, bg: str, fg: str):
        self.frame = frame
        self._on_return = None
        self._on_focus_in = None
        self._on_focus_out = None
        self._on_escape = None
        self._fg = _rgb(fg)
        self._bg = _rgb(bg)
        self._brush = gdi32.CreateSolidBrush(self._bg)
        frame.update_idletasks()
        self.parent = frame.winfo_id()
        self.hwnd = user32.CreateWindowExW(0, "EDIT", "", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL,
                                           0, 0, max(10, frame.winfo_width()), max(10, frame.winfo_height()),
                                           self.parent, None, None, None)
        if not self.hwnd:
            raise OSError(ctypes.get_last_error(), "EDIT を作れませんでした")
        self._font = gdi32.CreateFontW(-font_px, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, font_name)  # 5 = CLEARTYPE
        user32.SendMessageW(self.hwnd, WM_SETFONT, self._font, 1)
        user32.SendMessageW(self.hwnd, EM_SETMARGINS, 3, 0)  # 左右の余白なし（枠の側で取る）
        # 枠（tk の子窓）を差し替えて背景の色を返す。EDIT を差し替えて Enter と焦点の出入りを拾う
        self._parent_proc = WNDPROC(self._parent_wndproc)
        self._old_parent = user32.SetWindowLongPtrW(self.parent, GWLP_WNDPROC,
                                                    ctypes.cast(self._parent_proc, ctypes.c_void_p))
        self._edit_proc = WNDPROC(self._edit_wndproc)
        self._old_edit = user32.SetWindowLongPtrW(self.hwnd, GWLP_WNDPROC,
                                                  ctypes.cast(self._edit_proc, ctypes.c_void_p))
        frame.bind("<Configure>", lambda e: user32.MoveWindow(self.hwnd, 0, 0, e.width, e.height, True))
        # 窓の手続きの中から tkinter を呼ぶと Python ごと落ちる（tk の処理の最中に呼び戻すことになる）。
        # 手続きでは出来事を書き留めるだけにして、tk の側から拾う
        self._events: collections.deque[str] = collections.deque()
        self._poll()

    def _poll(self) -> None:
        while self._events:
            ev = self._events.popleft()
            fn = {"return": self._on_return, "in": self._on_focus_in, "out": self._on_focus_out,
                  "escape": self._on_escape}.get(ev)
            if fn:
                fn()
        self.frame.after(30, self._poll)

    # --- 窓の手続き ---
    def _parent_wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_CTLCOLOREDIT and lparam == (self.hwnd or 0):
            gdi32.SetBkColor(wparam, self._bg)
            gdi32.SetTextColor(wparam, self._fg)
            return self._brush
        return user32.CallWindowProcW(self._old_parent, hwnd, msg, wparam, lparam)

    def _edit_wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_KEYDOWN and wparam == VK_RETURN:
            self._events.append("return")
            return 0
        if msg == WM_KEYDOWN and wparam == VK_ESCAPE:  # 欄に吸い込まれて窓の Esc が効かなかった
            self._events.append("escape")
            return 0
        if msg == WM_CHAR and wparam in (VK_RETURN, 0x0A, 0x1B):
            return 0  # 一行の欄で Enter の音を鳴らさない
        if msg == WM_SETFOCUS:
            self._events.append("in")
        elif msg == WM_KILLFOCUS:
            self._events.append("out")
        return user32.CallWindowProcW(self._old_edit, hwnd, msg, wparam, lparam)

    # --- tk.Entry に似た使い方 ---
    def bind(self, event: str, fn) -> None:
        cb = (lambda: fn(None))
        if event == "<Return>":
            self._on_return = cb
        elif event == "<FocusIn>":
            self._on_focus_in = cb
        elif event == "<FocusOut>":
            self._on_focus_out = cb
        elif event == "<Escape>":
            self._on_escape = cb

    def get(self) -> str:
        n = user32.SendMessageW(self.hwnd, WM_GETTEXTLENGTH, 0, 0)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.SendMessageW(self.hwnd, WM_GETTEXT, n + 1, ctypes.addressof(buf))
        return buf.value

    def delete(self, first=0, last="end") -> None:
        user32.SendMessageW(self.hwnd, WM_SETTEXT, 0, ctypes.addressof(ctypes.create_unicode_buffer("")))

    def insert(self, index, text: str) -> None:
        user32.SendMessageW(self.hwnd, EM_SETSEL, 0 if index == 0 else -1, 0 if index == 0 else -1)
        buf = ctypes.create_unicode_buffer(text)
        user32.SendMessageW(self.hwnd, EM_REPLACESEL, 1, ctypes.addressof(buf))

    def focus_set(self) -> None:
        user32.SetFocus(self.hwnd)

    def has_focus(self) -> bool:
        return user32.GetFocus() == self.hwnd

    def set_cue(self, text: str) -> bool:
        """空のときの薄い案内（Windows の部品の機能。焦点があっても出す）。出せなければ False。"""
        buf = ctypes.create_unicode_buffer(text)
        return bool(user32.SendMessageW(self.hwnd, EM_SETCUEBANNER, 1, ctypes.addressof(buf)))

    def configure(self, **kw) -> None:
        if "fg" in kw:
            self._fg = _rgb(kw["fg"])
            user32.InvalidateRect(self.hwnd, None, True)
