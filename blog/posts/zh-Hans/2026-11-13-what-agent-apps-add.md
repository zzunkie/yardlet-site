---
title: "编程代理桌面应用究竟给 Claude Code 和 Codex 加了些什么"
slug: what-agent-apps-add
date: 2026-11-13
kind: 原理解析
description: "同时运行多个代理的应用，必须知道每个代理当前是在干活、等你确认还是已经完成。九款应用分别采用全局 Hook、命令包装器、终端信号或代理原生协议来解决，有的还会往系统提示词里塞入自己的文本。本文整理截至 11 月 13 日各款应用的做法、留在 Mac 上的痕迹，以及静置内存占用。"
---

我开发了 [Yardlet](https://github.com/zzunkie/yardlet)，一款免费开源的 Mac 应用，可以在同一个窗口中并行运行 Claude Code、Codex 等编程代理。也就是说，本文评测的应用里有一款是我自己写的，阅读时请把这一点纳入考量。文中的每一项事实陈述，我都附上了对应应用在固定 commit 下的源码链接或官方文档链接（截至 2026 年 11 月 13 日）；查不到的地方也会直接写明。

只要一个应用同时跑着多个代理，就必须搞清楚每个代理此刻的状态：正在执行、等待你的输入，还是已经做完。Claude Code 和 Codex 原本都是为直接使用而设计的，于是各家桌面应用各自挑了不同的探测手段。而这个选择，直接决定了应用往代理里塞了什么，以及当你不再使用这款应用之后，Mac 上还会留下些什么。

除 Yardlet 之外，本文收录的每一款应用，要么是商业产品，要么隶属于 GitHub 星标超过 10,000 的开源项目。

## 应用如何获知代理的当前状态

**写入代理自身配置的全局 Hook。** Claude Code 和 Codex 都支持在会话关键节点触发注册好的命令：比如轮次结束、代理请求权限或发出通知时。两者都把这作为官方扩展点写入了文档。Claude Code 会从全局 `~/.claude/settings.json`、项目内的 `.claude/settings.json` 以及其他几处读取 Hook（[文档](https://code.claude.com/docs/en/hooks)）；Codex 则从 `~/.codex/hooks.json` 或 `~/.codex/config.toml` 的 `[hooks]` 段读取，并会在运行前请你审查并信任该 Hook（[文档](https://learn.chatgpt.com/docs/hooks)）。注册在这里的 Hook 能精确告知应用轮次何时结束、权限提示何时弹出——即便代理以原生终端界面运行也不受影响，且适用于任何支持 Hook 的代理。代价在于它落盘的位置：写进全局配置的 Hook 会在该代理的每一次会话里执行，包括你关掉桌面应用、自己在 Terminal 里新开的会话；而且把应用拖进废纸篓后，除非有人专门清理，否则它依然会留在那里。Orca 和 Paradev（10 月之前叫 Superset）采用的就是这种方式，两者都在 Hook 里加了判断，确保在自家终端之外立即退出。

**仅限单进程的 Hook。** 终端类应用可以在自己打开的 shell 里，用 shell 函数或排在 `PATH` 最前面的脚本，把自己的 `claude` 和 `codex` 垫在真正的命令前面。包装脚本再把 Hook 只传给这一个进程：Claude Code 通过 `--settings <file>` 接收附加配置（[CLI 参考](https://code.claude.com/docs/en/cli-reference)），Codex 通过 `-c` 传入配置覆盖。cmux 采用的就是这种方案，不会碰你的配置文件。它的代价在于，你敲下去的命令并不是最终原样执行的命令。今年 5 月，cmux 有个版本给每次 `claude` 启动都加上了 `--allow-dangerously-skip-permissions`，好让界面上的按钮能随时切到跳过审批模式。这个参数本身并不会开启跳过审批（Yardlet 也会传它，见下文），但在终端 UI 里它把普通的 `claude` 启动带进了 Claude Code 的危险模式分支，正如[修复 PR](https://github.com/manaflow-ai/cmux/pull/3564) 所描述的那样。发布约一小时后就有用户[提了 issue](https://github.com/manaflow-ai/cmux/issues/3547)，维护者当天就把它移除了。

**来自终端的状态信号。** Claude Code 2.1.295 [新增了](https://github.com/anthropics/claude-code/blob/6e1e44f6433bfa17d198e932bff53373aa229eea/CHANGELOG.md#L1547-L1550) Program Status Protocol，通过一条转义序列（OSC 7501）告诉终端自己正在运行、等待输入还是已经结束；Codex 自 10 月合并的一项改动起也[开始发送这一信号](https://github.com/openai/codex/pull/52725)。读取该信号的终端应用不需要在任何地方安装任何东西。Herdr 应用完全只靠它，cmux 和 Orca 则在 Hook 之外也一并监听它（[cmux](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Sources/Workspace+ProgramStatus.swift#L8-L25)、[Orca](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L1-L14)）。它的局限是只支持较新版本的代理，且携带的信息比 Hook 少：Claude Code 会发状态加一行简短说明（例如待审批的内容），Codex 目前只发状态本身（[Orca 的说明](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L40-L50)）。

**代理自身的协议。** Claude Code 支持以读写 JSON 事件的进程模式运行（`-p --input-format stream-json --output-format stream-json`），Claude Agent SDK 也是这么驱动它的。Codex 提供讲 JSON-RPC 的 [App Server](https://learn.chatgpt.com/docs/app-server)，也是其 VS Code 扩展所用的接口。其他许多代理则支持 [Agent Client Protocol](https://agentclientprotocol.com)（ACP）。用协议驱动代理的应用直接以结构化数据拿到轮次、工具调用和审批请求，既不需要 Hook 也不需要包装器。T3 Code、Paseo、Vibe Kanban 和 Yardlet 都走这条路，Orca 和 Paradev 的对话视图同样如此。代价落在应用这边：应用得自己绘制对话界面而不是直接套用代理的终端 UI，只能支持具备此类协议的代理，而且协议还没暴露出来的能力就只能等上游补上。

## 除了状态探测，还顺带加了什么

知道代理在干什么只是第一步。部分应用还会往系统提示词里拼接自己的文本，好让代理知道自己正跑在这款应用里——比如怎么关联 Pull Request、怎么把任务转交给另一个代理。这确实管用，但也意味着你对话的代理已经不完全是官方应用里的那个代理了。还有的应用会往代理的全局 skills 目录里装技能文件，或者在代理配置里把自己的工作目录标成受信任路径。

## 截至 11 月 13 日的九款应用

下表聚焦 Claude Code 和 Codex，不过其中大多数应用也支持其他代理。

| 应用 | 如何获知代理状态 | 会写入代理自身配置吗 | 会往系统提示词加自家文本吗 | 静置内存[^1] |
|---|---|---|---|---:|
| cmux 0.65.2.2 | 包装器按进程传入 Hook[^2]，以及 OSC 7501 | 默认不写入[^3] | 否[^4] | 193 MiB |
| Conductor | 未公开文档 | 未公开文档[^5] | 是[^6] | 153 MiB |
| Herdr app 0.1.15 | OSC 7501 | 不写入[^7] | 否 | 77 MiB |
| Orca 1.4.257 | 全局配置中的 Hook，以及 OSC 7501 | 写入 Hook、状态栏和信任条目[^8] | 否[^9] | 675 MiB |
| Paradev 2.0.8（原 Superset） | 全局配置中的 Hook | 写入 Hook 和技能[^10] | 否[^11] | 259 MiB |
| Paseo 0.15.4 | Agent SDK 与 App Server 事件 | 若保留引导默认项则写入技能[^12] | 否[^13] | 537 MiB |
| T3 Code 0.1.9 | Agent SDK 与 App Server 事件 | 不写入[^14] | 是，每次会话都加[^15] | 532 MiB |
| Vibe Kanban 0.1.44 | stream-json 与 App Server 事件 | 默认不写入[^16] | 否[^17] | 未测试 |
| Yardlet 0.11.11 | stream-json 与 App Server 事件 | 不写入 | 附带其 MCP 服务说明[^18] | 53 MiB |

[^1]: 首次启动静置内存，取自[我 11 月 9 日和 10 日的实测](/blog/agent-apps-memory-cpu.html)，在同一台 MacBook Pro（M1 Pro，16 GB）上使用当时最新版本测得：cmux 0.65.2、Herdr 0.1.14、Orca 1.4.254、Superset 2.0.6、Paseo 0.15.3、T3 Code 0.1.7 与 Yardlet 0.11.10。Conductor 与 Superset 停在登录界面。详见下文。
[^2]: 在 cmux 的终端里，`claude` 是一个 shell 函数，`codex` 是排在 `PATH` 最前面的 shim（[函数](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/shell-integration/cmux-zsh-integration.zsh#L558-L596)、[shim](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Packages/macOS/CmuxTerminal/Sources/CmuxTerminal/Spawn/TerminalSurfaceAgentCommandShimDefinition.swift#L20-L29)）。Claude 包装器会在 `~/.cmuxterm/claude-settings/` 下生成配置文件并通过 `--settings` 传入（[目录](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L1218-L1234)、[启动](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2434-L2448)）；Codex 包装器通过 `-c` 传入每个 Hook，并附带 `--dangerously-bypass-hook-trust`，它跳过的是 Codex 对这些 Hook 的信任确认，而非命令审批（[源码](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+CodexFireAndForgetHooks.swift#L169-L220)）。在 cmux 外部，这些包装器会直接透传原命令。
[^3]: 只有当你手动执行 `cmux hooks codex install` 时，才会写入 `~/.codex/hooks.json` 并在 `config.toml` 里开启 Hook（[源码](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+AgentHookCatalog.swift#L7-L27)）。除非设置了 `CMUX_COMPUTER_USE_MCP_DISABLED=1`，否则 Claude 和 Codex 启动时还会带上 cmux 的 Computer Use MCP 服务（[Claude](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2394-L2411)、[Codex](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-codex-wrapper#L360-L382)）。在“设置 › Automation”里可以关掉 Claude 和 Codex 集成。
[^4]: 只有 `cmux claude-teams` 命令会追加一段简短说明（[源码](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+ExecutableResolution.swift#L287-L318)）。
[^5]: Conductor 闭源。其文档未说明是否会写入 `~/.claude` 或 `~/.codex`，它自身的配置位于 `~/.conductor/`（[配置参考](https://www.conductor.build/docs/reference/settings/reference)）。它内置了自己打包的 Claude Code 和 Codex，也支持改用你本机安装的版本（[harnesses](https://www.conductor.build/docs/reference/harnesses)）。
[^6]: “Conductor 会注入系统提示词，向代理说明自己正运行在 Conductor 内部”（[FAQ](https://www.conductor.build/docs/faq)）。仓库还可以通过 `prompts.general` 追加自定义提示词。
[^7]: 其核心“不从屏幕文本猜测状态，也不识别代理品牌；不上报状态的程序就没有状态”（[herdr-core](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/README.md#L136-L142)），因此需要 Claude Code 2.1.295 及以上版本。它会在每个终端里设置几个自有环境变量（[源码](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/crates/herdr-core/src/api/run.rs#L211-L249)）。独立的 Herdr TUI 提供了一项可选集成，会添加一个 `SessionStart` Hook，并附带卸载命令（[文档](https://herdr.dev/docs/integrations/)）。
[^8]: 往 `~/.claude/settings.json` 和 `~/.codex/hooks.json` 写入 Hook（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-service.ts#L186-L228)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/reconciliation/codex-real-home-hook-install.ts#L129-L190)）；若用户未配置，则向 Claude 写入 `statusLine`（[源码](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/statusline-install.ts#L15-L39)）；在 `~/.codex/config.toml` 里为自家 Hook 写入信任条目以免 Codex 询问审查（[源码](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/installation/codex-hook-local-install.ts#L120-L134)）；并在 `~/.claude.json` 与 Codex 配置中为其工作区写入目录信任（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/claude-folder-trust-file.ts#L86-L98)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/trust/toml/config-toml-project-trust.ts#L17-L30)）。这些 Hook 在 Orca 外部也会被触发，但会立刻退出（[脚本](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-script.ts#L97-L105)）。关闭“Settings › Agents › Agent status hooks”即可将其移除（[文档](https://orca.dev/docs/agents/hooks-memory)）。
[^9]: 其对话视图保留 Claude Code 原本的系统提示词，也不向 Codex 发送 developer instructions（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/structured/launch/claude-structured-launch-resolution.ts#L79-L87)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/structured/turns/codex-structured-turn-start.ts#L121-L130)）。
[^10]: 每次启动都会向 `~/.claude/settings.json`、`~/.codex/hooks.json` 以及它支持的其他代理配置文件写入 Hook（[初始化](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/main/index.ts#L665-L680)、[Hook](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-claude-codex-opencode.ts#L85-L100)），并将技能写入 `~/.claude/skills/superset/` 与 `~/.agents/`（[源码](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/managed-skills.ts#L9-L35)）。每个 Hook 都会检查 `SUPERSET_HOME_DIR` 环境变量（仅在自家终端内设置），未设置则直接跳过（[保护逻辑](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-common.ts#L37-L43)）；“Settings › Agents”里按代理提供的“Paradev hooks”开关可移除它们（[开关](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/lib/trpc/routers/settings/index.ts#L1296-L1325)）。Claude 的 Hook 原本就有这道保护，但开关以及其他代理缺少的保护是在 8 月补上的，起因是[有用户在普通终端里看到这些 Hook 被触发](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/plans/done/20260729-1500-agent-hooks-guard-and-per-agent-setting.md#L5-L16)。技能在 Plugins 视图中有独立开关。它的 `claude` 和 `codex` 包装器位于 `~/.paradev/bin`，仅在自家 shell 里排在 `PATH` 最前（[源码](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/shell-wrappers.ts#L135-L322)）。
[^11]: 未发现追加系统提示词的代码。在 Paradev 的终端里，有一条 Claude Hook 会拦截会话中的首次 Artifact 发布，并建议改用 Paradev Page（[源码](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/templates/artifact-guard.template.sh#L6-L38)）。
[^12]: 首次引导界面默认全部勾选，点“Continue”会把 Paseo 的技能复制到 `~/.claude/skills` 和 `~/.agents/skills`（[引导](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/app/src/onboarding/internal/orchestration-setup.ts#L33-L43)、[路径](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/orchestration-skills/internal/paths.ts#L17-L24)）。终端代理 Hook 默认关闭，在 Paseo 外部不起作用，关闭开关时会被移除（[默认值](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L681)、[保护逻辑](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/agent-hook-installer.ts#L136-L142)、[移除](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/terminal-agent-hook-setting.ts#L15-L41)）。
[^13]: 其自定义提示词默认为空（[源码](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L522-L524)）；开启语音模式时会附加一段说明。保留引导默认选项时，还会给每个会话挂载 Paseo 自己的 MCP 服务（[源码](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/agent/runtime-mcp-config.ts#L29-L58)）。
[^14]: 全部按会话传入：Claude 走 SDK 选项，Codex 走线程配置（[Claude](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2043-L2111)、[Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L1416-L1474)）。
[^15]: Claude 会话会收到运行时说明与 Pull Request 规则，常规使用下挂载了 T3 的 MCP 服务时还会带上委派规则（[源码](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2092-L2106)、[文本](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/runtimeInstructions.ts#L2-L4)）。Codex 每轮会以附加上下文收到同样内容，ACP 代理的提示词则会被包在 `<t3_code_instructions>` 标签里（[Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L813-L826)、[ACP](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/orchestrationInstructions.ts#L76-L105)）。我没有找到能关闭它的设置项。
[^16]: 它的 Hook 是进程内回调（[源码](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L209-L259)）。不过在它的 MCP 设置页点击保存时，会改写 `~/.claude.json` 或 `~/.codex/config.toml`（[源码](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/server/src/routes/config.rs#L327-L398)）。另外它通过 `npx` 运行锁死版本的 CLI，而不是你本机安装好的 CLI（[Claude](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L149-L197)、[Codex](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/codex.rs#L446-L459)）。背后的公司已于[今年 4 月停运](https://www.vibekanban.com/blog/shutdown)，目前由社区维护。
[^17]: 默认开启的一项设置会在轮次留下未提交改动时提醒代理去 commit，另一项则在你新建 Pull Request 时要求它撰写 PR 描述（[文本](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/mod.rs#L9-L23)、[默认值](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/versions/v8.rs#L56-L63)）。
[^18]: 约 900 个字符的服务说明（Claude Code 和 Codex 会展示给模型）以及工具描述，加上你在 Yardlet 自定义指令里自己写的内容（默认为空）。见下一节。

应用挂载的 MCP 服务本身也会向代理注入文本——包括工具描述以及有时附带的服务说明：cmux 的 Computer Use 服务、T3 Code 的服务、Paseo（保留引导默认设置时）的服务，以及 Yardlet 自己的服务，都会这样做。

文中的源码链接均指向表格所列发布版；T3 Code、Paseo 和 Vibe Kanban 指向 11 月 12 日时的 `main` 分支，但我已核对所引用的默认值、启动参数和提示词文本与表中发布版一致。

整理下来有几点很明显。凡是往全局配置写 Hook 的应用，也都各自补上了撤销办法：Paradev 在收到用户反馈后加上了开关以及之前缺失的环境变量保护；Orca 关闭开关就会清理 Hook；Paseo 的终端 Hook 则干脆默认不开启。而 cmux 证明了，哪怕要用 Hook，其实也完全不必写进用户的全局配置文件。

## Yardlet 自身也是同样的标准

Yardlet 以 `--print --input-format stream-json --output-format stream-json` 启动 Claude Code，以 `app-server --stdio` 启动 Codex；OpenCode、Antigravity、Kimi Code、Grok Build 和 Hermes 走 ACP（[Claude](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)、[Codex](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProcessTransport.swift#L86)）。它不注册任何 Hook，也不往 `~/.claude`、`~/.claude.json` 或 `~/.codex` 写任何东西。内置终端面板启动的是你的登录 shell，只设置四个环境变量（`TERM`、`COLORTERM`，以及将 `PAGER` 和 `GIT_PAGER` 设为 `cat`），不会在代理命令前面垫任何包装层（[源码](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Runtime/ShellLaunchEnvironment.swift#L20-L28)）。

以下是 Yardlet 确实会附加的内容：

- **内置 MCP 服务。** Yardlet 启动的每个 Codex、Claude Code 和 ACP 会话，都会通过该会话各自的单次选项带上 `yardlet-mcp`，我在[之前的文章](/blog/mcp-server-without-settings.html)里详细介绍过。代理因此会看到约 900 字符的服务说明（讲解如何使用浏览器与任务工具，[原文](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/YardletAgentTools/AgentToolCatalog.swift#L84-L100)）、最多 46 个自带工具的描述（其中 21 个属于浏览器，[列表](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L319-L334)），以及你登录过的连接器所提供的工具。
- **关闭工具。** 在“设置 › 通用 › 代理浏览器工具”里关闭后，之后启动的会话不再带有这 20 个浏览器工具（若保存了密码则是 21 个，[设置](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/YardletSettings.swift#L316-L319)）；关闭“与代理共享终端”还能再去掉 1 个；连接器则可以按任务单独关闭。其余 24 个工具和那段服务说明目前仍会保留：暂时还没有一个总开关能彻底不挂 `yardlet-mcp` 启动会话（[源码](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L151-L152)）。
- **Claude Code 的启动参数。** Yardlet 通过 `--allowedTools` 预先放行自家的任务、会话和设置类工具，避免 Claude Code 每次调用前都弹窗确认（[源码](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L35-L39)）。除非你在设置里主动打开，否则 claude.ai 账号自带的连接器默认关闭，因为 Yardlet 的连接器是跨账号共享的（[源码](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L172-L178)）。当某个 Yardlet 连接器与你自己的某个 MCP 服务指向同一地址时，会通过 `--settings` 在该进程内排除重复项（[源码](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L58-L62)）。
- **权限模式。** Yardlet 会为每个 Codex 线程显式指定权限模式（除非你改选，否则默认为“Ask for approval”），因此你 `config.toml` 里的默认值只有在选择“Custom”时才生效（[线程](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProtocol.swift#L74-L89)、[取值](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/CodexCapabilities.swift#L108-L150)）。传给 Claude Code 的参数里包含 `--allow-dangerously-skip-permissions`，以便你中途把会话切到跳过审批模式，但会话启动时仍处于 Claude Code 默认模式（[源码](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)）。
- **Yardlet 自定义指令。** 你在设置里填写的文本会按单次会话传给支持的代理（Claude Code、Codex、Grok Build、Pi 和 Antigravity），分别追加到 Claude Code 系统提示词末尾或作为 Codex 的 developer instructions。只要你不写，这里就是空的，Yardlet 不会私自塞入任何话术（[源码](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/YardletInstructions.swift#L181-L184)）。唯一的例外是默认关闭的“每日路由评估”功能：当你主动打开它时，才会附带一小段关于哪类工作适合用哪个代理和模型的说明（[默认值](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/RoutingEvaluation.swift#L120)）。

走协议路线同样有代价。Cursor Agent、Pi 和 Muse Code 目前没有按会话接收 MCP 服务的机制，因此它们在 Yardlet 里的任务不带 Yardlet 工具；而且 Yardlet 展示的是自己渲染的对话界面，而不是 Claude Code 或 Codex 原生的终端 UI。

## 静置内存

表格最后一列引自[我 11 月 11 日发布的实测文章](/blog/agent-apps-memory-cpu.html)，于 11 月 9 日和 10 日在同一台 MacBook Pro（M1 Pro，16 GB，macOS 15.6.1）上测得。每款应用在空白主目录里首次启动，静置一分钟后采样两分钟；内存取 macOS 计入该应用名下的全部进程的 `phys_footprint` 之和，也就是活动监视器显示的数值。测试使用的是替身代理 CLI 且未计入总量，因此不含 Yardlet 启动时拉起的 Codex App Server。Conductor 和 Superset（现 Paradev）是在登录界面测得的，cmux 当时正在播放欢迎视频（第二次启动时为 168 MiB）。Vibe Kanban 未纳入那次实测。

在十个任务同时流式输出的场景下，Yardlet 为 214 MiB，T3 Code 为 867 MiB，Paseo 为 987 MiB；其余应用未跑负载场景。那篇文章里提供了逐轮原始数据、Yardlet 表现更差的环节，以及这些数字未覆盖的部分。

## 检查你自己的 Mac

如果你试用过其中几款应用，可以用下面几条命令看看它们留下了什么：

```sh
# Hooks every session runs
grep -n '"command"' ~/.claude/settings.json
cat ~/.codex/hooks.json
grep -n -A3 '^\[hooks' ~/.codex/config.toml

# Skills every session loads
ls ~/.claude/skills ~/.agents/skills

# Run in an app's terminal
type claude codex

# A running agent's flags
ps -o args= -p "$(pgrep -nx claude)"
```

应用注册的 Hook 通常会先检查只有自家终端才会设置的环境变量，所以看到残留并不代表它在你的其他会话里真的干了什么。如果想清掉，优先使用对应应用自带的开关会更稳妥。

## 本文未涵盖的范围

本文依据的是源码与官方文档，除了内存实测附带的实机记录外，我并没有把每款应用都装起来逐一监控它的文件写入。Conductor 闭源，我看不到代码；各款应用在卸载后究竟会怎么处理这些文件，我在公开资料里也都没查到，所以没有写进表格。这些应用每隔几天就会发新版本。如果文中某处有误或已经过时，欢迎[提一个 issue](https://github.com/zzunkie/yardlet/issues)，我会标明日期在文中更正。
