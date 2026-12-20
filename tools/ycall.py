#!/usr/bin/env python3
"""この機体から、Windows の画面で動く yubisaki の道具を1つ呼ぶ（tools/relay_start.sh の後）。
使い方: tools/ycall.py <道具> '<引数の JSON>'   画像は out/ycall-<n>.png に保存して道を出す。"""
import base64, json, os, socket, sys, time
here = os.path.dirname(os.path.abspath(__file__))
token = open(os.path.join(here, "win", "relay.token")).read().strip()
name = sys.argv[1]
args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
s = socket.create_connection(("127.0.0.1", 47110))
f = s.makefile("rw", encoding="utf-8")
f.write(token + "\n")
if name == "STOP":
    f.write(json.dumps({"stop": True}) + "\n"); f.flush(); sys.exit(0)
t0 = time.perf_counter()
f.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, ensure_ascii=False) + "\n")
f.flush()
r = json.loads(f.readline())["result"]
ms = (time.perf_counter() - t0) * 1000
for c in r["content"]:
    if c["type"] == "text":
        print(c["text"])
    else:
        os.makedirs(os.path.join(here, "..", "out"), exist_ok=True)
        p = os.path.abspath(os.path.join(here, "..", "out", f"ycall-{int(time.time())}.png"))
        open(p, "wb").write(base64.b64decode(c["data"]))
        print("画像:", p)
print(f"[{'失敗 ' if r.get('isError') else ''}{ms:.0f}ms]")
