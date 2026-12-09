---
title: "什么是“Code Mode”？10 款编程代理 CLI 中的直接工具调用与沙盒脚本对比"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
updated: 2026-12-09
keywords: "什么是 code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, 直接工具调用, 编程代理 CLI, ToolSearch, Codex, OpenCode, token 效率, Yardlet"
description: "Anthropic 在 Claude Code（v2.1.323）中加入了实验性 Code Mode，而 Codex、OpenCode 和 Pi 早已默认内置。本文拆解 Code Mode 的本质、10 款编程代理 CLI 如何加载 MCP 工具，以及 Yardlet 在生产环境中 4,459 次运行的实测数据。"
---

11 月中旬，Anthropic 在 Claude Code 中加入了实验性的 **Code Mode**（`v2.1.323`，通过 `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1` 开启），让模型可以写一段 JavaScript 一次性串联多个工具调用，而不必一轮一轮逐个触发。与此同时，Codex、OpenCode 和 Pi 早已默认内置了各自的实现。

那么，Code Mode 到底*是*什么？当编程代理通过 MCP 与外部工具（浏览器、邮件、Slack、问题追踪器、数据库）交互时，如今调用工具并读回结果的方式分化成了两条根本不同的路线：**Direct Tool Calling（直接工具调用）**与 **Code Mode**。

讨论这两种模式时，大家往往围绕同一个表面问题展开：几百个工具 Schema 在第一轮就把上下文窗口塞满了。但只要检查当下 10 款编程代理 CLI 实际加载 MCP 工具的方式，再结合生产环境中 4,459 次沙盒脚本运行的实测数据，就会发现事实并非如此。大多数现代 CLI 早就解决了第一轮 Schema 膨胀问题。两种模式真正的分水岭，在于**中间工具结果存放在哪里，以及多步读取如何穿过上下文窗口**。

```diagram tool-calling-modes
Direct Tool Calling（每轮调用一次，原始文本直接进入 LLM 上下文）
  Model -> callTool(A) -> [完整原始文本进入上下文] -> Model -> callTool(B) -> [原始结果进入上下文] -> 回答

Code Mode（在沙盒内执行多次调用，提炼后的 JSON 进入 LLM 上下文）
  Model -> run_script(JS) -> [Sandbox: callTool(A) -> filter -> callTool(B) -> distill] -> [中位数 534 B JSON 进入上下文] -> 回答
```

## Direct Tool Calling 与 Code Mode 一览

| 维度 | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **执行循环** | 模型每轮发出一个结构化工具调用；宿主执行后将原始结果直接返回到上下文 | 模型编写简短脚本；沙盒串联多次 `callTool()` 调用，只返回一个提炼后的 JSON 值 |
| **中间数据存放位置** | 留在 LLM 上下文窗口内（后续每一轮都会被重复读取） | 留在沙盒内存中（脚本返回后立即释放） |
| **Schema 加载方式** | 要么第一轮全量加载（eager），要么通过 `ToolSearch` / `tool_load` 延迟加载（deferred） | 用两个紧凑的元工具（`search` + `run_script`）替代几百个 Schema |
| **审批粒度** | 宿主 CLI 原生支持按工具审批 | 必须在工具代理层（broker）按*内部*调用逐个审批；外层包装工具的审批粒度过粗 |
| **图片与 UI 渲染工具** | 原生支持（截图、建议芯片、内联组件可直接渲染） | 不太适配（脚本返回提炼后的 JSON，并把内部调用折叠成单条记录） |
| **最适用场景** | 单次操作、需要明确确认的外部写入、截图、UI 渲染工具 | 多步读取-过滤-再读取链路、噪声较大的快照、跨服务聚合 |

在 **Direct Tool Calling** 内部，客户端又进一步分为 **eager loading（全量即时加载）**（第一轮注入所有 MCP 工具 Schema）和 **deferred loading（延迟加载）**（将 Schema 放在按需搜索工具后面，直到模型请求时才加载）。

