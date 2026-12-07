---
title: "ACP vs. MCP vs. Native Protocols: How 10 Coding Agent CLIs Talk to Editors and Desktop Apps"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, coding agent CLI protocol, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, MCP per-session injection, Yardlet"
description: "Most explanations stop at 'MCP is for tools, ACP is for editors.' Auditing 10 coding agent CLIs in production shows four wire families, where ACP implementations diverge on MCP injection and permissions, and how to attach tools without editing user config."
---

Most explainers comparing **ACP (Agent Client Protocol)** and **MCP (Model Context Protocol)** stop at a clean diagram: MCP connects an agent to tools and data, while ACP connects a code editor or desktop app to the agent itself.

That separation holds on paper. Once you wire up ten coding agent CLIs inside one native desktop app without mutating each CLI's config files, the protocol landscape looks messier. Only six of the ten speak ACP, the two most widely used CLIs (**Claude Code** and **Codex**) speak their own JSON protocols instead, and even among the six ACP implementations, per-session MCP injection, lazy tool loading, permissions, and plan updates behave differently enough to break a naive client.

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

## Why structured protocols replaced terminal scraping

Early multi-agent workspaces spawned each CLI inside a pseudo-terminal (PTY) and parsed ANSI screen output. PTY wrapping is fast to prototype, yet it breaks down as soon as a host app tries to render native diff views, structured approval cards, per-turn token usage, or checklist progress. Every CLI redesigns its terminal layout regularly, and a PTY stream cannot cleanly separate tool arguments, permission options, and assistant text.

Structured stdio protocols fix that contract. The host app spawns the user's installed CLI binary with a machine-readable flag, exchanges JSON frames over `stdin` and `stdout`, and leaves `stderr` for diagnostics. The agent keeps its own sign-in, model loop, and native session storage, while the host gets typed events for text deltas, tool calls, permission requests, and plan steps.

## How 10 coding agent CLIs actually talk to a host

