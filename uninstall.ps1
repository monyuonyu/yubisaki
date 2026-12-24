# yubisaki を外す: Claude Code の登録を消し、%LOCALAPPDATA%\yubisaki の app・venv・runtime を消す（記録 log は残す）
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
if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
  $wclaude = & wsl.exe -e bash -lc 'command -v claude || ls ~/.local/bin/claude' 2>$null | Select-Object -Last 1
  if ($LASTEXITCODE -eq 0 -and $wclaude -like "/*" -and $wclaude -notlike "/mnt/*") { & wsl.exe -e $wclaude.Trim() mcp remove yubisaki -s user }
}
foreach ($d in @("app", "venv", "runtime")) { $p = Join-Path $dst $d; if (Test-Path $p) { Remove-Item -Recurse -Force $p } }
Write-Host "外しました（記録は $dst\log に残っています）"
