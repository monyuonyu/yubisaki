"""試験で共通: MCP サーバーを本物のやり取りで呼ぶ。"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f" ― {detail}" if detail and not ok else ""))


class Client:
    def __init__(self, rust=None):
        # out/use_rust があれば、Rust 版（out/yubisaki.exe）を相手にする。同じ通しの試験で両方を確かめるため
        rust = os.path.exists(os.path.join(REPO, "out", "use_rust")) if rust is None else rust
        cmd = [os.path.join(REPO, "out", "yubisaki.exe")] if rust else [sys.executable, "-X", "utf8", "-I", os.path.join(REPO, "yubisaki", "__main__.py")]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", creationflags=0x08000000)
        self.n = 0
        if rust: print("（相手は Rust 版）")

    def rpc(self, method, params=None):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}},
                                      ensure_ascii=False) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def tool(self, name, quiet=False, **args):
        return self.call(name, args, quiet)

    def call(self, name, args, quiet=False):
        """引数を辞書で渡す（引数に name を含む道具のため）。"""
        t0 = time.perf_counter()
        r = self.rpc("tools/call", {"name": name, "arguments": args})["result"]
        ms = (time.perf_counter() - t0) * 1000
        text = "\n".join(c["text"] for c in r["content"] if c["type"] == "text")
        imgs = [c for c in r["content"] if c["type"] == "image"]
        if not quiet:
            print(f"--- {name} {json.dumps(args, ensure_ascii=False)[:160]}  [{ms:.0f}ms]{' ERROR' if r.get('isError') else ''}")
            print(text)
        return text, imgs, r.get("isError", False), ms

    def close(self):
        self.p.stdin.close()
        self.p.wait(5)


def ref_of(tree, kind, name):
    m = re.search(rf"^[ +~]\s*(\d+) \[{kind}\] {re.escape(name)}", tree, re.M)
    return int(m.group(1)) if m else None


def wait_window(c, title_re, tries=15):
    for _ in range(tries):
        time.sleep(1)
        text, _, _, _ = c.tool("windows", quiet=True)
        m = re.search(rf"^(w\d+) 「{title_re}」.*$", text, re.M)
        if m:
            print("--- windows（対象の行だけ）\n" + m.group(0))
            return m.group(1)
    return None
