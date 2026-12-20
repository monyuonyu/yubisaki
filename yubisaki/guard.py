"""見張り: 低レベルフックで人の入力を拾う。

- 自分が送った入力には印（winapi.MARK）が付いているので、印の無い入力＝人の入力（Anil-matcha 版）。
- Esc を 1 秒以内に 2 回 → 一時停止。「再開する」で続き、「やめる」で止まる（2026-12-20 作者「一時停止になって、
  再開ボタンで再開する方が共同作業しやすい」）。
- 操作の最中に人が触っても止めない（2026-12-20 作者「多少触ったところでリトライしてほしい。簡単に諦めないで」）。
  触った時刻を覚えておき、手を出す前に人の手が止むのを少し待ち、触られた手には印を付けて返す（確かめてやり直す）。
- フックは聞くだけで、入力を横取りしない（ThinkFlowLab 版のように Esc を奪わない）。
- Python の処理が遅いと Windows がフックを黙って外すので、受けた処理は最小にし、
  印付きの「動かない移動」を送って届くかで生きているかを確かめる。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import threading
import time

from . import winapi as w

WH_KEYBOARD_LL, WH_MOUSE_LL = 13, 14
WM_KEYDOWN, WM_SYSKEYDOWN = 0x100, 0x104
WM_MOUSEMOVE = 0x200
MOUSE_BUTTON_DOWNS = {0x201, 0x204, 0x207, 0x20B, 0x20A, 0x20E}  # 左・右・中・X ボタン、ホイール
LLKHF_INJECTED, LLMHF_INJECTED = 0x10, 0x01
VK_ESCAPE = 0x1B
MOVE_THRESHOLD = 12
PAUSE_WINDOW_S = 30  # 手が終わってからこの秒数のうちの Esc 2回も一時停止にする
# 割り当ての無い仮想キー。ほかのソフトが「空押し」に使う（2026-12-20、通知が出ているときに
# 0xB9 が flags=0x10（ソフトが送った）で届き、人の入力と取り違えた）。人が打つキーには出ない。
UNASSIGNED_VKS = {0x07, 0x0A, 0x0B, 0x0E, 0x0F, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x5E,
                  *range(0x88, 0x90), *range(0x97, 0xA0), 0xB8, 0xB9, *range(0xC1, 0xDB), 0xE0, 0xE8, 0xFF}  # これ以上動いたら人が動かしたとみなす（手ぶれは無視）


class Guard:
    def __init__(self):
        self.stopped = False          # stop・一時停止で「やめる」で立つ。resume で確認して下ろす
        self.paused = False           # Esc 2回で立つ。次の手の前に「再開する／やめる」を聞く
        self.stop_reason = ""
        self._busy = False            # 操作の最中か
        self._interrupted = ""        # 止める理由（Esc 2回・stop）
        self._touched = ""            # 最中に人が触ったら理由が入る（止めない）
        self._last_human = 0.0        # 人の入力が最後にあった時刻
        self._last_esc = 0.0
        self._last_end = -1e9          # 最後に手が終わった時刻
        self._anchor = None
        self._last_marked = 0.0       # 印付きの入力が最後に届いた時刻（生きている確かめ）
        self._thread_id = 0
        self._ready = threading.Event()
        self._ok = False
        self._procs = []

    # ---------------------------------------------------------------- 起動

    def start(self) -> bool:
        t = threading.Thread(target=self._run, name="yubisaki-hook", daemon=True)
        t.start()
        self._ready.wait(5)
        return self._ok

    def _run(self) -> None:
        self._thread_id = w.kernel32.GetCurrentThreadId()
        kproc = w.HOOKPROC(self._on_key)
        mproc = w.HOOKPROC(self._on_mouse)
        self._procs = [kproc, mproc]  # 回収されないよう持っておく
        hmod = w.kernel32.GetModuleHandleW(None)
        hk = w.user32.SetWindowsHookExW(WH_KEYBOARD_LL, kproc, hmod, 0)
        hm = w.user32.SetWindowsHookExW(WH_MOUSE_LL, mproc, hmod, 0)
        self._ok = bool(hk and hm)
        self._ready.set()
        msg = wt.MSG()
        while w.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        if hk:
            w.user32.UnhookWindowsHookEx(hk)
        if hm:
            w.user32.UnhookWindowsHookEx(hm)

    # ---------------------------------------------------------------- フックの中（最小に）

    def _on_key(self, code, wparam, lparam):
        if code >= 0:
            k = ctypes.cast(lparam, ctypes.POINTER(w.KBDLLHOOKSTRUCT))[0]
            if k.dwExtraInfo == w.MARK:
                self._last_marked = time.monotonic()
            elif (k.flags & LLKHF_INJECTED) and k.vkCode in UNASSIGNED_VKS:
                pass  # ほかのソフトの空押し。人の入力ではない
            elif wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                now = time.monotonic()
                if k.vkCode == VK_ESCAPE:
                    # 一時停止は、操作の最中か、手が終わってすぐ（次の手を考えているあいだ）だけ。
                    # 何もしていないときの普段の Esc 2回で、あとから一時停止の窓が出ないように
                    if now - self._last_esc < 1.0 and (self._busy or now - self._last_end < PAUSE_WINDOW_S):
                        self.paused = True
                    self._last_esc = now
                self._last_human = now
                if self._busy and not self._touched:
                    self._touched = f"キーボードが押されました（vk=0x{k.vkCode:02X}）"
        return w.user32.CallNextHookEx(None, code, wparam, lparam)

    def _on_mouse(self, code, wparam, lparam):
        if code >= 0:
            m = ctypes.cast(lparam, ctypes.POINTER(w.MSLLHOOKSTRUCT))[0]
            if m.dwExtraInfo == w.MARK:
                self._last_marked = time.monotonic()
                self._anchor = (m.pt.x, m.pt.y)
            elif wparam in MOUSE_BUTTON_DOWNS:
                self._last_human = time.monotonic()
                if self._busy and not self._touched:
                    self._touched = "マウスがクリックされました"
            elif wparam == WM_MOUSEMOVE:
                if self._anchor is None:
                    self._anchor = (m.pt.x, m.pt.y)
                elif abs(m.pt.x - self._anchor[0]) + abs(m.pt.y - self._anchor[1]) > MOVE_THRESHOLD:
                    self._last_human = time.monotonic()
                    self._anchor = (m.pt.x, m.pt.y)
                    if self._busy and not self._touched:
                        self._touched = "マウスが動かされました"
        return w.user32.CallNextHookEx(None, code, wparam, lparam)

    # ---------------------------------------------------------------- 外から

    def alive(self, timeout: float = 0.3) -> bool:
        """印付きの動かない移動を送り、フックに届くかで確かめる。"""
        if not self._ok:
            return False
        before = self._last_marked
        try:
            w.mouse_nudge()
        except w.InputBlocked:
            return False
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self._last_marked > before:
                return True
            time.sleep(0.01)
        return False

    def begin(self) -> None:
        if not self.stopped:
            self._interrupted = ""
        self._touched = ""
        self._anchor = None
        self._busy = True

    def take_touch(self) -> str:
        """この手のあいだに人が触ったか（読んだら消す）。"""
        t, self._touched = self._touched, ""
        return t

    def wait_idle(self, idle: float = 0.4, limit: float = 6.0) -> bool:
        """人の手が idle 秒止むまで待つ（最長 limit 秒）。止めるよう言われたら False。"""
        end = time.monotonic() + limit
        while time.monotonic() < end:
            if self.stopped:
                return False
            if time.monotonic() - self._last_human >= idle and not w.user_holding_modifier():
                return True
            time.sleep(0.05)
        return not self.stopped

    def end(self) -> None:
        self._busy = False
        self._last_end = time.monotonic()

    def interrupted(self) -> str:
        return self._interrupted or (self.stop_reason if self.stopped else "")

    def resume(self) -> None:
        self.stopped = False
        self.stop_reason = ""
        self._interrupted = ""

    def request_stop(self, reason: str) -> None:
        self.stopped = True
        self.stop_reason = reason
        self._interrupted = reason
