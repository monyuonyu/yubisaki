# 指先の部品を Rust に（2026-12-28 から）
yubisaki（単体）と、遠隔操作の tsh の両方から同じ部品を使う。よその部品（クレート・Python・comtypes）は使わない。全部そろうまで、今の Python 版がそのまま本番。部品ごとに、Python 版と答えを突き合わせてから進む。

1. 済 安全の判定（rs/yubi/src/safety.rs・re.rs。tests/rs_safety_same.py）
2. 済 画面の部品の読み取りと操作（rs/yubi/src/tree.rs・uia.rs・com.rs。読み取りは tests/rs_uia_same.py で一致。押す・入れるは tests/rs_act.py）
3. ほぼ済 窓・入力・撮影（win.rs・keys.rs・shot.rs・png.rs）と見張り（watch.rs）。tests/rs_win_same.py・rs_watch_same.py で一致。本物の入力は tests/rs_input.py
4. 途中 手順の実行（session.rs）と、AI との口（bin/yubisaki.rs。MCP）。下ごしらえは json.rs・progress.rs・launch.rs・beacon.rs。返事は tests/rs_mcp_same.py で一致。通しの試験は `RUST=1 tools/test_all.sh`
5. 途中 確認の窓（ask.rs・ui.rs）は済み（通しの試験と見比べ tests/rs_ask_look.py）。残りは青い印と小窓（beacon.py の受け手・app.py）
6. tsh から使う。許可は「画面を見る・操作する」とは別にし、指先はふつうの権限（管理者でも SYSTEM でもない）で動かす

Windows 用の exe は、rs/tools/win-ld で連結し、rs/tools/check-exe.py で調べる（Ubuntu の ld 2.41 は、起動直後に落ちる exe を作る）。
