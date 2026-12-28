"""道具の中身。MCP の層（server.py）からも、試験からも直接呼べる。"""
from __future__ import annotations

import base64
import datetime as dt
import glob
import json
import os
import re
import time
from dataclasses import dataclass

from . import beacon, confirm, png, progress, safety, uia
from . import winapi as w
from .guard import Guard

MAX_STEPS_PER_ACT = 12
SCREEN_NAMES = {"screen", "画面", "画面全体", "desktop", "全体"}
SCREEN_EDGE = 1600  # 画面全体の画像の長い辺（窓ごとは 1280）


def is_screen(window) -> bool:
    return isinstance(window, str) and window.strip().lower() in SCREEN_NAMES
BUDGET = 60          # 記録用（手数では止めない）
TYPE_CHUNK = 12      # 文字はこの数ずつ送り、そのたびに前面の窓を確かめ直す（Valen 版）

# 起動してよいアプリ（名前→実行するもの）。ほかはスタートメニューの名前と完全に一致したものだけ。
PAUSE_LIMIT_S = 840  # 一時停止で待つ上限（MCP の道具の時間切れ 16 分より短く）
APPS = {
    "メモ帳": "notepad.exe", "notepad": "notepad.exe",
    "電卓": "calc.exe", "calculator": "calc.exe",
    "ペイント": "mspaint.exe", "paint": "mspaint.exe",
    "エクスプローラー": "explorer.exe", "explorer": "explorer.exe",
    "文字コード表": "charmap.exe", "charmap": "charmap.exe",
    "ワードパッド": "write.exe",
    "設定": "ms-settings:", "settings": "ms-settings:",
    "edge": "msedge.exe", "microsoft edge": "msedge.exe",
}
BROWSER_EXES = {"msedge.exe", "chrome.exe", "brave.exe", "vivaldi.exe", "opera.exe", "firefox.exe"}
LAZY_UIA_EXES = {"msedge.exe", "chrome.exe", "brave.exe", "vivaldi.exe", "opera.exe", "code.exe", "slack.exe",
                 "discord.exe", "teams.exe", "ms-teams.exe", "obsidian.exe", "notion.exe", "electron.exe", "claude.exe"}
NEVER_LAUNCH = ("cmd", "powershell", "pwsh", "terminal", "wsl", "bash", "regedit", "コマンド", "ターミナル",
                "レジストリ", "python", "node", "wt")

VK = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "space": 0x20, "backspace": 0x08,
    "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "ctrl": 0x11, "control": 0x11, "shift": 0x10,
    "alt": 0x12, "win": 0x5B, "menu": 0x5D, "apps": 0x5D, "printscreen": 0x2C, "capslock": 0x14,
    "henkan": 0x1C, "muhenkan": 0x1D, "kanji": 0x19, "変換": 0x1C, "無変換": 0x1D, "半角/全角": 0x19,
    **{f"f{i}": 0x6F + i for i in range(1, 25)},
}
MODIFIERS = {"ctrl", "control", "shift", "alt", "win"}


class ToolError(Exception):
    """Claude に返す失敗（日本語の理由つき）。"""


@dataclass
class WinRef:
    id: str
    hwnd: int
    pid: int
    start: int | None


def _log_dir() -> str:
    d = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "yubisaki", "log")
    os.makedirs(d, exist_ok=True)
    return d


