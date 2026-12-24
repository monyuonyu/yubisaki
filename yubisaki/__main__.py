"""起動の入口: python -X utf8 -I <このリポジトリ>\\yubisaki\\__main__.py

-I（隔離）で走らせるため、親のフォルダを自分で探索パスに入れる。
"""
import os
import sys

sys.coinit_flags = 0  # COM を MTA で（comtypes を読み込む前に。UIA の推奨）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from yubisaki.server import main  # noqa: E402

if "--pidfile" in sys.argv[1:-1]:  # 小窓が止めるときに使う（WSL の Claude Code から起動されると、小窓の子孫にならない）
    from yubisaki import winapi
    with open(sys.argv[sys.argv.index("--pidfile") + 1], "w", encoding="ascii") as f:
        f.write(f"{os.getpid()} {winapi.process_start_time(os.getpid())}")

main()
