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
ls.listen(16)  # 1 だと前の呼び出しの最中に来た接続が溢れて、黙って切られた
running = True
logf = open(os.path.join(here, "relay.log"), "a", encoding="utf-8")


def log(*a):
    import time
    print(time.strftime("%H:%M:%S"), *a, file=logf, flush=True)


while running:
    conn, _ = ls.accept()
    with conn, conn.makefile("r", encoding="utf-8") as rf, conn.makefile("w", encoding="utf-8") as wf:
        # 1回の接続で1つの呼び出し。返したら自分から閉じる
        # （ssh のトンネル越しだと、相手が閉じたことの伝わりが遅れて、次の接続を受けられなくなった）
        conn.settimeout(10)
        try:
            if rf.readline().strip() != token:
                log("合言葉が違う")
                continue
            # 受けたことを先に返す。呼び手はこれを見てから依頼を送るので、ok が無ければ依頼は届いていない
            # （トンネルで門前払いされた接続を、押す操作でも安全にやり直せる。12/20）
            wf.write("ok\n")
            wf.flush()
            line = rf.readline()
        except (socket.timeout, OSError) as e:
            log("読めない", repr(e))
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
        log(">", msg.get("method"), msg.get("id"))
        if "id" in msg:
            reply = srv.stdout.readline()
            log("<", len(reply))
            try:
                wf.write(reply)
                wf.flush()
                # 呼び手が読み終えて done を返すまで閉じない。書いてすぐ閉じると小さな返事でも届かないことがあり
                # （12/20、40回に2回）、送る側だけ閉じて待つ形でも、画像入りの大きな返事は ssh のトンネルの中で
                # 途中で切れた（12/21、179163 字のうち 2923 字で切れた）。done を待つ呼び手でないときは時間切れで片付ける
                conn.settimeout(60)
                ack = rf.readline()
                if ack.strip() != "done":
                    log("done が来ない", repr(ack[:40]))
            except OSError as e:
                log("返せない", repr(e))
srv.stdin.close()
srv.wait(5)
