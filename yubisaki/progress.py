"""画面の部品から、進み具合（0〜1）を読む。Windows に依存しない（単体の試験ができるように分けた）。"""
from __future__ import annotations

import re

UNITS = {"KB": 1e3, "MB": 1e6, "GB": 1e9, "KIB": 1024, "MIB": 1024 ** 2, "GIB": 1024 ** 3}
SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*([KMG]i?B)\s*/\s*(\d+(?:[.,]\d+)?)\s*([KMG]i?B)", re.I)
PCT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*[%％]")


def read(nodes) -> float | None:
    """「419 MB / 570 MB」のような大きさの表示、進み具合の棒の値の順に探す。"""
    for n in nodes:
        for t in (n.name or "", n.value or ""):
            m = SIZE_RE.search(t)
            if m:
                done = float(m.group(1).replace(",", ".")) * UNITS[m.group(2).upper()]
                total = float(m.group(3).replace(",", ".")) * UNITS[m.group(4).upper()]
                if total > 0 and done <= total:
                    return done / total
    for n in nodes:
        if n.kind in ("progressbar", "progress"):
            for t in (n.value or "", n.name or ""):
                m = PCT_RE.search(t) or re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", t)
                if m and 0 <= float(m.group(1)) <= 100:
                    return float(m.group(1)) / 100
    return None
