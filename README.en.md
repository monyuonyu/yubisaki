[日本語](README.md) | **English** | [简体中文](README.zh-CN.md)

# yubisaki ("fingertip")

Lets [Claude Code](https://claude.com/claude-code) operate the Windows screen. Its messages are in Japanese.

```
You       "Work out 1234×5678 on the calculator, tell me the answer, and close it."
yubisaki  opens the calculator → presses the keys → closes it (about 7 seconds)
```

- Ask in a small window (Ctrl+Alt+Y)
- It asks first before sending, paying, or anything else that can't be undone
- What's on the screen goes to Claude only
- Press Esc twice to stop

## Install

You need Windows 11 and Claude Code, logged in. Unpack the [latest release](https://github.com/monyuonyu/yubisaki/releases/latest) and, in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

[More about it](docs/guide.en.md): safety, and what it's not good at

Apache License 2.0. Unofficial, not affiliated with Anthropic or Microsoft.
