[日本語](guide.md) | **English** | [简体中文](guide.zh-CN.md)

# yubisaki ("fingertip")

Lets [Claude Code](https://claude.com/claude-code) operate the Windows screen. Claude Code is the head; yubisaki is only the eyes and hands.

- **Just ask.** Press Ctrl+Alt+Y for a small window, and write what you want done
- **Text rather than pictures.** It reads the parts of a window as text, which is quick and light. Pictures are only for when text won't do
- **Asks before what can't be undone.** Where money moves, or something is sent or posted, it doesn't press until you allow it
- **What's on the screen goes to Claude only.** Neither pictures nor text are sent to any other server
- **Works beside you.** Touching the mouse or keyboard doesn't stop it. Press Esc twice to stop
- **Uses the plan you have.** It runs on your Claude Code login (Pro or Max), and Python comes with it
- **Not blocked by Windows.** Every exe and dll it runs is signed, so it works with Smart App Control on

**→ [Download](https://github.com/monyuonyu/yubisaki/releases/latest) (Windows 11)**

**Its messages, prompts and documents are in Japanese.** An unofficial tool, not affiliated with Anthropic or Microsoft.

## Two ways to use it

1. **The small window** in the corner: ask there, and Claude Code works behind it. A blue virtual cursor shows what's being touched.
2. **From Claude Code over MCP**: of what you ask Claude Code to do, yubisaki does only the parts that need the screen.

## Safety

It stops to ask only for what can't be undone and reaches beyond you. Asking all the time would make people stop reading the question.

| When | What it does |
|---|---|
| Money moves (paying, ordering, transfers, contracts) | asks in a window; without an answer in 60 seconds, it doesn't |
| Something goes out (sending, posting, sharing, inviting) | asks |
| "Allow" or "Yes" in a Claude window | asks, so that the AI can't give itself permission |
| Terminals, password fields, commands that seem to delete, text that looks like a key or card number | asks |
| Deleting, overwriting or uninstalling on your own computer | **doesn't ask** |
| Windows running as administrator | can't: Windows doesn't let it |

## Install

You need Windows 11 and [Claude Code](https://claude.com/claude-code), logged in. It may be the one for Windows or one inside WSL.

1. Get `yubisaki-<version>-windows-x64.zip` from the [latest release](https://github.com/monyuonyu/yubisaki/releases/latest) and unpack it.
2. In that folder, in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

It goes to `%LOCALAPPDATA%\yubisaki`, is registered with Claude Code as an MCP server, and the small window starts with Windows.
`uninstall.ps1` takes it all away.

## What it's not good at

- Claude thinks before every step, so even simple things take some seconds
- User Account Control and Smart App Control windows take no input from programs: you have to press those yourself
- Windows only, for now

The MCP tools, development and design are described in the [Japanese README](../README.md).

## License

Apache License 2.0. The ideas were learned from several open versions of Skydive; see [NOTICE](../NOTICE).
