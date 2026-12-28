#!/usr/bin/env bash
# exe の版の配布用 zip を組み立てる（Linux で。Windows も Python も要らない）。 tools/build_dist_exe.sh [出す所]
# 中身: bin（yubisaki.exe・yubisaki-app.exe）・install.ps1・uninstall.ps1・README・LICENSE・NOTICE。exe に署名は無い
set -euo pipefail; export PATH=~/.cargo/bin:$PATH
here=$(cd "$(dirname "$0")/.." && pwd); out=${1:-$here/out/dist}; ver=$(sed -n 's/^version = "\(.*\)"/\1/p' "$here/rs/yubi/Cargo.toml" | head -1); name=yubisaki-$ver-windows-x64-exe
cd "$here/rs"; cargo build -q --release --bins --target x86_64-pc-windows-gnu; b=target/x86_64-pc-windows-gnu/release
for x in yubisaki yubisaki-app; do python3 -I tools/check-exe.py $b/$x.exe; if grep -aqE "/home/|$USER@|$(hostname)" $b/$x.exe; then echo "だめ: $x.exe に、作った機械の名前や場所が入っている"; exit 1; fi; done
mkdir -p "$out"; python3 -I - "$here" "$out" "$name" "$b" <<'P'
import hashlib,os,sys,zipfile
here,out,name,b=sys.argv[1:];v=[(f'{b}/yubisaki.exe','bin/yubisaki.exe'),(f'{b}/yubisaki-app.exe','bin/yubisaki-app.exe')]+[(f'{here}/{f}',f) for f in('install.ps1','uninstall.ps1','README.md','LICENSE','NOTICE')]
p=f'{out}/{name}.zip'
with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for f,n in v:
        i=zipfile.ZipInfo(f'{name}/{n}',(2026,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o644<<16;z.writestr(i,open(f,'rb').read())      # 同じ中身なら、いつ作っても同じ zip
h=hashlib.sha256(open(p,'rb').read()).hexdigest();open(p+'.sha256','w').write(f'{h}  {name}.zip\n');print(f'できました: {p}（{os.path.getsize(p)/1e6:.1f} MB）sha256 {h}')
P
