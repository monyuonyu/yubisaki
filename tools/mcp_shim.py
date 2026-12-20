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
    # 中継は合言葉を受けたら ok を返す。ok の前に切れたら依頼は届いていないので、押す操作でもやり直してよい（12/20）
    for attempt in range(5):
        with socket.create_connection(("127.0.0.1", 47110), timeout=300) as s:
            f = s.makefile("rb")
            s.sendall((token + "\n").encode("ascii"))
            if f.readline().strip() != b"ok":
                log("門前払い。やり直します")
                time.sleep(0.3)
                continue
            s.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
            buf = f.readline()
            if buf.endswith(b"\n"):
                s.sendall(b"done\n")  # 読み終えた。中継はこれを待ってから閉じる（12/21、画像入りの返事が途中で切れた）
            else:
                log("返事が途中で切れた", len(buf))
                buf = b""
        break
    if not buf:  # 返事が無いことを Claude Code に伝える
        buf = (json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32000, "message": "中継から返事がありませんでした（操作が実行されたかは不明。observe で確かめてください）"}}, ensure_ascii=False) + "\n").encode("utf-8")
    log("<", buf[:120])
    sys.stdout.write(buf.decode("utf-8"))
    sys.stdout.flush()
