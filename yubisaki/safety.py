"""安全の判定。順番は Anil-matcha 版に倣う: 必ず止める → 必ず聞く → 部品の名前の床。

判定に使うのは、押す部品の表示名（UIA）・打つ文字・キー・Claude が付けた説明の全部。
モデルの言い分だけには頼らない（ThinkFlowLab・Anil-matcha 版の教訓）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 端末の窓に入力するときはご本人に聞く（Valen 版は一切しない。12/20 作者「拒むんじゃなくて良いですかと確認する」）。
# cmd や powershell の黒い窓はクラス（ConsoleWindowClass）で捕まえる。exe で見ると、
# PowerShell や Python が開いた普通の窓まで止めてしまうため、exe は端末アプリだけ。
TERMINAL_EXES = {"windowsterminal.exe", "openconsole.exe", "mintty.exe", "wt.exe", "alacritty.exe",
                 "wezterm-gui.exe", "putty.exe", "kitty.exe", "hyper.exe", "tabby.exe"}
TERMINAL_CLASSES = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow", "mintty",
                    "PuTTY", "VirtualConsoleClass"}
# yubisaki 自身の窓は触らない（自分で自分の確認を押せてしまうため）。
# Claude の窓は触ってよい（更新や設定など）。ただし許可の部品だけは聞く（check_step の claude）
CLAUDE_EXES = {"claude.exe"}
SELF_TITLES = ("yubisaki",)  # 確認の窓（yubisaki の確認）と常駐アプリの小窓（yubisaki）

# 聞く: 文字として打つと危ないもの（Anil-matcha 版 WINDOWS_DENY_TEXT を下敷きに広げた）
DENY_TEXT = [
    r"\brm\s+-[a-z]*[rf]", r"\bsudo\b", r"curl[^|\n]*\|\s*(sh|bash)", r"\bmkfs\b", r"\bdd\s+if=",
    r"(^|[\s;&|])(del|erase|rd|rmdir)\s+/[sqf]", r"\bformat\s+[a-z]:", r"\bdiskpart\b", r"\bbcdedit\b",
    r"remove-item\b", r"\biex\b", r"invoke-expression", r"invoke-webrequest[^|\n]*\|", r"\breg\s+(delete|add)\b",
    r"vssadmin\s+delete", r"wbadmin\s+delete", r"powershell(\.exe)?\s+.*-e(nc|ncodedcommand)?\s", r"\bcipher\s+/w",
    r"set-executionpolicy", r"\bwsl\b.*\brm\b", r"\bpython[0-9.]*\s+-c\b", r"\bnet\s+user\b", r"\bschtasks\s+/create",
    r"\bicacls\b.*\b/grant", r"\btakeown\b", r"shutdown\s+/[srp]",
]
_DENY_RE = [re.compile(p, re.I) for p in DENY_TEXT]

# 聞く: お金が動く操作と、本人の外へ出ていく操作（人に送る・載せる・見せる・承認を頼む）だけ。
# 2026-12-20 作者「お金であったり、自分以外の誰かにメッセージを送るとか、承認を依頼するとか…そういうときだけ止めてほしい」。
# 削除・上書き・アンインストールなど、本人の手元で済むことは聞かない。
RISK_WORDS_EN = [
    "send", "submit", "post", "publish", "share", "invite", "reply", "reply all", "forward", "tweet",
    "request review", "request approval", "ask for approval", "comment", "email", "message",
    "pay", "payment", "purchase", "buy", "order", "checkout", "check out", "transfer", "donate", "billing",
    "subscribe", "subscription", "upgrade plan", "place order", "top up", "withdraw", "invoice",
    "book now", "reserve", "reservation", "confirm booking", "complete booking", "buy tickets",
]
RISK_WORDS_JA = [
    "支払", "支払い", "お支払", "購入", "注文", "決済", "振込", "振り込", "送金", "課金", "入金", "出金",
    "申し込", "申込", "契約", "解約", "発注", "寄付", "チャージ", "定期便", "サブスク", "有料", "プランを変更",
    "会計", "精算", "ポイントを使", "投資", "買付", "売却", "買い注文", "売り注文",
    "予約する", "予約を確定", "予約確定", "予約を完了", "予約に進", "この内容で予約", "購入手続", "チケットを購入", "席を確保",
    "送信", "送る", "返信", "転送", "投稿", "公開", "共有", "招待", "申請", "承認を依頼", "承認依頼", "レビューを依頼",
    "提出", "コメントする", "メッセージを送", "メールを送", "ツイート", "ポスト",
    # レビュー 2026-12-20 で抜けていた言葉（「今すぐ買う」「シェア」「応募」などが確認なしで通った）
    "買う", "シェア", "応募", "購読", "書き込む", "承認する", "コメント",
]
_EN_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in RISK_WORDS_EN) + r")\b", re.I)

# Claude の窓で押すと、Claude Code の許可を AI 自身が出せてしまう部品（ここだけはご本人に聞く）
CLAUDE_PERMISSION_WORDS = re.compile(r"\b(allow|always|approve|yes|accept|trust)\b|許可|承認|はい|常に|信頼", re.I)

# 危ないキー（Valen 版＋）
# 残すのはコマンドを動かす入口（CLI は Claude Code の auto モードの判断を通すため）と送信のキーだけ
RISK_KEYS = {"win+r", "win+x", "ctrl+enter", "alt+s"}  # Ctrl+Enter はチャットやメールの送信、Alt+S は Outlook の送信

# Enter で人へ送ってしまうアプリ（Slack・Teams・LINE・Discord など）と、送る欄らしい名前。
# Enter は普段は聞かないが、ここでは聞く（レビュー 2026-12-20: 打って Enter で確認なしに送れた）
CHAT_EXES = {"slack.exe", "ms-teams.exe", "teams.exe", "line.exe", "discord.exe", "whatsapp.exe", "telegram.exe",
             "signal.exe", "chatwork.exe", "lineworks.exe", "zoom.exe", "skype.exe"}
CHAT_FIELD = re.compile(r"メッセージ|返信|チャット|コメント|投稿|つぶやき|\b(message|reply|chat|comment|post|tweet)", re.I)

_KEY_ALIAS = {"control": "ctrl", "return": "enter", "escape": "esc", "windows": "win", "lwin": "win", "rwin": "win",
              "super": "win", "meta": "win", "option": "alt", "menu": "alt", "del": "delete"}
_MODS = ("ctrl", "alt", "shift", "win")


def normal_key(key: str) -> str:
    """キーの組み合わせを1つの書き方に（"Enter+Control" も "ctrl + return" も "ctrl+enter"）。
    書き方を変えるだけで危ないキーの判定をすり抜けていた（レビュー 2026-12-20）"""
    parts = [_KEY_ALIAS.get(p, p) for p in key.lower().replace(" ", "").split("+") if p]
    mods = [m for m in _MODS if m in parts]
    rest = [p for p in parts if p not in _MODS]
    return "+".join(mods + rest)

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


# お金・予約の言葉でも、次の画面へ進むだけのボタンは聞かない（お金が動くのは確定のとき）。
# 2026-12-20: TOHOシネマズの「ログインせずに購入する」（座席を選ぶ画面へ進むだけ）で確認が出て止まった。
# カートに入れる・レジに進むも、お金は動かないので聞かない。確定・支払いの言葉があれば聞く
_PROCEED_RE = re.compile(r"進む|進み|へ進|に進|手続きへ|手続きに|ログインせず|ゲスト|会員登録しない|会員登録せず|"
                         r"席を選|日時を選|枚数を選|空室|空席|詳細|を見る|"
                         r"\b(continue|proceed|next|guest|select seats?|see details|view)\b", re.I)
_COMMIT_RE = re.compile(r"確定|完了|この内容で|支払う|決済する|注文する|申し込む|"
                        r"\b(pay|place order|confirm|complete|submit)\b", re.I)
_OUTWARD_WORDS = set(RISK_WORDS_JA[RISK_WORDS_JA.index("送信"):]) | {
    "send", "submit", "post", "publish", "share", "invite", "reply", "reply all", "forward", "tweet",
    "request review", "request approval", "ask for approval", "comment", "email", "message"}


def risky_word(text: str) -> str | None:
    if not text:
        return None
    m = _EN_RE.search(text)
    hit = m.group(1) if m else next((w for w in RISK_WORDS_JA if w in text), None)
    if hit and hit.lower() not in _OUTWARD_WORDS and _PROCEED_RE.search(text) and not _COMMIT_RE.search(text):
        return None  # お金・予約へ「進む」だけ
    return hit


def is_terminal(exe: str, cls: str) -> bool:
    return exe.lower() in TERMINAL_EXES or cls in TERMINAL_CLASSES


def check_window(exe: str, cls: str, title: str, integrity: int | None, own: int | None) -> Verdict:
    """窓そのものに入力してよいか。"""
    if is_terminal(exe, cls):
        return Verdict("ask", f"端末の窓（{exe}）に入力します（コマンドは Claude Code の CLI で動かすほうが確か）")
    # 題名だけで見ると、名前に yubisaki が入ったフォルダ（エクスプローラーの窓）まで拒んでしまった（12/20）。
    # yubisaki の窓は tkinter（クラス Tk…）で、Python のプロセスが作る。Rust 版の窓はクラス yubisaki…
    if any(title.startswith(t) for t in SELF_TITLES) and (
            cls.startswith(("Tk", "yubisaki")) or exe.lower() in ("python.exe", "pythonw.exe")):
        return Verdict("deny", "yubisaki 自身の窓には入力しません")
    if integrity is None:
        return Verdict("ask", "相手の権限が読めない窓（管理者の窓かもしれない）に入力します")
    if own is not None and integrity > own:
        return Verdict("deny", "管理者として動いている窓には入力が届きません（Windows が止めます）")
    return OK


def is_claude(exe: str) -> bool:
    return exe.lower() in CLAUDE_EXES


def check_step(op: str, *, text: str = "", key: str = "", target_name: str = "", note: str = "",
               password: bool = False, claude: bool = False, exe: str = "", focus: str = "") -> Verdict:
    """1手を判定する。claude=True は Claude の窓での手。exe は窓のプログラム、focus はキーの焦点の部品の名前"""
    if password and op in ("type", "set_value"):
        return Verdict("ask", "パスワードの欄に入れます")
    if text:
        for r in _DENY_RE:
            if r.search(text):
                return Verdict("ask", f"消したり設定を変えたりするコマンドに見える文字を打ちます（{r.pattern}）")
        if any(r.search(text) for r in _SECRET_RE):
            return Verdict("ask", "秘密の情報（鍵・カード番号など）らしい文字を入れようとしています")
    if key:
        k = normal_key(key)
        if k in RISK_KEYS:
            return Verdict("ask", f"危ないキー「{key}」を押そうとしています")
        if k == "enter" and op == "key" and ((exe or "").lower() in CHAT_EXES or CHAT_FIELD.search(focus or "")):
            return Verdict("ask", f"Enter で送信になるかもしれません（{focus or exe}）")
    pressing = op in ("click", "invoke", "toggle", "select", "key", "double_click", "drag")
    if claude and pressing:
        if op == "key" or not target_name:
            # キーや座標だけでは、許可の窓に当たるか分からない
            if normal_key(key) in ("enter", "space", "y", "1", "2", "alt+a"):
                return Verdict("ask", f"Claude の窓で「{key or '座標の押し'}」を押そうとしています（許可の答えになるかもしれません）")
        m = CLAUDE_PERMISSION_WORDS.search(target_name or "") or CLAUDE_PERMISSION_WORDS.search(note or "")
        if m:
            return Verdict("ask", f"Claude の許可に関わる部品かもしれません（「{m.group(0)}」）")
    for source, label in ((target_name, "押す部品"), (note, "操作の説明")):
        w = risky_word(source)
        if w and op in ("click", "invoke", "toggle", "select", "key", "double_click", "drag"):
            return Verdict("ask", f"{label}に「{w}」とあります: {source[:80]}")
    return OK
