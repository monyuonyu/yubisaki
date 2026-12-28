"""Windows の関数を ctypes で呼ぶ部分。

スマート アプリ コントロール対策で、署名済みの Python 本体と ctypes だけを使う
（docs/00-design.md の 9 節）。座標はすべて物理ピクセル（仮想デスクトップ基準）。
"""
from __future__ import annotations

import contextlib
import ctypes
import ctypes.wintypes as wt
import os
import time
from dataclasses import dataclass

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")
gdi32 = ctypes.WinDLL("gdi32")
imm32 = ctypes.WinDLL("imm32")

# 自分が送った入力の印（フックで人の入力と見分ける）。"YUBI" の ASCII。
MARK = 0x59554249

LRESULT = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t


def set_dpi_aware() -> None:
    """Per-Monitor v2。失敗したら古い方法に落とす。"""
    try:
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except AttributeError:
        pass
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
    except Exception:
        user32.SetProcessDPIAware()


# ---------------------------------------------------------------- セッション

def session_id() -> int:
    sid = wt.DWORD()
    kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid))
    return sid.value


def has_input_desktop() -> bool:
    """画面（入力を受ける desktop）に触れられるか。ssh のセッション0やロック中は False。"""
    h = user32.OpenInputDesktop(0, False, 0x0100)  # DESKTOP_READOBJECTS 相当で十分
    if not h:
        return False
    user32.CloseDesktop(h)
    return True


# ---------------------------------------------------------------- プロセス

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008


class FILETIME(ctypes.Structure):
    _fields_ = [("lo", wt.DWORD), ("hi", wt.DWORD)]


def _open_process(pid: int):
    return kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)


def process_start_time(pid: int) -> int | None:
    """pid の使い回しを見分けるための起動時刻（100ns 単位）。"""
    h = _open_process(pid)
    if not h:
        return None
    try:
        c, e, k, u = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        if not kernel32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
            return None
        return (c.hi << 32) | c.lo
    finally:
        kernel32.CloseHandle(h)


def process_image(pid: int) -> str:
    h = _open_process(pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wt.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(h)


def _integrity_of_token(htoken) -> int | None:
    need = wt.DWORD()
    advapi32.GetTokenInformation(htoken, 25, None, 0, ctypes.byref(need))  # TokenIntegrityLevel
    if not need.value:
        return None
    buf = ctypes.create_string_buffer(need.value)
    if not advapi32.GetTokenInformation(htoken, 25, buf, need, ctypes.byref(need)):
        return None
    psid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
    advapi32.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
    advapi32.GetSidSubAuthority.restype = ctypes.POINTER(wt.DWORD)
    count = advapi32.GetSidSubAuthorityCount(ctypes.c_void_p(psid))[0]
    return advapi32.GetSidSubAuthority(ctypes.c_void_p(psid), count - 1)[0]


def process_integrity(pid: int) -> int | None:
    """整合性レベル（0x2000=中、0x3000=高＝管理者）。読めなければ None。"""
    h = _open_process(pid)
    if not h:
        return None
    try:
        tok = wt.HANDLE()
        if not advapi32.OpenProcessToken(h, TOKEN_QUERY, ctypes.byref(tok)):
            return None
        try:
            return _integrity_of_token(tok)
        finally:
            kernel32.CloseHandle(tok)
    finally:
        kernel32.CloseHandle(h)


def own_integrity() -> int | None:
    return process_integrity(os.getpid())


# ---------------------------------------------------------------- 窓

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindow.argtypes = [wt.HWND]
user32.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetForegroundWindow.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetAncestor.restype = wt.HWND
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.IsIconic.argtypes = [wt.HWND]
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
user32.BringWindowToTop.argtypes = [wt.HWND]
user32.SwitchToThisWindow.argtypes = [wt.HWND, wt.BOOL]
user32.GetWindow.argtypes = [wt.HWND, wt.UINT]
user32.GetWindow.restype = wt.HWND
dwmapi.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]


def window_text(hwnd) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def class_name(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def window_pid(hwnd) -> int:
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def window_rect(hwnd) -> tuple[int, int, int, int]:
    """見えない縁を除いた外枠（DWMWA_EXTENDED_FRAME_BOUNDS）。左・上・右・下。"""
    r = wt.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def is_cloaked(hwnd) -> bool:
    v = wt.DWORD()
    if dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(v), ctypes.sizeof(v)) != 0:
        return False
    return v.value != 0


def top_level_of(hwnd):
    return user32.GetAncestor(hwnd, 2)  # GA_ROOT


