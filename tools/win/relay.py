"""試験用の中継: 画面のセッションで yubisaki を起動したままにし、127.0.0.1 のポートで JSON-RPC を受けて渡す。

Windows の Claude Code がまだ使えないとき、ほかの機体の Claude が ssh のトンネル越しに同じ道具を呼ぶため。
127.0.0.1 だけで待ち受け、最初の行で合言葉を確かめる。止めるには {"stop": true} を送る。
"""
import json
import os
import socket
import subprocess
import sys

PORT = 47110
here = os.path.dirname(os.path.abspath(__file__))
repo = os.path.dirname(os.path.dirname(here))
token = open(os.path.join(here, "relay.token"), encoding="ascii").read().strip()
srv = subprocess.Popen([sys.executable, "-X", "utf8", "-I", os.path.join(repo, "yubisaki", "__main__.py")],
                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
# 自分の番号を書き残す（tools/relay_start.sh が次の起動の前に止める）
open(os.path.join(here, "relay.pid"), "w").write(f"{os.getpid()} {srv.pid}")
ls = socket.socket()
ls.bind(("127.0.0.1", PORT))
ls.listen(1)
running = True
while running:
    conn, _ = ls.accept()
    with conn, conn.makefile("r", encoding="utf-8") as rf, conn.makefile("w", encoding="utf-8") as wf:
        # 1回の接続で1つの呼び出し。返したら自分から閉じる
        # （ssh のトンネル越しだと、相手が閉じたことの伝わりが遅れて、次の接続を受けられなくなった）
        conn.settimeout(10)
        try:
            if rf.readline().strip() != token:
                continue
            line = rf.readline()
        except (socket.timeout, OSError):
            continue
        conn.settimeout(None)
        if not line:
            continue
        msg = json.loads(line)
        if msg.get("stop"):
            running = False
            continue
        srv.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
        srv.stdin.flush()
        if "id" in msg:
            wf.write(srv.stdout.readline())
            wf.flush()
srv.stdin.close()
srv.wait(5)
