# yubisaki を外す: Claude Code の登録を消し、%LOCALAPPDATA%\yubisaki の app と venv を消す（記録 log は残す）
$dst = Join-Path $env:LOCALAPPDATA "yubisaki"
if (Get-Command claude -ErrorAction SilentlyContinue) { & claude mcp remove yubisaki -s user }
foreach ($d in @("app", "venv")) { $p = Join-Path $dst $d; if (Test-Path $p) { Remove-Item -Recurse -Force $p } }
Write-Host "外しました（記録は $dst\log に残っています）"
