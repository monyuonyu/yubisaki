# yubisaki を入れる（Windows 11、PowerShell 5.1 以上）。
#   powershell -ExecutionPolicy Bypass -File install.ps1
#   戻す（exe の版を入れる前の版へ）: install.ps1 -Back
# 入れる場所: %LOCALAPPDATA%\yubisaki。Claude Code があれば MCP として登録する。
# 中身は 2 通り: bin\yubisaki.exe があれば exe の版（Python は要らない）、無ければ Python の版。
param([switch]$Back, [string]$Dest = (Join-Path $env:LOCALAPPDATA "yubisaki"), [switch]$FilesOnly)  # Dest と FilesOnly（登録も起動もしない）は試験用
$ErrorActionPreference = "Stop"
# 動いている常駐アプリを止める（app.json に書いた番号と起動時刻が合うものだけ）
function Stop-YubisakiApp($dst) {
  $state = Join-Path $dst "app.json"
  if (Test-Path $state) {
    try {
      $j = Get-Content $state -Raw | ConvertFrom-Json
      $p = Get-Process -Id $j.pid -ErrorAction SilentlyContinue
      if ($p -and ($p.ProcessName -like "python*" -or $p.ProcessName -eq "yubisaki-app")) { Stop-Process -Id $j.pid -Force; Start-Sleep 1 }
    } catch {}
    Remove-Item $state -ErrorAction SilentlyContinue
  }
}
# WSL の中の Claude Code（既定のディストリビューション）。無ければ $null
function Find-WslClaude {
  if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) { return $null }
  $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
  try {
    # 引用符が PowerShell 5.1 で壊れないよう、二重引用符を使わない
    $p = & wsl.exe -e bash -lc 'command -v claude || ls ~/.local/bin/claude' 2>$null | Select-Object -Last 1
    if ($LASTEXITCODE -eq 0 -and $p -like "/*" -and $p -notlike "/mnt/*") { return $p.Trim() }
  } catch {} finally { $ErrorActionPreference = $eap }
  return $null
}
# Claude Code（Windows と WSL）に登録する。$cmd を $args_ つきで動かす
function Register-Claude($cmd, $args_) {
  $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"  # PowerShell 5.1 は外部コマンドの標準エラーで止まるので
  try {
    $claude = Get-Command claude -ErrorAction SilentlyContinue
    if ($claude) {
      $null = & claude mcp remove yubisaki -s user 2>&1
      & claude mcp add -s user yubisaki -- $cmd @args_ 2>&1 | Out-Host
      Write-Host "Claude Code に登録しました（claude mcp list で確かめられます）" -ForegroundColor Green
    }
    $wclaude = Find-WslClaude
    if ($wclaude) {
      $wcmd = & wsl.exe -e wslpath -a -u ($cmd -replace '\\', '/')
      $wargs = @($args_ | % { $_ -replace '\\', '/' })
      $null = & wsl.exe -e $wclaude mcp remove yubisaki -s user 2>&1
      & wsl.exe -e $wclaude mcp add -s user yubisaki -- $wcmd @wargs 2>$null | Out-Host  # 2> は WSL の起動時の警告が混ざるので出さない
      if ($LASTEXITCODE -eq 0) { Write-Host "WSL の Claude Code に登録しました" -ForegroundColor Green } else { Write-Host "WSL の Claude Code に登録できませんでした" -ForegroundColor Yellow }
    }
    if (-not $claude -and -not $wclaude) { Write-Host "Claude Code が見つからないので、登録は手で: claude mcp add -s user yubisaki -- `"$cmd`" $($args_ -join ' ')" }
  } finally { $ErrorActionPreference = $eap }
}
# 常駐アプリを、サインインしたら起動するようにして、いまも起動する
function Start-Resident($exe, $arg) {
  $sc = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath("Startup")) "yubisaki.lnk"))
  $sc.TargetPath = $exe; $sc.Arguments = $arg; $sc.WorkingDirectory = $dst
  $sc.Description = "yubisaki（右下に常駐して、頼むと画面を操作します）"; $sc.Save()
  if ((Get-Process -Id $PID).SessionId -ne 0) {  # ssh などの画面の無いセッションでは起動しない
    if ($arg) { Start-Process -FilePath $exe -ArgumentList $arg -WorkingDirectory $dst } else { Start-Process -FilePath $exe -WorkingDirectory $dst }
    Write-Host "常駐アプリを起動しました（右下のアイコン。Ctrl+Alt+Y で開きます）" -ForegroundColor Green
  } else { Write-Host "常駐アプリは次にサインインしたときに起動します" }
}
# 前から入っている Python の版の入口（無ければ $null）
function Get-PythonEntry {
  $main = Join-Path $dst "app\yubisaki\__main__.py"
  foreach ($d in @("runtime", "venv\Scripts")) { $e = Join-Path $dst "$d\python.exe"; if ((Test-Path $e) -and (Test-Path $main)) { return @{ py = $e; pyw = (Join-Path $dst "$d\pythonw.exe"); main = $main; app = (Join-Path $dst "app\yubisaki\app.py") } } }
  return $null
}
# この置き場の bin から動いている yubisaki.exe（Claude Code が使っている物も）を止める。止めないと差し替えられない
function Stop-Exe { Get-Process yubisaki, yubisaki-app -ErrorAction SilentlyContinue | ? { $_.Path -like "$dst\bin\*" } | Stop-Process -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500 }
# exe が本当に動くか（返事をするか）
function Test-Exe($exe) { try { $r = '{"jsonrpc":"2.0","id":1,"method":"ping"}' | & $exe 2>$null; return ("$r" -like '*"result"*') } catch { return $false } }

$src = Join-Path $PSScriptRoot "yubisaki"
$dst = $Dest

if ($Back) {
  $old = Join-Path $dst "bin.old"; $py = Get-PythonEntry
  if (-not (Test-Path $old) -and -not $py) { Write-Host "戻す先の前の版がありません" -ForegroundColor Yellow; exit 1 }
  Stop-YubisakiApp $dst; Stop-Exe
  $bin = Join-Path $dst "bin"; if (Test-Path $bin) { Remove-Item -Recurse -Force $bin }
  if (Test-Path $old) { Move-Item $old $bin; Write-Host "1 つ前の exe の版に戻しました"; if (-not $FilesOnly) { Register-Claude (Join-Path $bin "yubisaki.exe") @(); Start-Resident (Join-Path $bin "yubisaki-app.exe") "" } }
  else { Write-Host "Python の版に戻しました"; if (-not $FilesOnly) { Register-Claude $py.py @("-X", "utf8", "-I", $py.main); Start-Resident $py.pyw "-X utf8 -I `"$($py.app)`"" } }
  exit 0
}

Write-Host "yubisaki を入れます: $dst"

$newbin = Join-Path $PSScriptRoot "bin"
if (Test-Path (Join-Path $newbin "yubisaki.exe")) {
  # exe の版。署名が無いので、スマート アプリ コントロールがオンの Windows では止められることがある。
  # 先に別の名前で写して動くかを確かめ、動かなければ、前の版に触らずに終える
  $try = Join-Path $dst "bin.new"; if (Test-Path $try) { Remove-Item -Recurse -Force $try }
  New-Item -ItemType Directory -Force $dst | Out-Null; Copy-Item -Recurse $newbin $try; Get-ChildItem $try -File | Unblock-File
  if (-not (Test-Exe (Join-Path $try "yubisaki.exe"))) {
    Remove-Item -Recurse -Force $try
    $sac = try { (Get-MpComputerStatus).SmartAppControlState } catch { "不明" }
    Write-Host "yubisaki.exe を起動できませんでした。前の版はそのままです。" -ForegroundColor Yellow
    Write-Host "  スマート アプリ コントロール: $sac。オン（On）なら、署名の無い exe は起動できません。Python の版（v0.1.3）を使ってください。"
    exit 1
  }
  Stop-YubisakiApp $dst; Stop-Exe
  $bin = Join-Path $dst "bin"; $old = Join-Path $dst "bin.old"
  if (Test-Path $bin) { if (Test-Path $old) { Remove-Item -Recurse -Force $old }; Move-Item $bin $old }
  Move-Item $try $bin
  if (-not $FilesOnly) { Register-Claude (Join-Path $bin "yubisaki.exe") @(); Start-Resident (Join-Path $bin "yubisaki-app.exe") "" }
  Write-Host ""
  Write-Host "入れました。使い方: 右下の yubisaki のアイコンをクリックするか Ctrl+Alt+Y で開き、日本語で頼んでください。"
  Write-Host "  止める: Esc を 2 回。 記録: $dst\log 。 前の版に戻す: install.ps1 -Back"
  exit 0
}

# 1)〜3) Python と本体。配布の zip なら同梱の runtime（埋め込み用 Python＋tkinter＋comtypes）を使い、
#         Python を入れなくてよい。リポジトリから入れるときは python.org の Python で専用の venv を作る
$bundled = Join-Path $PSScriptRoot "runtime\pythonw.exe"
Stop-YubisakiApp $dst
New-Item -ItemType Directory -Force (Join-Path $dst "app") | Out-Null
$app = Join-Path $dst "app\yubisaki"
if (Test-Path $app) { Remove-Item -Recurse -Force $app }
Copy-Item -Recurse $src $app
Get-ChildItem $app -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
if (Test-Path $bundled) {
  $rt = Join-Path $dst "runtime"
  if (Test-Path $rt) { Remove-Item -Recurse -Force $rt }
  Copy-Item -Recurse (Join-Path $PSScriptRoot "runtime") $rt
  $vpy = Join-Path $rt "python.exe"
  $pyw = Join-Path $rt "pythonw.exe"
  $sig = (Get-AuthenticodeSignature $pyw).Status
  Write-Host "同梱の Python を使います（$rt、署名: $sig）"
} else {
  $py = $null
  try { $py = (& py -3 -c "import sys; print(sys.executable)" 2>$null) } catch {}
  if (-not $py) { try { $py = (& python -c "import sys; print(sys.executable)" 2>$null) } catch {} }
  if (-not $py -or $py -like "*WindowsApps*") {
    Write-Host "Python 3.11 以上（python.org 版）が見つかりません。配布の zip（runtime 入り）を使うか、次で入れてから、もう一度実行してください:" -ForegroundColor Yellow
    Write-Host "  winget install Python.Python.3.13"
    exit 1
  }
  $ver = & $py -c "import sys; print('%d.%d' % sys.version_info[:2])"
  if ([version]$ver -lt [version]"3.11") { Write-Host "Python $ver は古いです（3.11 以上が要ります）" -ForegroundColor Yellow; exit 1 }
  $sig = (Get-AuthenticodeSignature $py).Status
  Write-Host "Python $ver ($py) 署名: $sig"
  if ($sig -ne "Valid") { Write-Host "署名の無い Python は、スマート アプリ コントロールに止められることがあります" -ForegroundColor Yellow }
  # 専用の venv に comtypes だけを入れる（中に dll を含む部品は入れない）
  $venv = Join-Path $dst "venv"
  if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) { & $py -m venv $venv }
  $vpy = Join-Path $venv "Scripts\python.exe"
  $pyw = Join-Path $venv "Scripts\pythonw.exe"
  & $vpy -m pip install --quiet --disable-pip-version-check "comtypes==1.5.0"
  $native = Get-ChildItem (Join-Path $venv "Lib\site-packages") -Recurse -Include *.pyd, *.dll -ErrorAction SilentlyContinue
  if ($native) { Write-Host "注意: venv に dll が入っています（スマート アプリ コントロールに止められるかもしれません）:" -ForegroundColor Yellow; $native | % { "  " + $_.FullName } }
}

# 4) 動くかを確かめる（UIA の型を先に作っておく）
& $vpy -X utf8 -I -c "import sys; sys.coinit_flags=0; import comtypes.client; comtypes.client.GetModule('UIAutomationCore.dll'); print('UIA: OK')"

# 5) Claude Code に登録し、常駐アプリを起動する
if (-not $FilesOnly) {
  Register-Claude $vpy @("-X", "utf8", "-I", (Join-Path $app "__main__.py"))
  Start-Resident $pyw "-X utf8 -I `"$(Join-Path $app "app.py")`""
}

Write-Host ""
Write-Host "使い方: 右下の yubisaki のアイコンをクリックするか Ctrl+Alt+Y で開き、日本語で頼んでください。"
Write-Host "  Claude Code の画面から頼むこともできます（例:「電卓で 1234×5678 を計算して」）。"
Write-Host "  止める: Esc を 2 回。作業中に触っても止まらず、手が止むのを待って続けます。"
Write-Host "  記録:   $dst\log"
