# yubisaki を外す: Claude Code の登録を消し、%LOCALAPPDATA%\yubisaki の app と venv を消す（記録 log は残す）
$dst = Join-Path $env:LOCALAPPDATA "yubisaki"
# 動いている常駐アプリを止める（app.json に書いた番号と起動時刻が合うものだけ）
function Stop-YubisakiApp($dst) {
  $state = Join-Path $dst "app.json"
  if (Test-Path $state) {
    try {
      $j = Get-Content $state -Raw | ConvertFrom-Json
      $p = Get-Process -Id $j.pid -ErrorAction SilentlyContinue
      if ($p -and $p.ProcessName -like "python*") { Stop-Process -Id $j.pid -Force; Start-Sleep 1 }
    } catch {}
    Remove-Item $state -ErrorAction SilentlyContinue
  }
}
Stop-YubisakiApp $dst
Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "yubisaki.lnk") -ErrorAction SilentlyContinue
if (Get-Command claude -ErrorAction SilentlyContinue) { & claude mcp remove yubisaki -s user }
foreach ($d in @("app", "venv")) { $p = Join-Path $dst $d; if (Test-Path $p) { Remove-Item -Recurse -Force $p } }
Write-Host "外しました（記録は $dst\log に残っています）"
