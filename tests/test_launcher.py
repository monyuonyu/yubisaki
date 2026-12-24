"""起動のしかた（launcher）の単体の試験。sh は本物の bash で走らせて、引数が壊れないことを確かめる。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from yubisaki import launcher as la  # noqa: E402


def _with(**fakes):
    old = {k: getattr(la, k) for k in fakes}
    for k, v in fakes.items():
        setattr(la, k, v)
    return lambda: [setattr(la, k, v) for k, v in old.items()]


def test_script_keeps_arguments():
    if not shutil.which("bash") or os.name == "nt":
        return
    nasty = ["日本語 と 空白", "引用'符\"と$HOME `x`", "改行\nあり", "", "\\", "*"]
    with tempfile.TemporaryDirectory() as d:
        code = "import sys,os,json;print(json.dumps([sys.argv[1:],os.getcwd(),os.environ['A'],os.getpid()]))"
        sh = os.path.join(d, "a.sh")
        la.write(sh, la.wsl_script(sys.executable, ["-c", code, *nasty], d, {"A": "あ い"}, os.path.join(d, "pid")))
        got = json.loads(subprocess.run(["bash", sh], capture_output=True, check=True).stdout)
        assert got[0] == nasty and got[1] == os.path.realpath(d) and got[2] == "あ い", got
        assert int(open(os.path.join(d, "pid")).read()) == got[3]


def test_find_order_and_windows_claude_in_wsl_path():
    undo = _with(find_windows=lambda: None, run_wsl=lambda *a, **k: "ようこそ\n/home/a/.local/bin/claude")
    try:
        assert la.find_claude() == la.Claude("wsl", "/home/a/.local/bin/claude")
        assert la.find_claude("windows") is None
        la.run_wsl = lambda *a, **k: "/mnt/c/Users/a/.local/bin/claude.exe"
        assert la.find_claude() is None
        la.run_wsl = lambda *a, **k: None
        assert la.find_claude("wsl") is None
        la.find_windows = lambda: la.Claude("windows", "C:\\claude.exe")
        assert la.find_claude().kind == "windows"
    finally:
        undo()


def test_prepare_wsl():
    undo = _with(to_wsl=lambda p: "/mnt/c/" + la.slash(p).split("/")[-1])
    try:
        with tempfile.TemporaryDirectory() as d:
            cmd, env = la.prepare(la.Claude("wsl", "/x/claude"), ["-p", "--mcp-config", "{mcp}"], "C:\\r\\python.exe",
                                  "C:\\a\\__main__.py", d, os.path.join(d, "work"), {"K": "1"})
            root = "/mnt/c/" + os.path.basename(d)
            assert cmd[1:] == ["-e", "bash", "-l", root + "/claude-wsl.sh"] and env == {}
            sh = open(os.path.join(d, "claude-wsl.sh"), newline="").read()
            assert f"--mcp-config {root}/mcp.json" in sh and "\r" not in sh and "export K=1" in sh
            y = json.load(open(os.path.join(d, "mcp.json")))["mcpServers"]["yubisaki"]
            assert y["command"] == "/mnt/c/python.exe" and "C:/a/__main__.py" in y["args"]
    finally:
        undo()


def test_prepare_windows():
    with tempfile.TemporaryDirectory() as d:
        cmd, env = la.prepare(la.Claude("windows", "claude.exe"), ["{mcp}"], "p", "m", d, os.path.join(d, "work"), {"K": "1"})
        assert cmd == ["claude.exe", os.path.join(d, "mcp.json")] and env == {"K": "1"}
