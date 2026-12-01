---
title: "不改代理的配置文件，也能为编程代理接入 MCP 服务"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet 按会话逐次把自己的 MCP 服务交给 Codex、Claude Code 和 ACP 代理：有的走启动参数，有的走请求字段，绝不写入任何代理的配置文件。"
---

我开发了 [Yardlet](https://github.com/zzunkie/yardlet)，一款免费开源的 Mac 应用，用于在一个窗口中并行运行 Codex、Claude Code 等编程代理。代理在 Yardlet 里会获得几项额外工具：可供代理在你眼前操控的浏览器面板、查看其他任务的能力，以及只需登录一次即可复用的各类连接器。这些能力都由应用包里的一个轻量 MCP 服务 `yardlet-mcp` 提供。

给代理接入 MCP 服务，常见做法是直接写进代理的配置文件：Claude Code 执行 `claude mcp add`，Codex 则在 `config.toml` 里加一段 `mcp_servers`。Yardlet 不这么做。它在每次会话启动时，按各个代理所支持的单次会话方式把服务传进去。这篇文章讲清楚为什么这么选，以及不同代理各自支持哪种传参机制。

## 为什么不写进配置文件

早期我也考虑过几种让 Yardlet 与代理绑得更紧的做法：比如加一个负责接管审批的 Hook，或者在每轮对话里附带性能指标。后来我都放弃了。Yardlet 运行的是各代理自己的 CLI，所有为会话附加的改动，都只靠进程启动参数或环境变量限定在当前进程内。我定下了两条底线：

- Yardlet 附加的功能都可以在设置里关闭，且不管开或关，代理自己的文件都不会被改写。
- 只要退出 Yardlet 或把它拖进废纸篓，所有代理、它们的登录态和会话记录都和从前一模一样。

如果把 MCP 服务写进代理配置文件，第二条底线就会被打破。之后无论是否在 Yardlet 里，每次会话都会去拉起这个服务。Yardlet 关着的时候，代理依然会列出浏览器工具，但一调用就报错；卸载应用之后，配置里还会留下一个指向不存在命令的残留项。

## 各代理支持哪些单次会话传入方式

**Claude Code** 支持 `--mcp-config <file>`。Yardlet 会为每个会话生成一个临时文件，里面写明 MCP 服务及该会话专属的环境变量令牌：

```json claude-<session>.json
{
  "mcpServers": {
    "yardlet": {
      "type": "stdio",
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      }
    }
  }
}
```

直接传 JSON 字符串参数也能工作，但那样令牌会暴露在进程列表里。因此这个文件被放在本次 Yardlet 运行临时目录下的私有文件夹中，仅当前用户可读。Yardlet 退出时会自动清理；如果发生崩溃留下残留，下次启动也会清掉。此外 `--mcp-config` 放在参数列表末尾，因为它可以接收多个值，放最后能避免后面的参数被误读为配置文件。我也没有传 `--strict-mcp-config`，因为那样会屏蔽掉用户自己注册的 MCP 服务。用户自己的服务会和 Yardlet 的服务一起加载，只有一个例外：如果某个 Yardlet 连接器对应的服务地址与用户自己在 Claude 里配的 MCP 服务重复，就会通过 `--settings` 在当前进程中屏蔽掉那个重复项，以免代理看到两套相同的服务。这个 `--settings` 同样只是启动参数。

**Codex** 以 App Server 方式运行，`thread/start`、`thread/resume` 和 `thread/fork` 都可以为当前线程传入 `config` 对象：

```json config in thread/start
{
  "mcp_servers": {
    "yardlet": {
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      },
      "tool_timeout_sec": 1800
    }
  }
}
```

Codex 会把它合并到用户原有配置之上。我在临时主目录的 `config.toml` 里放了一个自建服务来验证：`mcpServerStatus/list` 显示两个服务都正常连上了。这里专门加了超时配置，是因为浏览器工具等待页面加载的时间有时会超过 Codex 的默认超时。

**ACP 代理**（OpenCode、Kimi Code、Grok Build、Hermes）在 `session/new` 和 `session/load` 中接收 `mcpServers` 字段。ACP 协议规定所有实现都必须支持 stdio 类型的服务。在临时主目录里实测 OpenCode 时，它确实按该字段拉起了服务并请求了工具列表。

**Cursor Agent、Antigravity CLI、Pi 和 Muse Code** 则没有这类接口。Yardlet 对接它们所用的协议里，不提供按会话传入 MCP 服务的字段，它们只加载自己配置文件里的服务。所以在 Yardlet 里运行这些代理时，不会附带 Yardlet 的工具。比起改动它们的配置文件，我宁可让这些任务不带这些工具。

## Antigravity 差点成了，但留下了记录

Antigravity 当时差一点就能行。它的 CLI 会从 `--add-dir` 传入的任意目录里加载 `.agents/mcp_config.json`，Yardlet 传一个自己的目录进去，服务确实加载成功了。但随后我检查了 CLI 落盘的数据：它把这个目录记进了会话的 `workspace_uris` 里。当你到终端里继续这个会话时，它会把这个目录重新带出来，并再次尝试加载 Yardlet 的服务。也就是说，在 Yardlet 之外恢复会话时，CLI 依然会试图去连 Yardlet 的 MCP 服务。当天我就把这段改动回滚了，没有带进任何发布版。

从那之后，我评判的标准不再是“服务能不能加载起来”，而是“代理会不会把这件事写进磁盘”。前面提到的那三类方式，都不会在代理自己的任何文件里留下这个服务。它们的对话记录只保存代理调用过的工具记录，和任何普通工具调用一样；在 Yardlet 之外恢复会话时，只不过不再拥有这些工具而已。

## 把令牌锁定在对应会话内

`yardlet-mcp` 本身逻辑很薄。它向正在运行的 Yardlet 应用查询当前任务的工具列表，再把每次调用通过本地 Socket 转发给应用，由应用去操作浏览器和连接器。每个会话在服务端环境变量里都会分到一个随机生成的 256 位令牌。只有当令牌与任务 ID 匹配，且建立连接的进程确实归属于 Yardlet 为该任务拉起的代理进程树时（对应任务的 Claude Code 进程、Yardlet 启动的 Codex App Server，或 ACP 代理场景下的 Yardlet 自身），应用才会执行调用。同用户的其他进程即便从环境变量里读到了令牌，也无法从别处发起调用。审批权则完全留在代理那边——沿用 Claude 的权限卡片或 Codex 的审批策略，Yardlet 不会再弹第二次确认。

## 卸载后会剩下什么

各代理的配置文件里什么都不会剩。Yardlet 自己的文件都列在 README 里：`~/.yardlet`（任务与草稿）、`~/Library/Application Support/Yardlet`（浏览器配置文件）、它的日志与缓存，以及钥匙串里为连接器保存的、名称以 Yardlet 开头的条目。如果之前开启过“合盖时保持任务运行”，记得在删除应用前先关掉，因为应用删掉后 macOS 仍会保留它的后台登录项。
