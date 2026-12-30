[日本語](guide.md) | [English](guide.en.md) | **简体中文**

# yubisaki（指尖）

让 [Claude Code](https://claude.com/claude-code) 操作 Windows 屏幕的工具。Claude Code 负责思考，yubisaki 只负责“眼睛和手”。

- **说出要求即可。** 按 Ctrl+Alt+Y 打开小窗口，写下想做的事
- **以文字为主，而非图像。** 以文字读取窗口中的部件，又快又轻。只有文字不够时才使用图像
- **无法挽回的操作会先询问。** 涉及付款、发送或发布时，未经允许不会按下
- **屏幕内容只发给 Claude。** 图像和文字不会发送到其他服务器
- **可以与人同时使用。** 触碰鼠标或键盘也不会中断。连按两次 Esc 即可停止
- **使用现有的订阅。** 用 Claude Code（Pro、Max）的登录即可运行，并自带 Python
- **不会被 Windows 拦截。** 运行的 exe 和 dll 全部有签名，开启智能应用控制也能使用

**→ [下载](https://github.com/monyuonyu/yubisaki/releases/latest)（Windows 11）**

**提示信息和文档为日语。** 非官方工具，与 Anthropic、Microsoft 无关。

## 安全

只有无法挽回、并且会影响到您以外的操作才会停下来询问。

| 场景 | 动作 |
|---|---|
| 涉及金钱（付款、下单、转账、合同） | 弹窗询问；60 秒内没有回答则不执行 |
| 向外发出（发送、发布、共享、邀请） | 询问 |
| Claude 窗口中的“允许”“是” | 询问，避免 AI 自己给自己授权 |
| 终端、密码栏、疑似删除的命令、疑似密钥或卡号的文字 | 询问 |
| 在自己电脑上的删除、覆盖、卸载 | **不询问** |
| 以管理员身份运行的窗口 | Windows 不允许，无法操作 |

## 安装

需要 Windows 11 和已登录的 [Claude Code](https://claude.com/claude-code)（装在 Windows 或 WSL 中均可）。

1. 从[最新版本](https://github.com/monyuonyu/yubisaki/releases/latest)下载 `yubisaki-<版本>-windows-x64.zip` 并解压。
2. 在该文件夹中打开 PowerShell，运行：

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

卸载请运行 `uninstall.ps1`。

## 不擅长的事

- 每一步都由 Claude 思考，简单的操作也需要几秒
- 用户账户控制和智能应用控制的窗口不接受程序输入，需要本人按下
- 目前仅支持 Windows

MCP 工具、开发和设计说明见[日语 README](../README.md)。

## 许可证

Apache License 2.0。设计思路参考了多个公开的 Skydive 实现，详见 [NOTICE](../NOTICE)。