def owned_by(hwnd, target, depth: int = 8) -> bool:
    """hwnd の持ち主（GW_OWNER）をたどって target に着くか。"""
    h = hwnd
    for _ in range(depth):
        h = user32.GetWindow(h, 4)  # GW_OWNER
        if not h:
            return False
        if h == target:
            return True
    return False


def belongs_to(hwnd, target) -> bool:
    """hwnd が目当ての窓 target そのものか、その窓が持つダイアログ・メニュー・ポップアップか。
    同じプロセスの別の窓（メモ帳の別の窓など）は含めない（pid で見ると別の窓にキーが入る）。"""
    if not hwnd or not target:
        return False
    root = top_level_of(hwnd) or hwnd
    if root == target or owned_by(root, target):
        return True
    if window_pid(root) != window_pid(target) or user32.GetWindow(root, 4):
        return False
    # 持ち主の無い同じプロセスの窓: メニュー・ツール窓・題名の無いポップアップだけ認める
    ex = user32.GetWindowLongPtrW(root, -20)
    return class_name(root) == "#32768" or bool(ex & 0x80) or not window_text(root)


def foreground():
    return user32.GetForegroundWindow()


@dataclass
class WinInfo:
    hwnd: int
    pid: int
    start: int | None
    title: str
    cls: str
    exe: str
    rect: tuple[int, int, int, int]
    integrity: int | None
    owner: int  # 持ち主の窓（ダイアログなら親）。無ければ 0


def window_info(hwnd) -> WinInfo:
    pid = window_pid(hwnd)
    return WinInfo(
        hwnd=int(hwnd), pid=pid, start=process_start_time(pid), title=window_text(hwnd),
        cls=class_name(hwnd), exe=os.path.basename(process_image(pid)), rect=window_rect(hwnd),
        integrity=process_integrity(pid), owner=int(user32.GetWindow(hwnd, 4) or 0),  # GW_OWNER
    )


def list_windows() -> list[WinInfo]:
    """人が見ている普通の窓（見える・隠されていない・題名がある・ツール窓でない）。前面から順。"""
    hs: list[int] = []

    @WNDENUMPROC
    def cb(h, _):
        if not user32.IsWindowVisible(h) or is_cloaked(h):
            return True
        ex = user32.GetWindowLongPtrW(h, -20)  # GWL_EXSTYLE
        if ex & 0x80:  # WS_EX_TOOLWINDOW
            return True
        if not window_text(h):
            return True
        hs.append(h)
        return True

    user32.EnumWindows(cb, 0)
    return [window_info(h) for h in hs]


def find_windows(title_prefix: str) -> list[WinInfo]:
    """題名が title_prefix で始まる、見えている最上位の窓（ツール窓も含む。list_windows は外す）。"""
    hs: list[int] = []

    @WNDENUMPROC
    def cb(h, _):
        if user32.IsWindowVisible(h) and window_text(h).startswith(title_prefix):
            hs.append(h)
        return True

    user32.EnumWindows(cb, 0)
    return [window_info(h) for h in hs]


def bring_to_front(hwnd) -> bool:
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    if foreground() == hwnd:
        return True
    # 1) 前面にする許可を得るため、割り当ての無いキー（0x88）を印付きで押して離す。
    #    よく使われる Alt の空押しは、前面のアプリのメニューを開いてしまうので使わない。
    send_keys([(0x88, False), (0x88, True)])
    if user32.SetForegroundWindow(hwnd) and foreground() == hwnd:
        return True
    # 2) 前面の窓の糸に入力をつないでから前に出す（通知が前面を握っていたとき、1 だけでは出せなかった）
    fg = foreground()
    me = kernel32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = bool(other and other != me and user32.AttachThreadInput(me, other, True))
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(me, other, False)
    if foreground() == hwnd:
        return True
    # 3) Alt を押している間は前面の取り合いの制限が外れる。Alt を単独で押して離すと
    #    相手のメニューが開くので、割り当ての無いキー（0x88）を挟んでから離す
    try:
        send_keys([(0x12, False)])
        user32.SetForegroundWindow(hwnd)
        send_keys([(0x88, False), (0x88, True)])
    finally:
        send_keys([(0x12, True)])
    time.sleep(0.03)
    if foreground() == hwnd:
        return True
    # 4) 最後の手
    user32.SwitchToThisWindow(hwnd, True)
    time.sleep(0.05)
    return foreground() == hwnd