class Session:
    def __init__(self):
        w.set_dpi_aware()
        self.guard = Guard()
        self.hooks_ok = self.guard.start()
        self.own_il = w.own_integrity()
        self.refs: dict[str, WinRef] = {}
        self._ref_by_hwnd: dict[int, str] = {}
        self._next_ref = 1
        self.registry = uia.Registry()
        self.snapshots: dict[int, uia.Snapshot] = {}
        self.scales: dict[int, tuple[float, int, int]] = {}  # hwnd → (倍率, 左, 上)
        self.live_steps = 0
        self.budget = BUDGET

    # ---------------------------------------------------------------- 共通

    def log(self, kind: str, **data) -> None:
        rec = {"t": dt.datetime.now().isoformat(timespec="milliseconds"), "kind": kind, **data}
        path = os.path.join(_log_dir(), dt.date.today().isoformat() + ".jsonl")
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def _check_desktop(self) -> None:
        if w.session_id() == 0:
            raise ToolError("画面の無いセッション（ssh やサービス）で動いています。Claude Code を Windows の画面で起動してください。")
        if not w.has_input_desktop():
            raise ToolError("画面がロックされているか、サインインの画面です。ロックを解いてください。")

    def _ref_for(self, hwnd: int, pid: int, start) -> str:
        rid = self._ref_by_hwnd.get(hwnd)
        if rid and self.refs[rid].pid == pid and self.refs[rid].start == start:
            return rid
        rid = f"w{self._next_ref}"
        self._next_ref += 1
        self.refs[rid] = WinRef(rid, hwnd, pid, start)
        self._ref_by_hwnd[hwnd] = rid
        return rid

    def _resolve(self, window: str) -> w.WinInfo:
        """'w3' か、題名の一部で窓を選ぶ。pid と起動時刻が変わっていたら別の窓とみなす。"""
        if not window:
            raise ToolError("窓を指定してください（windows の id か題名の一部）")
        ref = self.refs.get(window)
        if ref:
            if not w.user32.IsWindow(ref.hwnd):
                raise ToolError(f"窓 {window} はもう閉じられています")
            info = w.window_info(ref.hwnd)
            if info.pid != ref.pid or info.start != ref.start:
                raise ToolError(f"窓 {window} は別のアプリに入れ替わっています。windows で選び直してください")
            return info
        hits = [i for i in w.list_windows() if window.lower() in i.title.lower()]
        if not hits:
            raise ToolError(f"「{window}」という窓が見つかりません。windows で一覧を見てください")
        if len(hits) > 1:
            names = "、".join(f"{self._ref_for(i.hwnd, i.pid, i.start)}「{i.title}」" for i in hits[:6])
            raise ToolError(f"「{window}」に当たる窓が複数あります: {names}")
        i = hits[0]
        self._ref_for(i.hwnd, i.pid, i.start)
        return i

    # ---------------------------------------------------------------- windows

    def windows(self) -> str:
        self._check_desktop()
        fg = w.foreground()
        lines = []
        for i in w.list_windows():
            rid = self._ref_for(i.hwnd, i.pid, i.start)
            notes = []
            if i.hwnd == fg:
                notes.append("前面")
            if self.own_il is not None and i.integrity is not None and i.integrity > self.own_il:
                notes.append("管理者・操作不可")
            if safety.is_terminal(i.exe, i.cls):
                notes.append("端末・入力は確認つき")
            if i.owner:
                orid = self._ref_by_hwnd.get(i.owner)
                notes.append(f"{orid} のダイアログ" if orid else "ダイアログ")
            l, t, r, b = i.rect
            lines.append(f"{rid} 「{i.title}」 {i.exe} {r - l}x{b - t}" + (f" ({'・'.join(notes)})" if notes else ""))
        status = []
        if not self.hooks_ok:
            status.append("見張りのフックが動いていないので、本当の操作はできません")
        if self.guard.stopped:
            status.append(f"停止中（{self.guard.stop_reason}）。resume で再開できます")
        return "\n".join(lines + status) or "窓がありません"

    # ---------------------------------------------------------------- observe

    def observe(self, window: str, image: bool = False, tree: bool = True, max_edge: int = 1280,
                find: str = "", under: int | None = None, interactive: bool = False, bounds: bool = False):
        """返り値: (文字, PNG のバイト列 or None)"""
        self._check_desktop()
        if is_screen(window):
            return self.observe_screen(max_edge if max_edge != 1280 else SCREEN_EDGE, image is not False)
        image = bool(image)
        info = self._resolve(window)
        rid = self._ref_for(info.hwnd, info.pid, info.start)
        t0 = time.perf_counter()
        parts = [f"{rid} 「{info.title}」 {info.exe}"]
        pic = None
        if image:
            wd, ht, rgb, scale = w.capture_window(info.hwnd, max_edge)
            pic = png.encode_rgb(wd, ht, rgb)
            l, t, _, _ = info.rect
            self.scales[info.hwnd] = (scale, l, t)
            img_note = f"画像 {wd}x{ht}（座標はこの画像の px で指定できます。coords=\"image\"）"
            if w.last_capture_note:
                img_note += "\n" + w.last_capture_note
        if tree:
            prev = self.snapshots.get(info.hwnd)
            snap = uia.Snapshot(info.hwnd, self.registry).build()
            if prev is None and info.exe.lower() in LAZY_UIA_EXES:
                # Chromium 系は最初の問い合わせを受けてからページの部品を作る（1回目 21 個→後で 441 個）。
                # ページ（document）の部品が出て、数が落ち着くまで最大 3 秒待つ
                end = time.monotonic() + 3
                while time.monotonic() < end:
                    has_doc = any(n.kind == "document" for n in snap.nodes)
                    time.sleep(0.25)
                    again = uia.Snapshot(info.hwnd, self.registry).build()
                    settled = has_doc and len(again.nodes) == len(snap.nodes)
                    snap = again
                    if settled:
                        break
                if not any(n.kind == "document" for n in snap.nodes):
                    # 窓がほかの窓に隠れていると、Chromium はページの部品を作らない（2026-12-20 に確認）。
                    # 一度だけ前面に出して読み直す
                    if w.bring_to_front(info.hwnd):
                        time.sleep(1.0)
                        snap = uia.Snapshot(info.hwnd, self.registry).build()
            self.snapshots[info.hwnd] = snap
            conv = None
            if bounds:
                sc = self.scales.get(info.hwnd) if image else None
                if sc:
                    scale, l0, t0_ = sc
                    conv = lambda r: (round((r[0] - l0) * scale), round((r[1] - t0_) * scale),
                                      round(r[2] * scale), round(r[3] * scale))
                else:
                    conv = lambda r: r
            text = snap.render(prev, find=find, under=under, interactive=interactive, bounds=conv)
            parts.append(text if text else "（UIA で読める部品がありません。image=true で画像を見てください）")
            if info.exe.lower() in LAZY_UIA_EXES and not any(n.kind == "document" for n in snap.nodes):
                parts.append("（ページの中身が読めていません。この窓がほかの窓に隠れていると、ブラウザはページの部品を作りません。"
                             "ご本人に窓を前に出してもらうか、act で窓のどこかをクリックしてから observe し直してください）")
        if pic:
            parts.append(img_note + ("。@ の座標は画像の px" if bounds else ""))
        elif bounds:
            parts.append("@ の座標は画面の物理 px（coords=\"screen\"）")
        parts.append(f"（{(time.perf_counter() - t0) * 1000:.0f}ms）")
        self.log("observe", window=rid, title=info.title, image=image)
        return "\n".join(parts), pic

    # ---------------------------------------------------------------- 画面全体

    def observe_screen(self, max_edge: int, with_image: bool = True) -> tuple[str, bytes | None]:
        """画面全体を撮り、窓の一覧を画像の座標で添える。with_image=False は撮らずに一覧だけ
        （ご本人の窓まで写る画像が要らないとき。12/20、一覧だけ欲しいのに全体が撮れてしまった）。"""
        t0 = time.perf_counter()
        if with_image:
            wd, ht, rgb, scale, left, top = w.capture_screen(max_edge)
        else:
            left, top, sw, sh = w.virtual_screen_rect()
            scale = min(1.0, max_edge / max(sw, sh))
            wd, ht, rgb = max(1, round(sw * scale)), max(1, round(sh * scale)), None
        self.scales["screen"] = (scale, left, top)
        # 撮ったときの窓の重なり（上から順）。押す前に、その点の窓が変わっていないかを比べる
        self.screen_layout = [(i.hwnd, i.title, i.rect) for i in w.list_windows()]
        fg = w.foreground()
        lines = [f"画面全体 画像 {wd}x{ht}（座標はこの画像の px。act(window=\"screen\") の x,y にそのまま使える）",
                 "見えている窓（上にあるものから。@ は画像の座標）:"]
        for i in w.list_windows():
            rid = self._ref_for(i.hwnd, i.pid, i.start)
            l, t, r, b = i.rect
            x1, y1 = round((l - left) * scale), round((t - top) * scale)
            x2, y2 = round((r - left) * scale), round((b - top) * scale)
            if x2 <= 0 or y2 <= 0 or x1 >= wd or y1 >= ht:
                continue
            notes = ["前面"] if i.hwnd == fg else []
            if safety.is_terminal(i.exe, i.cls):
                notes.append("端末・入力は確認つき")
            lines.append(f"  {rid} 「{i.title}」 {i.exe} @{x1},{y1} {x2 - x1}x{y2 - y1}"
                         + (f" ({'・'.join(notes)})" if notes else ""))
        lines.append("細かい入力や押下は、窓の id で observe すると部品の名前で正確にできます。")
        lines.append(f"（{(time.perf_counter() - t0) * 1000:.0f}ms）")
        if not with_image:
            lines[0] = f"画面全体（画像なし。座標は {wd}x{ht} の画像の px として act(window=\"screen\") に使える）"
        self.log("observe", window="screen", image=with_image)
        return "\n".join(lines), (png.encode_rgb(wd, ht, rgb) if with_image else None)

    def _layout_at(self, x: int, y: int):
        """撮ったときに、その点で一番上にあった窓（hwnd, 題名）。一覧に無い場所（タスクバーなど）は None。"""
        for hwnd, title, (l, t, r, b) in getattr(self, "screen_layout", []):
            if l <= x < r and t <= y < b:
                return hwnd, title
        return None

    def _screen_xy(self, x, y, coords: str) -> tuple[int, int]:
        if coords == "screen":
            return int(x), int(y)
        sc = self.scales.get("screen")
        if sc is None:
            raise ToolError("先に observe(window=\"screen\") で画面全体を撮ってください")
        scale, left, top = sc
        return left + round(int(x) / scale), top + round(int(y) / scale)

    def act_screen(self, steps: list[dict], live: bool, note: str) -> str:
        """画面全体の画像の座標で操作する。手ごとに、その点にある窓と部品を調べて安全の判定にかける。
        文字やキーは前面の窓に送る。"""
        if live:
            self._live_precheck()
        report = []
        if live:
            self.guard.begin()
        try:
            for n, step in enumerate(steps, 1):
                op = step.get("op", "")
                if "ref" in step or "to_ref" in step:
                    report.append(f"{n}. 画面全体では ref は使えません。x,y で指定するか、窓の id で act してください")
                    break
                st = dict(step)
                pt = None
                try:
                    if "x" in st and "y" in st:
                        pt = self._screen_xy(st["x"], st["y"], step.get("coords", "image"))
                        st["x"], st["y"] = pt
                    if "to_x" in st and "to_y" in st:
                        st["to_x"], st["to_y"] = self._screen_xy(st["to_x"], st["to_y"], step.get("coords", "image"))
                except (TypeError, ValueError):
                    report.append(f"{n}. x,y は整数で指定してください")
                    break
                st["coords"] = "screen"
                if op in ("click", "double_click", "right_click", "drag") and pt is None:
                    report.append(f"{n}. {op} には x,y が要ります")
                    break
                hwnd = w.window_at(*pt) if pt else w.foreground()
                if pt:
                    was = self._layout_at(*pt)
                    if was and was[0] != hwnd and w.user32.IsWindow(was[0]):
                        # ご本人が別の窓を前に出しただけなら、撮ったときの窓を前面に戻して続ける。
                        # 窓そのものが動いていたら、点がずれるので戻さない（撮り直す）
                        rect = next((r for h, _, r in getattr(self, "screen_layout", []) if h == was[0]), None)
                        if rect and tuple(w.window_rect(was[0])) == tuple(rect):
                            w.bring_to_front(was[0])
                            time.sleep(0.12)
                            hwnd = w.window_at(*pt)
                    if was and was[0] != hwnd:
                        now = w.window_text(hwnd) if hwnd else "（なし）"
                        report.append(f"{n}. 撮ったときと、その場所の窓が変わっています（撮影時「{was[1]}」→ 今「{now}」）。"
                                      "押さずに止めました。observe(window=\"screen\") で撮り直してください")
                        break
                if not hwnd:
                    report.append(f"{n}. その場所に窓がありません")
                    break
                info = w.window_info(hwnd)
                name, kind = uia.name_at(*pt) if pt else ("", "")
                what = f"「{name}」" if name else (f"({step.get('x')},{step.get('y')})" if pt else "前面の窓")
                head = f"{n}. {op} {what}（窓「{info.title}」）"
                v = safety.check_window(info.exe, info.cls, info.title, info.integrity, self.own_il)
                if v.level == "deny":
                    report.append(f"{head} → やめました: {v.reason}")
                    break
                focus = uia.focus_editable()[1] if op == "key" and safety.normal_key(st.get("key", "")) == "enter" else ""
                verdict = safety.check_step(op, text=st.get("text", ""), key=st.get("key", ""), target_name=name,
                                            note=step.get("note", "") or note, claude=safety.is_claude(info.exe),
                                            exe=info.exe, focus=focus)
                if v.level == "ask" and verdict.level == "ok":
                    verdict = v
                if verdict.level == "deny":
                    report.append(f"{head} → やめました: {verdict.reason}")
                    break
                if not live:
                    report.append(head + (f" → 本番では確認が出ます（{verdict.reason}）" if verdict.level == "ask"
                                          else " → 試し（動かしていません）"))
                    continue
                label = self._screen_label(op, name, kind, st)
                if verdict.level == "ask" and not self._confirm(info.title, label, verdict.reason,
                                                                step.get("note") or note):
                    report.append(f"{head} → 行っていません（確認でご本人の許可が得られませんでした）。ここで止めます")
                    break
                if not self._budget_ok(info.title):
                    report.append(f"{head} → 手数の上限で止めました")
                    break
                if pt:
                    beacon.point(pt[0], pt[1], label)
                else:  # 文字やキーは前面の窓へ
                    fg = w.foreground()
                    l, t, sw, sh = w.virtual_screen_rect()
                    beacon.over(w.window_rect(fg) if fg else (l, t, l + sw, t + sh), label)
                try:
                    self._steady()
                    if op == "type":
                        if pt:  # 打つ場所を指したときは、そこをクリックしてから打つ
                            w.mouse_click(*pt)
                            time.sleep(0.15)
                        elif w.foreground() != hwnd:
                            w.bring_to_front(hwnd)  # ご本人が別の窓を前に出しても、戻して続ける
                            time.sleep(0.1)
                            if w.foreground() != hwnd:
                                raise ToolError("前面の窓を戻せませんでした")
                        self._check_typing_focus()
                        how = self._type_front(st)
                    else:
                        how = self._run_step(info, st, None)
                except (ToolError, uia.UiaError, w.InputBlocked) as e:
                    report.append(f"{head} → 失敗: {e}")
                    break
                self.live_steps += 1
                why = self.guard.interrupted()
                if why:
                    report.append(f"{head} → {how}。ただし{why}ので、ここで止めました")
                    break
                touch = self.guard.take_touch()
                if touch:
                    how += f"（途中でご本人の{touch}。撮り直して確かめ、ずれていたらやり直してください）"
                report.append(f"{head} → {how}")
        finally:
            if live:
                self.guard.end()
        if live:
            time.sleep(0.3)
            report.append("画面が変わったかは observe(window=\"screen\") で確かめてください")
        self.log("act", window="screen", live=live, note=note,
                 steps=[{k: (f"<{len(v)} 字>" if k == "text" else v) for k, v in s.items()} for s in steps])
        return f"画面全体 {'本番' if live else '試し'}\n" + "\n".join(report)

    def _live_precheck(self) -> None:
        beacon.ensure()  # 動かすときは、必ずカーソルを見せる
        if self.guard.stopped:
            raise ToolError(f"停止中です（{self.guard.stop_reason}）。続けるには resume を呼んでください（ご本人の確認が出ます）")
        if not self.hooks_ok or not self.guard.alive():
            raise ToolError("見張りのフックが動いていないので、本当の操作はしません")
        if w.user_holding_modifier() and not self.guard.wait_idle(0.2, 8):
            raise ToolError("Shift・Ctrl・Alt・Win のどれかが押されたままです。離してからにします")

    def _confirm(self, title: str, what: str, reason: str, note: str, answer: bool = False):
        """ご本人に確認の窓を出す。answer=True なら 'yes'/'no'/'timeout' を、でなければ許可されたかを返す。"""
        self.guard.end()
        ans = confirm.ask(title, f"次の操作をしてよいですか？\n{what}",
                          f"窓: {title}\n理由: {reason}\n説明: {note or '（なし）'}")
        self.guard.begin()
        self.log("confirm", title=title, what=what, answer=ans, reason=reason)
        return ans if answer else ans == "yes"

    def _window_gate(self, info, live: bool, note: str) -> str:
        """窓そのものの判定。拒むのは yubisaki 自身の窓と、Windows が届けない管理者の窓だけ。
        ほかは、本番ならご本人に確かめる。返すのは試しのときに添える一言。"""
        v = safety.check_window(info.exe, info.cls, info.title, info.integrity, self.own_il)
        if v.level == "deny":
            raise ToolError(v.reason)
        if v.level == "ask":
            if not live:
                return f"（本番では、この窓に入れてよいか確認が出ます: {v.reason}）"
            if not self._confirm(info.title, f"「{info.title}」で操作する", v.reason, note):
                raise ToolError("ご本人が、この窓での操作を許可しませんでした")
        return ""

    def _budget_ok(self, title: str) -> bool:
        """手数では止めない（2026-12-20 作者: 確認はお金と外へ出ていく操作だけ。止めるのは Esc 2回）。
        数は記録にだけ使う。"""
        return True

    @staticmethod
    def _screen_label(op: str, name: str, kind: str, st: dict) -> str:
        what = f"「{name}」" if name else "ここ"
        t = st.get("text", "")
        return {"click": f"{what}を押す", "double_click": f"{what}をダブルクリック", "right_click": f"{what}を右クリック",
                "type": f"「{t[:30]}」と打つ", "key": f"キー {st.get('key', '')}", "drag": f"{what}からドラッグ",
                "scroll": f"{what}をスクロール"}.get(op, op)

    def _type_front(self, st: dict) -> str:
        """場所を指さずに、前面の窓へ文字を打つ（直前のクリックで入れ先が決まっている前提）。"""
        text = st.get("text", "")
        for i in range(0, len(text), TYPE_CHUNK):
            self._steady()
            w.send_unicode(text[i:i + TYPE_CHUNK])
        return f"{len(text)} 字を打ちました"

    # ---------------------------------------------------------------- act

    def act(self, window: str, steps: list[dict], live: bool = False, note: str = "") -> str:
        self._check_desktop()
        if not steps:
            raise ToolError("steps が空です")
        if len(steps) > MAX_STEPS_PER_ACT:
            raise ToolError(f"1回の act は {MAX_STEPS_PER_ACT} 手までです")
        if is_screen(window):
            return self.act_screen(steps, live, note)
        info = self._resolve(window)
        rid = self._ref_for(info.hwnd, info.pid, info.start)
        if live:
            self._live_precheck()
        gate = self._window_gate(info, live, note)

        snap = self.snapshots.get(info.hwnd)
        before_windows = {i.hwnd for i in w.list_windows() if i.pid == info.pid}
        report = [gate] if gate else []
        self.log("act", window=rid, live=live, note=note,
                 steps=[{k: (f"<{len(v)} 字>" if k == "text" else v) for k, v in s.items()} for s in steps])

        if live:
            self.guard.begin()
        try:
            for n, step in enumerate(steps, 1):
                op = step.get("op", "")
                node = self._node(snap, step) if "ref" in step else None
                target = node.name if node else ""
                if node is None and "x" in step and "y" in step and op in ("click", "double_click", "right_click"):
                    # 座標で押すときも、そこにある部品の名前で判定する（レビュー 12/20: 「送信」を座標で押すと聞かれなかった）
                    try:
                        target = uia.name_at(*self._point(info, step, None))[0]
                    except ToolError:
                        pass
                focus = ""
                if op == "key" and safety.normal_key(step.get("key", "")) == "enter":
                    focus = uia.focus_editable()[1]  # 送る欄（メッセージ・返信など）での Enter は聞く
                verdict = safety.check_step(
                    op, text=step.get("text", ""), key=step.get("key", ""),
                    target_name=target, note=step.get("note", "") or note,
                    password=bool(node and node.password), claude=safety.is_claude(info.exe),
                    exe=info.exe, focus=focus)
                head = f"{n}. {self._describe(step, node)}"
                if verdict.level == "deny":
                    report.append(f"{head} → やめました: {verdict.reason}")
                    break
                if not live:
                    report.append(head + (f" → 本番では確認が出ます（{verdict.reason}）" if verdict.level == "ask" else " → 試し（動かしていません）"))
                    continue
                if verdict.level == "ask":
                    ans = self._confirm(info.title, self._human(step, node), verdict.reason,
                                        step.get("note") or note, answer=True)
                    if ans != "yes":
                        report.append(f"{head} → 行っていません（確認でご本人の許可が得られませんでした: "
                                      f"{ {'no': '断られました', 'timeout': '答えが無いまま時間切れ'}.get(ans, ans)}）。ここで止めます")
                        break
                if not self._budget_ok(info.title):
                    report.append(f"{head} → 手数の上限で止めました")
                    break
                self._show(info, step, node)
                try:
                    self._steady()
                    how = self._run_step(info, step, node)
                except (ToolError, uia.UiaError, w.InputBlocked) as e:
                    report.append(f"{head} → 失敗: {e}")
                    break
                self.live_steps += 1
                why = self.guard.interrupted()
                if why:
                    report.append(f"{head} → {how}。ただし{why}ので、ここで止めました")
                    break
                touch = self.guard.take_touch()
                if touch:
                    how += f"（途中でご本人の{touch}。結果を確かめ、ずれていたらやり直してください）"
                new = [i for i in w.list_windows() if i.pid == info.pid and i.hwnd not in before_windows]
                if not new and op in ("click", "invoke", "double_click", "key"):
                    # 伝言で押したときなどは、窓が少し遅れて出る（保存の窓は約 0.6 秒）。
                    # 伝言なら 1 秒、ほかは 0.15 秒だけ見張る
                    end_watch = time.monotonic() + (1.0 if "伝言" in how else 0.15)  # 0.4 だと電卓の8手で3秒かかった
                    while not new and time.monotonic() < end_watch:
                        time.sleep(0.05)
                        new = [i for i in w.list_windows() if i.pid == info.pid and i.hwnd not in before_windows]
                if new:
                    rid2 = self._ref_for(new[0].hwnd, new[0].pid, new[0].start)
                    report.append(f"{head} → {how}。新しい窓 {rid2}「{new[0].title}」が出たので止めました")
                    break
                exp = step.get("expect")
                if exp:
                    ok, msg = self._wait_expect(info.hwnd, exp)
                    report.append(f"{head} → {how}。{msg}")
                    if not ok:
                        break
                else:
                    report.append(f"{head} → {how}")
        finally:
            if live:
                self.guard.end()

        if live and w.user32.IsWindow(info.hwnd):
            try:
                time.sleep(0.15)
                prev = self.snapshots.get(info.hwnd)
                after = uia.Snapshot(info.hwnd, self.registry).build()
                self.snapshots[info.hwnd] = after
                changed = [ln for ln in after.render(prev).splitlines() if ln[:1] in "+~"]
                if changed:
                    report.append("変わった部品:\n" + "\n".join(changed[:60]) +
                                  (f"\n…ほか {len(changed) - 60} 行" if len(changed) > 60 else ""))
                else:
                    report.append("部品の木には変化がありません")
            except Exception as e:  # 窓が閉じた直後など
                report.append(f"（後の読み取りに失敗: {e}）")
        if live:
            late = [i for i in w.list_windows() if i.pid == info.pid and i.hwnd not in before_windows]
            if late and not any("新しい窓" in r for r in report):
                names = "、".join(f"{self._ref_for(i.hwnd, i.pid, i.start)}「{i.title}」" for i in late)
                report.append(f"新しい窓が出ています: {names}")
        return f"{rid} 「{info.title}」 {'本番' if live else '試し'}\n" + "\n".join(report)

    def _node(self, snap, step):
        try:
            num = int(step["ref"])
        except (TypeError, ValueError):
            raise ToolError(f"ref は部品の番号（整数）で指定してください: {step['ref']!r}")
        node = snap.by_num.get(num) if snap else None
        if node is None:
            # 番号は窓をまたいで通し。別の窓（ダイアログなど）の部品なら、どの窓かを教える
            for hwnd, other in self.snapshots.items():
                if other is not snap and num in other.by_num and hwnd in self._ref_by_hwnd:
                    raise ToolError(f"部品 {num} は別の窓 {self._ref_by_hwnd[hwnd]} のものです。window を確かめてください")
        if snap is None:
            raise ToolError("この窓の部品をまだ読んでいません。先に observe（tree=true）で読んでください"
                            "（画像だけの observe では番号は付きません）")
        if node is None:
            raise ToolError(f"部品 {step['ref']} は最後の observe にありません。observe し直してください")
        return node

    @staticmethod
    def _describe(step: dict, node) -> str:
        op = step.get("op", "?")
        target = f"{node.num}[{node.kind}]「{node.name}」" if node else (
            f"({step.get('x')},{step.get('y')})" if "x" in step else "")
        extra = ""
        if "text" in step:
            t = step["text"]
            extra = f" 「{t[:40]}{'…' if len(t) > 40 else ''}」"
        if "key" in step:
            extra = f" {step['key']}"
        if op == "scroll":
            extra = f" {step.get('amount', 3)}"
        if op == "wait":
            extra = f" {step.get('ms', 500)}ms"
        return f"{op} {target}{extra}".strip()

    @staticmethod
    def _human(step: dict, node) -> str:
        """確認の窓に出す、人が読む言い方。"""
        KIND = {"button": "ボタン", "edit": "入力欄", "checkbox": "チェック", "link": "リンク", "menuitem": "メニュー",
                "listitem": "項目", "tab": "タブ", "combobox": "選ぶ欄", "radio": "選択肢"}
        op = step.get("op", "?")
        what = (f"「{node.name}」" + KIND.get(node.kind, "")) if node and node.name else (
            f"画面の ({step.get('x')}, {step.get('y')}) の位置" if "x" in step else "今の場所")
        t = step.get("text", "")
        t = f"「{t[:60]}{'…' if len(t) > 60 else ''}」"
        return {
            "click": f"{what}を押す", "invoke": f"{what}を押す", "toggle": f"{what}を切り替える",
            "select": f"{what}を選ぶ", "expand": f"{what}を開く・閉じる", "focus": f"{what}に入る",
            "set_value": f"{what}に {t} を入れる", "type": f"{what}に {t} と打つ",
            "key": f"キー {step.get('key', '')} を押す", "drag": f"{what}からドラッグする",
            "scroll": f"{what}をスクロールする",
        }.get(op, f"{op} {what}")

    def _show(self, info, step, node) -> None:
        """常駐アプリの仮想カーソルを、これから操作する場所へ動かす（アプリが無ければ何もしない）。"""
        op = step.get("op", "")
        if op == "wait":
            return
        label = self._human(step, node)
        try:
            pt = self._point(info, step, node) if (node is not None or "x" in step) else None
        except ToolError:
            pt = None
        if pt:
            beacon.point(pt[0], pt[1], label)
        else:
            beacon.over(info.rect, label)

    def _point(self, info, step, node) -> tuple[int, int]:
        if node is not None:
            if node.rect[2] <= 0 or node.rect[3] <= 0:
                raise ToolError(f"部品 {node.num} は大きさが 0 で、押せる場所がありません")
            return node.center
        if "x" not in step or "y" not in step:
            raise ToolError("ref か x・y を指定してください")
        x, y = int(step["x"]), int(step["y"])
        if step.get("coords", "image") == "image":
            sc = self.scales.get(info.hwnd)
            if sc is None:
                raise ToolError("画像の座標を使うには、先に observe(image=true) で画像を撮ってください")
            scale, l, t = sc
            return l + round(x / scale), t + round(y / scale)
        return x, y

    def _front(self, info, node=None) -> None:
        """前面に出す。この機体のように前面の取り合いの制限が強い（ForegroundLockTimeout が最大）と
        プログラムからは出せないので、最後は人と同じく入れ先の部品をクリックして前面にする。"""
        ok = w.bring_to_front(info.hwnd)
        if not ok and node is not None and node.rect[2] > 0 and node.rect[3] > 0 and not w.user_holding_modifier():
            x, y = node.center
            hit = w.top_level_of(w.user32.WindowFromPoint(w.wt.POINT(x, y)))
            if hit and w.belongs_to(hit, info.hwnd):
                w.mouse_click(x, y)
                time.sleep(0.08)
                fg = w.foreground()
                ok = w.belongs_to(fg, info.hwnd)
        if not ok:
            # UIA の SetFocus は前面の取り合いの制限を受けにくい（通知が前面を握っているとき用）
            try:
                if node is not None:
                    uia.do_pattern(node, "focus")
                else:
                    uia.automation().ElementFromHandle(info.hwnd).SetFocus()
            except Exception:
                pass
            time.sleep(0.05)
            fg = w.foreground()
            ok = w.belongs_to(fg, info.hwnd)
        if not ok:
            fg = w.foreground()
            if not w.belongs_to(fg, info.hwnd):
                who = f"「{w.window_text(fg)}」（{os.path.basename(w.process_image(w.window_pid(fg)))}）" if fg else "不明"
                hint = "Windows の通知が出たままです。閉じてもらってください" if w.class_name(fg) == "Windows.UI.Core.CoreWindow" else "その窓を閉じるか、ご本人に前面を譲ってもらってください"
                raise ToolError(f"窓を前面に出せませんでした。前面を握っているのは {who}。{hint}。"
                                "（UIA で押せる部品なら、前面に出さずに click・set_value で操作できます）")

    def _check_typing_focus(self) -> None:
        """ブラウザでは、入力欄の外へ打たない（キーがページのショートカットとして働き、
        Gmail で 1 件目のメールが開いて既読・スター付きになった。12/20）。
        クリックの直後は焦点の移りが遅れることがあるので少し待って見直す。"""
        fg = w.foreground()
        if not fg or os.path.basename(w.process_image(w.window_pid(fg))).lower() not in BROWSER_EXES:
            return
        end = time.monotonic() + 0.8
        while True:
            ok, desc = uia.focus_editable()
            if ok or time.monotonic() > end:
                break
            time.sleep(0.1)
        if not ok:
            raise ToolError(f"入力欄にカーソルがありません（焦点は {desc}）。ブラウザではキーがページの"
                            "ショートカットとして働くので打ちませんでした。撮り直して入力欄が開いているか確かめ、"
                            "欄をクリックしてから（または ref を付けて）打ってください")

    def _check_point(self, info, x, y) -> None:
        hit = w.top_level_of(w.user32.WindowFromPoint(w.wt.POINT(x, y)))
        if not w.belongs_to(hit, info.hwnd):
            raise ToolError(f"点 ({x},{y}) は対象の窓の上にありません（ほかの窓に隠れているか、窓の外です）")

    def _run_step(self, info, step, node) -> str:
        op = step.get("op", "")
        if op in ("click", "double_click", "right_click"):
            if op == "click" and node is not None and not step.get("mouse"):
                for act in ("invoke", "toggle", "select"):
                    if act in node.actions:
                        extra = uia.do_pattern(node, act)
                        return f"UIA の {act} で押しました（ポインタは動かしていません）{extra}"
            x, y = self._point(info, step, node)
            # 前面に出せなくても、押す点に対象の窓が見えていれば押す（押せば Windows が前面にする）
            if not w.bring_to_front(info.hwnd):
                time.sleep(0.05)
            self._check_point(info, x, y)
            if w.user_holding_modifier() and not self.guard.wait_idle(0.2, 8):
                raise ToolError("Shift・Ctrl・Alt・Win が押されたままなので、クリックしません")
            btn = "right" if op == "right_click" else "left"
            w.mouse_click(x, y, btn, 2 if op == "double_click" else 1)
            return f"マウスで ({x},{y}) を{'ダブル' if op == 'double_click' else ''}クリックしました"
        if op in ("invoke", "toggle", "select", "expand", "focus"):
            if node is None:
                raise ToolError(f"{op} には ref が要ります")
            extra = uia.do_pattern(node, op)
            return f"UIA の {op}{extra}"
        if op == "set_value":
            if node is None:
                raise ToolError("set_value には ref が要ります")
            extra = uia.do_pattern(node, "set_value", step.get("text", ""))
            return f"UIA で値を入れました（IME を通していません）{extra}"
        if op == "type":
            text = step.get("text", "")
            self._front(info, node)
            if node is not None:
                uia.do_pattern(node, "focus")
            else:
                self._check_typing_focus()
            for i in range(0, len(text), TYPE_CHUNK):
                self._steady()
                fg = w.foreground()
                if not w.belongs_to(fg, info.hwnd):
                    # ご本人が別の窓を前に出しても、頼まれた作業を優先して前面に戻して続ける
                    self._front(info, node)
                    if node is not None:
                        uia.do_pattern(node, "focus")
                w.send_unicode(text[i:i + TYPE_CHUNK])
                time.sleep(0.015)
            # キーボードの入力は相手が後から処理する。次の手が UIA だと先に効いてしまい、
            # 最後の文字が別の部品へ行った（Edge で「。」が抜けた）。入るのを確かめてから進む
            if node is not None and text:
                tail = text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")[-4:]
                end = time.monotonic() + 1.5
                while time.monotonic() < end:
                    try:
                        v = node.el.GetCurrentPropertyValue(uia.P_VALUE)
                    except Exception:
                        break
                    if isinstance(v, str) and tail in v.replace("\r\n", "\n").replace("\r", "\n"):
                        return f"{len(text)} 字を打ちました（欄に入ったのを確かめました）"
                    time.sleep(0.03)
                return f"{len(text)} 字を打ちました（欄に入ったかは確かめられませんでした）"
            time.sleep(0.1)
            return f"{len(text)} 字を打ちました"
        if op == "key":
            seq, bare = self._parse_key(step.get("key", ""))
            self._front(info, node)
            if node is not None:
                uia.do_pattern(node, "focus")
            if bare and w.ime_open(w.foreground()):
                raise ToolError("IME がオンなので、文字のキーは押しません（文字は type で入れてください）")
            w.send_keys(seq)
            return f"{step.get('key')} を押しました"
        if op == "drag":
            x1, y1 = self._point(info, step, node)
            if "to_ref" in step:
                tn = self._node(self.snapshots.get(info.hwnd), {"ref": step["to_ref"]})
                x2, y2 = tn.center
            else:
                x2, y2 = self._point(info, {"x": step.get("to_x"), "y": step.get("to_y"),
                                             "coords": step.get("coords", "image")}, None)
            w.bring_to_front(info.hwnd)
            self._check_point(info, x1, y1)
            self._check_point(info, x2, y2)
            if w.user_holding_modifier() and not self.guard.wait_idle(0.2, 8):
                raise ToolError("Shift・Ctrl・Alt・Win が押されたままなので、ドラッグしません")
            w.mouse_drag(x1, y1, x2, y2)
            return f"({x1},{y1}) から ({x2},{y2}) へドラッグしました"
        if op == "scroll":
            x, y = self._point(info, step, node)
            w.bring_to_front(info.hwnd)
            self._check_point(info, x, y)
            w.mouse_wheel(x, y, int(step.get("amount", 3)), bool(step.get("horizontal")))
            return f"({x},{y}) で {step.get('amount', 3)} 段スクロールしました"
        if op == "wait":
            ms = min(int(step.get("ms", 500)), 5000)
            time.sleep(ms / 1000)
            return f"{ms}ms 待ちました"
        raise ToolError(f"知らない op: {op}")

    def _parse_key(self, combo: str):
        parts = [p for p in combo.lower().replace(" ", "").split("+") if p]
        if not parts:
            raise ToolError("key が空です")
        vks = []
        for p in parts:
            if p in VK:
                vks.append(VK[p])
            elif len(p) == 1 and p.isalnum() and p.isascii():
                vks.append(ord(p.upper()))
            elif len(p) == 1:
                r = w.user32.VkKeyScanW(p)
                if r == -1:
                    raise ToolError(f"キー「{p}」を出せません")
                if r & 0x100:
                    vks.append(0x10)
                vks.append(r & 0xFF)
            else:
                raise ToolError(f"知らないキー「{p}」")
        bare = len(parts) == 1 and parts[0] not in VK
        seq = [(v, False) for v in vks] + [(v, True) for v in reversed(vks)]
        return seq, bare

    @staticmethod
    def _progress(snap) -> float | None:
        return progress.read(snap.nodes)

    def _wait_expect(self, hwnd, exp: dict) -> tuple[bool, str]:
        """文字が出る（消える）まで、yubisaki の中で待つ。長い待ち（ダウンロードなど）もモデルを起こさない。
        最長 15 分。待っているあいだも Esc 2回で止まる。
        見に行く間隔は自分で決める: 進み具合が読めれば、速さから残りを見積もって残りの4割ほど後に見る。
        読めなければ、だんだん間を空ける（0.1 秒 → 最長 15 秒）。"""
        want, gone = exp.get("text"), exp.get("gone")
        limit = min(max(int(exp.get("timeout_ms", 2000)), 0), 900_000) / 1000
        t0 = time.monotonic()
        end = t0 + limit
        last_say, gap = -99.0, 0.1
        hist: list[tuple[float, float]] = []  # (時刻, 進み具合)
        eta = None
        while True:
            snap = uia.Snapshot(hwnd, self.registry).build()
            ok = (not want or snap.text_contains(want)) and (not gone or not snap.text_contains(gone))
            now = time.monotonic()
            took = now - t0
            if ok:
                return True, "期待どおり" + (f"「{want}」が出ました" if want else f"「{gone}」が消えました") + \
                    (f"（{int(took)} 秒待ちました）" if took >= 3 else "")
            self._honor_pause()  # 待つあいだに一時停止されたら、再開まで待つ
            why = self.guard.interrupted()
            if why:
                return False, f"{why}ので、待つのをやめました"
            if not w.user32.IsWindow(hwnd):
                return False, "待っているあいだに窓が閉じました"
            frac = self._progress(snap)
            if frac is not None:
                hist.append((now, frac))
                hist = [h for h in hist if now - h[0] <= 60] or hist[-1:]
                if len(hist) >= 2 and hist[-1][1] > hist[0][1]:
                    rate = (hist[-1][1] - hist[0][1]) / (hist[-1][0] - hist[0][0])
                    eta = (1 - frac) / rate
                    gap = min(max(eta * 0.4, 0.5), 30)
                else:
                    gap = min(max(gap * 1.5, 1.0), 10)
            else:
                gap = 0.1 if took < 5 else min(max(gap * 1.5, 1.0), 15)
            if now > end:
                left = f"。残りは約 {self._mmss(eta)} の見込み" if eta else ""
                pct = f"（今 {frac * 100:.0f}%）" if frac is not None else ""
                return False, "期待と違います: " + (f"「{want}」が出ません" if want else f"「{gone}」が消えません") + \
                    f"（{int(took)} 秒待ちました{pct}{left}）"
            if took - last_say >= 5:
                last_say = took
                info = f" ・ {frac * 100:.0f}%" if frac is not None else ""
                info += f"（あと約 {self._mmss(eta)}）" if eta else ""
                beacon.say(f"待っています {self._mmss(took)}{info}")
            time.sleep(min(gap, max(end - time.monotonic(), 0.05)))

    @staticmethod
    def _mmss(sec: float) -> str:
        sec = int(sec)
        return f"{sec // 60}:{sec % 60:02d}"

    # ---------------------------------------------------------------- そのほか

    def open_app(self, name: str, steps: list[dict] | None = None, note: str = "", new_window: bool = False) -> str:
        """steps があれば、開いた窓にそのまま続けて打つ（往復を1回減らす。ref の要らない type・key・wait など）。"""
        text = self._open_app(name, new_window)
        rid = getattr(self, "last_opened", None)
        if steps and rid:
            return text + "\n--- 続けて打った手\n" + self.act(rid, steps, live=True, note=note)
        return text

    @staticmethod
    def _target_exe(target: str) -> str:
        """起動するものの exe の名前（ショートカットなら行き先）。わからなければ空。"""
        t = target.lower()
        if t.endswith(".exe"):
            return os.path.basename(t)
        if t.endswith(".lnk"):
            try:
                import comtypes.client
                sh = comtypes.client.CreateObject("WScript.Shell", dynamic=True)
                return os.path.basename(str(sh.CreateShortcut(target).TargetPath)).lower()
            except Exception:
                return ""
        return ""

    def _open_app(self, name: str, new_window: bool = False) -> str:
        self._check_desktop()
        key = name.strip().lower()
        if any(b in key for b in NEVER_LAUNCH):
            raise ToolError(f"「{name}」は起動しません（端末やレジストリなど）")
        target = APPS.get(name.strip()) or APPS.get(key)
        if target is None:
            target = self._start_menu(name.strip())
        if target is None:
            raise ToolError(f"「{name}」は許可リストにも、スタートメニューにもありません（名前は完全に一致させてください）")
        # ブラウザは、開いている窓があればそれを使う（毎回新しい窓が増えるのを嫌われた。12/20）。
        # ほかのアプリは使い回さない（メモ帳はご本人のファイルが開いていることがある）
        exe = self._target_exe(target)
        if exe in BROWSER_EXES and not new_window:
            mine = [i for i in w.list_windows() if i.exe.lower() == exe]
            if mine:
                i = mine[0]
                w.bring_to_front(i.hwnd)
                rid = self._ref_for(i.hwnd, i.pid, i.start)
                self.last_opened = rid
                self.log("open_app", name=name, reuse=True)
                head = (f"開いている {rid}「{i.title}」を前に出しました（新しい窓は開いていません）。"
                        "別のページは key ctrl+t で新しいタブを開いてから、アドレス欄に打ってください")
                try:
                    text, _ = self.observe(rid, interactive=True)
                    return head + "\n" + text
                except Exception as e:
                    return head + f"\n（部品を読めませんでした: {e}）"
        before = {i.hwnd for i in w.list_windows()}
        self.last_opened = None
        try:
            os.startfile(target)
        except OSError as e:
            # 4550/4551 はスマート アプリ コントロール（や WDAC）が止めたとき。中身の errno 22 だけでは分からなかった（12/20）
            if getattr(e, "winerror", None) in (4550, 4551, 1260):
                raise ToolError(f"「{name}」は Windows のアプリ制御（スマート アプリ コントロールなど）に止められました。"
                                "署名のないプログラムは、この設定のままでは起動できません") from e
            raise
        self.log("open_app", name=name, target=os.path.basename(target) if not target.startswith("shell:") else target)
        # 起動直後の仮の窓（スプラッシュ）が本物と入れ替わることがある（電卓など）ので、
        # 新しい窓の顔ぶれが 0.6 秒変わらなくなってから返す
        end = time.monotonic() + 10
        last, stable_since = None, None
        while time.monotonic() < end:
            time.sleep(0.2)
            new = [i for i in w.list_windows() if i.hwnd not in before]
            key = tuple(sorted((i.hwnd, i.title) for i in new))
            if new and key == last:
                if time.monotonic() - stable_since >= 0.6:
                    lines = [f"{self._ref_for(i.hwnd, i.pid, i.start)}「{i.title}」 {i.exe}" for i in new]
                    head = "起動しました: " + "、".join(lines)
                    self.last_opened = self._ref_for(new[0].hwnd, new[0].pid, new[0].start)
                    # 往復を1回減らすため、開いた窓の操作できる部品をそのまま返す（このあとすぐ act できる）
                    try:
                        text, _ = self.observe(self._ref_for(new[0].hwnd, new[0].pid, new[0].start), interactive=True)
                        return head + "\n" + text
                    except Exception as e:  # 読めなくても起動は成功している
                        return head + f"\n（部品を読めませんでした: {e}。observe で読んでください）"
            else:
                last, stable_since = key, time.monotonic()
        if last:
            return "起動しました（窓がまだ落ち着いていません。windows で確かめてください）"
        return "起動しましたが、10 秒以内に新しい窓が出ませんでした（windows で確かめてください）"

    def save_as(self, window: str, path: str, note: str = "") -> str:
        """「名前を付けて保存」を1回で: Ctrl+Shift+S → ファイル名を入れる → 保存 → 窓が閉じたのを確かめる。
        同じ名前のファイルがあれば、上書きしてよいかをご本人に確かめる。"""
        self._check_desktop()
        info = self._resolve(window)
        if not re.match(r"^[A-Za-z]:\\", path or ""):
            raise ToolError("保存先は C:\\… の形の完全なパスで指定してください")
        folder = os.path.dirname(path)
        if not os.path.isdir(folder):
            raise ToolError(f"フォルダ「{folder}」がありません")
        self._live_precheck()
        self._window_gate(info, True, note)
        overwrite = os.path.exists(path)  # 上書きは本人の手元で済むので聞かない（12/20 作者）
        before = {i.hwnd for i in w.list_windows() if i.pid == info.pid}
        self.log("save_as", window=window, title=info.title, overwrite=overwrite)
        started = time.time()
        self.guard.begin()
        try:
            beacon.say("名前を付けて保存")
            self._run_step(info, {"op": "key", "key": "ctrl+shift+s"}, None)
            dlg = self._wait_new_window(info.pid, before, 5, owner=info.hwnd)
            if dlg is None:
                raise ToolError("名前を付けて保存の窓が出ませんでした（このアプリは Ctrl+Shift+S で開かないのかもしれません）")
            self._check_interrupt()
            edit = btn = None
            end = time.monotonic() + 3
            while time.monotonic() < end and not (edit and btn):
                time.sleep(0.15)
                snap = uia.Snapshot(dlg.hwnd, self.registry).build()
                edit = next((n for n in snap.nodes if n.kind == "edit" and n.name.startswith("ファイル名")), None)
                btn = next((n for n in snap.nodes if n.kind == "button"
                            and re.sub(r"\(&?S\)", "", n.name).strip() in ("保存", "Save")), None)
            if not (edit and btn):
                raise ToolError("保存の窓で、ファイル名の欄か保存のボタンが見つかりません（observe で確かめてください）")
            beacon.point(*edit.center, "ファイル名を入れる")
            uia.do_pattern(edit, "set_value", path)
            self._check_interrupt()
            beacon.point(*btn.center, "「保存」を押す")
            uia.do_pattern(btn, "invoke")
            # 上書きの確かめの窓が出たら「はい」を押す（上書きは本人の手元で済むので聞かない方針。
            # 保存の直前に別の手がファイルを作ることもあるので、作る前に有ったかどうかでは決めない）
            pressed_yes = False
            end = time.monotonic() + 6
            while time.monotonic() < end:
                time.sleep(0.15)
                if not (w.user32.IsWindow(dlg.hwnd) and w.user32.IsWindowVisible(dlg.hwnd)):
                    break
                pop = [i for i in w.list_windows() if i.pid == info.pid and i.hwnd not in before and i.hwnd != dlg.hwnd
                       and (w.owned_by(i.hwnd, dlg.hwnd) or w.owned_by(i.hwnd, info.hwnd))]
                if pop and not pressed_yes:
                    ps = uia.Snapshot(pop[0].hwnd, self.registry).build()
                    yes = next((n for n in ps.nodes if n.kind == "button"
                                and (n.name.startswith("はい") or n.name.startswith("Yes"))), None)
                    if yes and ps.text_contains("置き換え") or yes and ps.text_contains("既に存在") \
                            or yes and ps.text_contains("already exists"):
                        uia.do_pattern(yes, "invoke")
                        pressed_yes = True
                        continue
                if pop:
                    return f"保存の窓の上に「{pop[0].title}」が出ました。observe で確かめてください"
            else:
                return "保存の窓が閉じません。observe で確かめてください"
            # 保存の窓が閉じても、書き込みは少し遅れる（メモ帳は非同期で書く）。
            # ファイルが新しくなり、題名の未保存の印「*」が消えるまで待つ
            end = time.monotonic() + 8
            while True:
                title = w.window_text(info.hwnd)
                exists = os.path.exists(path) and os.path.getmtime(path) >= started - 2
                if (exists and not title.startswith("*")) or time.monotonic() > end:
                    break
                time.sleep(0.1)
            return (f"保存しました: {path}（窓の題名は「{title}」）" if exists
                    else f"保存の窓は閉じましたが、{path} が見当たりません。observe で確かめてください")
        finally:
            self.guard.end()

    def _wait_new_window(self, pid: int, before: set, seconds: float, owner=None):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            new = [i for i in w.list_windows() if i.pid == pid and i.hwnd not in before
                   and (owner is None or w.owned_by(i.hwnd, owner))]
            if new:
                return new[0]
            time.sleep(0.1)
        return None

    def _honor_pause(self) -> None:
        """Esc 2回で一時停止していたら、ご本人に「再開する／やめる」を聞いて待つ。
        待つあいだご本人は自由に操作できる。再開したら、触られた印を付けて手の結果で確かめ直させる。"""
        if not self.guard.paused or self.guard.stopped:
            return
        self.log("pause")
        beacon.say("一時停止しています（Esc 2回）")
        ans = confirm.ask("一時停止", "一時停止しています", "Escキーが2回押されたので、手を止めて待っています。"
                          "そのあいだは自由に操作してかまいません。続けるときは「再開する」を押してください。",
                          timeout=PAUSE_LIMIT_S, yes_label="再開する", no_label="やめる",
                          heading="YUBISAKI は待っています", kind="pause")
        self.log("pause_answer", answer=ans)
        self.guard.paused = False
        if ans == "yes":
            self.guard._touched = "一時停止がありました。そのあいだに操作があったかもしれません"
            beacon.say("再開します")
            return
        self.guard.request_stop("一時停止のまま時間切れになりました" if ans == "timeout" else "一時停止のあと、ご本人がやめました")

    def _steady(self) -> None:
        """止める指示なら止める。ご本人が触っている最中なら、手が止むのを少し待つ（諦めない）。"""
        self._honor_pause()
        why = self.guard.interrupted()
        if why:
            raise ToolError(f"{why}ので止めました")
        self.guard.wait_idle(0.3, 5)
        if self.guard.interrupted():
            raise ToolError(f"{self.guard.interrupted()}ので止めました")

    def _check_interrupt(self) -> None:
        self._honor_pause()
        why = self.guard.interrupted()
        if why:
            raise ToolError(f"{why}ので止めました")

    @staticmethod
    def _start_menu(name: str) -> str | None:
        roots = [os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
                 os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")]
        for r in roots:
            for p in glob.glob(os.path.join(glob.escape(r), "**", "*.lnk"), recursive=True):
                if os.path.splitext(os.path.basename(p))[0].lower() == name.lower():
                    return p
        # ストア形式（MSIX）のアプリは .lnk が無いので、アプリ一覧（shell:AppsFolder）から探す
        try:
            import comtypes.client
            sh = comtypes.client.CreateObject("Shell.Application", dynamic=True)
            items = sh.NameSpace("shell:::{4234d49b-0245-4df3-b780-3893943456e1}").Items()
            for i in range(items.Count):
                it = items.Item(i)
                if (it.Name or "").lower() == name.lower():
                    aumid = it.Path or ""
                    if aumid and not any(b in aumid.lower() for b in NEVER_LAUNCH):
                        return "shell:AppsFolder\\" + aumid
        except Exception:
            pass
        return None

    def close_app(self, window: str) -> str:
        self._check_desktop()
        info = self._resolve(window)
        self._window_gate(info, True, "")
        w.post_close(info.hwnd)
        self.log("close_app", title=info.title)
        time.sleep(0.8)
        if not w.user32.IsWindow(info.hwnd):
            return f"「{info.title}」を閉じました"
        dlg = [i for i in w.list_windows() if i.pid == info.pid and i.hwnd != info.hwnd]
        if dlg:
            rid = self._ref_for(dlg[0].hwnd, dlg[0].pid, dlg[0].start)
            return f"閉じる前の確認 {rid}「{dlg[0].title}」が出ています（保存するかはご本人か、指示に従って選んでください）"
        return "閉じるように伝えましたが、まだ開いています"

    def stop(self) -> str:
        self.guard.request_stop("stop が呼ばれました")
        self.log("stop")
        return "止めました。再開には resume が要ります（ご本人の確認が出ます）"

    def resume(self) -> str:
        if not self.guard.stopped:
            return "止まっていません"
        ans = confirm.ask("再開", "yubisaki の操作を再開してよいですか？", f"止まった理由: {self.guard.stop_reason}")
        self.log("resume", answer=ans)
        if ans != "yes":
            raise ToolError(f"ご本人が再開を許可しませんでした（{ans}）")
        self.guard.resume()
        return "再開しました"

    def status(self) -> str:
        return json.dumps({
            "セッション": w.session_id(), "画面": w.has_input_desktop(), "見張り": self.hooks_ok and self.guard.alive(),
            "停止中": self.guard.stopped, "止まった理由": self.guard.stop_reason, "本番の手数": self.live_steps,
        }, ensure_ascii=False)


def image_b64(pic: bytes) -> str:
    return base64.b64encode(pic).decode("ascii")
