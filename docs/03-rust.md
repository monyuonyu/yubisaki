# 指先の部品を Rust に（2026-12-28 から）
yubisaki（単体）と、遠隔操作の tsh の両方から同じ部品を使う。よその部品（クレート・Python・comtypes）は使わない。全部そろうまで、今の Python 版がそのまま本番。部品ごとに、Python 版と答えを突き合わせてから進む。

1. 済 安全の判定（rs/yubi/src/safety.rs・re.rs。tests/rs_safety_same.py）
2. 済 画面の部品の読み取りと操作（rs/yubi/src/tree.rs・uia.rs・com.rs。読み取りは tests/rs_uia_same.py で一致。押す・入れるは tests/rs_act.py）
3. ほぼ済 窓・入力・撮影（win.rs・keys.rs・shot.rs・png.rs）と見張り（watch.rs）。tests/rs_win_same.py・rs_watch_same.py で一致。本物の入力は tests/rs_input.py
4. 済 手順の実行（session.rs）と、AI との口（bin/yubisaki.rs。MCP）。下ごしらえは json.rs・progress.rs・launch.rs・beacon.rs。返事は tests/rs_mcp_same.py で一致。通しの試験は `RUST=1 tools/test_all.sh`
5. 済 確認の窓（ask.rs・ui.rs）、青い印・小窓・右下のアイコン（app.rs）、Claude Code を動かす係（runner.rs）。試験 tests/rs_ask_look.py・rs_app.py（後の方は本物の Claude に 1 回頼むので、通しの試験には入れていない）
6. 口は済 離れた所からの指先（hand.rs）。常駐アプリが、この機械の中の名前つきパイプで待つ。`tsh 名前 -- yubisaki --call` に MCP の頼みを 1 行ずつ渡す。指先はご本人の画面で、ふつうの権限で動く（頼む側が管理者でも上がらない）。tsh を通した確かめも済
7. 配布の形は済 zip は tools/build_dist_exe.sh、入れる・戻す・外すは install.ps1・uninstall.ps1（Python の版と共用）。別の置き場（-Dest … -FilesOnly）で、入れる・上書き・壊れた exe で前の版が残る・戻す・外すを確かめた。作者の機械の本番は 12/28 に Rust 版へ入れ替えた。Claude Code（Windows と WSL）への登録、常駐アプリ、離れた所からの口（tools/ycall.py）を本番で確かめた。まだ確かめていないのは、サインインしたときの自動起動と、Python の版へ戻す道。リリースは、まだ

Windows 用の exe は、rs/tools/win-ld で連結し、rs/tools/check-exe.py で調べる（Ubuntu の ld 2.41 は、起動直後に落ちる exe を作る）。