def post_close(hwnd) -> None:
    user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE（保存の確認は残る）


# ---------------------------------------------------------------- 入力

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wt.UINT
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.VkKeyScanW.argtypes = [wt.WCHAR]
user32.VkKeyScanW.restype = ctypes.c_short

KEYEVENTF_EXTENDEDKEY = 0x1
KEYEVENTF_KEYUP = 0x2
KEYEVENTF_UNICODE = 0x4
EXTENDED_VKS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C, 0x5D, 0x6F, 0x90, 0xA3, 0xA5}


class InputBlocked(Exception):
    """SendInput が全部は通らなかった（管理者の窓への入力など）。"""


def _send(inputs: list[INPUT]) -> None:
    if not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise InputBlocked(f"{len(inputs)} 個のうち {sent} 個しか送れなかった")


def _key(vk: int, up: bool, scan: int = 0, unicode: bool = False) -> INPUT:
    flags = (KEYEVENTF_KEYUP if up else 0)
    if unicode:
        flags |= KEYEVENTF_UNICODE
    elif vk in EXTENDED_VKS:
        flags |= KEYEVENTF_EXTENDEDKEY
    i = INPUT(type=1)
    i.u.ki = KEYBDINPUT(wVk=0 if unicode else vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=MARK)
    return i


def send_keys(seq: list[tuple[int, bool]]) -> None:
    """(仮想キー, 離すか) の並びを送る。途中で失敗したら押したものだけ離す。"""
    pressed: list[int] = []
    try:
        for vk, up in seq:
            _send([_key(vk, up)])
            if up:
                if vk in pressed:
                    pressed.remove(vk)
            else:
                pressed.append(vk)
    except InputBlocked:
        for vk in reversed(pressed):
            try:
                _send([_key(vk, True)])
            except InputBlocked:
                pass
        raise


def send_unicode(text: str) -> None:
    """文字をそのまま送る（KEYEVENTF_UNICODE）。IME を通らないので日本語もそのまま入る。
    改行は Shift+Enter で送る（チャットのアプリで Enter だと送信されるため。メモ帳などでは普通の改行になる）。
    """
    inputs = []
    for ch in text.replace("\r\n", "\n").replace("\r", "\n"):
        if ch == "\n":
            inputs += [_key(0x10, False), _key(0x0D, False), _key(0x0D, True), _key(0x10, True)]
            continue
        data = ch.encode("utf-16-le")
        for i in range(0, len(data), 2):
            u = int.from_bytes(data[i:i + 2], "little")
            inputs.append(_key(0, False, scan=u, unicode=True))
            inputs.append(_key(0, True, scan=u, unicode=True))
    _send(inputs)


def _virtual_screen():
    return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
            user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))


def _abs(x: int, y: int) -> tuple[int, int]:
    vx, vy, vw, vh = _virtual_screen()
    return (round((x - vx) * 65535 / max(vw - 1, 1)), round((y - vy) * 65535 / max(vh - 1, 1)))


MOUSE_FLAGS = {"left": (0x2, 0x4), "right": (0x8, 0x10), "middle": (0x20, 0x40)}


def _mouse(flags: int, x: int = 0, y: int = 0, data: int = 0) -> INPUT:
    i = INPUT(type=0)
    i.u.mi = MOUSEINPUT(dx=x, dy=y, mouseData=ctypes.c_uint32(data).value, dwFlags=flags, time=0, dwExtraInfo=MARK)
    return i


def mouse_move(x: int, y: int) -> None:
    ax, ay = _abs(x, y)
    _send([_mouse(0x1 | 0x8000 | 0x4000, ax, ay)])  # MOVE|ABSOLUTE|VIRTUALDESK


def _cursor_pos() -> tuple[int, int]:
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _back_to(pos: tuple[int, int]):
    bx, by = _abs(*pos)
    return _mouse(0x1 | 0x8000 | 0x4000, bx, by)


def mouse_click(x: int, y: int, button: str = "left", count: int = 1, restore: bool = True) -> None:
    """本物のマウスで押す。押したらすぐ元の場所へ戻す（ご本人のマウスを持っていったままにしない）。"""
    down, up = MOUSE_FLAGS[button]
    ax, ay = _abs(x, y)
    move = _mouse(0x1 | 0x8000 | 0x4000, ax, ay)
    back = [_back_to(_cursor_pos())] if restore else []
    # 移動・押下・戻りを1回の SendInput で送る（間に人のマウスの動きが割り込めない）
    _send([move] + [_mouse(down), _mouse(up)] * count + back)


