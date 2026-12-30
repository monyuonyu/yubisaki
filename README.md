**日本語** | [English](README.en.md) | [简体中文](README.zh-CN.md)

# yubisaki（指先）

[Claude Code](https://claude.com/claude-code) に、Windows の画面を操作させる道具です。頭は Claude Code が、「目と手」は yubisaki が受け持ちます。

- **日本語で頼むだけ。** Ctrl+Alt+Y で小窓を開き、「電卓で 1234×5678 を計算して」のように書きます
- **画像より文字。** 画面の部品を文字で読むので、速くて軽い。画像は、文字で足りないときだけ使います
- **取り返しのつかないことは、先に聞く。** お金が動くとき、送信や投稿をするときは、許可されるまで押しません
- **画面の中身は Claude だけへ。** 画像や文字を、Claude 以外のサーバーへ送ることはありません
- **一緒に使える。** 作業中にマウスやキーボードを触っても止まりません。止めるときは Esc を 2 回
- **今のプランのまま使える。** Claude Code（Pro・Max）のログインで動き、Python も同梱しています
- **止められない作り。** 動かす exe と dll は全部署名付きなので、スマート アプリ コントロールがオンでも使えます

```
あなた「電卓で 1234×5678 を計算して、答えを教えて。終わったら電卓を閉じて」
指先  → open_app 電卓（開いた窓の部品も一緒に返る）→ act（キーをまとめて打つ）→ close_app
       約 7 秒・3 往復（Sonnet 5.5）
```

**→ [ダウンロード](https://github.com/monyuonyu/yubisaki/releases/latest)（Windows 11）**　入れ方は[下](#入れ方)に。

Lets Claude Code operate the Windows screen: it reads windows as text rather than pictures, asks before anything that
can't be undone, and works from a small window or over MCP. Its messages are in Japanese. → [English](README.en.md)

Anthropic・Microsoft とは関係のない、非公式の道具です。

## 使い方は 2 通り

1. **右下に常駐する小窓**：Ctrl+Alt+Y で開いて頼むと、裏で Claude Code が動き、画面を操作します。青い仮想カーソルが、今どこを触っているかを示します。
2. **Claude Code から MCP で**：頼んだ作業のうち、画面でしかできない部分だけを yubisaki で行います。

画面の要らない作業（調べもの・ファイル・コマンド）は Claude Code が速く行います。画面が要るときだけ指先を使います。小窓は画面の操作だけを行い、コマンドは使いません。何をしているかが全部見えて、途中で手も出せます。

## 特長

- **画像より文字**：画面の部品を UI Automation で読み、番号付きの短い木にして渡します。画像を使うのは、文字で足りないとき（ゲーム・地図・キャンバスなど）だけです。前回から増えた部品には `+`、変わった部品には `~` が付きます。
- **見方を切り替える**：画面全体を画像で見る（`window="screen"`）か、窓ごとに部品を読むかを、依頼に合わせて選びます。
- **まとめて実行**：1回の `act` で最大 12 手を、途中でモデルを呼ばずに実行します。「この文字が出るまで待つ」も付けられます。ダウンロードの終わりのような長い待ち（最長 15 分）も、yubisaki の中で待ちます。進み具合（「419 MB / 570 MB」や %）が読めるときは、残り時間を見積もって見に行く間隔を決めます。
- **往復を減らす道具**：`open_app` の `steps`（開いてすぐ打つ）、`save_as`（名前を付けて保存を1回で）。
- **人と一緒に使える**：作業中に人がマウスやキーボードを触っても止まりません。人の手が止むのを待って続け、別の窓が前に来たら前面を取り戻します。触られた手には印が付くので、Claude が確かめてやり直します。止めるときは Esc を 2 回押します。
- **日本語**：返事・確認の窓・途中の表示は日本語です。入力欄には、値を直接入れる（IME を通らない）か、文字をそのまま送ります。

## 安全の仕組み

止まって聞くのは、取り返しがつかず、本人の外に影響が出る操作だけです。それ以外は確認なしで進めます（確認に慣れてしまうと、本当の確認が効かなくなるため）。

| 場面 | 動き |
|---|---|
| お金が動く（支払い・購入・注文・振込・契約など） | 確認の窓を出し、許可されたときだけ押す（60 秒で「やめる」） |
| 本人の外へ出ていく（送信・投稿・共有・招待・返信・転送・承認の依頼など） | 同じく確認 |
| Claude の窓の「許可」「はい」など | 同じく確認（Claude Code の許可を、AI が自分で出せないように） |
| 端末の窓・パスワードの欄・消すコマンドらしい文字・鍵やカード番号らしい文字・Win+R | 確認（拒みはしない） |
| 削除・上書き・アンインストールなど、本人の手元で済むこと | 聞かない |
| yubisaki 自身の窓（確認の窓など） | 触らない |
| 管理者として動いている窓 | Windows が入力を届けないので操作できない |
| Esc を 2 回 | 停止。再開には本人の確認が要る |

座標で押すときも、その点にある部品の名前で判定します。撮ったときと押す直前で、その点の窓が違えば押しません（その窓が動いていなければ、前に戻してから押します）。

## 入れ方

要るものは、Windows 11 と、ログイン済みの [Claude Code](https://claude.com/claude-code) です。Python は同梱しているので入れなくてかまいません。Claude Code は、Windows に入れたものでも、WSL の中に入れたものでも使えます。

1. [最新のリリース](https://github.com/monyuonyu/yubisaki/releases/latest) から `yubisaki-<版>-windows-x64.zip` を落とし、展開します。
2. 展開したフォルダで PowerShell を開き、次を実行します。

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

`%LOCALAPPDATA%\yubisaki` に本体と同梱の Python（runtime）を写します。Claude Code に MCP として登録し、常駐の小窓をスタートアップに置きます。外すときは `uninstall.ps1` です。

リポジトリから入れることもできます（開発用）。その場合は [python.org](https://www.python.org/) の Python 3.11 以上（`winget install Python.Python.3.13`）が要り、専用の venv を作ります。

```powershell
git clone https://github.com/monyuonyu/yubisaki
cd yubisaki
powershell -ExecutionPolicy Bypass -File install.ps1
```

配布の zip は `tools\build_dist.ps1` で作ります。

小窓の右クリックで、モデル（Sonnet が既定・Opus・Haiku）を選べます。

### WSL の Claude Code を使う

- `install.ps1` は、WSL（既定のディストリビューション）の中の Claude Code も探して、MCP として登録します。
- 小窓は、Windows の Claude Code を先に探し、無ければ WSL のものを使います。決めておきたいときは、`%LOCALAPPDATA%\yubisaki\settings.json` に `"claude": "wsl"`（または `"windows"`）を足します。
- 青い仮想カーソルは、常駐の小窓が描きます。Claude Code から MCP で使うときも、小窓が動いていないと出ません。

### スマート アプリ コントロールについて

スマート アプリ コントロールがオンの Windows では、署名の無い exe や dll は止められます。yubisaki は、署名済みの Python 本体・標準の部品（tkinter と Tcl/Tk を含む）・Python だけで書かれた comtypes だけで動くので、止められません。配布の zip を作るときに、同梱の exe・dll が全部署名付きであることを確かめています。exe に固めないのはこのためです。

## 道具（MCP）

| 道具 | 働き |
|---|---|
| `windows` | 窓の一覧（`w1` などの id・題名・アプリ・状態） |
| `observe` | 窓の部品を番号付きの木で読む（`image`・`find`・`under`・`interactive`・`bounds`）。`window="screen"` で画面全体の画像と窓の配置 |
| `act` | 最大 12 手をまとめて実行。`click`・`set_value`・`type`・`key`・`select`・`toggle`・`expand`・`scroll`・`drag`・`wait`。`expect` で待って確かめる。`live: true` で本番 |
| `open_app` | 許可リストか、スタートメニューの名前と完全に一致するアプリを起動（ストアのアプリも）。`steps` で続けて打つ |
| `save_as` | 名前を付けて保存を1回で |
| `close_app` | 窓を閉じる（保存の確認は残る） |
| `stop` / `resume` / `status` | 停止・再開（確認つき）・状態 |

記録は `%LOCALAPPDATA%\yubisaki\log` に日ごとに残ります（打った文字は長さだけ）。

## 得意でないこと

- 本家（OpenAI の Skydive）のように、画面の映像と声を流し続ける速さはありません。1手ごとに Claude が考えるので、簡単な作業でも数秒かかります。
- 管理者の確認（ユーザー アカウント制御）とスマート アプリ コントロールの窓は、Windows がプログラムからの入力を受け付けません。本人が押します。
- いまは Windows だけです。中身は「共通の部分」と「Windows の目と手」に分けて、macOS・Linux へ広げる予定です。
- 声で頼むには、Claude Desktop の Quick write（右 Ctrl を押しながら話す）か、Windows の音声入力（Win+H）で、小窓の入力欄に話しかけてください。

## 開発

- 設計は [docs/00-design.md](docs/00-design.md) にあります。
- 試験は次の2つです。
  - `python3 tests/run_unit.py`：どこでも走ります。
  - `tools/test_all.sh`：Windows 機の画面のセッションで、通しの試験を走らせます。宛先は `YUBISAKI_WIN_HOST` か `tools/win/host` に書きます。

## ライセンスとクレジット

Apache License 2.0 です。考え方は、ThinkFlowLab/openSkydive・Valen-Team/open-skydive・Anil-matcha/open-skydive（Freefall 由来）から学びました。詳しくは [NOTICE](NOTICE) を見てください。
