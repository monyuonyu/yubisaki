#!/usr/bin/env bash
# Windows 機の画面のセッション（session 1）で Python のスクリプトを走らせ、出力を回収する。
# 使い方: tools/wrun.sh <Windows 側で走らせる .py（リポジトリからの相対パス）> [待つ秒数]
# 先に yubisaki/ と tests/ を Windows の C:\skydive-lab\yubisaki-repo へ送る。
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
# Windows 機の ssh の宛先は YUBISAKI_WIN_HOST か、git に入れない tools/win/host に書く（例: user@host）
host=${YUBISAKI_WIN_HOST:-$(cat "$(dirname "$0")/win/host" 2>/dev/null)}
[[ -n $host ]] || { echo "Windows 機の宛先を YUBISAKI_WIN_HOST か tools/win/host に書いてください" >&2; exit 2; }
remote='C:\skydive-lab\yubisaki-repo'
script=${1:?スクリプトを指定して}
wait=${2:-60}

ssh "$host" "New-Item -ItemType Directory -Force '$remote' | Out-Null" >/dev/null
# 送るのは自分のコードだけ（.venv や出力は送らない）
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
# Windows の tar は日本語のファイル名を展開できない（試験/ が落ちた）ので scp -r で送る
mkdir -p "$tmp/src"
cp -r "$here/yubisaki" "$here/tests" "$tmp/src/"
find "$tmp/src" -name __pycache__ -prune -exec rm -rf {} +
ssh "$host" "Remove-Item -Recurse -Force '$remote\\yubisaki','$remote\\tests' -ErrorAction SilentlyContinue" >/dev/null
scp -q -r "$tmp/src/yubisaki" "$tmp/src/tests" "$host:C:/skydive-lab/yubisaki-repo/"

name="yb$$"
out="$remote\\out\\$name.txt"
done_flag="$remote\\out\\$name.done"
winscript=$(echo "$script" | tr '/' '\\')
# 黒い窓を出さないよう vbs から走らせる
vbs=$(printf 'Set s = CreateObject("WScript.Shell")\r\ns.Run "cmd /c chcp 65001 >nul & %s\\.venv\\Scripts\\python.exe -X utf8 -I %s\\%s > %s 2>&1 & echo ok > %s", 0, True\r\n' \
  "$remote" "$remote" "$winscript" "$out" "$done_flag")
printf '%s' "$vbs" > "$tmp/$name.vbs"
ssh "$host" "New-Item -ItemType Directory -Force '$remote\\out' | Out-Null" >/dev/null
scp -q "$tmp/$name.vbs" "$host:C:/skydive-lab/yubisaki-repo/out/$name.vbs"

ssh "$host" "schtasks /create /tn $name /tr 'wscript.exe $remote\\out\\$name.vbs' /sc once /st 00:00 /it /f 2>&1 | Out-Null; schtasks /run /tn $name | Out-Null" >/dev/null
for ((i=0; i<wait; i++)); do
  if [[ $(ssh "$host" "Test-Path '$done_flag'") == *True* ]]; then break; fi
  sleep 1
done
ssh "$host" "schtasks /delete /tn $name /f 2>&1 | Out-Null" >/dev/null || true
if [[ $(ssh "$host" "Test-Path '$done_flag'") != *True* ]]; then
  echo "!! ${wait} 秒で終わらなかった（途中までの出力）" >&2
  scp -q "$host:C:/skydive-lab/yubisaki-repo/out/$name.txt" "$tmp/out.txt" 2>/dev/null && cat "$tmp/out.txt"
  exit 2
fi
# 結果はファイルのまま持ってくる（ssh の画面出力は CP932 を通って化ける）
scp -q "$host:C:/skydive-lab/yubisaki-repo/out/$name.txt" "$tmp/out.txt"
ssh "$host" "Remove-Item '$remote\\out\\$name.*'" >/dev/null
cat "$tmp/out.txt"
