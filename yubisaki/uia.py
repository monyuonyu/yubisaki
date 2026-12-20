"""UI Automation（UIA3）で窓の部品を読み、番号付きの短い文字にする。

考え方は ThinkFlowLab の番号付きの木と差分の印、パスワードの扱いは Anil-matcha 版
（値はキャッシュに入れず、パスワードでないと分かってから読む。分からなければパスワード扱い）。
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

import comtypes
import comtypes.client

comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen.UIAutomationClient import CUIAutomation8, IUIAutomation  # noqa: E402

# プロパティの番号
P_RUNTIME, P_RECT, P_TYPE, P_NAME = 30000, 30001, 30003, 30005
P_FOCUS, P_FOCUSABLE, P_ENABLED, P_AUTOID, P_CLASS = 30008, 30009, 30010, 30011, 30012
P_PASSWORD, P_HWND, P_OFFSCREEN = 30019, 30020, 30022
P_HAS_EXPAND, P_HAS_INVOKE, P_HAS_SCROLL, P_HAS_SELITEM, P_HAS_TOGGLE, P_HAS_VALUE = 30028, 30031, 30034, 30036, 30041, 30043
P_VALUE, P_READONLY, P_EXPAND_STATE, P_SELECTED, P_TOGGLE_STATE = 30045, 30046, 30070, 30079, 30086
CACHED = [P_RUNTIME, P_RECT, P_TYPE, P_NAME, P_FOCUS, P_FOCUSABLE, P_ENABLED, P_AUTOID, P_CLASS, P_PASSWORD, P_HWND,
          P_OFFSCREEN, P_HAS_EXPAND, P_HAS_INVOKE, P_HAS_SCROLL, P_HAS_SELITEM, P_HAS_TOGGLE, P_HAS_VALUE,
          P_READONLY, P_EXPAND_STATE, P_SELECTED, P_TOGGLE_STATE]
# 値（P_VALUE）はわざとキャッシュに入れない（パスワード欄の値を一度も取らないため）

PAT_INVOKE, PAT_VALUE, PAT_SCROLL, PAT_EXPAND, PAT_SELITEM, PAT_TOGGLE, PAT_LEGACY = 10000, 10002, 10004, 10005, 10010, 10015, 10018

TYPES = {
    50000: "button", 50001: "calendar", 50002: "checkbox", 50003: "combobox", 50004: "edit", 50005: "link",
    50006: "image", 50007: "listitem", 50008: "list", 50009: "menu", 50010: "menubar", 50011: "menuitem",
    50012: "progress", 50013: "radio", 50014: "scrollbar", 50015: "slider", 50016: "spinner", 50017: "statusbar",
    50018: "tab", 50019: "tabitem", 50020: "text", 50021: "toolbar", 50022: "tooltip", 50023: "tree",
    50024: "treeitem", 50025: "custom", 50026: "group", 50027: "thumb", 50028: "datagrid", 50029: "dataitem",
    50030: "document", 50031: "splitbutton", 50032: "window", 50033: "pane", 50034: "header", 50035: "headeritem",
    50036: "table", 50037: "titlebar", 50038: "separator", 50039: "semanticzoom", 50040: "appbar",
}
# 値を読む部品の種類（パスワードでないと分かったものだけ）
VALUE_TYPES = {"edit", "combobox", "spinner", "slider", "document"}
# 名前も働きも無ければ、行にせず子だけを出す種類
PLAIN_CONTAINERS = {"pane", "group", "custom", "window", "titlebar", "separator", "thumb", "scrollbar"}

MAX_NODES = 3000     # 読む上限
MAX_LINES = 400      # 返す行の上限（超えたら find・under・interactive で絞ってもらう）
MAX_DEPTH = 30
MAX_VALUE = 200

_tls = threading.local()


def automation() -> IUIAutomation:
    """糸ごとに1つ（COM の決まり）。"""
    u = getattr(_tls, "uia", None)
    if u is None:
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass  # この糸はもう初期化済み（comtypes が読み込み時に済ませている）
        u = comtypes.client.CreateObject(CUIAutomation8, interface=IUIAutomation)
        _tls.uia = u
    return u


def _cache_request():
    u = automation()
    cr = u.CreateCacheRequest()
    for p in CACHED:
        cr.AddProperty(p)
    for pat in (PAT_INVOKE, PAT_VALUE, PAT_TOGGLE, PAT_SELITEM, PAT_EXPAND, PAT_SCROLL):
        cr.AddPattern(pat)
    cr.TreeScope = 7  # 自分・子・子孫
    cr.TreeFilter = u.ControlViewCondition
    return cr


@dataclass
class Node:
    num: int
    key: tuple
    kind: str
    name: str
    value: str | None
    states: list[str]
    rect: tuple[int, int, int, int]  # 左・上・幅・高さ（物理 px）
    depth: int
    password: bool
    actions: list[str]
    el: object = field(repr=False, default=None)
    hwnd: int = 0          # 部品が自分の窓を持つ（普通の Win32 のボタンなど）ならその番号
    cls: str = ""

    @property
    def center(self) -> tuple[int, int]:
        l, t, w, h = self.rect
        return l + w // 2, t + h // 2

    def signature(self) -> tuple:
        return (self.name, self.value, tuple(self.states))


def _cached(el, pid, default=None):
    try:
        v = el.GetCachedPropertyValue(pid)
    except comtypes.COMError:
        return default
    return default if v is None else v


def _clean_name(s: str) -> str:
    s = (s or "").replace("\r", " ").replace("\n", " ").strip()
    return s[:120] + ("…" if len(s) > 120 else "")


class Snapshot:
    """1つの窓の読み取り。番号は同じ部品（RuntimeId が同じ）なら次の読み取りでも同じ。"""

    def __init__(self, hwnd: int, registry: "Registry"):
        self.hwnd = hwnd
        self.nodes: list[Node] = []
        self.by_num: dict[int, Node] = {}
        self.truncated = False
        self._reg = registry

    def build(self) -> "Snapshot":
        u = automation()
        # ElementFromHandleBuildCache だと子がキャッシュに入らなかった（2026-12-20）ので、
        # 窓の要素を取ってから BuildUpdatedCache で木ごとキャッシュする
        root = u.ElementFromHandle(self.hwnd).BuildUpdatedCache(_cache_request())
        self._walk(root, 0, False)
        return self

    def _walk(self, el, depth: int, under_password: bool) -> None:
        if len(self.nodes) >= MAX_NODES:
            self.truncated = True
            return
        kind = TYPES.get(_cached(el, P_TYPE, 0), "other")
        name = _clean_name(_cached(el, P_NAME, ""))
        pw_flag = _cached(el, P_PASSWORD, None)
        # IsPassword が読めなければパスワードとみなす（edit だけ。ボタンなどは関係しない）
        password = under_password or bool(pw_flag) or (pw_flag is None and kind == "edit")
        actions = []
        if _cached(el, P_HAS_INVOKE, False):
            actions.append("invoke")
        if _cached(el, P_HAS_TOGGLE, False):
            actions.append("toggle")
        if _cached(el, P_HAS_SELITEM, False):
            actions.append("select")
        if _cached(el, P_HAS_EXPAND, False):
            actions.append("expand")
        if _cached(el, P_HAS_VALUE, False) and not _cached(el, P_READONLY, True) and not password:
            actions.append("set_value")
        if _cached(el, P_HAS_SCROLL, False):
            actions.append("scroll")

        states = []
        if not _cached(el, P_ENABLED, True):
            states.append("無効")
        if _cached(el, P_FOCUS, False):
            states.append("フォーカス")
        if _cached(el, P_OFFSCREEN, False):
            states.append("画面外")
        ts = _cached(el, P_TOGGLE_STATE, None)
        if "toggle" in actions and ts is not None:
            states.append({0: "オフ", 1: "オン", 2: "中間"}.get(ts, ""))
        if _cached(el, P_SELECTED, False):
            states.append("選択中")
        es = _cached(el, P_EXPAND_STATE, None)
        if "expand" in actions and es is not None:
            states.append({0: "閉", 1: "開", 2: "一部", 3: "末端"}.get(es, ""))
        if password:
            states.append("パスワード")

        value = None
        if kind in VALUE_TYPES and not password and _cached(el, P_HAS_VALUE, False):
            try:
                v = el.GetCurrentPropertyValue(P_VALUE)
                if isinstance(v, str):
                    value = v.replace("\r\n", "⏎").replace("\n", "⏎").replace("\r", "⏎")
                    if len(value) > MAX_VALUE:
                        value = value[:MAX_VALUE] + f"…（全 {len(v)} 字）"
            except comtypes.COMError:
                pass

        r = _cached(el, P_RECT, (0, 0, 0, 0))
        rect = tuple(int(round(x)) for x in r) if r else (0, 0, 0, 0)
        rid = _cached(el, P_RUNTIME, None)
        key = tuple(rid) if rid else ("noid", depth, kind, name, rect)

        show = depth > 0 and not (kind in PLAIN_CONTAINERS and not name and not actions) \
            and not (kind in ("text", "image") and not name and not actions)
        if show:
            num = self._reg.number(key)
            n = Node(num, key, kind, name, value, [s for s in states if s], rect, depth, password, actions, el,
                     int(_cached(el, P_HWND, 0) or 0), str(_cached(el, P_CLASS, "") or ""))
            self.nodes.append(n)
            self.by_num[num] = n
        if depth >= MAX_DEPTH:
            return
        kids = None
        try:
            kids = el.GetCachedChildren()
        except comtypes.COMError:
            kids = None
        if not kids:  # 子が無いと空の COM ポインタが返る（None ではない）
            return
        for i in range(kids.Length):
            # 窓そのもの（depth 0）は行にしないが、その子は depth 1 から数える
            self._walk(kids.GetElement(i), depth + (1 if show or depth == 0 else 0), password)

    def render(self, previous: "Snapshot | None", *, find: str = "", under: int | None = None,
               interactive: bool = False, bounds=None) -> str:
        """bounds: 物理 px の (左, 上, 幅, 高さ) を表示用の座標に直す関数。渡すと各行に @x,y 幅x高さ を付ける。"""
        prev = {n.key: n.signature() for n in previous.nodes} if previous else None
        nodes = self.nodes
        if under is not None:
            if under not in self.by_num:
                return f"部品 {under} はこの読み取りにありません"
            i = self.nodes.index(self.by_num[under])
            d = self.nodes[i].depth
            j = i + 1
            while j < len(self.nodes) and self.nodes[j].depth > d:
                j += 1
            nodes = self.nodes[i:j]
        if find:
            f = find.lower()
            nodes = [n for n in nodes if f in (n.name or "").lower() or f in (n.value or "").lower()]
        if interactive:
            nodes = [n for n in nodes if n.actions or n.kind in ("edit", "link", "combobox", "checkbox", "radio")]
        lines = []
        flat = bool(find or interactive)
        base = min((n.depth for n in nodes), default=1)
        for n in nodes:
            mark = " "
            if prev is not None:
                if n.key not in prev:
                    mark = "+"
                elif prev[n.key] != n.signature():
                    mark = "~"
            indent = "" if flat else "  " * min(n.depth - base, 8)
            s = f"{mark}{indent}{n.num} [{n.kind}] {n.name}"
            if n.value is not None:
                s += f' = "{n.value}"'
            if n.states:
                s += f" ({'・'.join(n.states)})"
            if bounds is not None and n.rect[2] > 0:
                x, y, bw, bh = bounds(n.rect)
                s += f" @{x},{y} {bw}x{bh}"
            lines.append(s)
        total = len(lines)
        if total > MAX_LINES:
            lines = lines[:MAX_LINES] + [f"…ほか {total - MAX_LINES} 行。find（文字で探す）・under（部品の番号の下だけ）・"
                                         "interactive（操作できる部品だけ）で絞ってください"]
        if self.truncated:
            lines.append(f"…（部品が {MAX_NODES} 個を超えたので、読むのを打ち切りました）")
        if (find or interactive) and not total:
            lines.append("当てはまる部品がありません")
        return "\n".join(lines)

    def text_contains(self, needle: str) -> bool:
        return any(needle in (n.name or "") or needle in (n.value or "") for n in self.nodes)


class Registry:
    """部品の番号を配る。番号は読み取りをまたいで同じ部品に同じ番号。"""

    def __init__(self):
        self._map: dict[tuple, int] = {}
        self._next = 1

    def number(self, key: tuple) -> int:
        n = self._map.get(key)
        if n is None:
            n = self._next
            self._next += 1
            self._map[key] = n
        return n


# ---------------------------------------------------------------- 部品を動かす

class UiaError(Exception):
    pass


PATTERN_TIMEOUT = 5.0


def do_pattern(node: Node, action: str, text: str | None = None) -> str:
    """部品を動かす。返り値は補足（空なら普通に済んだ）。

    UIA の invoke は、押したボタンが「閉じるまで戻らない窓」を開くと、その窓が閉じるまで返らず、
    その間ほかの問い合わせも詰まる（2026-12-20、保存の窓で 20 秒止まって時間切れ）。そこで
    - 自分の窓を持つ普通のボタンは BM_CLICK を相手に置いてすぐ戻る（PostMessage）
    - それ以外は別の糸で走らせ、5 秒で見切る
    """
    if action == "invoke" and node.hwnd and "button" in node.cls.lower():
        from . import winapi as w
        w.user32.PostMessageW(node.hwnd, 0x00F5, 0, 0)  # BM_CLICK
        return "（ボタンに押す伝言を置きました）"
    box: dict = {}

    def run():
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass
        try:
            _do_pattern(node, action, text)
        except BaseException as e:  # noqa: BLE001
            box["e"] = e

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(PATTERN_TIMEOUT)
    if t.is_alive():
        return "（相手が 5 秒たっても返事をしません。閉じるまで戻らない窓が開いた可能性があります）"
    if "e" in box:
        raise box["e"]
    return ""


def _do_pattern(node: Node, action: str, text: str | None = None) -> None:
    el = node.el
    try:
        if action == "invoke":
            el.GetCurrentPattern(PAT_INVOKE).QueryInterface(_iface("IUIAutomationInvokePattern")).Invoke()
        elif action == "toggle":
            el.GetCurrentPattern(PAT_TOGGLE).QueryInterface(_iface("IUIAutomationTogglePattern")).Toggle()
        elif action == "select":
            el.GetCurrentPattern(PAT_SELITEM).QueryInterface(_iface("IUIAutomationSelectionItemPattern")).Select()
        elif action == "expand":
            p = el.GetCurrentPattern(PAT_EXPAND).QueryInterface(_iface("IUIAutomationExpandCollapsePattern"))
            if p.CurrentExpandCollapseState == 1:
                p.Collapse()
            else:
                p.Expand()
        elif action == "set_value":
            if node.password:
                raise UiaError("パスワードの欄には入れません（ご本人が入れてください）")
            el.GetCurrentPattern(PAT_VALUE).QueryInterface(_iface("IUIAutomationValuePattern")).SetValue(text or "")
        elif action == "focus":
            el.SetFocus()
        elif action == "default":
            el.GetCurrentPattern(PAT_LEGACY).QueryInterface(_iface("IUIAutomationLegacyIAccessiblePattern")).DoDefaultAction()
        else:
            raise UiaError(f"知らない操作: {action}")
    except comtypes.COMError as e:
        raise UiaError(f"{action} に失敗: {e}") from e
    except (AttributeError, ValueError) as e:
        raise UiaError(f"{action} はこの部品では使えない: {e}") from e


def _iface(name: str):
    from comtypes.gen import UIAutomationClient as m
    return getattr(m, name)


def name_at(x: int, y: int) -> tuple[str, str]:
    """画面の点にある部品の（名前, 種類）。座標で押す前に、何を押すのかを安全の判定に渡すため。"""
    try:
        from comtypes.gen.UIAutomationClient import tagPOINT
        el = automation().ElementFromPoint(tagPOINT(x, y))
        kind = TYPES.get(el.CurrentControlType, "")
        return _clean_name(el.CurrentName or ""), kind if isinstance(kind, str) else ""
    except Exception:  # 読めないアプリ（ゲームなど）もある
        return "", ""


def focus_editable() -> tuple[bool, str]:
    """キーボードの焦点が文字を入れられる部品にあるか。と、その部品の説明。
    ブラウザで入力欄の外へ打つと、キーがページのショートカット（Gmail の o・s など）として働くので、その前に見る。
    Chrome で確かめた: 普通の欄・role=textbox は edit で読み取り専用でない。役の無い contenteditable は group だが
    TextPattern があり aria の性質に readonly=true が無い。ページ本体は document、リンク・ボタンは readonly=true。"""
    try:
        el = automation().GetFocusedElement()
        kind = TYPES.get(el.CurrentControlType, "")
        name = _clean_name(el.CurrentName or "")[:30]
        g = el.GetCurrentPropertyValue
        desc = f"{kind or '部品'}「{name}」" if name else (kind or "部品")
        if kind in ("edit", "combobox"):
            return True, desc
        if g(P_HAS_VALUE) and not g(P_READONLY) and kind != "document":
            return True, desc
        props = str(g(30102) or "")  # AriaProperties
        if kind != "document" and g(30040) and "readonly=true" not in props and "multiline=true" in props:
            return True, desc  # 役の無い contenteditable
        return False, desc
    except Exception:
        return True, "不明"  # 読めないときは止めない（ブラウザ以外の窓など）
