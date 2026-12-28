# Windows 機への通り道（relay_start.sh と wrun.sh が読み込む）
# 宛先は YUBISAKI_WIN_HOST か、git に入れない tools/win/host に書く。「user@host」なら ssh、「tsh:名前」なら tsh（https://github.com/monyuonyu/tsunagu-shell）
host=${YUBISAKI_WIN_HOST:-$(cat "$(dirname "${BASH_SOURCE[0]}")/win/host" 2>/dev/null || true)}
[[ -n $host ]] || { echo "Windows 機の宛先を YUBISAKI_WIN_HOST か tools/win/host に書いてください" >&2; exit 2; }
if [[ $host == tsh:* ]]; then
  peer=${host#tsh:}
  on_win() { tsh "$peer" -- "$1"; }
  put_win() { if [[ -d $1 ]]; then tsh cp -r "$1" "$peer:$2"; else tsh cp "$1" "$peer:$2"; fi; }   # 1 つずつ。2 つ目は入れ先のフォルダ（/ で終える）かファイル
  get_win() { tsh cp "$peer:$1" "$2"; }
  tunnel_win() { exec tsh "$peer" -L "$1:127.0.0.1:$1"; }
else
  on_win() { ssh "$host" "$1"; }
  put_win() { scp -q -r "$1" "$host:$2"; }
  get_win() { scp -q "$host:$1" "$2"; }
  tunnel_win() { exec ssh -N -L "$1:127.0.0.1:$1" "$host"; }
fi