def mouse_drag(x1: int, y1: int, x2: int, y2: int, button: str = "left", steps: int = 12) -> None:
    down, up = MOUSE_FLAGS[button]
    mouse_move(x1, y1)
    _send([_mouse(down)])
    try:
        for i in range(1, steps + 1):
            mouse_move(round(x1 + (x2 - x1) * i / steps), round(y1 + (y2 - y1) * i / steps))
            time.sleep(0.01)
    finally:
        _send([_mouse(up)])


def mouse_wheel(x: int, y: int, notches: int, horizontal: bool = False, restore: bool = True) -> None:
    flag = 0x1000 if horizontal else 0x0800
    ax, ay = _abs(x, y)
    back = [_back_to(_cursor_pos())] if restore else []
    _send([_mouse(0x1 | 0x8000 | 0x4000, ax, ay), _mouse(flag, data=(notches if horizontal else -notches) * 120)] + back)


def mouse_nudge() -> None:
    """位置を変えない印付きの移動。フックが生きているかの確かめに使う。
    相対で 0 の移動はフックに届かない（2026-12-20 に確かめた）ので、今の位置へ絶対座標で動かす。"""
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    mouse_move(pt.x, pt.y)


def key_down_now(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


MODIFIER_VKS = (0x10, 0x11, 0x12, 0x5B, 0x5C)  # Shift Ctrl Alt Win(左右)


def user_holding_modifier() -> bool:
    return any(key_down_now(v) for v in MODIFIER_VKS)


def ime_open(hwnd) -> bool | None:
    """IME がオンか。分からなければ None。"""
    imm32.ImmGetDefaultIMEWnd.argtypes = [wt.HWND]
    imm32.ImmGetDefaultIMEWnd.restype = wt.HWND
    ime = imm32.ImmGetDefaultIMEWnd(hwnd)
    if not ime:
        return None
    user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.SendMessageW.restype = LRESULT
    # WM_IME_CONTROL / IMC_GETOPENSTATUS
    return bool(user32.SendMessageW(ime, 0x0283, 0x0005, 0))


# ---------------------------------------------------------------- フック

class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wt.POINT), ("mouseData", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD]
user32.SetWindowsHookExW.restype = wt.HHOOK
user32.CallNextHookEx.argtypes = [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [wt.HHOOK]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
kernel32.GetModuleHandleW.restype = wt.HMODULE
kernel32.GetCurrentThreadId.restype = wt.DWORD


# ---------------------------------------------------------------- 画面の撮影（窓だけ）

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


for _f, _a, _r in [
    ("GetDC", [wt.HWND], wt.HDC), ("ReleaseDC", [wt.HWND, wt.HDC], ctypes.c_int),
    ("PrintWindow", [wt.HWND, wt.HDC, wt.UINT], wt.BOOL),
]:
    getattr(user32, _f).argtypes = _a
    getattr(user32, _f).restype = _r
for _f, _a, _r in [
    ("CreateCompatibleDC", [wt.HDC], wt.HDC), ("CreateCompatibleBitmap", [wt.HDC, ctypes.c_int, ctypes.c_int], wt.HBITMAP),
    ("SelectObject", [wt.HDC, wt.HGDIOBJ], wt.HGDIOBJ), ("DeleteObject", [wt.HGDIOBJ], wt.BOOL),
    ("DeleteDC", [wt.HDC], wt.BOOL), ("SetStretchBltMode", [wt.HDC, ctypes.c_int], ctypes.c_int),
    ("StretchBlt", [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.DWORD], wt.BOOL),
    ("GetDIBits", [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT], ctypes.c_int),
]:
    getattr(gdi32, _f).argtypes = _a
    getattr(gdi32, _f).restype = _r


user32.GetDpiForWindow.argtypes = [wt.HWND]
user32.GetDpiForWindow.restype = wt.UINT
user32.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
user32.MonitorFromWindow.restype = wt.HMONITOR


def window_dpi(hwnd) -> int:
    return user32.GetDpiForWindow(hwnd) or 96


def monitor_dpi(hwnd) -> int:
    mon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    x, y = wt.UINT(), wt.UINT()
    try:
        if ctypes.WinDLL("shcore").GetDpiForMonitor(mon, 0, ctypes.byref(x), ctypes.byref(y)) == 0:
            return x.value or 96
    except OSError:
        pass
    return 96


last_capture_note = ""  # 直前の capture_window で、撮り方を変えたときの説明


def capture_window(hwnd, max_edge: int = 1280) -> tuple[int, int, bytes, float]:
    """窓だけを撮る（PrintWindow。重なっている他の窓は写らない）。
    返り値: 幅, 高さ, 上から下への RGB の行, 縮めた倍率（画像の1px = 画面の 1/倍率 px）。
    """
    left, top, right, bottom = window_rect(hwnd)
    # PrintWindow は GetWindowRect の大きさで描くので、そちらで撮ってから外枠に切り出す
    wr = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(wr))
    fw, fh = wr.right - wr.left, wr.bottom - wr.top
    if fw <= 0 or fh <= 0:
        raise RuntimeError("窓の大きさが 0")
    ox, oy = left - wr.left, top - wr.top
    w, h = right - left, bottom - top
    # 倍率に対応していない窓（DPI 96 のまま）は、PrintWindow が倍率をかける前の大きさで描く。
    # 画面の DPI との比で切り出す範囲を縮める（2026-12-20、125% の画面で左上に縮んで写った）
    r = window_dpi(hwnd) / monitor_dpi(hwnd)
    if abs(r - 1.0) > 0.01:
        fw, fh, ox, oy = round(fw * r), round(fh * r), round(ox * r), round(oy * r)
        src_w, src_h = round(w * r), round(h * r)
    else:
        src_w, src_h = w, h
    scale = min(1.0, max_edge / max(w, h))
    tw, th = max(1, round(w * scale)), max(1, round(h * scale))

    screen = user32.GetDC(None)
    full_dc = gdi32.CreateCompatibleDC(screen)
    full_bmp = gdi32.CreateCompatibleBitmap(screen, fw, fh)
    small_dc = gdi32.CreateCompatibleDC(screen)
    small_bmp = gdi32.CreateCompatibleBitmap(screen, tw, th)
    try:
        old1 = gdi32.SelectObject(full_dc, full_bmp)
        if not user32.PrintWindow(hwnd, full_dc, 2):  # PW_RENDERFULLCONTENT
            raise RuntimeError("PrintWindow に失敗")
        old2 = gdi32.SelectObject(small_dc, small_bmp)
        gdi32.SetStretchBltMode(small_dc, 4)  # HALFTONE
        gdi32.StretchBlt(small_dc, 0, 0, tw, th, full_dc, ox, oy, src_w, src_h, 0x00CC0020)  # SRCCOPY
        bi = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=tw, biHeight=-th, biPlanes=1,
                              biBitCount=24, biCompression=0)
        stride = (tw * 3 + 3) & ~3
        buf = ctypes.create_string_buffer(stride * th)
        gdi32.SelectObject(small_dc, old2)
        if gdi32.GetDIBits(small_dc, small_bmp, 0, th, buf, ctypes.byref(bi), 0) != th:
            raise RuntimeError("GetDIBits に失敗")
        gdi32.SelectObject(full_dc, old1)
    finally:
        gdi32.DeleteObject(small_bmp)
        gdi32.DeleteDC(small_dc)
        gdi32.DeleteObject(full_bmp)
        gdi32.DeleteDC(full_dc)
        user32.ReleaseDC(None, screen)
    raw = buf.raw
    global last_capture_note
    last_capture_note = ""
    if _looks_blank(raw, stride, tw, th):
        # Qt・OpenGL・Chromium 系の一部の窓は PrintWindow で中身が写らず一色になる（12/20、freecad-plus が真っ白）。
        # 窓が何にも隠れていないときに限り、画面からその窓の範囲だけを切り出す（ほかの窓は写らない）
        if _unobscured(hwnd, left, top, w, h):
            raw = _grab_screen_rect(left, top, w, h, tw, th)
            last_capture_note = "窓の中身が直接は撮れなかったので、画面からこの窓の範囲だけを切り出しました"
            if _looks_blank(raw, stride, tw, th):
                last_capture_note += "。画面でも一色なので、窓がまだ描けていないようです"
        else:
            last_capture_note = "窓の中身が一色に写りました（直接は撮れない窓かもしれません。前面に出して隠れていなければ、画面から切り出します）"
    rows = bytearray()
    for y in range(th):
        line = raw[y * stride:y * stride + tw * 3]
        # BGR → RGB
        b = bytearray(line)
        b[0::3], b[2::3] = line[2::3], line[0::3]
        rows += b
    return tw, th, bytes(rows), scale


