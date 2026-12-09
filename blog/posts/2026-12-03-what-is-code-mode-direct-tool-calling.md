---
title: "What Is \"Code Mode\"? Direct Tool Calling vs. Sandboxed Scripts Across 10 Coding Agent CLIs"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
updated: 2026-12-09
keywords: "what is code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, direct tool calling, coding agent CLI, ToolSearch, Codex, OpenCode, token efficiency, Yardlet"
description: "Anthropic added experimental Code Mode to Claude Code (v2.1.323), while Codex, OpenCode, and Pi already ship it by default. What Code Mode is, how 10 coding agent CLIs handle MCP tools, and what 4,459 production runs in Yardlet measured."
---

In mid-November, Anthropic added an experimental **Code Mode** to Claude Code (`v2.1.323`, behind `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`), letting the model write JavaScript to run multiple tool calls in one go instead of calling them turn by turn. Codex, OpenCode, and Pi already ship their own versions of it by default.

When a coding agent talks to external tools over MCP (browsers, email, Slack, issue trackers, databases), it now calls them and reads back results in one of two ways: **Direct Tool Calling** or **Code Mode**.

Both patterns are usually framed around the same turn-one problem: hundreds of tool schemas crowding out the context window. Auditing how 10 coding agent CLIs load MCP tools and measuring 4,459 sandboxed script runs in production points elsewhere. Most modern CLIs already solve turn-one schema bloat. The practical difference between the two modes is where intermediate tool results live and how multi-step reads move through the context window.

```diagram tool-calling-modes
Direct Tool Calling (one call per turn, raw text enters LLM context)
  Model -> callTool(A) -> [Full raw text into context] -> Model -> callTool(B) -> [raw result into context] -> Answer

Code Mode (multiple calls inside sandbox, distilled JSON enters LLM context)
  Model -> run_script(JS) -> [Sandbox: callTool(A) -> filter -> callTool(B) -> distill] -> [534 B median JSON into context] -> Answer
```

## Direct Tool Calling vs. Code Mode at a glance

| Dimension | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **Execution loop** | Model emits one structured tool call per turn; host executes and returns the raw result to context | Model writes a short script; sandbox chains `callTool()` calls and returns one distilled JSON value |
| **Where intermediate data lives** | Inside the LLM context window (re-read on every following turn) | Inside sandbox memory (discarded once the script returns) |
| **Schema loading** | Either eager (every schema on turn 1) or deferred via `ToolSearch` / `tool_load` | Two compact meta-tools (`search` + `run_script`) stand in for hundreds of schemas |
| **Approval granularity** | Native per-tool approval in the host CLI | Must live inside the tool broker per *inner* call; outer wrapper approval is too coarse |
| **Images & UI-rendered tools** | Native support (screenshots, suggestion chips, inline widgets render directly) | Poor fit (scripts return distilled JSON and collapse inner calls into one entry) |
| **Best suited for** | Single-shot actions, external writes needing clear confirmation, screenshots, UI tools | Multi-step read-filter-read chains, noisy snapshots, cross-service aggregation |

Within **Direct Tool Calling**, clients further split into **eager loading** (injecting every MCP tool schema on turn one) and **deferred loading** (keeping schemas behind an on-demand search tool until the model asks for them).

## How 10 coding agent harnesses handle MCP tools

Before deciding whether an MCP server or workspace should add Code Mode, it helps to look at what the CLIs themselves already do. Inspecting source code, installed binaries, and documentation across 10 coding agent harnesses (as of late November 2026) shows that **8 of the 10 already avoid eager MCP schema loading by default**.

