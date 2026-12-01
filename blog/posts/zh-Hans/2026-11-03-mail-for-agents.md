---
title: "把邮件交给编程代理处理，但把“发送”留给自己"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8 新增支持 Gmail、Outlook 和 IMAP 账号的邮箱视图。代理通过账号对应的连接器读取邮件往来并起草回复，每次发送都必须经过代理的审批。"
---

我开发了 [Yardlet](https://github.com/zzunkie/yardlet)，一款免费开源的 Mac 应用，可以在同一个窗口中并行运行 Codex、Claude Code 等编程代理。

以前我一直用 Apple Mail 处理邮件。这周换新 Mac 时，邮箱账号没有自动迁移过来；重新配置到一半我才意识到，自己其实已经很久没在 Apple Mail 里看邮件或写回复了。这段时间一直都是 Yardlet 里的代理通过 Gmail 和 Outlook 连接器读邮件线程、再把回信写成草稿。既然邮件客户端已经不再是我处理邮件的地方，那邮箱干脆就该放进工作台里，紧挨着代理。

Yardlet 0.11.8 加入了邮箱功能。它默认关闭，在“设置 › 通用 › 邮箱”里打开后，侧边栏会在“任务”和“个人代理”旁边多出一个“邮件”入口。这篇文章讲清楚它本地存什么、怎么把一封邮件线程交给代理、谁来点发送，以及为什么为了 Naver Mail 补上了 IMAP 支持。

## 直连邮件服务，本地几乎不留数据

邮箱直接复用连接器已有的登录态。Gmail 使用连接器此前申请的 `gmail.modify` 权限调用 Gmail API，Outlook 通过 Microsoft Graph 使用 `Mail.ReadWrite` 和 `Mail.Send`。不会额外申请新权限，连接器和邮箱共用同一份令牌。

邮件正文依然留在服务端。邮箱只有在打开时才拉取列表并缓存在内存中：每个收件箱的第一页、窗口打开过的文件夹，以及最近 30 条邮件线程。写入磁盘的只有每个账号一条进度标记，用来记录收件箱读到了哪儿（Gmail 的 history ID、Graph 的 delta link，或 IMAP 收件箱的 next UID），以便在 Yardlet 关闭期间收到的新邮件重新打开后仍能发出提醒。邮件主题、发件人地址和正文内容都不会写入磁盘或日志。

新邮件每分钟检查一次：Gmail 调 `users.history.list`（消耗 2 个配额单位），Outlook 跑收件箱的 delta 查询，IMAP 发 `STATUS`。全过程不调用任何模型。落在 Gmail“主要”标签页或 Outlook“重点”收件箱里的新邮件会触发系统通知。

渲染 HTML 邮件时，脚本、Cookie 和本地存储一律关闭，并加上一条内容拦截规则，阻止所有 `http` 和 `https` 外链加载，直到我手动为该封邮件点击**显示图片**，这样追踪像素就无从上报。如果拦截规则编译失败，邮件会自动退回纯文本显示。

## 把一封邮件线程交给代理

在邮件线程上点击**交给代理**，会打开一个新对话，并自动在输入框里填好线程信息：

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

接着我再写下想让它做什么。邮件原文并不会直接粘贴进来，而是由代理用这一行里指定的连接器工具去拉取——这样代理看到的是邮箱里最新状态的完整线程，同时陌生人在邮件里写的内容也不会直接混进我的指令区。

之后代理就和平常一样调用连接器工具：搜索这个账号、翻看其他相关往来邮件补齐上下文，然后用 `create_draft` 写好回复。草稿直接保存在邮箱服务自身的草稿箱里，因此在 Yardlet 邮箱视图的对应线程下会标出橙色的**草稿**标签，在其他邮件客户端里也能同步看到。

## 谁来按下“发送”

在邮箱里看到草稿时，我可以直接点**发送**、**编辑**或**丢弃**。点“发送”会原封不动发出保存好的草稿，哪怕代理写的是 HTML 回复也会原样发出去；点“编辑”则以纯文本继续修改，同时保留收件人、密送和附件。我自己点发送后会缓冲五秒，期间点**撤销**就能把邮件撤回。

代理也能发邮件，但不能自作主张。发送类工具（`send_draft` 和 `send_message`）都在每次调用必经代理审批的清单上。在 Claude Code 中，对应的审批卡片不提供“始终允许”选项。对于 Gmail 和 Outlook，卡片会展示收件人、主题以及正文前 1,200 个字符；如果代理是按 ID 发送一封 Gmail 草稿，Yardlet 会先从 Gmail 把草稿内容拉出来展示，而不是只给你看一串 ID。Codex 则依据任务的审批设置和工具注解来决定，ACP 代理走各自的 MCP 审批机制。Yardlet 自己不另起炉灶维护审批规则。如果某个任务本来就开着跳过权限审批模式，那这些工具和其他工具一样也不会再弹窗询问。

## Naver Mail 没有 API

Gmail 和 Outlook 都有现成 API，但在韩国，很多人的邮箱都在 Naver、Daum 或 Kakao，它们都没有可供 Yardlet 读邮件的 API。它们的共同点是都支持凭应用专用密码走 IMAP 和 SMTP，就像 Apple Mail 和 Thunderbird 添加账号那样。于是这就成了第三类账号：在“设置 › 连接器 › 添加连接器”里选择 **Mail (IMAP)**。

输入邮箱地址后，系统会自动识别对应服务商：填好 IMAP 和 SMTP 服务器地址、用户名（例如 iCloud 会截取 `@` 前面的部分），并列出需要先去官网完成的步骤及直达链接——通常是开启两步验证、生成应用专用密码，对于 Naver、Daum、Kakao 和 Zoho 还需要手动打开 IMAP 开关。预设列表里还包括 NAVER WORKS、iCloud、Yahoo、AOL、Fastmail 和 Proton Mail Bridge，也可以选**其他 IMAP 服务器**手动填写。

点击**连接**时，Yardlet 会分别登录一次 IMAP 和 SMTP 服务器随即登出，期间不读也不发任何邮件。只有两边都通过密码校验后，账号才会被添加。应用专用密码只存进钥匙串，绝不写入文件、日志或命令行参数。服务器地址和邮箱地址本身不涉密，存在连接器记录里。所有连接要么从第一个字节起就走 TLS，要么在登录前通过 STARTTLS 升级加密，并校验服务器证书与域名匹配；两者都不支持的服务器一律拒绝连接。

IMAP 留给客户端自己处理的事比 API 多得多。它没有原生线程概念，每封邮件都是独立一行。文件夹识别先看 special-use 标志，没有就按各服务商的英文或韩文常见命名匹配（보낸편지함、임시보관함、스팸편지함、휴지통），名称还要按 IMAP 的改良 UTF-7 解码。读邮件时用 `BODY.PEEK`，确保除非我在邮箱里亲自点开，否则不会误标已读。保存草稿时，会拼好自带 `From`、`Date` 和 `Message-ID` 的邮件追加进草稿箱。发送时通过 SMTP 投递给所有收件人并剥离 Bcc 头，如果按 `Message-ID` 查到服务器没有自动归档，就会顺手存一份到已发送文件夹。

代理对这类账号会拿到五个工具，命名和 Outlook 对齐：`search_messages`、`get_message`、`list_folders`、`create_draft` 和 `send_draft`。不提供删除工具，且 `send_draft` 每次调用都会先请求确认。

## 关闭以后

在设置里关掉邮箱，会立刻停止轮询、关闭已打开的视图、清空内存里的全部列表、线程与正在编辑的草稿，并删掉磁盘上的历史进度标记。连接器本身及其钥匙串条目会保留，因为它们归“设置 › 连接器”管理；在那里移除 IMAP 账号时，对应的钥匙串密码也会一并删除。应用专用密码本身在邮件服务商那边仍然有效，直到你去服务商网站撤销它为止。

邮箱的实现细节记录在 [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md)，连接器部分见 [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md)。
