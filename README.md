**日本語** | [English](README.en.md) | [简体中文](README.zh-CN.md)

# yubisaki（指先）

[Claude Code](https://claude.com/claude-code) に、Windows の画面を操作させる道具です。

```
あなた「電卓で 1234×5678 を計算して、答えを教えて。終わったら電卓を閉じて」
指先  → 電卓を開く → キーを打つ → 閉じる（約 7 秒）
```

- 小窓（Ctrl+Alt+Y）に日本語で頼むだけ
- 送信や支払いなど、取り返しのつかないことは先に聞く
- 画面の中身を、Claude 以外へ送らない
- 止めるときは Esc を 2 回

## 入れる

Windows 11 と、ログイン済みの Claude Code が要ります。[最新版](https://github.com/monyuonyu/yubisaki/releases/latest)を展開して、PowerShell で:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

[くわしい説明](docs/guide.md)（安全の仕組み・MCP の道具・得意でないこと）

Apache License 2.0。Anthropic・Microsoft とは関係のない、非公式の道具です。
