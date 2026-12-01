---
title: "大家口中的“Harness”到底指什么？编程代理技术栈的四层划分"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "编程代理 harness, AI harness 是什么, harness 工程, 智能体开发环境, ADE, 多路复用器, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "有人把同一套工具里的不同部分分别叫做 harness、multiplexer、orchestrator 或 ADE。把编程代理技术栈拆成四层，就能看清为什么这些词老打架、第三层的临时补丁为什么很快过期，以及第四层到底该做什么。"
---

11 月 30 日，Theo Browne [发了一条推文](https://x.com/theo/status/2127339634900578580)：“我放弃了，你们想把 T3 Code 叫 harness 就叫吧。”一句话道破了当下编程代理圈的术语有多混乱。CLI 运行时叫 harness，一堆技能、Hook 和提示词规则合在一起也叫 harness，能把 Claude Code 和 Codex 并排跑起来的桌面应用，则同时被称为“harness 的 harness”、编排器（orchestrator）、代理多路复用器（agent multiplexer）、控制台（control surface）、工作台（workbench），或是 ADE（Agentic Development Environment，代理式开发环境）。

![Theo Browne 的 X 推文：“I give up. You can call T3 Code a harness.”](/blog/assets/theo-harness-tweet.png)

同一个词之所以被拉扯得面目全非，是因为现代编程代理体系里其实存在**四个不同的层级**，而在现实中，这四层又经常互相越界。

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## 四层结构一览

| 层级 | 负责什么 | 代表例子 |
| --- | --- | --- |
| **第 1 层：模型（Model）** | 参数权重、推理能力、原始 Token 生成 | Claude、GPT、Gemini、开源权重模型 |
| **第 2 层：核心 Harness（Core Harness）** | 代理主循环：工具执行、文件编辑、Shell 命令、上下文压缩、权限确认、会话持久化 | 厂商自带：Claude Code、Codex、Antigravity CLI、Kimi Code、Grok Build。独立实现：OpenCode、Pi、Hermes Agent |
| **第 3 层：子 Harness（Sub-Harness / 工作流叠加层）** | 不替换核心二进制、叠在核心 Harness 之上的全部定制：规则、技能、Hook、领域上下文与编排流程 | `AGENTS.md`、`CLAUDE.md`、技能包、Hook、`superpowers`、`oh-my-claudecode`、`oh-my-opencode`、`gstack` |
| **第 4 层：外层工作空间（Outer Workspace）** | 围绕第 1～3 层组织多会话、多账号、Diff、浏览器、共享 MCP 连接器或远程设备 | PTY 多路复用器（`tmux`、`cmux`）、协议直连工作台（`Yardlet`、`T3 Code`）、远程/团队会话桥接工具 |

## 第 1 层与第 2 层：模型与核心 Harness

**核心 Harness** 就是代理架构本身：那个把语言模型真正变成编程代理的运行时，负责驱动代理循环、调用工具、压缩上下文、执行权限约束并把会话落盘保存。

核心 Harness 已经分化成两种清晰形态：

- **厂商自带 Harness**，由模型实验室把模型与运行时打包交付（Claude Code、Codex、Antigravity CLI、Kimi Code、Grok Build）。针对自家模型调优的提示词缓存、上下文压缩和工具加载机制，往往最先在这里落地。
- **独立 Harness**，通过 API 或现有登录态调用各家模型，从零实现自己的代理循环（OpenCode、Pi、Hermes Agent）。开发者选择它们，通常是为了自由切换模型、直接读懂主循环源码，或者深度定制运行时。

两类工具都位于第 2 层，因为它们都直接掌管模型循环。

近期的基准测试也说明，在前沿模型之间并不存在唯一的“最强”Harness。Google DeepMind 的 [MultiVerse 基准](https://arxiv.org/abs/2611.37957)在 35 个模拟服务和 809 个工具上，用一套裸循环和四款终端用户 Harness（OpenCode、OpenClaw、OpenHands、Hermes）评测了 12 个模型，结果没有任何一款 Harness 始终占优。从均值来看，终端用户 Harness 与朴素的“模型加工具循环”表现几乎持平，但在具体的“模型 + 场景”组合上却可能带来显著提升或明显回退。强模型并不依赖某一个神奇的 Harness，而且帮到甲模型的 Harness 反而可能拖累乙模型。

## 第 3 层：子 Harness（以及为什么四类截然不同的东西混在了一起）

第 3 层是整个技术栈里最拥挤、迭代最快的一层。几乎没人自己去训第 1 层模型，维护第 2 层 CLI 运行时的团队也屈指可数；相比之下，第 3 层大多只是纯 Markdown、脚本和 Hook，所以每周都有开发者在 GitHub 上发布新的技能包、审查循环或多代理配置，并称之为“我的 harness”。

今天大家聊“harness engineering”时，说的多半就是第 3 层。但如果只按文件类型来给第 3 层分类，反而会掩盖真正重要的差异。更有用的分法，是按**它解决什么问题，以及能活多久**来拆：

| 第 3 层类型 | 解决什么问题 | 代表例子 | 生命周期 |
| --- | --- | --- | --- |
| **1. 模型或 CLI 版本临时补丁** | 绕过某一代模型或某一版 CLI 的怪癖、缺陷或缺失能力 | 防止模型过早停手的 Hook、为旧 CLI 补记忆或工具搜索的垫片、针对特定 CLI 的提示词绕道 | **最短。** 往往在下一次模型或 CLI 更新后就失效，甚至会拖累新模型 |
| **2. 默认倾向与品味纠偏** | 对抗即便模型更聪明也依然存在的大路货习惯 | 写作语调与去套话技能、UI 审美规范、代码风格与测试标准 | **较长。** 模型再聪明也仍会趋向平均风格，你的个人品味必须显式写出来 |
| **3. 复杂工作流与编排** | 把多步骤工作拆成规格、计划、测试、独立审查与角色交接 | `superpowers`、`gstack`、`oh-my-claudecode`、`oh-my-opencode`、自定义协调者-执行者流水线 | **中长期，形态会演变。** 通用循环会被第 2 层吸收；团队专属的审查关卡会保留下来 |
| **4. 领域上下文与硬性护栏** | 提供模型权重里绝不可能自带的本地事实、仓库规矩和安全边界 | 仓库 `AGENTS.md`、公司背景资料、发布检查表、拦截危险命令的确定性 Hook | **永久。** 无论未来模型多强，不告诉它，它也不会知道你的私有代码库、团队成员或部署红线 |

第 3 层之所以频繁折腾，很大一部分原因就是把这四类东西全都混在同一个目录里。纯文本指令文件在 Claude Code、Codex 和 OpenCode 之间移植起来还算顺畅；但绑定特定版本的临时补丁、Hook 格式和插件 API 与单一核心 Harness 强耦合，第 1 层或第 2 层一往前走，它们很快就会腐烂。

## 第 4 层：外层工作空间

一旦你开始跨多个仓库或多个账号并行跑十来个会话，就需要一个外层来把它们理顺。第 4 层本身也已经分化出至少三种形态：

- **PTY 多路复用器**（`tmux`、Ghostty 分屏，以及面向代理的终端如 `cmux`）。每个 Harness 跑在自己的终端窗格里，外层工具靠盯屏幕输出或 OSC 转义序列判断等待状态。好处是零适配滞后、保留各 CLI 原生 TUI；代价是拿到的只有终端文本流，而不是带类型的结构化事件。
- **协议直连工作台**（通过结构化 CLI 协议接入的桌面应用）。应用不抓取 PTY 文本，而是直接讲每个 Harness 的机器协议。在构建 [Yardlet](https://github.com/zzunkie/yardlet) 时，我们通过 6 种传输协议接入了 10 个内置 Harness：`codex app-server --stdio`（Codex）、`stream-json`（Claude Code、Cursor Agent）、ACP（OpenCode、Antigravity CLI、Kimi Code、Grok Build、Hermes Agent）、MSP（Muse Code）以及 RPC（Pi）。结构化事件让原生审批卡片、手机端审批、多账号额度路由和共享面板成为可能，代价则是要跟着上游 CLI 的演进持续维护适配层。
- **会话桥接与远程界面**，不试图做成一个完整的桌面 IDE，而是把本机运行中的 CLI 会话暴露给手机、浏览器或团队聊天流。

## 正在层间成形的标准协议

现在之所以越来越容易把这几层说清楚，一个重要原因是若干关键能力正从单个 Harness 里抽离出来，成长为跨层的公共协议或约定：

- **MCP（Model Context Protocol）** 横跨第 2、3、4 层。就像编辑器生态里的 LSP 一样，它已经不再属于某一个 Harness。第 2 层运行时原生支持它，第 3 层工作流调用它的工具，第 4 层工作空间则可以把共享 MCP 服务统一挂给所有 CLI。
- **ACP（Agent Client Protocol）** 瞄准的是第 2 层与第 4 层的边界。我们在 Yardlet 里接入的十个 Harness 中，已有五个（OpenCode、Antigravity CLI、Kimi Code、Grok Build 和 Hermes Agent）直接支持 ACP，其余还在用各自的传输协议（`app-server`、`stream-json`、MSP、RPC）。随着 ACP 逐渐成熟，第 4 层支持多 Harness 的适配成本会大幅下降。
- **`AGENTS.md` 与 `SKILL.md`** 虽然不是网络或进程通信协议，但在第 3 层内部起着类似作用：让仓库指令和可复用技能可以在不同 CLI 之间迁移，不必为每个工具重写一遍。

随着这些跨层标准逐渐定型，替换其中任意一层而不必推倒其余各层，会变得轻松得多。

## 为什么现实中各层总是糊成一团、互相打架

架构图画起来清清爽爽，但真实工具每天都在跨界，这正是术语一直理不清的根源。

**第 2 层和第 3 层一直在互相拉扯。** 许多最初以第 3 层插件或提示词技巧形态出现的模式（记忆文件、技能加载、子代理委派、工具搜索、生命周期 Hook），会不断被第 2 层吸收成 CLI 内置功能。反过来，重型的第 3 层插件又会靠 Hook 和注入指令去覆盖第 2 层的默认循环，结果 CLI 发一个小更新，就可能一夜之间把第 3 层配置撞坏。

**第 4 层工具则经常把手伸进第 2 层和第 3 层。** 为了追踪会话状态、发通知或把自己的工作流主张塞进去，许多外层工作空间会往 `~/.claude/settings.json` 写 Hook、往 Harness 配置目录里塞全局技能文件，或者直接修改共享的 MCP 配置文件。第 4 层应用一旦动手改了你的第 2 层和第 3 层文件，它就开始扮演子 Harness 的角色，和你自己写好的规则撞车，等你想换别的工具时还会留下一堆清理不干净的残留。

## 第 4 层真正该做什么（以及这如何塑造了 Yardlet）

无论在个人项目还是公司工作里，我都在不停更换和试验第 2 层与第 3 层。不同任务适合不同的模型和 Harness，过时的版本补丁要及时删掉，仓库规则几乎每周都在演进。

正因为第 1、2、3 层一直在变，我不认为第 4 层应该试图把所有人锁进一个笨重、强主张的 ADE 里。何况第 2 层之上的工作流本来就因人而异：有的开发者在 `tmux` 里如鱼得水，有的偏爱几个各自独立的小工具；再加上编程代理把打造个人专属软件的成本压得极低，越来越多人会亲手拼出贴合自己的外层环境。

第 4 层真正有价值的，是保持**轻盈、无侵入，让你随时自由替换第 1、2、3 层，同时在外围提供实实在在的日常便利**。落到具体工程上，就是只在启动进程时临时传入本次会话的配置与 MCP 服务（`--mcp-config`、线程 `config`、ACP 的 `mcpServers`），绝不往 `~/.claude` 或 `~/.codex` 写任何东西，并把提升日常体验的功能（结构化审批卡片、多账号额度路由、共享 Diff/浏览器/模拟器面板、手机远程访问）干干净净地留在各 CLI 自身文件之外。要是下个月你觉得终端多路复用器或其他工具更趁手，删掉第 4 层后，你的第 2 层运行时和第 3 层规则应当毫发无损。

正是这条原则塑造了 [Yardlet](https://github.com/zzunkie/yardlet)——我为自己日常在 macOS 上干活而写的开源 Swift / AppKit 工作台（MIT 许可证，概览见 [yardlet.app](https://yardlet.app)）。我并不指望一个 ADE 能满足所有人；我把它做成轻盈且不挡着第 1、2、3 层的样子，好让任何想要协议级便利、又不想从零给六种 CLI 传输协议写适配层的人，可以直接从这里起步，也能在任何时候干干净净地转身离开。
