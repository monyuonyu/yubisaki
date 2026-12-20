# yubisaki（指先）

Claude Code に、Windows の画面を操作させる MCP サーバーです。
頭は Claude Code（Pro・Max のサブスクリプションのままで使えます）、yubisaki は「目と手」だけを受け持ちます。
画面の画像や中身を、Claude 以外のサーバーへ送ることはありません。

```
あなた「電卓で 1234×5678 を計算して、その答えを開いているフォームのお名前の欄に入れて、確認するを押して」
Claude → windows → open_app 電卓 → observe → act（10 手をまとめて 0.4 秒）
       → observe（Edge のページ）→ act（入力・選択・押す、結果を確かめる）
```

## 特長

- **画像より文字**: 画面の部品を UI Automation で読み、番号付きの短い木にして渡します。画像は文字で足りないときだけ。
  速く、トークンも少なく済みます。前回から増えた部品には `+`、変わった部品には `~` が付きます。
- **まとめて実行**: 1回の `act` で最大 12 手を、途中でモデルを呼ばずに実行します。手ごとに「この文字が出るまで待つ」の確かめを付けられます。
- **ポインタを動かさない**: ボタンや入力欄は UI Automation で直接押す・入れるので、作業中も画面のマウスを奪いません。
- **日本語**: 入力欄には値を直接入れる（IME を通らない）か、文字をそのまま送ります。返事・確認の窓は日本語です。
- **Windows の癖に対応**: 前面の取り合いの制限が強い設定、出たままの通知、隠れているとページを作らないブラウザ、
  閉じるまで戻らない保存の窓などで、固まったり誤ったりしないようにしてあります。

## 安全の仕組み

| 場面 | 動き |
|---|---|
| 送信・削除・支払い・公開・購入などの言葉が、押す部品やその説明にある | 画面に確認の窓を出し、許可されたときだけ押す（既定は「やめる」、60 秒で「やめる」） |
| Alt+F4・Delete・Win+R・Ctrl+W などのキー、複数行の入力、鍵やカード番号らしい文字 | 同じく確認 |
| `rm -rf`・`Remove-Item`・`format c:` などの危ないコマンドの文字 | 打たない |
| 端末（コマンドプロンプト・PowerShell・Windows Terminal）の窓 | 一切入力しない |
| 管理者として動いている窓、Claude や yubisaki 自身の窓 | 入力しない |
| パスワードの欄 | 値を読まない、入れない |
| 作業中に人がキーやマウスに触った | その場で止まる |
| Esc を 2 回 | 停止。再開はご本人の確認が要る |
| 60 手を動かした | 続けるかを確認 |

`act` の既定は「試し」（`live: false`）で、何をするかと確認が要るかだけを返し、動かしません。

## 入れ方

要るもの: Windows 11、[python.org](https://www.python.org/) の Python 3.11 以上（`winget install Python.Python.3.13`）、Claude Code。

```powershell
git clone <このリポジトリ>
cd skydive-lab
powershell -ExecutionPolicy Bypass -File install.ps1
```

`%LOCALAPPDATA%\yubisaki` に本体と専用の venv（中身は comtypes だけ）を作り、Claude Code に MCP として登録します。
外すときは `uninstall.ps1`。

**Claude Code は Windows の画面（デスクトップ）で起動してください。** ssh などの画面の無いセッションからは、窓が見えません。

### スマート アプリ コントロールについて

スマート アプリ コントロールがオンの Windows では、署名の無い新しい exe や dll が止められます。
yubisaki は、署名済みの Python 本体・標準の部品・Python だけで書かれた comtypes だけで動くので、止められません。
（C# で作った版は、作り直すたびに止められたり通ったりしたため、Python にしました。）

## 道具

| 道具 | 働き |
|---|---|
| `windows` | 窓の一覧（`w1` などの id・題名・アプリ・状態） |
| `observe` | 窓の部品を番号付きの木で読む。`image`（窓だけの画像）、`find`（文字で探す）、`under`（ある部品の下だけ）、`interactive`（操作できる部品だけ） |
| `act` | 最大 12 手をまとめて実行。`click`・`set_value`・`type`・`key`・`select`・`toggle`・`expand`・`scroll`・`wait` など。`live: true` で本番 |
| `open_app` | 許可リスト（メモ帳・電卓・ペイント・エクスプローラー・設定・Edge など）か、スタートメニューの名前と完全に一致するアプリを起動 |
| `close_app` | 窓を閉じる（保存の確認は残る） |
| `stop` / `resume` / `status` | 停止・再開（確認つき）・状態 |

記録は `%LOCALAPPDATA%\yubisaki\log` に日ごとに残ります（打った文字は長さだけ）。

## 得意でないこと

- UI Automation で部品を出さないアプリ（ゲーム、独自に描く画面）は、画像と座標で操作します。文字より遅く、確実さも落ちます。
- 本家（OpenAI の Skydive）のような、画面の映像を流し続ける速さはありません。1手ごとに Claude が考える時間がかかります。
- 管理者として動いている窓は操作できません（Windows がそうさせません）。

## 開発

- 設計は [docs/00-design.md](docs/00-design.md)。
- 試験: `python3 tests/run_unit.py`（どこでも）、`tools/test_all.sh`（Windows 機の画面のセッションで通しの試験）。

## ライセンスとクレジット

Apache License 2.0。考え方は、ThinkFlowLab/openSkydive・Valen-Team/open-skydive・Anil-matcha/open-skydive（Freefall 由来）から学びました。
詳しくは [NOTICE](NOTICE)。
