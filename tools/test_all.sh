#!/usr/bin/env bash
# 全部の試験: この機体で単体の試験、Windows の画面で通しの試験。
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
fail=0
python3 "$here/tests/run_unit.py" | tail -1 || fail=1
if command -v cargo >/dev/null || [[ -x ~/.cargo/bin/cargo ]]; then (cd "$here/rs" && PATH=~/.cargo/bin:$PATH cargo build -q --release --example safety) && python3 "$here/tests/rs_safety_same.py" | tail -1 || fail=1; fi
for t in e2e_basic e2e_edge e2e_dialog e2e_more e2e_confirm e2e_screen e2e_macro e2e_touch e2e_pause e2e_pointer e2e_cursor e2e_browser; do
  out=$("$here/tools/wrun.sh" "tests/$t.py" 180 2>&1)
  echo "$t: $(grep '^結果' <<<"$out")"
  grep '^FAIL' <<<"$out"
  grep -q '^結果: \([0-9]*\)/\1 通過' <<<"$out" || fail=1
done
exit $fail
