---
title: "ACP vs. MCP vs. 原生協定：10 款編碼代理 CLI 如何與編輯器和桌面應用程式溝通"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, 編碼代理 CLI 協定, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, MCP 工作階段注入, Yardlet"
description: "多數介紹只停在「MCP 接工具、ACP 接編輯器」。實地檢查 10 款編碼代理 CLI 後可以看到，底層分成 4 套協定家族，同為 ACP 的實作在 MCP 注入與權限處理上也各有分歧。本文整理實際差異，並說明不修改使用者設定檔的工作階段工具掛載做法。"
---

多數比較 **ACP（Agent Client Protocol）** 與 **MCP（Model Context Protocol）** 的文章，畫完一張整齊的分層圖就結束了：MCP 把代理連到外部工具與資料，ACP 把程式碼編輯器或桌面應用程式連到代理本體。

這樣的分工在紙面上說得通。但真的把 10 款編碼代理 CLI 接進同一款原生桌面應用程式，而且不去改動任何一款 CLI 的設定檔時，底層協定的現況要雜亂得多。10 款之中只有 6 款支援 ACP，最多人用的兩款（**Claude Code** 與 **Codex**）跑的都是各自的 JSON 協定；就算在支援 ACP 的 6 款之間，逐工作階段注入 MCP、延遲載入工具、權限核准與計畫更新的行為也差到足以讓照規範寫的用戶端出錯。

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

## 結構化協定為何取代終端機畫面擷取

早期的多代理工作區會在偽終端機（PTY）裡啟動各款 CLI，再解析 ANSI 畫面輸出。包一層 PTY 做原型很快，但只要主程式想繪製原生 diff 檢視、結構化核准卡片、單輪 token 用量或檢查清單進度，這套做法馬上撐不住。每款 CLI 都會定期改版終端機排版，PTY 字元流也切不開工具參數、權限選項與模型回覆文字。

結構化 stdio 協定把這層契約定清楚了。主程式帶上機器可讀旗標啟動本機安裝好的 CLI 執行檔，透過 `stdin` 與 `stdout` 交換 JSON 訊框，把 `stderr` 留給診斷紀錄。代理繼續管理自己的登入狀態、模型迴圈與本機工作階段儲存，主程式則直接收到帶型別的事件，包括文字增量、工具呼叫、權限請求與計畫步驟。

## 10 款編碼代理 CLI 與主程式的實際通訊方式

