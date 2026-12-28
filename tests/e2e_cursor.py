"""指先の印（仮想カーソル）が、必ず出て、画面の共有・遠隔操作にも写り、yubisaki 自身の画像には写らないか。
窓は出さず、前面も取らない。画面の画像は色を数えるだけで、保存しない。先に新しい版の常駐アプリを動かしておく。"""
import contextlib, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mcpclient import check, results  # noqa: E402
from yubisaki import beacon, winapi as w  # noqa: E402
w.set_dpi_aware()


def blue(raw_view: bool, at) -> int:
    """印の青（#2f6feb）の点の数（印のまわりだけ）。raw_view は、ほかのソフト（遠隔操作など）から見たとき"""
    keep = w.hidden
    if raw_view:
        w.hidden = contextlib.nullcontext
    try:
        tw, th, rgb, scale, left, top = w.capture_screen(10000)
    finally:
        w.hidden = keep
    n = 0
    for y in range(max(0, at[1] - top - 5), min(th, at[1] - top + 90)):
        row = rgb[y * tw * 3:(y + 1) * tw * 3]
        for x in range(max(0, at[0] - left - 5), min(tw, at[0] - left + 600)):
            r, g, b = row[x * 3:x * 3 + 3]
            n += abs(r - 0x2f) < 6 and abs(g - 0x6f) < 6 and abs(b - 0xeb) < 6
    return n


l, t, sw, sh = w.virtual_screen_rect()
A, B = (l + sw // 2, t + sh * 3 // 4), (l + sw // 4, t + sh // 3)
fg = w.foreground()
check("常駐アプリが動いている（無ければ起こす）", beacon.ensure())
base = blue(True, A)
beacon.point(*A, "印の試験です")
time.sleep(0.6)
seen, own = blue(True, A), blue(False, A)
check("画面の共有・遠隔操作から見える", seen > base + 200, (base, seen))
check("自分の画像には写らない", own <= base + 5, (base, own))
time.sleep(0.3)
check("撮ったあと、すぐ見えるように戻る", blue(True, A) > base + 200)
beacon.over((l, t, l + sw // 2, t + sh // 2), "場所の決まっていない操作（キーなど）")
time.sleep(0.6)
b2 = blue(True, (l + sw // 4, t + sh // 4))
check("場所の無い操作でも、相手の窓の上に出る", b2 > 200, b2)
for i in range(20):
    blue(False, A)
check("続けて 20 回撮っても、見えるまま", blue(True, (l + sw // 4, t + sh // 4)) > 200)
beacon._shot(True)  # 撮る側が途中で落ちたつもり
time.sleep(2.2)
check("撮る側が落ちても、戻る", blue(True, (l + sw // 4, t + sh // 4)) > 200)
check("前面の窓を変えていない", w.foreground() == fg)
time.sleep(15.5)
check("操作が終わってしばらくすると消える", blue(True, (l + sw // 4, t + sh // 4)) < 200)
beacon.say("消えたあとのキー操作")
time.sleep(0.5)
check("消えたあとでも、札だけの知らせで出る", blue(True, (l + sw // 4, t + sh // 4)) > 200)
beacon.done()
print(f"結果: {sum(results)}/{len(results)} 通過")
