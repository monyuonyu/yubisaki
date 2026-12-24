"""部品の番号（ref）の引き当て。窓は使わない。"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(here, "..", "yubisaki", "session.py"), encoding="utf-8").read()


class ToolError(Exception):
    pass


class Snap:
    def __init__(self, **by):
        self.by_num = {int(k[1:]): v for k, v in by.items()}


def _node(snapshots, refs, hwnd, step):
    """session.py は Windows でしか読み込めないので、_node だけを取り出して動かす。"""
    body = re.search(r"    def _node\(self, snap, step\):\n(?:        .*\n|\n)+", SRC).group(0)
    ns = {"ToolError": ToolError}
    exec("class S:\n" + body, ns)
    s = ns["S"]()
    s.snapshots, s._ref_by_hwnd = snapshots, refs
    try:
        return s._node(snapshots.get(hwnd), step)
    except ToolError as e:
        return str(e)


def test_ref_found():
    assert _node({1: Snap(n5="ok")}, {1: "w1"}, 1, {"ref": 5}) == "ok"


def test_ref_of_another_window_is_named():
    snaps = {1: Snap(n5="a"), 2: Snap(n9="b")}
    refs = {1: "w1", 2: "w2", 3: "w3"}
    assert "w2" in _node(snaps, refs, 1, {"ref": 9})
    assert "w1" in _node(snaps, refs, 3, {"ref": "5"})


def test_unread_window_and_bad_ref():
    assert "tree=true" in _node({}, {}, 1, {"ref": 5})
    assert "整数" in _node({1: Snap(n5="a")}, {1: "w1"}, 1, {"ref": "x"})
    assert "observe し直して" in _node({1: Snap(n5="a")}, {1: "w1"}, 1, {"ref": 6})
