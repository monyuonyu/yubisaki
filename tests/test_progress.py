"""進み具合の読み取りの単体の試験（Windows 不要）。"""
import importlib.util
import os
from types import SimpleNamespace as N

spec = importlib.util.spec_from_file_location("progress", os.path.join(os.path.dirname(__file__), "..", "yubisaki", "progress.py"))
progress = importlib.util.module_from_spec(spec)
spec.loader.exec_module(progress)


def node(name="", value=None, kind="text"):
    return N(name=name, value=value, kind=kind)


def test_size():
    assert abs(progress.read([node("FreeCAD_x.exe 419 MB / 570 MB, 1.3 MB/秒")]) - 419 / 570) < 1e-9
    assert abs(progress.read([node("1.2 GB / 2.4 GB")]) - 0.5) < 1e-9
    assert abs(progress.read([node("512 MB / 1 GB")]) - 0.512) < 1e-9


def test_bar():
    assert progress.read([node("ダウンロード", "74", "progressbar")]) == 0.74
    assert progress.read([node("進行状況 30%", None, "progressbar")]) == 0.3


def test_none():
    assert progress.read([node("ファイルを開く"), node("74", None, "text")]) is None
