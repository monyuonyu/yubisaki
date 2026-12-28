"""常駐アプリ（app.py）へ、仮想カーソルの位置と札を知らせる。指先で動かすときは、必ずカーソルを見せる（12/28）。
アプリが動いていなければ、入れてある物を起こす（ensure）。

127.0.0.1 の UDP に1行の JSON を投げるだけ（返事は待たない）。
アプリは %LOCALAPPDATA%\\yubisaki\\app.json に自分の pid と起動時刻を書く。
"""
from __future__ import annotations

import contextlib
import json
import os
import socket
import subprocess
import time

from . import winapi as w

PORT = int(os.environ.get("YUBISAKI_PORT", 47120))  # 変えるのは試験のときだけ
STATE = os.path.join(os.environ.get("YUBISAKI_HOME") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "yubisaki"), "app.json")
MOVE_PAUSE = 0.12  # カーソルが動くのが見える最小限（0.35 だと電卓の8手で約3秒かかった）

_sock: socket.socket | None = None
_checked = 0.0
_alive = False
_last: tuple[int, int] | None = None  # カーソルを最後に置いた所
_tried = 0.0


def app_alive() -> bool:
    global _checked, _alive
    now = time.monotonic()
    if now - _checked > 2:
        _checked = now
        try:
            with open(STATE, encoding="utf-8") as f:
                d = json.load(f)
            _alive = w.process_start_time(int(d["pid"])) == d.get("start")
        except (OSError, ValueError, KeyError, TypeError):
            _alive = False
    return _alive


def send(kind: str, x: int | None = None, y: int | None = None, label: str = "") -> bool:
    global _sock
    if not app_alive():
        return False
    try:
        if _sock is None:
            _sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        msg = {"kind": kind, "x": x, "y": y, "label": label[:60]}
        _sock.sendto(json.dumps(msg, ensure_ascii=False).encode("utf-8"), ("127.0.0.1", PORT))
        return True
    except OSError:
        return False


def point(x: int, y: int, label: str) -> None:
    """カーソルを (x, y)（物理 px）へ動かし、札を出す。動くのを見せるため少し待つ。"""
    global _last
    _last = (int(x), int(y))
    if send("move", x, y, label):
        time.sleep(MOVE_PAUSE)


def say(label: str) -> None:
    """場所はそのままで札だけ変える（キーを押すときなど）。"""
    send("say", label=label)


def over(rect, label: str) -> None:
    """場所の決まっていない操作（キーなど）でも、相手の窓の上に必ず出す。もうその窓の上にいれば、札だけ変える。"""
    l, t, r, b = rect
    if _last and l <= _last[0] < r and t <= _last[1] < b:
        say(label)
    else:
        point((l + r) // 2, (t + b) // 2, label)


def ensure() -> bool:
    """カーソルを見せる常駐アプリが動いていなければ起こす（入れてあるときだけ。30 秒に 1 度まで）。"""
    global _tried, _checked
    if app_alive():
        return True
    if os.environ.get("YUBISAKI_NO_APP") or time.monotonic() - _tried < 30 and _tried:
        return False
    _tried = time.monotonic()
    home = os.path.dirname(STATE)
    app = os.path.join(home, "app", "yubisaki", "app.py")
    exe = next((p for p in (os.path.join(home, "runtime", "pythonw.exe"), os.path.join(home, "venv", "Scripts", "pythonw.exe"))
                if os.path.exists(p)), None)
    if not exe or not os.path.exists(app):
        return False
    try:
        subprocess.Popen([exe, "-X", "utf8", "-I", app], cwd=home, creationflags=0x00000008 | 0x01000000,  # 切り離す・Job から出す
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    end = time.monotonic() + 4
    while time.monotonic() < end:
        time.sleep(0.2)
        _checked = 0.0
        if app_alive():
            time.sleep(0.4)  # 窓を作り終えるまで
            return True
    return False


def _shot(on: bool) -> None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.3)
            s.sendto(json.dumps({"kind": "shot", "on": on}).encode(), ("127.0.0.1", PORT))
            s.recvfrom(16)
    except OSError:
        pass  # 返事が無くても撮る（カーソルが写るだけ）


@contextlib.contextmanager
def hidden():
    """この間だけ、カーソルと小窓を画面の撮影に写さない。ふだんは写す（遠隔操作で見ている人にも見えるように。
    写さない設定のままだと、画面の共有やリモートの画面には出ない。12/28）。"""
    on = app_alive()
    if on:
        _shot(True)
    try:
        yield
    finally:
        if on:
            _shot(False)


w.hidden = hidden


def done() -> None:
    send("done")
