---
title: "ACP vs. MCP vs. 原生协议：10 款编程代理 CLI 如何与编辑器和桌面应用通信"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, 编程代理 CLI 协议, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, MCP 按会话注入, Yardlet"
description: "大多数对比文章只停在“MCP 接工具、ACP 接编辑器”。实地排查 10 款编程代理 CLI 后可以看到，底层通信分成了 4 套协议家族，同为 ACP 的实现也在 MCP 注入和权限上各有分歧。本文梳理实际差异，并总结不改动用户配置文件的会话级工具挂载方案。"
---

大多数比较 **ACP（Agent Client Protocol）** 与 **MCP（Model Context Protocol）** 的文章，画完一张干净的分层图就结束了：MCP 负责把代理接到外部工具和数据源，ACP 负责把代码编辑器或桌面应用接到代理本身。

这套划分在纸面上很清楚。但真要在同一个原生桌面应用里接入 10 款编程代理 CLI，还不去修改任何一款 CLI 的用户配置文件，实际协议格局远没有那么整齐。10 款里只有 6 款支持 ACP，用得最多的两款（**Claude Code** 和 **Codex**）跑的都是各自的 JSON 协议；即便在支持 ACP 的 6 款之间，按会话注入 MCP、延迟加载工具、权限审批和计划更新的做法也差得足够大，照着规范写一个通用客户端很快就会碰壁。

```diagram protocol-layers
Desktop App / Editor (UI, approvals, session list, worktrees)
  |
  |-- Host-to-Agent Protocol (4 wire families in production)
  |     1. ACP (JSON-RPC/stdio): OpenCode, Antigravity, Kimi, Grok, Hermes, Kiro
  |     2. Codex App Server (JSON-RPC/stdio): codex app-server --stdio
  |     3. Stream-JSON NDJSON: Claude Code, Cursor Agent (--print)
  |     4. Pi RPC (JSON-RPC/stdio): pi --mode rpc
  |
  v
Coding Agent CLI (owns model loop, sign-in, local session store)
  |
  |-- Agent-to-Tool Protocol: MCP (stdio / HTTP / 2026-07-28 stateless)
  v
External & Local Tools (browsers, GitHub, Slack, Google Workspace, databases)
```

## 结构化协议为什么取代了终端抓取

早期的多代理工作区会在伪终端（PTY）里拉起各个 CLI，再去解析 ANSI 屏幕输出。包一层 PTY 做原型很快，但只要宿主应用想渲染原生 diff 视图、结构化审批卡片、单轮 token 用量或任务清单进度，这套办法立刻失灵。每款 CLI 隔三岔五就会调整终端排版，PTY 字符流也无法把工具参数、权限选项和模型回复文本干净地拆开。

结构化 stdio 协议把这层边界立住了。宿主应用带上机器可读参数启动用户本地装好的 CLI 二进制文件，通过 `stdin` 和 `stdout` 收发 JSON 帧，`stderr` 留给诊断日志。代理继续自己管登录态、模型循环和本地会话存储，宿主应用则直接拿到带类型的事件流，涵盖文本增量、工具调用、权限请求和计划步骤。

## 10 款编程代理 CLI 与宿主的实际通信方式

