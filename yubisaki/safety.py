"""安全の判定。順番は Anil-matcha 版に倣う: 必ず止める → 必ず聞く → 部品の名前の床。

判定に使うのは、押す部品の表示名（UIA）・打つ文字・キー・Claude が付けた説明の全部。
モデルの言い分だけには頼らない（ThinkFlowLab・Anil-matcha 版の教訓）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 端末の窓では一切の入力をしない（Valen 版）。コマンドの拒否リストより確実。
# cmd や powershell の黒い窓はクラス（ConsoleWindowClass）で捕まえる。exe で見ると、
# PowerShell や Python が開いた普通の窓まで止めてしまうため、exe は端末アプリだけ。
TERMINAL_EXES = {"windowsterminal.exe", "openconsole.exe", "mintty.exe", "wt.exe", "alacritty.exe",
                 "wezterm-gui.exe", "putty.exe", "kitty.exe", "hyper.exe", "tabby.exe"}
TERMINAL_CLASSES = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow", "mintty",
                    "PuTTY", "VirtualConsoleClass"}
# 自分自身や Claude の窓も触らない（自分で自分の許可を押せてしまうため）
SELF_EXES = {"claude.exe"}
SELF_TITLES = ("yubisaki の確認",)

# 必ず止める: 文字として打つと危ないもの（Anil-matcha 版 WINDOWS_DENY_TEXT を下敷きに広げた）
DENY_TEXT = [
    r"\brm\s+-[a-z]*[rf]", r"\bsudo\b", r"curl[^|\n]*\|\s*(sh|bash)", r"\bmkfs\b", r"\bdd\s+if=",
    r"(^|[\s;&|])(del|erase|rd|rmdir)\s+/[sqf]", r"\bformat\s+[a-z]:", r"\bdiskpart\b", r"\bbcdedit\b",
    r"remove-item\b", r"\biex\b", r"invoke-expression", r"invoke-webrequest[^|\n]*\|", r"\breg\s+(delete|add)\b",
    r"vssadmin\s+delete", r"wbadmin\s+delete", r"powershell(\.exe)?\s+.*-e(nc|ncodedcommand)?\s", r"\bcipher\s+/w",
    r"set-executionpolicy", r"\bwsl\b.*\brm\b", r"\bpython[0-9.]*\s+-c\b", r"\bnet\s+user\b", r"\bschtasks\s+/create",
    r"\bicacls\b.*\b/grant", r"\btakeown\b", r"shutdown\s+/[srp]",
]
_DENY_RE = [re.compile(p, re.I) for p in DENY_TEXT]

# 聞く: 部品の名前や説明に出たら確認する言葉
RISK_WORDS_EN = [
    "send", "submit", "delete", "remove", "erase", "pay", "purchase", "buy", "order", "checkout", "transfer",
    "publish", "post", "share", "invite", "grant", "allow", "permission", "approve", "confirm", "sign out",
    "log out", "uninstall", "reset", "format", "overwrite", "replace", "discard", "unsubscribe", "cancel subscription",
    "deploy", "merge", "push", "empty trash", "empty recycle", "close account",
]
RISK_WORDS_JA = [
    "送信", "送る", "削除", "消去", "完全に", "支払", "購入", "注文", "決済", "確定", "振込", "振り込", "送金",
    "公開", "投稿", "共有", "招待", "権限", "許可", "承認", "退会", "解約", "初期化", "フォーマット", "上書き",
    "置き換え", "破棄", "ゴミ箱を空", "アンインストール", "サインアウト", "ログアウト", "申し込", "申込", "契約",
    "返信", "転送", "発注", "登録する", "変更を保存", "適用",
]
_EN_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in RISK_WORDS_EN) + r")\b", re.I)

# 危ないキー（Valen 版＋）
RISK_KEYS = {"delete", "shift+delete", "ctrl+w", "ctrl+q", "alt+f4", "ctrl+enter", "ctrl+shift+delete",
             "win+r", "win+x", "ctrl+shift+esc", "win+l", "ctrl+alt+delete", "win+d"}

_SECRET_RE = [
    re.compile(r"\b(sk|pk|rk)-[A-Za-z0-9_-]{16,}"), re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"), re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b[0-9a-f]{40,}\b", re.I), re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b"),
]


@dataclass
class Verdict:
    level: str  # "ok" | "ask" | "deny"
    reason: str = ""


OK = Verdict("ok")


def risky_word(text: str) -> str | None:
    if not text:
        return None
    m = _EN_RE.search(text)
    if m:
        return m.group(1)
    for w in RISK_WORDS_JA:
        if w in text:
            return w
    return None


def is_terminal(exe: str, cls: str) -> bool:
    return exe.lower() in TERMINAL_EXES or cls in TERMINAL_CLASSES


def check_window(exe: str, cls: str, title: str, integrity: int | None, own: int | None) -> Verdict:
    """窓そのものに入力してよいか。"""
    if is_terminal(exe, cls):
        return Verdict("deny", f"端末の窓（{exe}）には入力しません")
    if exe.lower() in SELF_EXES or any(title.startswith(t) for t in SELF_TITLES):
        return Verdict("deny", "Claude や yubisaki 自身の窓には入力しません")
    if integrity is None:
        return Verdict("deny", "相手の権限が読めない窓（管理者の窓かもしれない）には入力しません")
    if own is not None and integrity > own:
        return Verdict("deny", "管理者として動いている窓には入力が届きません（Windows が止めます）")
    return OK


def check_step(op: str, *, text: str = "", key: str = "", target_name: str = "", note: str = "",
               password: bool = False) -> Verdict:
    """1手を判定する。"""
    if password and op in ("type", "set_value"):
        return Verdict("deny", "パスワードの欄には入れません（ご本人が入れてください）")
    if text:
        for r in _DENY_RE:
            if r.search(text):
                return Verdict("deny", f"危ないコマンドに見える文字は打ちません（{r.pattern}）")
        if any(r.search(text) for r in _SECRET_RE):
            return Verdict("ask", "秘密の情報（鍵・カード番号など）らしい文字を入れようとしています")
        if "\n" in text or "\r" in text:
            return Verdict("ask", "複数行の文字です（途中の改行で送信されることがあります）")
    if key:
        k = key.lower().replace(" ", "")
        if k in RISK_KEYS:
            return Verdict("ask", f"危ないキー「{key}」を押そうとしています")
    for source, label in ((target_name, "押す部品"), (note, "操作の説明")):
        w = risky_word(source)
        if w and op in ("click", "invoke", "toggle", "select", "key", "double_click", "drag"):
            return Verdict("ask", f"{label}に「{w}」とあります: {source[:80]}")
    if op in ("type", "set_value"):
        w = risky_word(note)
        if w:
            return Verdict("ask", f"操作の説明に「{w}」とあります: {note[:80]}")
    return OK
