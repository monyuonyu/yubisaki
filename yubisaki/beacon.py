"""常駐アプリ（app.py）へ、仮想カーソルの位置と札を知らせる。アプリが動いていなければ何もしない。

127.0.0.1 の UDP に1行の JSON を投げるだけ（返事は待たない）。
アプリは %LOCALAPPDATA%\\yubisaki\\app.json に自分の pid と起動時刻を書く。
"""
from __future__ import annotations

import json
import os
import socket
import time

from . import winapi as w

PORT = 47120
STATE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "yubisaki", "app.json")
MOVE_PAUSE = 0.12  # カーソルが動くのが見える最小限（0.35 だと電卓の8手で約3秒かかった）

_sock: socket.socket | None = None
_checked = 0.0
_alive = False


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
    if send("move", x, y, label):
        time.sleep(MOVE_PAUSE)


def say(label: str) -> None:
    """場所はそのままで札だけ変える（キーを押すときなど）。"""
    send("say", label=label)


def done() -> None:
    send("done")
