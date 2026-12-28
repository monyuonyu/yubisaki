"""hand.exe（Rust の部品の試験用）と話す"""
import os, subprocess
class Hand:
    def __init__(self, here):
        self.p = subprocess.Popen([os.path.join(os.path.dirname(here), "out", "hand.exe")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=0x08000000)
    def __call__(self, *a):
        self.p.stdin.write(("\x1f".join(map(str, a)) + "\n").encode("utf-8")); self.p.stdin.flush(); o = bytearray()
        while (c := self.p.stdout.read(1)) and c != b"\x1e": o += c
        return o.decode("utf-8")