## 10 款编程代理 Harness 实际如何处理 MCP 工具

在决定 MCP 服务器或工作区是否需要加上 Code Mode 之前，先看清各家 CLI 本身已经做了什么会更有帮助。截至 2026 年 11 月下旬，排查 10 款编程代理 Harness 的源码、已安装二进制文件和官方文档后发现，**10 款中有 8 款已经默认避免全量加载 MCP Schema**，整体分为三类：

| Harness | 默认 MCP 模式 | 其他支持方式 | 关键细节 / 限制 |
| --- | --- | --- | --- |
| **Codex** | **原生 Code Mode** + 延迟加载（`tool_search`） | 在自带的 `exec` 运行时内直接调用 MCP | 本身已原生串联工具调用；再套一层外部 Code Mode 会形成嵌套 |
| **OpenCode** (2.4.1) | **原生 Code Mode**（`execute` + 约 2k token 目录） | 可在用户配置中按服务器设置 `codemode: false` 直接暴露 | 目录溢出时回退到全局 `search(...)`；无法通过 ACP 传递 `codemode: false` |
| **Pi** (1.6.1) | **原生 Code Mode**（`searchTools()`） | 可通过配置或扩展切换 `deferred`（`tool_search`）与直接模式 | 默认情况下每个 MCP 服务器仅向系统提示词增加一行 |
| **Claude Code** | **延迟直接调用**（`ToolSearch`） | 实验性本地 Code Mode（`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`，`v2.1.323+`，仅限交互式终端）；`anthropic/alwaysLoad: true`；外部 MCP Code Mode 服务器 | 本地 Code Mode 默认关闭；在标准/SDK 会话中，仅标记 `alwaysLoad` 的工具会在第一轮加载完整 Schema |
| **Grok Build** (1.0.92) | **延迟直接调用**（`search_tool` / `use_tool`） | 本地模式下始终开启；注入服务器 `instructions` 摘要 | BM25 前 5 名 Schema 搜索；不支持 `alwaysLoad` 元数据标记 |
| **Hermes** (0.21.2) | **延迟直接调用**（`tool_search: auto`） | 可在 `config.yaml` 中关闭（回退为全量加载） | 延迟索引上限取 4,000 token 或上下文 5% 中的较小值 |
| **Kiro CLI** (3.6.1, V3) | **延迟直接调用**（`tool_load` / `tool_call`） | 可在用户配置中通过 `toolSearch.neverDefer` 固定特定工具 | 默认按需加载 MCP 工具 Schema；不读取 `_meta` 中的 `alwaysLoad` |
| **Cursor Agent** | **延迟直接调用**（`get_mcp_tools` / `call_mcp_tool`） | 配置文件 MCP（`mcp.json`）与 ACP `session/new` | 将工具 Schema JSON 文件写入项目的 MCP 目录 |
| **Antigravity CLI** (1.5.17) | **配置文件按需延迟；ACP `session/new` 全量加载** | `mcp_config.json` 服务器支持 `call_mcp_tool` 延迟加载与 `antigravity/alwaysLoad` | ACP 服务器被强制全量加载，且与技能、子代理共享 20,000 token 的 `customization-token-budget`；超限时静默优先丢弃*体积最大*的条目 |
| **Kimi Code** (0.36.0) | **全量直接调用（Eager Direct）** | 可选实验特性 `tool-select`（`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`） | 除非同时开启实验开关且提供方支持，否则每轮都会发送全部 MCP 工具 Schema |

Antigravity ACP 的这个细节很容易被忽略，直到把线上会话直接弄坏。因为那份 20,000 token 的共享预算同时覆盖技能、工作流、子代理和 MCP 服务器，而截断逻辑优先删掉体积最大的条目，我们曾仅仅给参数描述增加了几百字节，就把核心工具顶出了剩余预算，结果最大的 12 个工具（`create_task`、`create_scheduled_task`、`spawn_task`、`run_agent`、`browser_snapshot`、`list_tasks` 以及另外 6 个）在没有任何报错的情况下被静默丢弃。