def _looks_blank(raw: bytes, stride: int, tw: int, th: int) -> bool:
    """題名の帯（上の 1/20）より下が、ほぼ一色か。"""
    seen: dict[bytes, int] = {}
    n = 0
    # 枠線（端の 1〜2px）を数えないよう、内側だけを見る
    for y in range(max(1, th // 20), th - max(2, th // 80), max(1, th // 40)):
        for x in range(max(2, tw // 80), tw - max(2, tw // 80), max(1, tw // 40)):
            px = raw[y * stride + x * 3:y * stride + x * 3 + 3]
            seen[px] = seen.get(px, 0) + 1
            n += 1
    return n > 0 and max(seen.values()) >= n * 0.995


def _unobscured(hwnd, left: int, top: int, w: int, h: int) -> bool:
    """窓の範囲の 7x7 の点が、全部その窓（か子の窓）に当たるか。"""
    for i in range(7):
        for j in range(7):
            x, y = left + (2 * i + 1) * w // 14, top + (2 * j + 1) * h // 14
            hit = top_level_of(user32.WindowFromPoint(wt.POINT(x, y)))
            if not hit or not belongs_to(hit, hwnd):
                return False
    return True


def _grab_screen_rect(left: int, top: int, w: int, h: int, tw: int, th: int) -> bytes:
    screen = user32.GetDC(None)
    dc = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, tw, th)
    try:
        old = gdi32.SelectObject(dc, bmp)
        gdi32.SetStretchBltMode(dc, 4)  # HALFTONE
        with hidden():
            ok = gdi32.StretchBlt(dc, 0, 0, tw, th, screen, left, top, w, h, 0x00CC0020 | 0x40000000)
        if not ok:
            raise RuntimeError("画面から切り出せませんでした")
        gdi32.SelectObject(dc, old)
        bi = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=tw, biHeight=-th, biPlanes=1,
                              biBitCount=24, biCompression=0)
        stride = (tw * 3 + 3) & ~3
        buf = ctypes.create_string_buffer(stride * th)
        if gdi32.GetDIBits(dc, bmp, 0, th, buf, ctypes.byref(bi), 0) != th:
            raise RuntimeError("GetDIBits に失敗")
        return buf.raw
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(dc)
        user32.ReleaseDC(None, screen)


def virtual_screen_rect() -> tuple[int, int, int, int]:
    """全部のモニタを合わせた範囲（左, 上, 幅, 高さ。物理 px）。"""
    return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
            user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))


