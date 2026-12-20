#!/usr/bin/env python3
"""この機体から、Windows の画面で動く yubisaki の道具を1つ呼ぶ（tools/relay_start.sh の後）。
使い方: tools/ycall.py <道具> '<引数の JSON>'   画像は out/ycall-<n>.png に保存して道を出す。"""
import base64, json, os, socket, sys, time
here = os.path.dirname(os.path.abspath(__file__))
token = open(os.path.join(here, "win", "relay.token")).read().strip()
name = sys.argv[1]
args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
def call():
    """依頼を1回送って返事の行を返す。中継の ok を受ける前に切れたら None（依頼は届いていない）"""
    s = socket.create_connection(("127.0.0.1", 47110))
    f = s.makefile("rw", encoding="utf-8")
    f.write(token + "\n"); f.flush()
    if f.readline().strip() != "ok":
        return None
    if name == "STOP":
        f.write(json.dumps({"stop": True}) + "\n"); f.flush(); sys.exit(0)
    f.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, ensure_ascii=False) + "\n")
    f.flush()
    line = f.readline()
    if line.endswith("\n"):
        f.write("done\n"); f.flush()  # 読み終えた。中継はこれを待ってから閉じる
    return line


t0 = time.perf_counter()
# トンネルで門前払いされることがある（12/20、60回に2回）。ok の前なら依頼は届いていないので、どの道具でもやり直してよい
for attempt in range(5):
    line = call()
    if line is not None:
        break
    time.sleep(0.3)
if not line or not line.strip():
    sys.exit(f"返事がありませんでした（{name} が実行されたかは不明。画面を確かめてください）")
if not line.endswith("\n"):
    sys.exit(f"返事が途中で切れました（{len(line)} 字。{name} は実行されたかもしれません。画面を確かめてください）")
r = json.loads(line)["result"]
ms = (time.perf_counter() - t0) * 1000
for c in r["content"]:
    if c["type"] == "text":
        print(c["text"])
    else:
        os.makedirs(os.path.join(here, "..", "out"), exist_ok=True)
        p = os.path.abspath(os.path.join(here, "..", "out", f"ycall-{time.time_ns()}.png"))
        open(p, "wb").write(base64.b64decode(c["data"]))
        print("画像:", p)
print(f"[{'失敗 ' if r.get('isError') else ''}{ms:.0f}ms]")