| Harness | Default MCP mode | What else it supports | Detail / constraint |
| --- | --- | --- | --- |
| **Codex** | **Native Code Mode** + deferred (`tool_search`) | Direct MCP calls inside its own `exec` runtime | Already chains tool calls natively; adding an external Code Mode wrapper nests one inside another |
| **OpenCode** (2.4.1) | **Native Code Mode** (`execute` + ~2k-token catalog) | Direct exposure via per-server `codemode: false` in user config | Falls back to global `search(...)` when the catalog overflows; `codemode: false` cannot be passed over ACP |
| **Pi** (1.6.1) | **Native Code Mode** (`searchTools()`) | `deferred` (`tool_search`) and direct modes via config/extension | Adds only one line per MCP server to the system prompt by default |
| **Claude Code** | **Deferred Direct** (`ToolSearch`) | Experimental local Code Mode (`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, `v2.1.323+`, interactive terminal only); `anthropic/alwaysLoad: true`; external MCP Code Mode servers | Off by default for local Code Mode; in standard/SDK sessions, only `alwaysLoad` tools load full schemas on turn one |
| **Grok Build** (1.0.92) | **Deferred Direct** (`search_tool` / `use_tool`) | Always enabled in local mode; injects server `instructions` summary | BM25 top-5 schema search; no `alwaysLoad` metadata flag |
| **Hermes** (0.21.2) | **Deferred Direct** (`tool_search: auto`) | Can be turned off in `config.yaml` (falls back to eager) | Deferred index capped at the smaller of 4,000 tokens or 5% of context |
| **Kiro CLI** (3.6.1, V3) | **Deferred Direct** (`tool_load` / `tool_call`) | Pinning specific tools via `toolSearch.neverDefer` in user config | Loads MCP tool schemas on demand by default; does not read `_meta` `alwaysLoad` |
| **Cursor Agent** | **Deferred Direct** (`get_mcp_tools` / `call_mcp_tool`) | Config-file MCP (`mcp.json`) and ACP `session/new` | Writes tool schema JSON files under the project's MCP folder |
| **Antigravity CLI** (1.5.17) | **Lazy for config files; Eager for ACP `session/new`** | `call_mcp_tool` lazy loading + `antigravity/alwaysLoad` on `mcp_config.json` servers | ACP servers are forced eager and share a 20,000-token `customization-token-budget` with skills and subagents; on overflow, it silently drops the *largest* items first |
| **Kimi Code** (0.36.0) | **Eager Direct** | Opt-in experimental `tool-select` (`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`) | Sends every MCP tool schema on every turn unless the experimental flag and provider capability are enabled |

That Antigravity ACP detail is easy to miss until it breaks a live session. Because its shared 20,000-token budget covers skills, workflows, subagents, and MCP servers together, and its truncation routine drops the largest items first, adding a few hundred bytes to parameter descriptions once pushed our core tools over the remaining budget and silently dropped our 12 largest tools (`create_task`, `create_scheduled_task`, `spawn_task`, `run_agent`, `browser_snapshot`, `list_tasks`, and six more) with no error.

> **Update, December 9:** Both exceptions in the table above have since switched to lazy loading by default. In **Antigravity CLI 1.5.26**, MCP servers passed over ACP `session/new` now load lazily through `call_mcp_tool` by default, with `_meta.antigravity.eagerMcpServers` available for clients that explicitly opt a server into eager loading. In **Kimi Code CLI 2.9.0** (released December 3), MCP tools now load on demand by default as well ([Kimi Code CLI changelog](https://www.kimi.com/code/docs/en/kimi-code-cli/changelog)). All 10 CLIs in the table now default to deferred loading or native Code Mode.

## Yardlet's MCP Code Mode and what 9 days of measurements showed

In [Yardlet](https://github.com/zzunkie/yardlet) (a free, open-source native Mac app that runs these CLIs side by side), a workspace can connect to local and remote MCP services alongside Yardlet's own browser, session, and scheduling tools. Because Anthropic's experimental Code Mode is limited to interactive terminal sessions and does not run in `stream-json` or desktop-wrapped sessions, and harnesses like Antigravity CLI and Kimi Code lack a native Code Mode altogether, we implemented Code Mode at the MCP server layer (`CodeModeToolCatalog.swift` and `CodeModeRunner.swift`).

The implementation exposes two meta-tools. `search_yardlet_tools` returns structured JSON (`{count, groups, tools}`), including full `inputSchema` whenever 10 or fewer tools match, and compact one-line summaries otherwise. `run_yardlet_script` executes model-authored JavaScript inside an isolated macOS `JavaScriptCore` sandbox with a synchronous `callTool(name, args)` bridge, no filesystem or network APIs, a 20-call cap, and a 30-second default timeout (60s max).

When Code Mode is active, connector tools are replaced on `tools/list` by those two meta-tools, while Yardlet's core tools remain directly listed (and `callTool()` can still reach both core and connector tools).

### Turn-one prompt tokens: 90% smaller `tools/list`, almost 0% turn-one savings

With 9 connected services (Gmail, Calendar, Drive/Docs/Sheets/Slides, Mail, Slack, Linear, Notion, GitHub, and Stripe) totaling 280 connector tools plus 58 core tools, turning Code Mode on cut `tools/list` from 644.3 KB (~160k to 184k tokens) to 65.3 KB, an **89.9% drop**.

Yet when we measured matched sessions before and after turning Code Mode on (deduplicating symlinked transcript paths via `realpath`), actual first-turn input tokens barely budged:

| Harness | `tools/list` size (9 services) | Median first-turn input tokens (OFF -> ON) | Why |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%, cache create 34,825 -> 32,579) | Native `ToolSearch` already withheld 336 of 338 schemas; Code Mode only trimmed deferred name lines |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220 (0% savings) | Already runs its own native code mode and defers MCP schemas |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | No schema reduction | Connectors were already folded behind a 2-tool gateway there |

That matches the 10-CLI audit above: when the host CLI already defers schemas, Code Mode saves almost nothing on turn one.

### Mid-conversation results: 4,459 runs and 2.6x to 3.9x smaller text payloads

The savings showed up during conversations instead. Across 9 days of production transcripts on my Mac Studio (November 24 at 19:35 KST through December 3, deduplicated by `realpath` and `tool_use.id`), Code Mode logged **4,459 sandboxed script runs**:

| Harness (Nov 24 to Dec 3) | `run_yardlet_script` calls | `search_yardlet_tools` calls | Sessions using Code Mode |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

Across the 3,555 Claude Code main-session runs through end-of-day Dec 3:

- 60.0% (2,130 of 3,548) chained two or more `callTool()` invocations or ran a loop in a single turn. There were `6,577` static inner calls, while parsing the runtime `toolCalls` count from script responses shows 9,756 actual inner calls (averaging 2.74 per script, with 27.8% containing loops).
- The error rate was 2.4% (86 of 3,555 tool results).
- Matched tool-for-tool on text responses, payloads shrank 61.7% to 74.4% (2.6x to 3.9x smaller). `run_yardlet_script` returned 6.56 MB total (mean 1,844 B, median 534 B). Replacing each of the 9,756 runtime inner calls with the empirical text-only response size of that exact same tool (excluding base64 screenshots, which Code Mode cannot return) would have injected 17.1 MB (tool medians) to 25.6 MB (tool means).

Excluding screenshots matters here. On 58,774 direct `mcp__yardlet__*` calls in the same window, 95.2% of raw response bytes came from base64 screenshot images (`browser_screenshot`, `browser_batch`, `simulator_screenshot`). On text-only direct calls, the median is 145 B and the mean is 690 B (4.8x) because clicks and short waits return tiny acknowledgements, while heavy read tools like `list_tasks` (12.8 KB mean), `read_task` (9.7 KB), `wait_tasks` (6.3 KB), and `browser_snapshot` (1.3 to 5.3 KB) drive context growth.

Full-session token cost depended heavily on workload mix. Reconstructing saved turns (3,602 to 6,214 fewer turns) and avoided downstream context re-reads up to compaction, minus the 443 standalone `search_yardlet_tools` lookup turns (which offset 10% to 15% of gross savings), gives the following breakdown:

- Across all 137 Claude Code sessions that called `run_yardlet_script` (`126,424` turns total, where ordinary coding and coordination make up 97.2% of turns), net full-session cost savings were **2.1% to 3.8%** (`2.6% to 4.5%` under standard 0.1x cache-read pricing).
- Across MCP- and browser-heavy sessions (18 sessions where `run_yardlet_script` was at least 15% of turns), net full-session savings rose to **26.6% to 33.1%** (per-session median 14.7% to 24.2%).
- Our cleanest before-and-after recurring scheduled task (identical prompt and model, `n=10` before vs. `n=34` after Nov 24) showed a matching shift: turns per run dropped 20.0% to 24.3% (median 5 to 4), context growth per run dropped 26.8% to 33.2%, and warm-session cost normalized to the same starting context dropped **21.1% to 23.3%**.

These full-session estimates come from production logs and a natural recurring-task comparison on one developer's Mac Studio rather than a controlled A/B benchmark.

The inner tool breakdown shows what Claude Code chose to run inside `run_yardlet_script`:

| Inner tool prefix inside `run_yardlet_script` | Static `callTool()` count (Claude Code, 9 days) |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*` (tasks, projects, schedules) | **662** |
| `send_*` (inter-task messages) | **466** |
| `read_*` (tasks, terminal) | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | **280** combined |

We added Code Mode to hide connector schemas, yet nearly half of all inner script calls were `browser_*` tools even though every browser tool stayed on `tools/list`. Given both options, the model routed noisy snapshot inspection and multi-tab reads through JavaScript and left single-shot actions on direct calls.

Codex called `run_yardlet_script` **0 times** over the same 9 days. Nesting an MCP Code Mode wrapper inside a harness with its own native code mode adds nothing.

## Structural limits of Code Mode

Running Code Mode in production exposed constraints that Direct Tool Calling does not face.

### Per-inner-call authorization inside the broker

Under Direct Tool Calling, the host CLI distinguishes `gmail_read_thread` from `gmail_send_message` and prompts accordingly. Under Code Mode, the host only sees `run_yardlet_script`. If a user grants session-level approval on a read-only script, the outer CLI can no longer separate later reads from external writes. In Yardlet, every inner `callTool()` passes through the broker's own authorization: read-only services ask once per task, every external write, schedule change, or credential fill asks on every call (with no blanket session allow), and `Plan` / `:read-only` tasks refuse state-changing inner calls even inside a script.

### Double-deferral burns extra turns

At first, `search_yardlet_tools` and `run_yardlet_script` were not marked `alwaysLoad: true`, and category searches returned plain text. Claude Code spent an extra `ToolSearch` turn just to find the search tool, and scripts expecting JSON got `{text: "..."}`. Marking both meta-tools `alwaysLoad: true` and returning structured JSON (with inline `inputSchema` when 10 or fewer tools match) removed the extra hop.

### Images and UI-rendered tools must stay direct

A script bridge that distills output to JSON strips binary images (screenshots) and hides individual calls behind one `run_script` row. Tools whose direct call draws UI in the transcript, such as task suggestion chips (`spawn_task`) and inline HTML widgets (`show_widget`), do not render from inside a script. Yardlet excludes them from `search_yardlet_tools` and refuses them inside `callTool()` so the model calls them directly.

## Choosing between the two

Neither mode replaces the other:

| Situation | Better fit |
| --- | --- |
| Single-shot action, external write needing clear confirmation, screenshot, or UI-rendered tool | **Direct Tool Calling** |
| Multi-step read-filter-read chain over noisy snapshots, logs, mail, or Slack threads | **Code Mode** |
| Host CLI already has native code mode (Codex, OpenCode, Pi) | **Direct / native** (do not nest wrappers) |
| Host CLI loads MCP schemas eagerly (Antigravity ACP, Kimi Code) or attaches 30+ connector tools on a deferred CLI | **Code Mode** (with per-inner-call broker approvals) |

That is why Yardlet's `Settings > General > Tasks > MCP Code Mode` (`CodeModePreference`) defaults to `Auto` instead of a global switch: Off for Codex and Pi, On starting at 30+ connector tools for Claude Code, and On from the first connector for Antigravity and the other harnesses. The implementation is open source in [Yardlet](https://github.com/zzunkie/yardlet) ([yardlet.app](https://yardlet.app)).