在开发 [Yardlet](https://github.com/zzunkie/yardlet) 时，截至 2026 年 12 月初，我们对照排查了 10 款编程代理 CLI 的本地二进制文件、源码和生产适配器。现实里并没有统一成单一标准，而是分成了 4 套通信协议家族：

| CLI（2026 年 12 月核验） | 启动命令 | 通信协议 | 按会话注入 MCP（不改配置文件） | 按会话传入系统指令 | 计划 / 清单通信事件 |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | 自定义 JSON-RPC (`app-server`) | `thread/start`、`resume`、`fork` 中的 thread `config` (`mcp_servers`) | thread 的 instructions 字段 | `tools.update_plan`（`0.152.0` 起默认关闭） |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | 自定义 NDJSON (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | 原生 `TaskCreate` 工具调用 |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `session/new` 和 `session/load` 的 `mcpServers` (`stdio`, `http`) | 不写文件则不支持 | 标准 ACP `plan` 更新 |
| **Antigravity CLI** (`1.5.25`) | `agy acp`（`1.4.11+` 起支持） | ACP (JSON-RPC / stdio) | `session/new` 和 `session/load` 的 `mcpServers` | `systemPrompt.append` | `update_steps` 工具调用（非 ACP `plan`） |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | 临时 `session/new` 的 `mcpServers`（`session/fork` 会忽略） | 不写文件则不支持 | 标准 ACP `plan` 更新 |
| **Grok Build** (`1.0.104`) | `grok agent stdio`（另有 `serve` / `headless` / `leader`） | ACP (JSON-RPC / stdio) | `session/new` 和 `session/load` 的 `mcpServers`；按进程传 `--plugin-dir` | `_meta.rules` (ACP) / `--rules` | 标准 ACP `plan` 更新 |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `session/new`、`load`、`resume` 的 `mcpServers`（会话级作用域） | 不写文件则不支持 | 标准 ACP `plan` 更新 |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `session/new` 和 `session/load` 的 `mcpServers` | 不写文件则不支持 | 标准 ACP `plan` 更新 |
| **Pi** (`1.6.1`) | `pi --mode rpc` | 自定义 JSON-RPC (`--mode rpc`) | `pi -e <private.cjs>` 调用 `pi.registerMcpServer()` | `--append-system-prompt` | 扩展 / 工具事件 |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json`（另有隐藏命令 `agent acp`） | 自定义 NDJSON (`stream-json`) + 隐藏 ACP 子命令 | `--print` 模式不支持（`agent acp` 接受 `mcpServers`） | `--print` 模式不支持 | 工具流事件 |

这张表里有两点很直观。第一，哪怕消息结构各自不同，**基于 stdio 的 JSON-RPC 已经拿下了传输层**。第二，**按会话传入系统指令依然很少见**：10 款里只有 5 款允许宿主临时附加系统指令，而不必往代码仓库或用户主目录里写文件。

## ACP 实战中的具体分歧

ACP 定义了一套干净的核心生命周期（`initialize`、`session/new`、`session/load`、`session/prompt`、`session/cancel`、`session/request_permission`），并要求 `mcpServers` 支持 stdio MCP 服务器。把 6 款 ACP CLI 放在一起跑之后，有 5 处实际差异是光看规范发现不了的。

### 1. OpenCode 按目录而不是按会话隔离 ACP MCP 服务器

ACP 把 `mcpServers` 放进 `session/new`，字面意思像是会话级隔离。但在 OpenCode `2.4.1` 中，`sessions.ts` 通过 `mcp.add({ server, location: { directory: cwd }, config })` 注册这些服务器，把覆盖项存在按目录划分、以服务器名为键的 map 里（`overrides.set(name, config)`）。

如果桌面宿主在同一个仓库里只起一个共享的 `opencode acp` 进程跑两个任务，第二个任务的 `session/new` 会直接覆盖掉第一个任务的 `yardlet` MCP 配置和任务 token，且不会报错。由于 OpenCode 的工具列表同样按目录共享，哪怕给每个任务换不同的服务器名，同目录的兄弟会话依然能互相看到对方的工具。宿主侧唯一靠谱的办法，是给同一工作区里并发运行的每个任务单独起一个 `opencode acp` 进程。传输类型也要留意：OpenCode 的 ACP 服务只接受 `stdio` 和 `http`，请求里只要带了 `sse` 条目，整条请求都会被拒。

### 2. Antigravity ACP 绕过了 MCP 延迟加载，并受 20k 共享 token 预算限制

Antigravity CLI（`1.5.17`）对写在 `~/.gemini/config/mcp_config.json` 里的服务器启用了延迟加载（`call_mcp_tool`）。一旦服务器改走 ACP `session/new` 传入，延迟加载就不会触发，所有工具 Schema 在第一轮全部立刻加载。

这款 CLI 还对 skills、workflows、subagents 以及全部 MCP 服务器共用同一个 `customization-token-budget`（默认 20,000 token）。声明总量一旦超限，截断逻辑会优先丢掉体积最大的条目。我们曾只给工具描述多加了几百字节，52 个工具就把剩余预算撑爆了，体积最大的 12 个工具（`create_task`、`spawn_task`、`run_agent`、`browser_snapshot` 及另外 8 个）直接被丢掉，界面上没有任何报错。后来把核心工具收拢成一个 5 工具网关（约 1.2k token），不动 `~/.gemini/config/mcp_config.json` 就跨过了这道硬上限。

### 3. Kimi Code 在 `session/fork` 时丢弃 `mcpServers`，且默认全量加载 Schema

Kimi Code（`0.36.0`）对 ACP `mcpServers` 的实现很干净，按会话临时挂载，不写磁盘。但旁边紧挨着两个坑：`session/fork` 会完全忽略 `mcpServers`（分叉出来的会话如果不从别的路径重新挂回去，宿主注入的工具就全没了）；延迟加载（`tool-select`）躲在实验开关后面，默认关闭。直接把 50 到 60 个扁平 MCP 工具塞给 Kimi，每次请求都要多背大约 12k 到 16k token。

### 4. 后台轮次与免审批模式打破了单进程 ACP 假设

在 `agy acp` 里，`session/request_permission` 只在 `session/prompt` 请求活跃期间推送，两次用户提问之间触发的自主轮次（例如后台任务唤醒或子代理回调）压根不会走 ACP 流。为了让时间线实时更新，我们的适配器不得不在两轮 prompt 之间持续读取 Antigravity 本地会话存储的新增写入。权限模式也同理：一个会话开 Bypass 免审批、另一个会话需要弹窗确认时，因为权限姿态在进程启动时就绑死了，必须分成两条 ACP 进程通道运行（`agy acp` 与 `agy acp --dangerously-skip-permissions`）。

### 5. ACP 还没有多根目录工作区字段

如今在 monorepo 或跨仓库任务里，单个任务经常要同时挂两三个目录。Claude Code、Cursor CLI（`agent`）和顶层 Grok Build 都支持 `--add-dir`，Codex 也接受多个根目录。ACP 的 `session/new` 至今只接收单个 `cwd` 路径，没有标准的附加工作区字段，跑多目录任务只能退回到显式路径引用或宿主侧附加指令。

## 不修改用户配置文件如何挂载 MCP 工具

很多桌面套壳图省事，直接把自己的 MCP 服务器配置写进 `~/.claude.json`、`~/.codex/config.toml` 或 `~/.cursor/mcp.json`。这么做很快会出问题：用户在应用外面单独跑 CLI 时行为会被改乱，卸载应用后会留下脏配置，所有任务还被迫共用同一个静态 token。

横跨这 10 款 CLI，有 4 种零修改的会话级注入方案跑得稳。

### Claude Code（`--mcp-config <file>`）

不要把原始 JSON 直接塞进命令行参数，否则 `ps` 一查就会暴露 token。应把 stdio 服务器条目和每任务独立的 token 写进仅当前用户可读（`0600`）的临时 JSON 文件。如果宿主连接器需要临时顶替某个重复的远程 MCP 服务器，可以配合 `--settings`（`deniedMcpServers`）只在当前进程内屏蔽原项。

### Codex（按 thread 传 `config`）

在 `thread/start`、`thread/resume` 和 `thread/fork` 中传入 `mcp_servers`，同时设好 `tool_timeout_sec`（Codex 默认超时太短，扛不住慢速浏览器操作或跨任务等待）。Codex `0.174.0` 有个细节：thread 的 `config` 会覆盖 `~/.codex/config.toml`。当我们要恢复 `tools.update_plan.enabled = true`（Codex 从 `0.152.0` 起默认关掉了它）时，必须先读 `~/.codex/config.toml`，只在用户没有明确写 `enabled = false` 的情况下才打开。

### ACP（`session/new` 与 `session/load` 的 `mcpServers`）

直接在 JSON-RPC 参数里传 stdio 启动描述，把 token 放在进程环境变量中，全程不落盘。

### Pi（`pi -e <file.cjs>`）

Pi 的 RPC 模式没有 `mcpServers` 参数，宿主可以临时生成一个极简扩展文件，在里面调用 `pi.registerMcpServer(name, config)`。文件名务必用 `.cjs`（CommonJS）结尾。我们测过 ES module 扩展，Pi 的 `jiti` 加载器会把包含任务 token 的转译副本写进共享的 `$TMPDIR/jiti` 缓存目录；换成 CommonJS 后直接加载，不会留下缓存副本。

Cursor CLI（`agent`，原 `cursor-agent`，`2026.11.22`）在 `--print --output-format stream-json` 模式下是个特例：既没有会话级 MCP 参数，`--plugin-dir` 路径在 print 模式下也会被一个恒拒绝的判定器拦住。想在 Cursor CLI 里按会话挂工具，只能切到 `agent acp`（顶层 `agent --help` 的 `Commands:` 里没列出来，但运行 `agent acp --help` 可以确认它会启动 ACP 服务），不过这个模式仍会在 `~/.cursor/projects/` 下写入工具 Schema JSON 文件。

## 审批与计划：最容易透出协议接缝的两个层面

即便传输层和 MCP 注入都打通了，有两个交互功能还是会立刻把底层协议差异暴露出来。

### 审批

Claude Code（`--permission-prompt-tool stdio`）通过 `stream-json` 发出 `can_use_tool` 控制请求；Codex 的 `app-server` 发送带类型的 JSON-RPC 审批请求（`command`、`fileChange`、`mcpToolCall`）；ACP 则发送带各家自定义选项 ID 的 `session/request_permission`。一旦你引入了包装层 MCP 工具（比如 Code Mode 脚本执行器或单入口网关），坑就出现了：CLI 只能看见最外层的包装工具名，只要给外层工具点了会话级放行，里面实际的写入调用就会顺带绕过审批。宿主必须在 CLI 边界自动放行外层包装工具，然后把细粒度的内部调用审批收进自己的 MCP broker 里执行。

### 清单与计划

宿主应用如果想展示实时任务清单面板，得同时适配 4 种方言：ACP 标准的 `plan` 通知（OpenCode、Kimi、Grok、Hermes、Kiro）、Antigravity 的 `update_steps` 工具调用、Codex 的 `tools.update_plan`（`0.152.0` 起需显式开启），以及 Claude Code 内置的 `TaskCreate`。但清单面板上线后我们才发现，光把协议接通还不够。统计 5 天里 469 个较长的 Claude Code 会话，`TaskCreate` 触发了 **0 次**，`ToolSearch` 却触发了 **745 次**，原因是 56 个扁平的宿主 MCP 工具在延迟工具列表里把 Claude Code 自己的内置工具挤下去了。我们把 MCP 工具面从 52 到 60 个收窄到 5 个（`spawn_task`、`show_widget`、`search_yardlet_tools`、`call_yardlet_tool`、`run_yardlet_script`）后，Claude Code 恢复了对内置工具的发现，同时也把 Antigravity 的全量加载 token 预算压回了安全线以内。

## 给宿主和 CLI 开发者的实操清单

如果你正在开发 **编程代理 CLI**：
- 提供基于 stdio 的 ACP（`<cli> acp`），让 `session/load` 和 `session/fork` 都支持 `mcpServers`，并按 **session ID** 而不是工作目录隔离 `mcpServers`。
- 对 ACP `session/new` 传入的服务器启用与配置文件服务器一致的延迟加载机制。
- 提供临时的会话级系统指令字段与多工作区根目录支持，避免宿主应用去改用户的 `AGENTS.md` 或全局配置。

如果你正在开发 **编辑器插件或桌面宿主**：
- 在宿主内部维护一层轻量的自有协议契约（[Yardlet](https://github.com/zzunkie/yardlet) 将它整理成了 [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)），别让 UI 直接耦合 ACP、`stream-json` 或 `app-server` 的细节差异。
- 只要 CLI 有按会话注入的路径，就不要把宿主的 MCP 服务器写进全局配置；同时把注入的 MCP 工具数量压在个位数，避免挤掉代理自带工具或撞上隐性的全量加载 token 预算。
- 只要包装工具或网关工具代理了多个内部动作，就把写操作审批放在自己的 MCP broker 层。