Inspecting installed binaries, source code, and production adapters across 10 coding agent CLIs (as of early December 2026, from building [Yardlet](https://github.com/zzunkie/yardlet)) shows four distinct wire families rather than one universal standard:

| CLI (verified Dec 2026) | Launch command | Wire protocol | Per-session MCP route (no config edits) | Per-session system instructions | Plan / checklist wire event |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | Custom JSON-RPC (`app-server`) | Thread `config` (`mcp_servers`) on `thread/start`, `resume`, `fork` | Thread instructions field | `tools.update_plan` (off by default since `0.152.0`) |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | Custom NDJSON (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | Native `TaskCreate` tool calls |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `session/new` and `session/load` `mcpServers` (`stdio`, `http`) | None without files | Standard ACP `plan` update |
| **Antigravity CLI** (`1.5.25`) | `agy acp` (from `1.4.11+`) | ACP (JSON-RPC / stdio) | `session/new` and `session/load` `mcpServers` | `systemPrompt.append` | `update_steps` tool calls (not ACP `plan`) |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | Ephemeral `session/new` `mcpServers` (`session/fork` ignores them) | None without files | Standard ACP `plan` update |
| **Grok Build** (`1.0.104`) | `grok agent stdio` (also `serve` / `headless` / `leader`) | ACP (JSON-RPC / stdio) | `session/new` and `session/load` `mcpServers`; `--plugin-dir` per process | `_meta.rules` (ACP) / `--rules` | Standard ACP `plan` update |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `session/new`, `load`, `resume` `mcpServers` (session-scoped) | None without files | Standard ACP `plan` update |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `session/new` and `session/load` `mcpServers` | None without files | Standard ACP `plan` update |
| **Pi** (`1.6.1`) | `pi --mode rpc` | Custom JSON-RPC (`--mode rpc`) | `pi -e <private.cjs>` calling `pi.registerMcpServer()` | `--append-system-prompt` | Extension / tool events |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json` (plus hidden `agent acp`) | Custom NDJSON (`stream-json`) + hidden ACP subcommand | None in `--print` mode (`agent acp` accepts `mcpServers`) | None in `--print` mode | Tool stream events |

Two things stand out immediately in that table. First, **JSON-RPC over stdio won the transport layer**, even where schemas differ. Second, **per-session system instructions remain rare**: only five of the ten CLIs let a host pass temporary session instructions without writing files into the repository or the user's home directory.

## Where ACP implementations diverge in practice

ACP specifies a clean core lifecycle (`initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel`, and `session/request_permission`) and requires stdio MCP servers in `mcpServers`. Running six ACP CLIs side by side turns up five concrete gaps that the spec alone does not warn you about.

### 1. OpenCode scopes ACP MCP servers by folder, not session

ACP passes `mcpServers` inside `session/new`, which implies per-session isolation. In OpenCode `2.4.1`, `sessions.ts` registers those servers via `mcp.add({ server, location: { directory: cwd }, config })`, storing overrides in a per-directory map keyed by server name (`overrides.set(name, config)`).

If a desktop host runs one shared `opencode acp` process for two tasks inside the same repository, the second task's `session/new` silently overwrites the first task's `yardlet` MCP config and task token. Because OpenCode also shares tool lists per directory, renaming the server per task still lets sibling sessions see each other's tools. The only reliable fix on the host side is spawning a separate `opencode acp` process per concurrent task in the same workspace. Also watch transport types: OpenCode's ACP service accepts `stdio` and `http`, and rejects the entire request if an `sse` entry is included.

### 2. Antigravity ACP bypasses lazy MCP loading and enforces a shared 20k-token budget

Antigravity CLI (`1.5.17`) supports lazy MCP loading (`call_mcp_tool`) for servers declared in `~/.gemini/config/mcp_config.json`. When a server arrives over ACP `session/new` instead, lazy loading does not engage: every tool schema loads eagerly on turn one.

At the same time, the CLI enforces a shared `customization-token-budget` (20,000 tokens by default) across skills, workflows, subagents, and all MCP servers combined. When total declarations cross that budget, its truncation routine drops the largest items first. Adding a few hundred bytes to tool descriptions once pushed our 52-tool surface past the remaining budget and silently dropped our 12 largest tools (`create_task`, `spawn_task`, `run_agent`, `browser_snapshot`, and eight others) with no user-visible error. Folding core tools down to a 5-tool gateway (about 1.2k tokens) removed the cliff without touching `~/.gemini/config/mcp_config.json`.

### 3. Kimi Code drops `mcpServers` on `session/fork` and loads every schema eagerly

Kimi Code (`0.36.0`) implements ACP `mcpServers` cleanly as ephemeral per-session servers that are never written to disk. Two traps sit right beside that: `session/fork` ignores `mcpServers` entirely (so forked sessions lose host-injected tools unless re-attached via another path), and deferred tool loading (`tool-select`) stays off by default behind an experimental flag. Sending 50 to 60 flat MCP tools to Kimi adds roughly 12k to 16k tokens on every single request.

### 4. Background turns and Bypass permissions break single-process ACP assumptions

In `agy acp`, `session/request_permission` only streams while a `session/prompt` request is active, and autonomous turns triggered between user prompts (such as background task wakeups or subagent callbacks) do not stream over ACP at all. To keep the timeline live, our adapter tails Antigravity's local conversation store between prompts. Likewise, running one session in Bypass permissions while another session asks for approval requires separate ACP process lanes (`agy acp` vs. `agy acp --dangerously-skip-permissions`) because permission posture is bound at process launch.

### 5. ACP has no multi-root workspace field yet

Modern monorepo and cross-repo work often attaches two or three folders to a single task. Claude Code, Cursor CLI (`agent`), and top-level Grok Build all support `--add-dir`, and Codex accepts multiple roots. ACP `session/new` still takes a single `cwd` path with no standard field for additional workspace roots, so a multi-root task on ACP has to fall back to explicit path references or host-side instructions.

## Attaching MCP tools without editing user config

A common shortcut for desktop wrappers is writing their own MCP server entry into `~/.claude.json`, `~/.codex/config.toml`, or `~/.cursor/mcp.json`. That breaks down quickly: it alters the user's standalone CLI outside the app, leaks stale config if the app is uninstalled, and shares one static token across every task.

Across the ten CLIs, four zero-mutation injection patterns work cleanly per session.

### Claude Code (`--mcp-config <file>`)

Write the stdio server entry and per-task token into a user-only (`0600`) temporary JSON file instead of passing raw JSON on the command line, which would expose the token in `ps`. Pair it with `--settings` (`deniedMcpServers`) when a host connector stands in for a duplicate remote MCP server for that process only.

### Codex (per-thread `config`)

Pass `mcp_servers` inside `thread/start`, `thread/resume`, and `thread/fork`, along with `tool_timeout_sec` (Codex's default timeout is too short for slow browser actions or cross-task waits). One subtlety in Codex `0.174.0`: thread `config` overrides `~/.codex/config.toml`. When we restored `tools.update_plan.enabled = true` (which Codex turned off by default in `0.152.0`), we had to read `~/.codex/config.toml` first so we only set it when the user has not explicitly written `enabled = false`.

### ACP (`session/new` and `session/load` `mcpServers`)

Pass the stdio descriptor directly in the JSON-RPC params, keeping the token in process environment variables without writing a file to disk.

### Pi (`pi -e <file.cjs>`)

Pi's RPC mode has no `mcpServers` parameter, so the host generates a tiny temporary extension calling `pi.registerMcpServer(name, config)`. Make sure the file ends in `.cjs` (CommonJS). When we tested ES module extensions, Pi's `jiti` loader wrote transpiled copies containing the task token into the shared `$TMPDIR/jiti` cache; CommonJS loads directly without leaving cached copies behind.

Cursor CLI (`agent`, formerly `cursor-agent`, `2026.11.22`) remains the odd one out in `--print --output-format stream-json` mode: it exposes no per-session MCP flag, and its `--plugin-dir` path is blocked by an always-deny decider in print mode. Supporting per-session tools there requires switching to `agent acp` (omitted from top-level `agent --help` `Commands:`, though `agent acp --help` confirms it starts an ACP server), which still writes tool schema JSON files under `~/.cursor/projects/`.

## Approvals and plans: the two layers that leak across protocols

Even when transport and MCP injection work, two UX features expose protocol seams immediately.

### Approvals

Under Claude Code (`--permission-prompt-tool stdio`), the CLI emits `can_use_tool` control requests over `stream-json`. Under Codex, `app-server` sends typed JSON-RPC approval requests (`command`, `fileChange`, `mcpToolCall`). Under ACP, the agent sends `session/request_permission` with provider-chosen option IDs. The trap appears when you introduce a wrapper MCP tool (such as a Code Mode script runner or single-call gateway): the CLI only sees the outer wrapper name, so granting a session-wide allow on the wrapper silently bypasses write approvals on inner calls. The host has to auto-allow the outer wrapper at the CLI boundary and enforce per-inner-call approval inside its own MCP broker.

### Checklists and plans

A host app displaying a live checklist dock has to bridge four different dialects: ACP's standard `plan` notification (OpenCode, Kimi, Grok, Hermes, Kiro), Antigravity's `update_steps` tool calls, Codex's `tools.update_plan` (opt-in since `0.152.0`), and Claude Code's built-in `TaskCreate`. And as we discovered after shipping our checklist dock, protocol plumbing alone is not enough: across 469 long Claude Code sessions over five days, `TaskCreate` fired **0 times** while `ToolSearch` fired **745 times** because 56 flat host MCP tools crowded out Claude Code's built-in tools in the deferred list. Reducing our MCP surface from 52 to 60 tools down to 5 (`spawn_task`, `show_widget`, `search_yardlet_tools`, `call_yardlet_tool`, `run_yardlet_script`) restored built-in tool discovery across Claude Code and cleared Antigravity's eager token budget at the same time.

## A practical checklist if you are building a host or CLI

If you are building a **coding agent CLI**:
- Ship ACP over stdio (`<cli> acp`), support `session/load` and `session/fork` with `mcpServers`, and scope `mcpServers` by **session ID**, not working directory.
- Apply the same lazy/deferred MCP loading to ACP `session/new` servers as you do to config-file servers.
- Support a transient per-session system-instruction field and multiple workspace roots so host apps never need to edit the user's `AGENTS.md` or config files.

If you are building an **editor plugin or desktop host**:
- Keep a small internal contract in your host app (in [Yardlet](https://github.com/zzunkie/yardlet), we documented ours as [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)) so your UI never couples directly to ACP, `stream-json`, or `app-server` quirks.
- Never write host MCP servers into global CLI configs when a per-session route exists, and keep the injected MCP tool count small (single digits) so you do not crowd out the agent's own built-in tools or trip hidden eager token budgets.
- Put write approvals inside your MCP broker whenever a wrapper or gateway tool proxies multiple inner actions.
