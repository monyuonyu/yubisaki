[日本語](README.md) | [English](README.en.md) | **简体中文**

# yubisaki（指尖）

让 [Claude Code](https://claude.com/claude-code) 操作 Windows 屏幕的工具。提示信息为日语。

- 在小窗口（Ctrl+Alt+Y）中说出要求即可
- 发送、付款等无法挽回的操作会先询问
- 屏幕内容只发给 Claude
- 连按两次 Esc 即可停止

## 安装

需要 Windows 11 和已登录的 Claude Code。解压[最新版本](https://github.com/monyuonyu/yubisaki/releases/latest)后，在 PowerShell 中运行：

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

[详细说明](docs/guide.zh-CN.md)

Apache License 2.0。非官方工具，与 Anthropic、Microsoft 无关。
