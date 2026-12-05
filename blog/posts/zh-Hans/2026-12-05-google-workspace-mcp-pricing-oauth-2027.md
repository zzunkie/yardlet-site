---
title: "Google Workspace MCP 深度拆解：定价、Personal Mode OAuth、Form Elicitation 与 2027 AI 条款"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, Google Workspace MCP 定价, Google Workspace MCP Personal Mode, Google Workspace MCP OAuth, is_agentic, Workspace AI Tools Addendum 2027, MCP form elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "基于一手文档与真实端点探测，拆解 Google 正式版 Workspace MCP 服务器：为什么每天 5,000 单位只够 500 次 Gmail 搜索、Scaled Tier 计费与 CASA 审核、Personal Mode OAuth 限制、无状态 Form Elicitation，以及 2027 年 2 月生效的 AI Tools Addendum。"
---

2026 年 11 月 24 日，Google 将九个官方 Workspace Model Context Protocol（MCP）服务器和 Workspace CLI（`gwscli`）推进到正式可用（GA）。发布公告甩出了三个很吸引人的数字和特性：每天 5,000 次免费请求、一页完成的 Personal Mode OAuth 配置，以及更精简的 OAuth 审核流程。

但当我们把一款本地桌面代理客户端迁到官方 MCP，并排查多用户代理应用接入 Google Workspace 的整条链路时，一手文档（`workspace.google.com/terms/ai-tools/`、`developers.google.com/workspace/guides/quota-pricing`、`gmail/api/guides/quotas`）加上对线上 `/mcp/v1` 端点的实测，暴露出六个很容易写到一半才踩到的架构约束。

```diagram gws-mcp-tracks
Shared Public OAuth App:
  is_agentic Client -> Standard Tier (5,000 units/day = 500 Gmail searches globally) -> Scaled Tier (0 free MCP units, $5/1k searches on dev card + annual CASA)

Per-Account Personal Mode + Separate Human UI:
  Human UI (Standard ID, Calendar REST / IMAP) -> Per-account Personal Mode (is_agentic=true, 5,000 free units/user) -> Stateless /mcp/v1 + Form Elicitation ($0/yr, no CASA)
```

## 九个 GA Workspace MCP 服务器与个人 `@gmail.com` 支持情况

我们在 2026 年 11 月 28 日直接探测了所有官方 GA 端点（`POST /mcp/v1`、`tools/list` 和 `/.well-known/oauth-protected-resource/mcp/v1`），结果如下：

| 服务 | 官方端点 | `/mcp/v1` 工具数 | `/mcp/v1self` 工具数 | 个人 `@gmail.com` |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | 支持 |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | 支持 |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | 支持 |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | 支持 |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | 支持 |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | 支持 |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | 仅只读（4 个写入工具需要 Workspace） |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | 支持 |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | 未提供 | 个人资料与联系人（`search_directory_people` 需要 Workspace） |

先记下三个小细节，能省掉好几个小时排查时间：

- People API 的主机名不按套路出牌。访问 `peoplemcp.googleapis.com` 会直接返回 404，真实线上地址是 `people.googleapis.com/mcp/v1`。
- 还有两项服务留在 Developer Preview。Classroom（`classroommcp.googleapis.com`）和 Universal Search（`workspacemcp.googleapis.com`）仍需申请预览资格。
- 普通 `@gmail.com` 账号几乎能用全部能力。现在不再需要付费 Google Workspace 域名才能跑 Workspace MCP，只有五个工具强制要求付费 Workspace 账号：Chat 的四个写入工具（`send_message`、`mark_as_read`、`mark_as_unread`、`update_notification_settings`）以及 `search_directory_people`。

## 定价与配额：为什么“每天 5,000 次请求”实际上是 500 次 Gmail 搜索

Google 把 Workspace MCP 的用量拆成两档：免费且无需绑定结算账号的 **Standard Tier**，以及从 2027 年 4 月 1 日起按量计费的 **Scaled Tier**。

Standard Tier 账面上的额度是**每个 Google Cloud 项目、每项产品每天 5,000 个计费单位**。只要多个用户共用同一个 OAuth 项目，配额文档里的两条细则就会把这笔账彻底改写：

