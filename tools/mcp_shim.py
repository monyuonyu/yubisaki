#!/usr/bin/env python3
"""試験用: 手元の Claude Code の MCP（stdio）を、ssh のトンネルの先の中継（tools/win/relay.py）へつなぐ。

Windows の Claude Code がまだ使えないとき、別の機体の本物の Claude Code から yubisaki を試すため。
先に tools/relay_start.sh を走らせておく。
"""
import json
import os
import socket
import sys
import time

LOG = os.environ.get("YB_SHIM_LOG")


def log(*a):
    if LOG:
        with open(LOG, "a", encoding="utf-8") as f:
            print(time.strftime("%H:%M:%S"), *a, file=f)

here = os.path.dirname(os.path.abspath(__file__))
token = open(os.path.join(here, "win", "relay.token"), encoding="ascii").read().strip()
for line in sys.stdin:
    if not line.strip():
        continue
    msg = json.loads(line)
    log(">", line.strip()[:200])
    if "id" not in msg:  # 通知は yubisaki が何もしないので送らない（中継の接続とぶつかって次の返事が消えた）
        continue
    buf = b""
    # 返事が空なら、読むだけの呼び出しに限って1回だけ送り直す（押す操作を2回しないように）
    readonly = msg.get("method") != "tools/call" or (msg.get("params") or {}).get("name") in ("windows", "observe", "status")
    for attempt in range(2 if readonly else 1):
        with socket.create_connection(("127.0.0.1", 47110), timeout=300) as s:
            s.sendall((token + "\n" + json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
            while not buf.endswith(b"\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        if buf or not readonly:
            break
        log("空の返事。送り直します")
        time.sleep(0.5)
    if not buf:  # 返事が無いことを Claude Code に伝える
        buf = (json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32000, "message": "中継から返事がありませんでした（操作が実行されたかは不明。observe で確かめてください）"}}, ensure_ascii=False) + "\n").encode("utf-8")
    log("<", buf[:120])
    sys.stdout.write(buf.decode("utf-8"))
    sys.stdout.flush()