> **12 月 9 日更新：** 上表中仅有的两个例外此后均已改为默认延迟加载。从 **Antigravity CLI 1.5.26** 起，通过 ACP `session/new` 传入的 MCP 服务器也默认经由 `call_mcp_tool` 按需加载，确需全量加载的服务器可通过 `_meta.antigravity.eagerMcpServers` 显式声明。**Kimi Code CLI 2.9.0**（12 月 3 日发布）同样将 MCP 工具改为默认按需加载（[Kimi Code CLI 更新日志](https://www.kimi.com/code/docs/en/kimi-code-cli/changelog)）。目前表中全部 10 款 CLI 在默认配置下均采用延迟加载或原生 Code Mode。

## Yardlet 的 MCP Code Mode 与 9 天实测结果

在 [Yardlet](https://github.com/zzunkie/yardlet)（一款免费、开源的原生 Mac 应用，用于并排运行这些 CLI）中，一个工作区可以同时挂载本地与远程 MCP 服务，以及 Yardlet 自带的浏览器、会话和定时调度工具。由于 Anthropic 的实验性 Code Mode 仅限于交互式终端会话，无法在 `stream-json` 或桌面封装会话中运行，而 Antigravity CLI 和 Kimi Code 等 Harness 又完全没有原生 Code Mode，我们在 MCP 服务器层实现了 Code Mode（`CodeModeToolCatalog.swift` 和 `CodeModeRunner.swift`）：

- **`search_yardlet_tools`：** 返回结构化 JSON（`{count, groups, tools}`）；当匹配工具不超过 10 个时直接附带完整 `inputSchema`，否则返回紧凑的单行摘要。
- **`run_yardlet_script`：** 在隔离的 macOS `JavaScriptCore` 沙盒中执行模型编写的 JavaScript，提供同步的 `callTool(name, args)` 桥接，不开放文件系统或网络 API，限制单次最多调用 20 次，默认超时 30 秒（上限 60 秒）。

启用 Code Mode 后，`tools/list` 中的连接器工具会被这两个元工具替换，而 Yardlet 的核心工具仍直接列在列表中（同时 `callTool()` 既可以调用核心工具，也可以调用连接器工具）。

### 第一轮提示词 Token：`tools/list` 缩减 90%，首轮节省几乎为 0%

接入 9 项服务（Gmail、Calendar、Drive/Docs/Sheets/Slides、Mail、Slack、Linear、Notion、GitHub 和 Stripe），共计 280 个连接器工具加 58 个核心工具。开启 Code Mode 后，`tools/list` 从 **644.3 KB**（约 160k 到 184k token）骤降至 **65.3 KB**，降幅达到 **89.9%**。

但当我们对比开启 Code Mode 前后的配对会话（通过 `realpath` 对符号链接记录路径去重），实际第一轮输入 token 几乎没有变化：

| Harness | `tools/list` 体积（9 项服务） | 第一轮输入 token 中位数（OFF -> ON） | 原因 |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482（-2.2%，cache create 34,825 -> 32,579） | 原生 `ToolSearch` 早已扣留了 338 个 Schema 中的 336 个；Code Mode 只裁掉了延迟名称列表 |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220（节省 0%） | 本身已在运行原生 code mode 并延迟加载 MCP Schema |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | 无 Schema 缩减 | 连接器在该处早已折叠在 2 工具网关之后 |

这与上面的 10 款 CLI 排查结果完全吻合：只要宿主 CLI 本身已经延迟加载 Schema，Code Mode 就不会在第一轮带来大幅 token 节省。

### 对话中途的收益：4,459 次运行，文本载荷缩小 2.6 到 3.9 倍

真正的收益出现在对话*中途*，而不是第一轮。统计我 Mac Studio 上连续 9 天的生产记录（11 月 24 日 19:35 KST 至 12 月 3 日，按 `realpath` 和 `tool_use.id` 去重），Code Mode 共记录了 **4,459 次沙盒脚本运行**：

| Harness（11 月 24 日至 12 月 3 日） | `run_yardlet_script` 调用次数 | `search_yardlet_tools` 调用次数 | 使用 Code Mode 的会话数 |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

细看 Claude Code 的运行数据（截至 12 月 3 日结束共 3,555 次主会话运行）：

- **60.0%（3,548 次中的 2,130 次）** 在单轮内串联了两次及以上的 `callTool()` 调用或执行了循环（静态内部调用总计 `6,577` 次；从脚本返回值解析运行时 `toolCalls` 计数，实际内部调用达到 **9,756 次**，平均 **每次脚本 2.74 次**，其中 27.8% 包含循环）。
- **错误率为 2.4%**（3,555 条工具结果中有 86 条出错）。
- **按同工具逐一匹配对比，文本载荷下降 61.7% 到 74.4%（缩小 2.6 到 3.9 倍）：** `run_yardlet_script` 累计返回 **6.56 MB**（均值 **1,844 B**，中位数 **534 B**）。若将这 9,756 次运行时内部调用逐一替换为同一工具的实测纯文本返回大小（剔除 Code Mode 无法返回的 base64 截图），写入上下文的体积将达到 **17.1 MB**（按各工具中位数）至 **25.6 MB**（按各工具均值）。

剔除截图对这组对比至关重要。同一时间窗口内共有 58,774 次直接 `mcp__yardlet__*` 调用，其中原始返回字节的 95.2% 来自 base64 截图图片（`browser_screenshot`、`browser_batch`、`simulator_screenshot`）。仅看纯文本直接调用，中位数是 145 B，均值是 690 B（4.8 倍）：点击和短暂等待只返回极简确认，而真正拉高上下文增长的是 `list_tasks`（均值 12.8 KB）、`read_task`（9.7 KB）、`wait_tasks`（6.3 KB）和 `browser_snapshot`（1.3 到 5.3 KB）等重度读取工具。

**对整场会话 token 成本的实际影响：** 结合还原出的节省轮次（减少 3,602 到 6,214 轮）以及上下文压缩前省下的后续重复读取，再扣掉 443 轮独立的 `search_yardlet_tools` 查询开销（抵消总节省的 10% 到 15%），可以看到整体收益高度取决于工作负载构成：

- 在所有调用过 `run_yardlet_script` 的 **137 场 Claude Code 会话**中（累计 `126,424` 轮，其中日常编码与协作占 97.2%），整场会话的净成本节省为 **2.1% 到 3.8%**（按标准 0.1 倍缓存读取定价为 `2.6% 到 4.5%`）。
- 在 **MCP 与浏览器重度会话**中（`run_yardlet_script` 占比达到 15% 及以上的 18 场会话），整场会话净节省升至 **26.6% 到 33.1%**（单会话中位数 **14.7% 到 24.2%**）。
- 这与我们最干净的定时重复任务前后对比完全一致（相同提示词与模型，11 月 24 日前 `n=10` 对比之后 `n=34`）：单次运行轮数下降 **20.0% 到 24.3%**（中位数从 5 降到 4），单次运行上下文增长下降 **26.8% 到 33.2%**，归一化到相同起始上下文后的热会话成本下降 **21.1% 到 23.3%**。

需要说明的是，这些整场会话估算来自单台开发机 Mac Studio 上的生产日志重建与定期任务自然前后对比，而非受控的 A/B 基准测试。

更有意思的是，Claude Code 在 `run_yardlet_script` 里主动选择调用了*哪些*工具：

| `run_yardlet_script` 内的工具前缀 | 静态 `callTool()` 调用次数（Claude Code，9 天） |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*`（任务、项目、定时计划） | **662** |
| `send_*`（跨任务消息） | **466** |
| `read_*`（任务、终端） | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | 合计 **280** |

我们最初引入 Code Mode 是为了隐藏连接器的 Schema。然而，尽管所有浏览器工具始终直接暴露在 `tools/list` 上，**将近一半的脚本内部调用竟然都是 `browser_*` 工具**。当模型同时拥有两种选择时，它会自发把噪声较大的快照检查和多标签页读取放进 JavaScript 里处理，把简单的单次操作留在直接调用上。

同一 9 天里，Codex 调用 `run_yardlet_script` 的次数为 **0**，印证了在自带原生 code mode 的 Harness 里再套一层 MCP Code Mode 包装毫无增益。

## Code Mode 的三个结构性边界

在生产环境交付 Code Mode，也暴露出三个 Direct Tool Calling 不会遇到的限制：

1. **权限审批必须下沉到代理层，并细化到每一次内部调用。** 在 Direct Tool Calling 下，宿主 CLI 能区分 `gmail_read_thread` 和 `gmail_send_message` 并分别弹窗确认。但在 Code Mode 下，宿主只能看到 `run_yardlet_script`。一旦用户对只读脚本授予了会话级放行，外层 CLI 就再也分不清后续是只读还是外部写入。在 Yardlet 中，每一次内部 `callTool()` 都会经过代理层自带的授权检查：只读服务每个任务询问一次；所有外部写入、日程修改和凭据填充每次调用都必须确认（不提供会话级一揽子放行）；而 `Plan` / `:read-only` 任务即便在脚本内部也会硬性拒绝任何修改状态的内部调用。
2. **双重延迟加载会白白烧掉轮次。** 最初，`search_yardlet_tools` 和 `run_yardlet_script` 没有标记 `alwaysLoad: true`，分类搜索返回的也是纯文本。结果 Claude Code 光是为了找到搜索工具就要多花一轮 `ToolSearch`，而原本期待 JSON 的脚本拿到的是 `{text: "..."}`。把两个元工具都标上 `alwaysLoad: true`，并改为返回结构化 JSON（匹配不超过 10 个工具时直接内联 `inputSchema`）后，这多出来的一跳就消失了。
3. **图片与 UI 渲染工具必须保持直接调用。** 把输出提炼为 JSON 的脚本桥接会剥离二进制图片（截图），也会把单次调用隐藏在一条 `run_script` 记录之下。凡是直接调用时需要在对话流里绘制 UI 的工具，例如任务建议芯片（`spawn_task`）和内联 HTML 组件（`show_widget`），在脚本内部都无法渲染。Yardlet 会把它们从 `search_yardlet_tools` 中排除，并在 `callTool()` 内直接拒绝，确保模型通过直接调用来触发它们。

## 如何在两者之间取舍

这两种模式谁也替代不了谁：

| 场景 | 更合适的模式 |
| --- | --- |
| 单次操作、需要明确确认的外部写入、截图或 UI 渲染工具 | **Direct Tool Calling** |
| 面向高噪声快照、日志、邮件或 Slack 线程的多步读取-过滤-再读取链路 | **Code Mode** |
| 宿主 CLI 已有原生 code mode（Codex、OpenCode、Pi） | **直接 / 原生模式**（不要嵌套包装） |
| 宿主 CLI 会全量加载 MCP Schema（Antigravity ACP、Kimi Code），或在延迟加载 CLI 上接入了 30+ 个连接器工具 | **Code Mode**（配合代理层按内部调用审批） |

正因如此，Yardlet 的 `Settings > General > Tasks > MCP Code Mode`（`CodeModePreference`）默认设为 **`Auto`**，而不是全局开关：对 Codex 和 Pi 为 **Off**，对 Claude Code 在连接器工具达到 30+ 个时变为 **On**，对 Antigravity 及其他 Harness 则从第一个连接器起就保持 **On**。相关实现已在 [Yardlet](https://github.com/zzunkie/yardlet)（[yardlet.app](https://yardlet.app)）开源。
