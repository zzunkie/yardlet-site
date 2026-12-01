---
title: "把每个代理任务分配给余量最充足的账号"
slug: accounts-with-room-left
date: 2026-11-04
description: "我的 Claude Code 和 Codex 都有工作和个人两套账号。Yardlet 直接从 CLI 读取每个账号的剩余限额，自动把任务分给余量最充足的那一个，不用每次都来问我。"
---

我开发了 [Yardlet](https://github.com/zzunkie/yardlet)，一款免费开源的 Mac 应用，用于在一个窗口中并行运行 Codex、Claude Code 等编程代理。

这两个代理我各有两个账号（工作号和个人号），平时同时开着大约十个会话。11 月 1 日那天，我的会话一连撞了三次限额：凌晨 5:21 触发一次 5 小时限额，晚上 9:27 弹出“You've hit your weekly limit · resets 3am”，到了 10:57 又撞上一次 5 小时限额。每次冒出来的问题都一模一样：现在到底哪个账号还有余量？

## 直接从 CLI 读取每个账号的限额

“设置 › 账号”里列出了每个登录账号的 5 小时窗口和周窗口用量，以及各自的重置时间。Yardlet 不会拿自己的令牌去调服务商接口，而是直接用每个 CLI 现有的登录态去问 CLI 本身：Claude Code 走 `get_usage` 控制请求（不触发模型轮次），Codex 走 App Server 的限额读取接口，Antigravity CLI 走 `agy --print /usage`。如果某个 CLI 不返回某项限额，界面上就显示为不可用，绝不伪装成零。

## 让任务自己挑账号

新建任务时，除非我手动指定，账号菜单默认选的是“自动”。代理发起的任务（子任务或子代理）、我采纳的建议任务，或是我在“自动”模式下新建的任务，都会落到剩余额度最充足的那个账号上；同时启动的多个任务则会自动分散到各个账号。任务卡片上会写明选了谁以及为什么：

```text Task card
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

账号会在任务启动时一并记录下来，之后恢复会话时继续使用同一个账号。

定时任务在每次触发前也会先检查一遍。如果原本要用的账号在某个窗口里只剩 10% 或更少，这次运行就会改到余量最多的账号上启动；要是所有账号都快耗尽了，就挑最早重置的那一个。定时任务的运行历史里会注明这次实际用了哪个账号、替代了原本的哪一个。

自己反复撞限额之后，还顺手补了两个小改进。从 0.11.7 开始，Claude 的限额卡片在额度重置后会直接给出“继续”按钮，回来时不用再手打“continue”。从 0.11.8 开始，在任务运行中途切换账号，会在当前轮次结束后生效，期间新发的消息会直接走新账号；而此前在轮次进行中切换账号会被悄悄忽略。

## 哪些代理支持多账号

- **Claude Code：** 支持，每个账号对应一个 `CLAUDE_CONFIG_DIR` 目录。Yardlet 创建的账号目录会共享默认目录的对话历史，因此任务换到另一个账号后依然能接着原对话继续。
- **Codex：** 支持，每个账号对应一个 `CODEX_HOME`。各目录独立保存历史，因此额外账号只有在我手动勾选纳入后才会参与自动分配。
- **Kimi Code 和 Grok Build：** 支持，分别通过 `KIMI_CODE_HOME` 和 `GROK_HOME` 实现，机制与 Codex 相同。
- **Cursor Agent 和 Antigravity CLI：** 不支持。它们各自把登录态固定存在同一个钥匙串条目里。

## 它不会做什么

每个账号都是我自己在该代理的 CLI 里登录好的。Yardlet 不会创建账号，不会把登录态从一个目录复制到另一个目录，也不会强行迁移正在进行中的轮次。它只决定下一个任务从哪个账号起跑。

详细规则见 [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md)（“Automatic account assignment”一节）和 [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md)。
