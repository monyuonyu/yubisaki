#!/usr/bin/env python3
"""離れた所から、Windows の常駐アプリ（右下の yubisaki）に道具を 1 つ頼む。中継もトンネルも要らない。
使い方: tools/ycall.py <道具> '<引数の JSON>'   画像は out/ycall-<n>.png に保存して道を出す。
宛先は YUBISAKI_WIN_HOST か tools/win/host（tsh:名前 か user@host）"""
import base64, json, os, subprocess, sys, time
here = os.path.dirname(os.path.abspath(__file__))
to = os.environ.get("YUBISAKI_WIN_HOST") or open(os.path.join(here, "win", "host")).read().strip()
line = [os.path.expanduser("~/.local/bin/tsh"), to[4:], "--"] if to.startswith("tsh:") else ["ssh", "-o", "BatchMode=yes", to]
name, args = sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
ask = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}
t0 = time.perf_counter()
p = subprocess.run([*line, '& "$env:LOCALAPPDATA\\yubisaki\\bin\\yubisaki.exe" --call'], input=json.dumps(ask, ensure_ascii=True).encode() + b"\n", capture_output=True)
ms = (time.perf_counter() - t0) * 1000
try:
    m = json.loads(p.stdout.decode("utf-8").strip().splitlines()[-1])
except (IndexError, ValueError):
    sys.exit(f"返事を読めません（{name} が実行されたかは不明。画面を確かめてください）\n{(p.stdout + p.stderr).decode('utf-8', 'replace')[-800:]}")
if "result" not in m:
    sys.exit(f"断られました: {m.get('error')}")
for c in m["result"]["content"]:
    if c["type"] == "text":
        print(c["text"])
    else:
        os.makedirs(os.path.join(here, "..", "out"), exist_ok=True)
        f = os.path.abspath(os.path.join(here, "..", "out", f"ycall-{time.time_ns()}.png"))
        open(f, "wb").write(base64.b64decode(c["data"]))
        print("画像:", f)
print(f"[{'失敗 ' if m['result'].get('isError') else ''}{ms:.0f}ms]")
sys.exit(bool(m["result"].get("isError")))
