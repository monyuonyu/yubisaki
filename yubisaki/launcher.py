"""小窓が使う Claude Code を探して、起動のしかたを決める。Windows の Claude Code と、WSL の中の Claude Code の両方に対応。

WSL のときの作り:
- 引数（日本語・引用符・改行）を wsl.exe のコマンドラインに載せると壊れるので、起動用の sh を書いて、それを走らせる。
- yubisaki 本体（MCP）は、WSL の Claude Code から Windows の python.exe として起動される（WSL の interop）。
- wsl.exe を止めても、中の claude と Windows の python.exe は残ることがある。両方の番号を控えておいて、直接止める。
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from dataclasses import dataclass

NO_WINDOW = 0x08000000
# ログインシェルの PATH に無いこともあるので、公式の入れ先も見る
FIND_SH = 'command -v claude || { [ -x "$HOME/.local/bin/claude" ] && echo "$HOME/.local/bin/claude"; }'


@dataclass
class Claude:
    kind: str   # "windows" か "wsl"
    path: str   # claude の場所（WSL なら Linux のパス）


def slash(p: str) -> str:
    """C:\\a\\b → C:/a/b（wsl.exe や sh を通しても壊れない。Windows の Python もそのまま読める）"""
    return p.replace("\\", "/")


def run_wsl(*args: str, timeout: float = 30) -> str | None:
    """WSL（既定のディストリビューション）で走らせて、標準出力を返す。WSL が無い・失敗なら None。"""
    exe = shutil.which("wsl")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-e", *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                           creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else None


def find_windows() -> Claude | None:
    p = shutil.which("claude")
    if not p:
        p = os.path.join(os.path.expanduser("~"), ".local", "bin", "claude.exe")
        if not os.path.exists(p):
            return None
    return Claude("windows", p)


def find_wsl() -> Claude | None:
    out = run_wsl("bash", "-lc", FIND_SH)
    # /mnt/ の下は Windows 側の claude が PATH に混ざったもの。最後の行を見る（.profile が何か書くことがある）
    p = out.splitlines()[-1].strip() if out else ""
    return Claude("wsl", p) if p.startswith("/") and not p.startswith("/mnt/") else None


def find_claude(prefer: str = "auto") -> Claude | None:
    """prefer: auto（Windows を先に、無ければ WSL）・windows・wsl"""
    if prefer == "windows":
        return find_windows()
    if prefer == "wsl":
        return find_wsl()
    return find_windows() or find_wsl()


def to_wsl(path: str) -> str | None:
    return run_wsl("wslpath", "-a", "-u", slash(path))


def wsl_script(claude: str, args: list[str], cwd: str, env: dict[str, str], pidfile: str) -> str:
    """WSL の中で走らせる sh。exec するので、控えた番号がそのまま claude の番号になる。"""
    q = shlex.quote
    lines = ["#!/bin/bash", f"cd {q(cwd)} || exit 97", f"echo $$ > {q(pidfile)}"]
    lines += [f"export {k}={q(v)}" for k, v in env.items()]
    lines.append("exec " + " ".join(q(a) for a in [claude, *args]))
    return "\n".join(lines) + "\n"


def mcp_json(python: str, main_py: str, pidfile: str) -> str:
    """yubisaki だけを載せた MCP の設定（本人のほかの MCP は読ませない）。"""
    return json.dumps({"mcpServers": {"yubisaki": {
        "command": python, "args": ["-X", "utf8", "-I", main_py, "--pidfile", pidfile]}}}, ensure_ascii=False, indent=2)


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:  # sh は LF でないと動かない
        f.write(text)


def prepare(claude: Claude, args: list[str], python: str, main_py: str, home: str, work: str,
            env: dict[str, str]) -> tuple[list[str], dict[str, str]]:
    """起動する (コマンド, 足す環境変数) を返す。args の "{mcp}" は MCP の設定ファイルの場所に置き換える。"""
    os.makedirs(work, exist_ok=True)
    cfg, pid = os.path.join(home, "mcp.json"), os.path.join(home, "mcp.pid")
    if claude.kind == "windows":
        write(cfg, mcp_json(python, main_py, pid))
        return [claude.path, *[cfg if a == "{mcp}" else a for a in args]], env
    root, wpy = to_wsl(home), to_wsl(python)
    if not root or not wpy:
        raise OSError("WSL から Windows のファイルが見えません（/mnt/c）")
    write(cfg, mcp_json(wpy, slash(main_py), slash(pid)))
    sh = os.path.join(home, "claude-wsl.sh")
    write(sh, wsl_script(claude.path, [f"{root}/mcp.json" if a == "{mcp}" else a for a in args],
                         f"{root}/{os.path.basename(work)}", env, f"{root}/claude-wsl.pid"))
    return [shutil.which("wsl") or "wsl.exe", "-e", "bash", "-l", f"{root}/claude-wsl.sh"], {}


def stop_wsl(home: str) -> None:
    """WSL の中の claude を止める（控えた番号が、まだ claude のときだけ）。"""
    try:
        with open(os.path.join(home, "claude-wsl.pid"), encoding="ascii") as f:
            pid = int(f.read())
    except (OSError, ValueError):
        return
    run_wsl("bash", "-c", f"grep -qa claude /proc/{pid}/cmdline && kill -TERM {pid}", timeout=10)
