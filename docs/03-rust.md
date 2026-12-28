# 指先の部品を Rust に（2026-12-28 から）
yubisaki（単体）と、遠隔操作の tsh の両方から同じ部品を使う。よその部品（クレート・Python・comtypes）は使わない。全部そろうまで、今の Python 版がそのまま本番。部品ごとに、Python 版と答えを突き合わせてから進む。

1. 済 安全の判定（rs/yubi/src/safety.rs・re.rs。tests/rs_safety_same.py）
2. 画面の部品の読み取りと操作（uia.py。UI Automation の COM を直接）
3. 窓・入力・撮影（winapi.py）と、手を出されたときの見張り（guard.py）
4. 手順の実行（session.py）と、AI との口（server.py。MCP）
5. 青い印・確認の窓・小窓（beacon.py・confirm.py・app.py）
6. tsh から使う。許可は「画面を見る・操作する」とは別にし、指先はふつうの権限（管理者でも SYSTEM でもない）で動かす
