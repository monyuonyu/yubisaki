# 配布用の zip を組み立てる（Windows で実行）。
#   powershell -ExecutionPolicy Bypass -File tools\build_dist.ps1 [-Out C:\path\dist]
# 中身: 本体・install.ps1・uninstall.ps1・README・LICENSE・NOTICE と、runtime（Python を入れなくても動くように）。
# runtime = python.org の埋め込み用 Python（PSF の署名付き）＋ tkinter の部品（同じ版の python.org の Python から写す）
#           ＋ comtypes（中身は Python のコードだけ）。dll を自前で作らないので、スマート アプリ コントロールに止められない。
param([string]$Out = (Join-Path $PSScriptRoot "..\out\dist"))
$ErrorActionPreference = "Stop"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..")
$pyver = "3.14.0"   # 埋め込み用と tkinter の部品は同じ版でないと読み込めない
$comtypes = "1.5.0"

$ver = (Select-String -Path (Join-Path $repo "yubisaki\__init__.py") -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
$name = "yubisaki-$ver-windows-x64"
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = Resolve-Path $Out
$stage = Join-Path $Out $name
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force $stage | Out-Null
Write-Host "組み立て: $name"

# 1) 同じ版の python.org の Python（tkinter の部品の出どころ）
$full = $null
foreach ($c in @((& py "-$($pyver.Substring(0,4))" -c "import sys; print(sys.executable)" 2>$null))) { $full = $c }
if (-not $full) { throw "python.org の Python $pyver が要ります（tkinter の部品を写すため）" }
$fv = & $full -c "import sys; print('%d.%d.%d' % sys.version_info[:3])"
if ($fv -ne $pyver) { throw "手元の Python は $fv です。$pyver を入れるか、`$pyver を合わせてください" }
$fullDir = Split-Path $full

# 2) 埋め込み用 Python
$cache = Join-Path $Out "cache"
New-Item -ItemType Directory -Force $cache | Out-Null
$ez = Join-Path $cache "python-$pyver-embed-amd64.zip"
if (-not (Test-Path $ez)) {
  Invoke-WebRequest "https://www.python.org/ftp/python/$pyver/python-$pyver-embed-amd64.zip" -OutFile $ez
}
$rt = Join-Path $stage "runtime"
Expand-Archive $ez $rt
if ((Get-AuthenticodeSignature (Join-Path $rt "pythonw.exe")).Status -ne "Valid") { throw "埋め込み用 Python の署名が確かめられません" }

# 3) tkinter の部品（小窓に使う）
foreach ($f in @("DLLs\_tkinter.pyd", "DLLs\tcl86t.dll", "DLLs\tk86t.dll", "DLLs\zlib1.dll")) {  # tcl86t は zlib1 を要る
  Copy-Item (Join-Path $fullDir $f) $rt
}
New-Item -ItemType Directory -Force (Join-Path $rt "Lib") | Out-Null
Copy-Item -Recurse (Join-Path $fullDir "Lib\tkinter") (Join-Path $rt "Lib\tkinter")
Copy-Item -Recurse (Join-Path $fullDir "tcl") (Join-Path $rt "tcl")
# 要らないもの（試験・デモ）を落とす
Remove-Item -Recurse -Force (Join-Path $rt "Lib\tkinter\test") -ErrorAction SilentlyContinue
Get-ChildItem (Join-Path $rt "tcl") -Recurse -Directory -Filter demos | Remove-Item -Recurse -Force
Remove-Item -Recurse -Force (Join-Path $rt "tcl\nmake") -ErrorAction SilentlyContinue
Get-ChildItem (Join-Path $rt "tcl") -File -Include *.lib, *.sh -Recurse | Remove-Item -Force  # ビルド用

# 4) comtypes（純粋な Python）
& $full -m pip install --quiet --disable-pip-version-check --no-compile --target (Join-Path $rt "Lib\site-packages") "comtypes==$comtypes"
$native = Get-ChildItem (Join-Path $rt "Lib\site-packages") -Recurse -Include *.pyd, *.dll
if ($native) { throw "site-packages に dll が入りました: $($native.FullName -join ', ')" }
Get-ChildItem (Join-Path $rt "Lib\site-packages") -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force

# 5) 探す場所（._pth があると、ここに書いたものだけが sys.path になる）
$pth = Get-ChildItem $rt -Filter "python*._pth" | Select-Object -First 1
Set-Content -Encoding ascii $pth.FullName @("python$($pyver.Replace('.','').Substring(0,3)).zip", ".", "Lib", "Lib\site-packages")

# 使わない実行ファイル（pip が作る起動用の exe、Tcl のビルド用）は署名が無いので落とす。
# 残った exe・dll・pyd は全部署名付きでないと止める（スマート アプリ コントロールに止められないように）
Remove-Item -Recurse -Force (Join-Path $rt "Lib\site-packages\bin") -ErrorAction SilentlyContinue
Get-ChildItem $rt -Recurse -Filter "*nmakehlp*.exe" | Remove-Item -Force
$unsigned = Get-ChildItem $rt -Recurse -Include *.exe, *.dll, *.pyd |
  Where-Object { (Get-AuthenticodeSignature $_.FullName).Status -ne "Valid" }
if ($unsigned) { throw "署名の無い実行ファイルがあります: $($unsigned.FullName -join ', ')" }

# 6) 本体と説明
Copy-Item -Recurse (Join-Path $repo "yubisaki") (Join-Path $stage "yubisaki")
Get-ChildItem (Join-Path $stage "yubisaki") -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
foreach ($f in @("install.ps1", "uninstall.ps1", "README.md", "LICENSE", "NOTICE")) { Copy-Item (Join-Path $repo $f) $stage }
Copy-Item (Join-Path $rt "LICENSE.txt") (Join-Path $stage "LICENSE-Python.txt")
Copy-Item (Join-Path $PSScriptRoot "dist\LICENSE-Tcl.txt") (Join-Path $stage "LICENSE-Tcl.txt")  # Python の配布物に入っていないので原文を同梱
Copy-Item (Join-Path $fullDir "tcl\tk8.6\license.terms") (Join-Path $stage "LICENSE-Tk.txt") -ErrorAction SilentlyContinue

# 7) 動くかを確かめる（同梱の Python だけで tkinter・comtypes・本体が読めるか）
$chk = & (Join-Path $rt "python.exe") -X utf8 -I -c "import sys, tkinter, comtypes; sys.path.insert(0, r'$stage'); import yubisaki.safety; r = tkinter.Tk(); r.destroy(); print('ok', sys.version.split()[0], tkinter.TkVersion, comtypes.__version__)"
Write-Host "確かめ: $chk"
if ($chk -notlike "ok*") { throw "同梱の Python で読み込めません" }
# 確かめで書かれた分と、tkinter の写しに付いてきた分（作った機械のパスが入っている）を落とす
Get-ChildItem $stage -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force

$zip = Join-Path $Out "$name.zip"
if (Test-Path $zip) { Remove-Item $zip }
# Compress-Archive（PowerShell 5.1）は区切りを「\」で書くので、zip の決まりどおり「/」で自分で書く
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$za = [System.IO.Compression.ZipFile]::Open($zip, [System.IO.Compression.ZipArchiveMode]::Create)
try {
  $base = (Split-Path $stage -Parent).TrimEnd("\") + "\"
  foreach ($f in Get-ChildItem $stage -Recurse -File) {
    $entry = $f.FullName.Substring($base.Length).Replace("\", "/")
    [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($za, $f.FullName, $entry,
      [System.IO.Compression.CompressionLevel]::Optimal)
  }
} finally { $za.Dispose() }
$h = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
Set-Content -Encoding ascii "$zip.sha256" "$h  $name.zip"
Write-Host ("できました: {0}（{1:N1} MB）sha256 {2}" -f $zip, ((Get-Item $zip).Length / 1MB), $h)
