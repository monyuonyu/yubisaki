#!/usr/bin/env bash
# Windows の画面のセッションで中継（tools/win/relay.py）を起動し、ssh のトンネルを張る。止めるのは tools/ycall.py STOP
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
# Windows 機の ssh の宛先は YUBISAKI_WIN_HOST か、git に入れない tools/win/host に書く（例: user@host）
host=${YUBISAKI_WIN_HOST:-$(cat "$(dirname "$0")/win/host" 2>/dev/null)}
[[ -n $host ]] || { echo "Windows 機の宛先を YUBISAKI_WIN_HOST か tools/win/host に書いてください" >&2; exit 2; }
remote='C:\skydive-lab\yubisaki-repo'
# 前の中継が残っていればポートを握ったままなので、書き残した番号で止める（自分が起動したものだけ）
ssh "$host" "if (Test-Path '$remote\\tools\\win\\relay.pid') { (Get-Content '$remote\\tools\\win\\relay.pid').Split(' ') | % { Stop-Process -Id ([int]\$_) -Force -ErrorAction SilentlyContinue } }" >/dev/null || true
if [[ -f /tmp/yubisaki-tunnel.pid ]]; then kill "$(cat /tmp/yubisaki-tunnel.pid)" 2>/dev/null || true; fi
head -c 24 /dev/urandom | base64 | tr -d '/+=' > "$here/tools/win/relay.token"
chmod 600 "$here/tools/win/relay.token"
ssh "$host" "Remove-Item -Recurse -Force '$remote\\yubisaki','$remote\\tools' -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force '$remote\\tools' | Out-Null" >/dev/null
scp -q -r "$here/yubisaki" "$host:C:/skydive-lab/yubisaki-repo/"
scp -q -r "$here/tools/win" "$host:C:/skydive-lab/yubisaki-repo/tools/"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
printf 'Set s = CreateObject("WScript.Shell")\r\ns.Run "%s\\.venv\\Scripts\\python.exe -X utf8 -I %s\\tools\\win\\relay.py", 0, False\r\n' "$remote" "$remote" > "$tmp/relay.vbs"
scp -q "$tmp/relay.vbs" "$host:C:/skydive-lab/yubisaki-repo/tools/win/relay.vbs"
ssh "$host" "schtasks /create /tn ybrelay /tr 'wscript.exe $remote\\tools\\win\\relay.vbs' /sc once /st 00:00 /it /f 2>&1 | Out-Null; schtasks /run /tn ybrelay | Out-Null; Start-Sleep 2; schtasks /delete /tn ybrelay /f | Out-Null" >/dev/null
setsid nohup ssh -N -L 47110:127.0.0.1:47110 "$host" >/dev/null 2>&1 &
echo $! > /tmp/yubisaki-tunnel.pid
sleep 1
echo "中継を起動しました"