1. **每次 Gmail 搜索消耗 10 个计费单位。**在 [Gmail API 与 MCP 服务器配额](https://developers.google.com/workspace/gmail/api/guides/quotas)文档中，`search_threads` 和 `list_drafts` 每次调用都要扣 10 个计费单位。放到 Standard Tier 的共享项目里，所有用户加起来每天一共只有 **500 次 Gmail 搜索**，用完后整个应用都会撞上 `429 RESOURCE_EXHAUSTED`。
2. **切到 Scaled Tier 后，MCP 的免费额度直接清零。**直接调 REST API 时，Scaled Tier 依然保留很大的免费日配额（例如 Gmail REST 每天 100 万到 7,000 万单位，Calendar REST 每天 100 万单位）。反观 MCP，项目一旦切进 Scaled Tier，**Gmail、Calendar 和 Drive MCP 服务器的每日免费单位全部变成 0**：从第一次返回 `2xx` 开始按量计费（每 1,000 个计费单位 `$0.10` 到 `$0.50`，折算下来 `search_threads` 每 1,000 次调用要 `$5.00`）。

对于付费云端 SaaS，可以给租户加限流，再把 Scaled Tier 的成本打包进订阅价里。但对免费或开源的本地桌面应用来说，内置一个共享 OAuth 项目基本是死路：留在 Standard Tier，全局每天 500 次 Gmail 搜索瞬间见底；升到 Scaled Tier，别人机器上的代理循环就会直接刷维护者的信用卡。

## OAuth、`is_agentic`、CASA 与 Personal Mode 的限制

### 不支持动态客户端注册（RFC 7591 / CIMD）

Google 的授权服务器（`accounts.google.com/.well-known/oauth-authorization-server`）既没有暴露 `registration_endpoint`，也不支持 CIMD。所有 MCP 客户端都必须使用预先注册好的 Google Cloud OAuth 客户端。

### Agentic 与 Standard 客户端 ID 必须拆开

Google Cloud Console 如今在 OAuth 客户端页面加了一个复选框：**Use this client for an AI-powered agent**（`is_agentic`）。`Desktop app`（回环地址 `127.0.0.1` 加 PKCE，默认签发离线刷新令牌）和 `Web application` 两种客户端都支持勾选。

- 如果拿普通 OAuth 客户端（`is_agentic = false`）去调 `/mcp/v1`，令牌交换本身会返回 `200 OK`，但随后调用 MCP 会报鉴权错误（`invalid token`）。
- 如果产品里同时存在人工操作的界面（比如直接调 REST API 的传统收件箱或日历标签页）和 AI 代理工作流，Google 的 OAuth 客户端政策要求配置**两个独立的客户端 ID**：人工界面走 Standard 客户端 ID，代理与 MCP 调用单独走 Agentic 客户端 ID。

### 接入官方 MCP 并不能替公开 External 应用免除 CASA

GA 公告提到官方 MCP 服务器可以“帮助精简 OAuth 审核、云应用安全评估（CASA）和企业安全审查”。精简不等于豁免。

按照 [Google Workspace 用户数据与开发者政策](https://developers.google.com/workspace/workspace-api-user-data-developer-policy)（条款里明确把 **MCP** 与 API 并列），任何申请受限作用域（`gmail.modify`、`drive.readonly`）的公开 External 应用，依然需要通过完整的 OAuth 审核和每年一次的 **CASA** 安全评估（AL1 起步大约每年 $500 到 $675+，若被 Google 划到 AL2 还会更高）。公开 MCP 应用还必须对提示词和响应做提示注入防护，要么接入 Google Cloud Model Armor，要么自建有文档记录的防护方案并让用户明确确认风险。

OAuth FAQ 里还有一条运维细节很容易让团队措手不及：如果送审应用被**驳回**（例如错过了 CASA 截止日期），Google 不会自动退回到未验证应用的 100 用户上限，而是直接彻底停用未获批的敏感或受限作用域 OAuth 访问。

### Personal Mode：上手很快，但有一条硬限制

面向个人用户，Google 提供了单页 Personal Mode 直达链接，能一站式创建或选定项目、启用 Workspace API 和 MCP 服务、勾选 `is_agentic`，并签发 Desktop OAuth 客户端，绕开应用审核、CASA、“未经验证的应用”警告页以及刷新令牌 7 天过期限制：

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Personal Mode 给每位用户独立分配每项产品每天 5,000 单位的免费 Standard Tier 配额。代价是一条毫不通融的限制：**Personal Mode 客户端只接受创建它的那个 Google 账号登录。**拿第二个 `@gmail.com` 或公司账号往同一个客户端授权，会立刻以 `error=client_user_mismatch` 失败。而且这个模式不可逆（Personal 项目之后无法转成 External 或 Internal）；如果企业 Workspace 管理员封禁了创建 GCP 项目的权限（`resourcemanager.projects.create`），员工仍然需要组织内部的 Internal 应用或管理员审批。

因此，只要桌面工具支持绑定多个 Google 账号，就必须**按 Google 账号分别保存 OAuth 客户端凭据**，不能做成全局唯一的客户端 ID。

## 2027 Workspace AI Tools Addendum 时间表

[Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/)（2026 年 11 月 24 日更新）定下了三个硬节点：

| 日期 | 里程碑 | 实际影响 |
| --- | --- | --- |
| **2026-11-24** | GA 发布 | 9 个 MCP 服务器与 `gwscli` 正式可用；每天 5,000 单位的 Standard Tier 生效。 |
| **2027-02-01** | 附加条款生效并执行 | AI 代理与 AI Harness 必须通过 Google MCP 或 `gwscli` 访问 Workspace 服务（禁止直接调 REST 或伪装绕过）。即便是 Scaled 项目，代理发出的直接 REST 请求也会被强行压回 Standard Tier 配额。 |
| **2027-04-01** | 全量配额执行与 Scaled 计费开启 | 未迁移项目退回 Standard 上限（返回 `403`/`429`）。Scaled Tier 按量计费启动，Gmail、Calendar 和 Drive 的每日免费 MCP 单位归 0。 |

除了传输通道，附加条款里还有两节直接影响系统架构：

- “GWS Service”与“AI Harness”的覆盖范围（第 1 节）。凡是触碰 Workspace 服务（Gmail、Drive、Docs、Sheets、Slides、Calendar、Chat、Tasks、Meet、Keep、Forms）的 AI 代理或编排层（“AI Harness”）都在约束范围内。Google Analytics 和 Google Ads 不属于 Workspace 服务，不受影响。链路中没有模型参与的人工 UI 标签页，仍可通过单独的 Standard 客户端 ID 继续直连 REST API。
- 衍生技术数据 30 天上限与解绑即清空（第 2 节）。条款禁止在用户已授权的活跃任务之外保留 Workspace 用户数据，将衍生技术信息（如向量嵌入、记忆索引、组织图谱）的留存上限定在 **30 天**，禁止用于模型训练或蒸馏，并要求用户断开连接或撤销授权后立即删除相关用户数据与衍生技术信息。

第 2 节的措辞给开发者留下了一块真实的灰色地带。大多数用户理所当然地认为 Gmail 和 Drive 里的邮件与文件属于自己或公司，希望代理能在几周的连续工作里记住或索引它们。但附加条款明确划开了界限：第三方 AI 工具不得把 Workspace 数据复制进持久化记忆库或长期 RAG 索引，而原文对企业自建 Internal 代理的内部记忆、以及留在用户 Mac 本地的编程代理对话记录文件，并没有写出明确豁免。在 Google 澄清这些边界前，最稳妥的做法是给自己应用能控制的所有缓存、索引和令牌加上 30 天 TTL 与解绑即清空机制，并优先通过 `/mcp/v1` 做无状态按需读取，而不是后台持续同步。

## 踩在 `/mcp/v1` 线缆协议上的四个坑

理顺 OAuth 和计费后，实际去调 Google 的 `/mcp/v1` 端点，还有四个协议怪癖最好一上来就处理掉。

1. **无状态纯 `POST` 协议与必填的 `_meta` elicitation 声明。**`/mcp/v1` 拒绝 `GET`（返回 `405`），不使用 `Mcp-Session-Id`，要求携带 `MCP-Protocol-Version: 2026-07-28`，且每次 `tools/call` 都必须附上 `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }`。缺了这个声明，凡是敏感操作（发外部邮件、改共享日程、把文件移入回收站）都会立刻返回 JSON-RPC 错误 `-32021`（`MissingRequiredClientCapability`）。退回 `/mcp/v1self` 可以绕开 elicitation，但 Gmail 的 `/mcp/v1self` 砍掉了五个工具，包括 `send_message`、`reply` 和 `forward`。那些出于架构策略刻意拒绝服务端下发 `input_required` 弹窗的多用户平台，会迎面撞上这个取舍。
2. **双重审批卡片与反直觉的 `DENY_ONCE` 载荷结构。**当 `/mcp/v1` 返回 `resultType: "input_required"` 时，载荷里带有 Markdown 提示文本、`requestState` 令牌，以及可选项（`ALLOW_ONCE`、`DENY_ONCE`、`ALLOW_TOOL_ALWAYS`、`ALLOW_AUDIENCE_ALWAYS`、`ALLOW_RESOURCE_ALWAYS`，最长生效 90 天）。如果你的客户端在调 `/mcp/v1` 之前先弹了一张自己的写入确认卡，用户每发一封邮件就要点两张卡，本地弹窗还会挡掉 Google 的 90 天记住授权选项。重试载荷的写法也要留心：用户点 `DENY_ONCE` 时，外层仍要传 `"action": "accept"`，并把 `"content": { "approval_choice": "DENY_ONCE" }` 放进去；只有直接关掉卡片才传 `"action": "cancel"`，且第二次请求必须在 `requestState` 过期前原样重发相同的 `name` 和 `arguments`。
3. **双重 API 启用与 50 KB 的 `403` Schema 转储。**Google Cloud 项目必须**同时**启用产品 REST API（`gmail.googleapis.com`）和对应的 MCP 服务（`gmailmcp.googleapis.com`）。只要漏开其中一个，`/mcp/v1` 就可能返回 HTTP `403`，并在错误体里塞进一整份 `{"result":{"tools":[...]}}` Schema 转储。写日志或把错误回传给模型前，一定要先截断这段载荷。
4. **禁止永久删除，且 Docs/Slides 工具集非常薄。**Google 在服务端直接拦截了第三方代理的永久删除操作（移入回收站也会每次询问一次）。迁移现有 REST 集成前也要先核对工具覆盖面：`docsmcp` 只暴露了 2 个工具，`slidesmcp` 只暴露了 4 个，远少于完整的 Docs 和 Slides REST API。

## 按应用类型选择合适架构

| 应用类型 | 推荐的 OAuth 与传输方案 | 主要取舍 |
| --- | --- | --- |
| **免费 / 开源桌面应用** | 从内置 OAuth 应用中剥离所有受限作用域（如有需要，只保留 Calendar REST 这类免费且免 CASA 的人工 UI 作用域）。代理使用的 Workspace 工具全部通过**按账号配置 Personal Mode** 链接（`clientType=desktop&isAgent=true`）直连 `/mcp/v1`，人工收件箱标签页则支持 IMAP 应用专用密码。 | 用户需要为每个账号一次性走完一页 Google Cloud 配置，换来 $0 成本、免 CASA、无警告页，以及每个账号每天 5,000 免费单位。 |
| **单一公司内部代理** | 在公司的 GCP 组织内创建一个 **Internal** Google Workspace OAuth 客户端（`is_agentic = true`）。 | 免除 OAuth 审核与 CASA，但全公司流量超过每产品每天 5,000 单位时需开通 Scaled Tier 计费，并落实第 2 节的 30 天留存上限与解绑清理。 |
| **付费多租户云端 SaaS** | 公开 External OAuth 应用，拆分 Standard（UI）和 Agentic（MCP）两套客户端，配合年度 CASA AL1/AL2、提示注入防护，以及 `/mcp/v1` Form Elicitation 交互界面。 | 客户享受顺滑的一键登录体验，但团队要承担年度 CASA 费用，并从 2027 年 4 月 1 日起支付 Scaled Tier 的 MCP 按次调用费。 |

我们在 [Yardlet](https://yardlet.app/zh-Hans/)（一款免费、MIT 开源的原生 Mac 应用，用来并排运行 Claude Code、Codex、Antigravity、OpenCode 等编程代理 CLI）中选择了第一种架构：内置日历界面留在免费的 Standard REST 客户端上，而代理调用的六个 Workspace 服务全部通过按账号隔离的 Personal Mode OAuth 和原生 Form Elicitation 审批卡片直连 Google 的 `/mcp/v1` 服务器。