開發 [Yardlet](https://github.com/zzunkie/yardlet) 期間，截至 2026 年 12 月初，我們核對了 10 款編碼代理 CLI 的本機執行檔、原始碼與正式環境轉接層。實際上並沒有收斂成單一標準，而是分成 4 套通訊協定家族：

| CLI（2026 年 12 月驗證） | 啟動指令 | 通訊協定 | 逐工作階段注入 MCP（不改設定檔） | 逐工作階段系統指令 | 計畫 / 檢查清單事件 |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | 自訂 JSON-RPC (`app-server`) | `thread/start`、`resume`、`fork` 的 thread `config` (`mcp_servers`) | thread 的 instructions 欄位 | `tools.update_plan`（`0.152.0` 起預設關閉） |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | 自訂 NDJSON (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | 原生 `TaskCreate` 工具呼叫 |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `session/new` 與 `session/load` 的 `mcpServers` (`stdio`, `http`) | 不寫檔案就不支援 | 標準 ACP `plan` 更新 |
| **Antigravity CLI** (`1.5.25`) | `agy acp`（`1.4.11+` 起） | ACP (JSON-RPC / stdio) | `session/new` 與 `session/load` 的 `mcpServers` | `systemPrompt.append` | `update_steps` 工具呼叫（非 ACP `plan`） |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | 暫時性 `session/new` 的 `mcpServers`（`session/fork` 會忽略） | 不寫檔案就不支援 | 標準 ACP `plan` 更新 |
| **Grok Build** (`1.0.104`) | `grok agent stdio`（另有 `serve` / `headless` / `leader`） | ACP (JSON-RPC / stdio) | `session/new` 與 `session/load` 的 `mcpServers`；逐行程傳 `--plugin-dir` | `_meta.rules` (ACP) / `--rules` | 標準 ACP `plan` 更新 |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `session/new`、`load`、`resume` 的 `mcpServers`（工作階段範圍） | 不寫檔案就不支援 | 標準 ACP `plan` 更新 |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `session/new` 與 `session/load` 的 `mcpServers` | 不寫檔案就不支援 | 標準 ACP `plan` 更新 |
| **Pi** (`1.6.1`) | `pi --mode rpc` | 自訂 JSON-RPC (`--mode rpc`) | `pi -e <private.cjs>` 呼叫 `pi.registerMcpServer()` | `--append-system-prompt` | 擴充套件 / 工具事件 |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json`（另有隱藏的 `agent acp`） | 自訂 NDJSON (`stream-json`) + 隱藏 ACP 子指令 | `--print` 模式不支援（`agent acp` 接受 `mcpServers`） | `--print` 模式不支援 | 工具串流事件 |

這張表裡有兩件事很明顯。第一，就算各家的訊息結構不同，**stdio 上的 JSON-RPC 已經成為傳輸層主流**。第二，**逐工作階段傳入系統指令仍然少見**：10 款之中只有 5 款允許主程式在不寫入儲存庫或使用者家目錄檔案的情況下，臨時附帶工作階段指令。

## ACP 實作在實務上的分歧

ACP 定義了一套簡潔的核心生命週期（`initialize`、`session/new`、`session/load`、`session/prompt`、`session/cancel`、`session/request_permission`），並要求 `mcpServers` 支援 stdio MCP 伺服器。把 6 款 ACP CLI 並排跑起來後，有 5 個實務落差是只看規格書不會先提醒你的。

### 1. OpenCode 是以資料夾而非工作階段隔離 ACP MCP 伺服器

ACP 把 `mcpServers` 放在 `session/new` 裡，看起來像是逐工作階段隔離。但在 OpenCode `2.4.1` 中，`sessions.ts` 是用 `mcp.add({ server, location: { directory: cwd }, config })` 註冊伺服器，並把覆寫設定存進以目錄為單位、伺服器名稱為鍵的 map（`overrides.set(name, config)`）。

如果桌面主程式在同一個儲存庫裡只開一個共用的 `opencode acp` 行程跑兩項任務，第二項任務的 `session/new` 會直接蓋掉第一項任務的 `yardlet` MCP 設定與任務 token，而且不會顯示錯誤。因為 OpenCode 的工具清單同樣以目錄共用，就算每項任務改用不同伺服器名稱，同目錄的相鄰工作階段依然能看到彼此的工具。主程式端唯一穩當的做法，是為同一個工作區內同時執行的每項任務各自啟動獨立的 `opencode acp` 行程。傳輸類型也得留意：OpenCode 的 ACP 服務只接受 `stdio` 與 `http`，只要請求裡夾帶 `sse` 項目，整筆請求就會被拒絕。

### 2. Antigravity ACP 跳過 MCP 延遲載入，並套用共用的 20k token 上限

Antigravity CLI（`1.5.17`）對寫在 `~/.gemini/config/mcp_config.json` 裡的伺服器支援 MCP 延遲載入（`call_mcp_tool`）。但如果伺服器是經由 ACP `session/new` 傳入，延遲載入不會啟動，所有工具 Schema 都會在第一輪直接全部載入。

這款 CLI 還對 skills、workflows、subagents 與所有 MCP 伺服器共用同一個 `customization-token-budget`（預設 20,000 token）。宣告總量一旦超過預算，截斷程序會先丟掉體積最大的項目。我們曾經只替工具說明多加幾百位元組，52 個工具就把剩餘預算撐滿，體積最大的 12 個工具（`create_task`、`spawn_task`、`run_agent`、`browser_snapshot` 以及另外 8 個）直接被移除，畫面上沒有任何錯誤提示。後來把核心工具收整成 5 工具閘道（約 1.2k token），不動 `~/.gemini/config/mcp_config.json` 就避開了這道上限。

### 3. Kimi Code 在 `session/fork` 會丟掉 `mcpServers`，且預設全量載入 Schema

Kimi Code（`0.36.0`）把 ACP `mcpServers` 做得很乾淨，屬於不寫入磁碟的暫時性工作階段伺服器。不過旁邊緊跟著兩個陷阱：`session/fork` 完全忽略 `mcpServers`（分支出來的工作階段除非改由其他路徑重新掛載，否則會失去主程式注入的工具）；延遲工具載入（`tool-select`）則藏在實驗性旗標後面，預設關閉。直接把 50 到 60 個扁平 MCP 工具送給 Kimi，每一次請求都會多出大約 12k 到 16k token。

### 4. 背景輪次與 Bypass 權限打破單一行程 ACP 的假設

在 `agy acp` 裡，`session/request_permission` 只在 `session/prompt` 請求執行期間串流，使用者兩次提問之間觸發的自主輪次（例如背景任務喚醒或子代理回呼）完全不會透過 ACP 傳送。為了讓時間軸保持即時，我們的轉接層會在兩次 prompt 之間持續讀取 Antigravity 本機對話儲存區的新增內容。權限設定也是如此：一個工作階段跑 Bypass 權限、另一個工作階段要求手動核准時，由於權限模式綁在行程啟動當下，必須拆成兩條 ACP 行程通道（`agy acp` 與 `agy acp --dangerously-skip-permissions`）。

### 5. ACP 還沒有多根目錄工作區欄位

現代 monorepo 或跨儲存庫作業常需要替單一任務掛上兩三個資料夾。Claude Code、Cursor CLI（`agent`）與頂層 Grok Build 都支援 `--add-dir`，Codex 也接受多個根目錄。ACP 的 `session/new` 目前仍只收單一 `cwd` 路徑，沒有標準的額外工作區根目錄欄位，跑多根目錄任務只能退回明確路徑參照或主程式端補充指令。

## 不修改使用者設定檔如何掛載 MCP 工具

桌面外殼常見的捷徑，是把自己的 MCP 伺服器設定直接寫進 `~/.claude.json`、`~/.codex/config.toml` 或 `~/.cursor/mcp.json`。這條路很快會出問題：使用者在應用程式外面單獨跑 CLI 時行為會被改亂、解除安裝後會殘留舊設定，所有任務還會共用同一個靜態 token。

跨過這 10 款 CLI，有 4 種不改動設定檔的逐工作階段注入方式能穩定運作。

### Claude Code（`--mcp-config <file>`）

把 stdio 伺服器設定與每項任務獨立的 token 寫進僅限本人讀取（`0600`）的暫存 JSON 檔，不要直接把原始 JSON 塞在指令列參數裡，免得 `ps` 露出 token。如果主程式連接器要在該行程內暫時替代重複的遠端 MCP 伺服器，可搭配 `--settings`（`deniedMcpServers`）。

### Codex（逐 thread 傳 `config`）

在 `thread/start`、`thread/resume` 與 `thread/fork` 裡傳入 `mcp_servers`，同時設定 `tool_timeout_sec`（Codex 的預設逾時太短，撐不住慢速瀏覽器操作或跨任務等待）。Codex `0.174.0` 有個細節：thread 的 `config` 會覆寫 `~/.codex/config.toml`。我們要恢復 `tools.update_plan.enabled = true`（Codex 從 `0.152.0` 起預設關閉）時，得先讀取 `~/.codex/config.toml`，只在使用者沒有明寫 `enabled = false` 的情況下才開啟。

### ACP（`session/new` 與 `session/load` 的 `mcpServers`）

直接在 JSON-RPC 參數中傳入 stdio 啟動描述，讓 token 留在行程環境變數裡，完全不寫入磁碟。

### Pi（`pi -e <file.cjs>`）

Pi 的 RPC 模式沒有 `mcpServers` 參數，所以由主程式產生一個極短的暫存擴充檔，呼叫 `pi.registerMcpServer(name, config)`。副檔名務必使用 `.cjs`（CommonJS）。我們測試 ES module 擴充檔時，Pi 的 `jiti` 載入器會把含任務 token 的轉譯複本寫進共用的 `$TMPDIR/jiti` 快取目錄；改用 CommonJS 就能直接載入，不留快取複本。

Cursor CLI（`agent`，原 `cursor-agent`，`2026.11.22`）在 `--print --output-format stream-json` 模式下是個例外：沒有提供逐工作階段的 MCP 旗標，`--plugin-dir` 路徑在 print 模式下也會被一律拒絕的判定器擋下。想在那裡支援逐工作階段工具，得改用 `agent acp`（頂層 `agent --help` 的 `Commands:` 沒有列出，但執行 `agent acp --help` 可確認它會啟動 ACP 伺服器），不過這個模式仍會在 `~/.cursor/projects/` 下寫入工具 Schema JSON 檔。

## 核准與計畫：最容易露出協定接縫的兩層

就算傳輸層與 MCP 注入都打通了，仍有兩項介面功能會立刻讓底層協定差異浮上檯面。

### 核准流程

Claude Code（`--permission-prompt-tool stdio`）透過 `stream-json` 送出 `can_use_tool` 控制請求；Codex 的 `app-server` 送出帶型別的 JSON-RPC 核准請求（`command`、`fileChange`、`mcpToolCall`）；ACP 則送出附帶各家自訂選項 ID 的 `session/request_permission`。一旦你加上一層包裝型 MCP 工具（例如 Code Mode 腳本執行器或單一呼叫閘道），陷阱就來了：CLI 只看得到外層包裝名稱，只要替外層工具按下工作階段全面允許，內部的寫入呼叫就會連帶繞過核准。主程式必須在 CLI 邊界自動放行外層包裝工具，並把每次內部呼叫的核准收進自己的 MCP broker 內把關。

### 檢查清單與計畫

主程式若要顯示即時檢查清單面板，得橋接 4 種方言：ACP 標準的 `plan` 通知（OpenCode、Kimi、Grok、Hermes、Kiro）、Antigravity 的 `update_steps` 工具呼叫、Codex 的 `tools.update_plan`（`0.152.0` 起改為手動啟用），以及 Claude Code 內建的 `TaskCreate`。但檢查清單面板上線後我們發現，光把協定接好並不夠：統計 5 天內 469 個較長的 Claude Code 工作階段，`TaskCreate` 觸發了 **0 次**，`ToolSearch` 卻觸發了 **745 次**，因為 56 個扁平的主程式 MCP 工具在延遲工具清單裡把 Claude Code 自己的內建工具擠掉了。把 MCP 工具面從 52 到 60 個縮減成 5 個（`spawn_task`、`show_widget`、`search_yardlet_tools`、`call_yardlet_tool`、`run_yardlet_script`）後，Claude Code 恢復了內建工具探索，同時也清掉了 Antigravity 的全量載入 token 預算壓力。

## 給主程式與 CLI 開發者的實作清單

如果你正在開發 **編碼代理 CLI**：
- 提供 stdio 上的 ACP（`<cli> acp`），讓 `session/load` 與 `session/fork` 都支援 `mcpServers`，並以 **session ID** 而非工作目錄隔離 `mcpServers`。
- 對 ACP `session/new` 傳入的伺服器套用與設定檔伺服器相同的延遲載入機制。
- 支援暫時性的逐工作階段系統指令欄位與多工作區根目錄，讓主程式不必去改使用者的 `AGENTS.md` 或設定檔。

如果你正在開發 **編輯器外掛或桌面主程式**：
- 在主程式內保留一層精簡的內部契約（[Yardlet](https://github.com/zzunkie/yardlet) 把這層契約整理成 [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)），別讓介面直接耦合 ACP、`stream-json` 或 `app-server` 的零散差異。
- 只要有逐工作階段注入路徑，就不要把主程式的 MCP 伺服器寫進全域 CLI 設定；注入的 MCP 工具數量也維持在個位數，避免擠掉代理內建工具或踩到隱藏的全量載入 token 預算。
- 只要包裝工具或閘道工具代理了多個內部動作，就把寫入核准放進自己的 MCP broker 內處理。