hidden = contextlib.nullcontext  # 画面を撮る間、カーソルと小窓を隠す（beacon が入れる）


def capture_screen(max_edge: int = 1600) -> tuple[int, int, bytes, float, int, int]:
    """画面全体（全部のモニタ）を撮る。常駐アプリの小窓・カーソルは、撮る間だけ隠すので写らない。
    返り値: 幅, 高さ, RGB の行, 縮めた倍率, 左, 上（画像の (0,0) が画面のどこか）。
    """
    left, top, w, h = virtual_screen_rect()
    scale = min(1.0, max_edge / max(w, h))
    tw, th = max(1, round(w * scale)), max(1, round(h * scale))
    screen = user32.GetDC(None)
    dc = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, tw, th)
    try:
        old = gdi32.SelectObject(dc, bmp)
        gdi32.SetStretchBltMode(dc, 4)  # HALFTONE
        with hidden():
            ok = gdi32.StretchBlt(dc, 0, 0, tw, th, screen, left, top, w, h, 0x00CC0020 | 0x40000000)  # SRCCOPY|CAPTUREBLT
        if not ok:
            raise RuntimeError("画面を撮れませんでした（画面がロックされているかもしれません）")
        gdi32.SelectObject(dc, old)
        bi = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=tw, biHeight=-th, biPlanes=1,
                              biBitCount=24, biCompression=0)
        stride = (tw * 3 + 3) & ~3
        buf = ctypes.create_string_buffer(stride * th)
        if gdi32.GetDIBits(dc, bmp, 0, th, buf, ctypes.byref(bi), 0) != th:
            raise RuntimeError("GetDIBits に失敗")
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(dc)
        user32.ReleaseDC(None, screen)
    raw = buf.raw
    rows = bytearray()
    for y in range(th):
        line = raw[y * stride:y * stride + tw * 3]
        b = bytearray(line)
        b[0::3], b[2::3] = line[2::3], line[0::3]
        rows += b
    return tw, th, bytes(rows), scale, left, top


def window_at(x: int, y: int):
    """画面の点にある一番上の窓（トップレベル）。"""
    return top_level_of(user32.WindowFromPoint(wt.POINT(x, y)))
