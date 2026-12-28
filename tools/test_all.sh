#!/usr/bin/env bash
# 全部の試験: この機体で単体の試験、Windows の画面で通しの試験。
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
fail=0
python3 "$here/tests/run_unit.py" | tail -1 || fail=1
if command -v cargo >/dev/null || [[ -x ~/.cargo/bin/cargo ]]; then (cd "$here/rs" && PATH=~/.cargo/bin:$PATH cargo build -q --release --example safety --example watch) && python3 "$here/tests/rs_safety_same.py" | tail -1 && python3 "$here/tests/rs_watch_same.py" | tail -1 || fail=1; fi
# RUST=1 なら、通しの試験の相手を Rust 版にする（終わったら印を消す）
if [[ -n ${RUST:-} ]]; then source "$here/tools/via.sh"; on_win "New-Item -Force C:\\skydive-lab\\yubisaki-repo\\out\\use_rust | Out-Null"; trap 'on_win "Remove-Item C:\\skydive-lab\\yubisaki-repo\\out\\use_rust -ErrorAction SilentlyContinue"' EXIT; fi
# Rust の部品の試験に使う exe（作れる機械だけ）
if (cd "$here/rs" && PATH=~/.cargo/bin:$PATH cargo build -q --release --bins --examples --target x86_64-pc-windows-gnu); then source "$here/tools/via.sh"; put_win "$here/rs/target/x86_64-pc-windows-gnu/release/yubisaki.exe" "C:/skydive-lab/yubisaki-repo/out/yubisaki.exe" >/dev/null; for x in uia hand; do put_win "$here/rs/target/x86_64-pc-windows-gnu/release/examples/$x.exe" "C:/skydive-lab/yubisaki-repo/out/$x.exe" >/dev/null; done; fi
for t in ${ONLY:-e2e_basic e2e_edge e2e_dialog e2e_more e2e_confirm e2e_screen e2e_macro e2e_touch e2e_pause e2e_pointer e2e_cursor e2e_browser rs_uia_same rs_win_same rs_mcp_same rs_act rs_input}; do
  if [[ -n ${STOP_IF:-} ]] && eval "$STOP_IF"; then echo "途中でやめました（$t の前）"; exit 3; fi
  out=$("$here/tools/wrun.sh" "tests/$t.py" 180 2>&1)
  echo "$t: $(grep '^結果' <<<"$out")$(grep -q '相手は Rust 版' <<<"$out" && echo '（相手は Rust 版）')"
  grep '^FAIL' <<<"$out"
  grep -q '^結果: \([0-9]*\)/\1 通過' <<<"$out" || fail=1
done
exit $fail
