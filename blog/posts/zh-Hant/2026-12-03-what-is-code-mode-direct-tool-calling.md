---
title: "什麼是「Code Mode」？10 款編碼代理 CLI 的直接工具呼叫與沙盒腳本對比"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
updated: 2026-12-09
keywords: "什麼是 code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, 直接工具呼叫, 編碼代理 CLI, ToolSearch, Codex, OpenCode, token 效率, Yardlet"
description: "Anthropic 在 Claude Code（v2.1.323）加入實驗性 Code Mode，而 Codex、OpenCode 與 Pi 早已預設內建。本文解析 Code Mode 的本質、10 款編碼代理 CLI 處理 MCP 工具的方式，以及 Yardlet 在實際環境中 4,459 次執行的量測結果。"
---

11 月中旬，Anthropic 為 Claude Code 加入了實驗性的 **Code Mode**（`v2.1.323`，由 `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1` 啟用），讓模型能撰寫 JavaScript 一次串連多個工具呼叫，而不必每輪逐一觸發。Codex、OpenCode 與 Pi 早已預設內建各自的版本。

那麼，Code Mode 到底*是*什麼？當編碼代理透過 MCP 與外部工具（瀏覽器、電子郵件、Slack、議題追蹤系統、資料庫）溝通時，呼叫工具與讀回結果的方式如今分成兩條根本不同的路線：**Direct Tool Calling（直接工具呼叫）**與 **Code Mode**。

談論這兩種模式時，大家常圍繞同一個表面問題：數百個工具 Schema 在第一輪就擠爆了上下文視窗。不過，檢視現今 10 款編碼代理 CLI 實際載入 MCP 工具的方式，並量測實際環境中 4,459 次沙盒腳本執行紀錄後，會看到不一樣的現實。多數現代 CLI 早已解決第一輪 Schema 膨脹的問題。兩者真正的分水嶺在於：**中間工具結果存放在哪裡，以及多步驟讀取如何流過上下文視窗**。

```diagram tool-calling-modes
Direct Tool Calling（每輪呼叫一次，原始文字直接進入 LLM 上下文）
  Model -> callTool(A) -> [完整原始文字進入上下文] -> Model -> callTool(B) -> [原始結果進入上下文] -> 回答

Code Mode（於沙盒內執行多次呼叫，精簡後的 JSON 進入 LLM 上下文）
  Model -> run_script(JS) -> [Sandbox: callTool(A) -> filter -> callTool(B) -> distill] -> [中位數 534 B JSON 進入上下文] -> 回答
```

## Direct Tool Calling 與 Code Mode 一覽

| 面向 | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **執行迴圈** | 模型每輪送出一筆結構化工具呼叫；主程式執行後把原始結果送回上下文 | 模型撰寫簡短腳本；沙盒串連多次 `callTool()`，只回傳一筆精簡後的 JSON 值 |
| **中間資料存放位置** | 留在 LLM 上下文視窗中（後續每一輪都會重讀） | 留在沙盒記憶體中（腳本回傳後即釋放） |
| **Schema 載入方式** | 第一輪全量即時載入（eager），或透過 `ToolSearch` / `tool_load` 延遲載入（deferred） | 以兩個精簡的元工具（`search` + `run_script`）取代數百個 Schema |
| **核准粒度** | 由主程式 CLI 原生提供逐工具核准 | 必須在工具代理層（broker）針對每次*內部*呼叫核准；外層包裝工具的核准過於粗略 |
| **圖片與 UI 繪製工具** | 原生支援（截圖、建議膠囊、行內小工具都能直接呈現） | 契合度低（腳本僅回傳精簡後的 JSON，並將內部呼叫收合為單一項目） |
| **最適合的情境** | 單次動作、需要明確確認的外部寫入、截圖、UI 繪製工具 | 多步驟讀取-篩選-再讀取鏈路、雜訊偏多的快照、跨服務彙整 |

在 **Direct Tool Calling** 之下，用戶端又細分為 **eager loading（即時全量載入）**（第一輪即注入所有 MCP 工具 Schema）與 **deferred loading（延遲載入）**（將 Schema 置於按需搜尋工具之後，直到模型主動查詢才載入）。

## 10 款編碼代理 Harness 實際如何處理 MCP 工具

在決定 MCP 伺服器或工作區是否該加入 Code Mode 之前，先看清各家 CLI 本身已經做了什麼更有幫助。截至 2026 年 11 月下旬，檢查 10 款編碼代理 Harness 的原始碼、已安裝執行檔與官方文件後可見，**10 款中有 8 款已預設避免即時全量載入 MCP Schema**，大致分為三群：

| Harness | 預設 MCP 模式 | 其他支援能力 | 關鍵細節 / 限制 |
| --- | --- | --- | --- |
| **Codex** | **原生 Code Mode** + 延遲載入（`tool_search`） | 於自身 `exec` 執行環境中直接呼叫 MCP | 原生即可串連工具呼叫；再加外部 Code Mode 包裝會造成巢狀重疊 |
| **OpenCode** (2.4.1) | **原生 Code Mode**（`execute` + 約 2k token 目錄） | 可於使用者設定為單一伺服器設 `codemode: false` 直接公開 | 目錄溢位時退回全域 `search(...)`；無法透過 ACP 傳遞 `codemode: false` |
| **Pi** (1.6.1) | **原生 Code Mode**（`searchTools()`） | 透過設定或擴充套件支援 `deferred`（`tool_search`）與直接模式 | 預設每個 MCP 伺服器僅在系統提示詞增加一行 |
| **Claude Code** | **延遲直接呼叫**（`ToolSearch`） | 實驗性本機 Code Mode（`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`，`v2.1.323+`，僅限互動式終端機）；`anthropic/alwaysLoad: true`；外部 MCP Code Mode 伺服器 | 本機 Code Mode 預設關閉；在標準/SDK 工作階段中，僅標記 `alwaysLoad` 的工具會在第一輪載入完整 Schema |
| **Grok Build** (1.0.92) | **延遲直接呼叫**（`search_tool` / `use_tool`） | 本機模式一律啟用；注入伺服器 `instructions` 摘要 | BM25 前 5 筆 Schema 搜尋；無 `alwaysLoad` 中繼資料旗標 |
| **Hermes** (0.21.2) | **延遲直接呼叫**（`tool_search: auto`） | 可於 `config.yaml` 關閉（退回即時全量載入） | 延遲索引上限取 4,000 token 或上下文 5% 中較小者 |
| **Kiro CLI** (3.6.1, V3) | **延遲直接呼叫**（`tool_load` / `tool_call`） | 於使用者設定透過 `toolSearch.neverDefer` 固定特定工具 | 預設按需載入 MCP 工具 Schema；不讀取 `_meta` 的 `alwaysLoad` |
| **Cursor Agent** | **延遲直接呼叫**（`get_mcp_tools` / `call_mcp_tool`） | 設定檔 MCP（`mcp.json`）與 ACP `session/new` | 會將工具 Schema JSON 檔寫入專案的 MCP 資料夾 |
| **Antigravity CLI** (1.5.17) | **設定檔採延遲；ACP `session/new` 採即時全量** | `mcp_config.json` 伺服器支援 `call_mcp_tool` 延遲載入與 `antigravity/alwaysLoad` | ACP 伺服器強制即時全量載入，並與技能、子代理共用 20,000 token 的 `customization-token-budget`；超額時會不顯示錯誤直接優先捨棄*體積最大*的項目 |
| **Kimi Code** (0.36.0) | **即時直接呼叫（Eager Direct）** | 可選實驗性 `tool-select`（`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`） | 除非啟用實驗旗標且供應商能力配合，否則每輪皆傳送全部 MCP 工具 Schema |

Antigravity ACP 的這項細節很容易漏看，直到實際工作階段出錯才察覺。因為 20,000 token 的共用預算同時涵蓋技能、工作流、子代理與 MCP 伺服器，且截斷邏輯會優先丟棄最大的項目，我們曾僅在參數說明裡加上幾百位元組，就讓核心工具超出剩餘預算，進而讓最大的 12 個工具（`create_task`、`create_scheduled_task`、`spawn_task`、`run_agent`、`browser_snapshot`、`list_tasks` 以及另外 6 個）在毫無錯誤訊息的情況下直接被丟棄。

> **12 月 9 日更新：** 上表中唯二的例外此後都已改為預設延遲載入。自 **Antigravity CLI 1.5.26** 起，透過 ACP `session/new` 傳入的 MCP 伺服器預設也改由 `call_mcp_tool` 按需載入，僅在確實需要時透過 `_meta.antigravity.eagerMcpServers` 明確指定即時載入。**Kimi Code CLI 2.9.0**（12 月 3 日釋出）同樣將 MCP 工具改為預設按需載入（[Kimi Code CLI 更新紀錄](https://www.kimi.com/code/docs/en/kimi-code-cli/changelog)）。目前表中全部 10 款 CLI 在預設狀態下皆採用延遲載入或原生 Code Mode。

## Yardlet 的 MCP Code Mode 與 9 天實測結果

在 [Yardlet](https://github.com/zzunkie/yardlet)（一款免費開源、能並排執行這些 CLI 的原生 Mac 應用程式）中，工作區能同時連接本機與遠端 MCP 服務，以及 Yardlet 自帶的瀏覽器、工作階段與排程工具。由於 Anthropic 的實驗性 Code Mode 僅限互動式終端機工作階段，無法在 `stream-json` 或桌面封裝工作階段執行，而 Antigravity CLI 與 Kimi Code 等 Harness 又完全缺少原生 Code Mode，我們便在 MCP 伺服器層實作了 Code Mode（`CodeModeToolCatalog.swift` 與 `CodeModeRunner.swift`）：

- **`search_yardlet_tools`：** 回傳結構化 JSON（`{count, groups, tools}`）；只要符合的工具不超過 10 個就附上完整 `inputSchema`，超過則回傳精簡的單行摘要。
- **`run_yardlet_script`：** 在隔離的 macOS `JavaScriptCore` 沙盒內執行模型撰寫的 JavaScript，提供同步的 `callTool(name, args)` 橋接介面，不開放檔案系統或網路 API，呼叫上限為 20 次，預設逾時 30 秒（上限 60 秒）。

啟用 Code Mode 時，`tools/list` 上的連結器工具會被這兩個元工具取代，而 Yardlet 的核心工具則維持直接列出（同時 `callTool()` 仍可呼叫核心與連結器工具）。

### 第一輪提示詞 Token：`tools/list` 縮小 90%，首輪省下的幾乎是 0%

掛載 9 項服務（Gmail、Calendar、Drive/Docs/Sheets/Slides、Mail、Slack、Linear、Notion、GitHub 與 Stripe），共 280 個連結器工具加 58 個核心工具後，開啟 Code Mode 讓 `tools/list` 從 **644.3 KB**（約 160k 到 184k token）縮減到 **65.3 KB**，降幅達 **89.9%**。

但當我們比對開啟 Code Mode 前後的配對工作階段（透過 `realpath` 排除符號連結造成的紀錄重複），實際的第一輪輸入 token 幾乎紋風不動：

| Harness | `tools/list` 大小（9 項服務） | 第一輪輸入 token 中位數（OFF -> ON） | 原因 |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482（-2.2%，cache create 34,825 -> 32,579） | 原生 `ToolSearch` 早已扣下 338 個 Schema 中的 336 個；Code Mode 只刪減了延遲清單的名稱行 |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220（節省 0%） | 本身已執行原生 code mode 並延遲載入 MCP Schema |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | 無 Schema 縮減 | 連結器在該處原本就已收合在 2 工具閘道器之後 |

這與前文的 10 款 CLI 盤點完全一致：只要主程式 CLI 已經延遲載入 Schema，Code Mode 在第一輪就省不下多少 token。

### 對話中途的成效：4,459 次執行與縮小 2.6 到 3.9 倍的文字負載

真正的紅利出現在對話*過程中*，而非第一輪。統計我 Mac Studio 上連續 9 天的實際對話紀錄（11 月 24 日 19:35 KST 至 12 月 3 日，以 `realpath` 與 `tool_use.id` 去重），Code Mode 共記錄了 **4,459 次沙盒腳本執行**：

| Harness（11 月 24 日至 12 月 3 日） | `run_yardlet_script` 呼叫次數 | `search_yardlet_tools` 呼叫次數 | 使用 Code Mode 的工作階段數 |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

進一步檢視 Claude Code 的執行紀錄（截至 12 月 3 日結束共 3,555 次主工作階段執行）：

- **60.0%（3,548 次中的 2,130 次）** 在單一輪內串連了兩次以上 `callTool()` 呼叫或執行迴圈（靜態內部呼叫總計 `6,577` 次；解析腳本回應中的執行期 `toolCalls` 計數後，實際內部呼叫達 **9,756 次**，平均 **每次腳本 2.74 次**，其中 27.8% 包含迴圈）。
- **錯誤率為 2.4%**（3,555 筆工具結果中有 86 筆錯誤）。
- **以同一工具逐一對照時，文字負載減少 61.7% 到 74.4%（縮小 2.6 到 3.9 倍）：** `run_yardlet_script` 總計回傳 **6.56 MB**（平均值 **1,844 B**，中位數 **534 B**）。若將這 9,756 次執行期內部呼叫逐一換回同一工具的實測純文字回應大小（排除 Code Mode 無法回傳的 base64 截圖），原本會注入 **17.1 MB**（工具中位數）到 **25.6 MB**（工具平均值）的內容。

排除截圖在這項對比中很關鍵。同一期間的 58,774 次直接 `mcp__yardlet__*` 呼叫裡，原始回應位元組有 95.2% 來自 base64 截圖圖片（`browser_screenshot`、`browser_batch`、`simulator_screenshot`）。單看純文字直接呼叫，中位數為 145 B、平均值為 690 B（4.8 倍）：點選與短暫等待只回傳極簡確認訊息，真正推升上下文成長的是 `list_tasks`（平均 12.8 KB）、`read_task`（9.7 KB）、`wait_tasks`（6.3 KB）與 `browser_snapshot`（1.3 到 5.3 KB）等重度讀取工具。

**對完整工作階段 token 成本的意義：** 重建省下的輪次（減少 3,602 到 6,214 輪）以及壓縮前免去的後續上下文重讀，再扣除 443 輪獨立的 `search_yardlet_tools` 查詢（抵銷總節省量的 10% 到 15%），可看出整體影響高度取決於工作負載比例：

- 在所有呼叫過 `run_yardlet_script` 的 **137 個 Claude Code 工作階段**中（總計 `126,424` 輪，其中一般編碼與協作占 97.2%），整體工作階段的淨成本節省為 **2.1% 到 3.8%**（以標準 0.1 倍快取讀取計價為 `2.6% 到 4.5%`）。
- 在 **MCP 與瀏覽器重度工作階段**中（`run_yardlet_script` 占總輪數 15% 以上的 18 個工作階段），整體工作階段淨節省升至 **26.6% 到 33.1%**（單一工作階段中位數 **14.7% 到 24.2%**）。
- 這與我們最純粹的排程重複任務前後對照相符（相同提示詞與模型，11 月 24 日前 `n=10` 對比之後 `n=34`）：每次執行輪數減少 **20.0% 到 24.3%**（中位數從 5 降到 4），每次執行上下文成長減少 **26.8% 到 33.2%**，標準化至相同起始上下文後的熱工作階段成本減少 **21.1% 到 23.3%**。

附帶一提，這些完整工作階段估算來自單一開發者 Mac Studio 上的實際紀錄重建與定期任務自然前後對照，而非受控的 A/B 基準測試。

更耐人尋味的是，Claude Code 在 `run_yardlet_script` 裡面主動挑選了*哪些*工具：

| `run_yardlet_script` 內的工具前綴 | 靜態 `callTool()` 呼叫次數（Claude Code，9 天） |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*`（任務、專案、排程） | **662** |
| `send_*`（跨任務訊息） | **466** |
| `read_*`（任務、終端機） | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | 合計 **280** |

我們最初導入 Code Mode 是為了隱藏連結器的 Schema。但即便所有瀏覽器工具仍直接列在 `tools/list` 上，**將近一半的腳本內部呼叫竟然都是 `browser_*` 工具**。當兩種選項同時存在時，模型自發把雜訊偏高的快照檢查與多分頁讀取交給 JavaScript，只把簡單的單次動作留給直接呼叫。

同一 9 天裡，Codex 呼叫 `run_yardlet_script` 的次數為 **0**，再次印證在已具原生 code mode 的 Harness 中套疊 MCP Code Mode 包裝沒有任何益處。

## Code Mode 的三個結構性限制

在實際環境上線 Code Mode，也浮現出三個 Direct Tool Calling 不會碰到的限制：

1. **授權檢查必須移入代理層，且以每次內部呼叫為單位。** 在 Direct Tool Calling 下，主程式 CLI 能辨別 `gmail_read_thread` 與 `gmail_send_message` 並分別提示確認。但在 Code Mode 下，主程式只看得到 `run_yardlet_script`。一旦使用者對唯讀腳本核准了整個工作階段的權限，外層 CLI 就再也無法區分後續是唯讀還是外部寫入。在 Yardlet 中，每次內部 `callTool()` 都必須經過代理層自建的授權流程：唯讀服務每個任務詢問一次；所有外部寫入、排程異動或憑證填入皆於每次呼叫時詢問（不提供工作階段整批核准）；而 `Plan` / `:read-only` 任務即使在腳本內部也會強制拒絕任何變更狀態的內部呼叫。
2. **雙重延遲載入會白白多花輪次。** 最初，`search_yardlet_tools` 與 `run_yardlet_script` 未標記 `alwaysLoad: true`，分類搜尋回傳的也是純文字。Claude Code 光是為了找出搜尋工具就得多走一輪 `ToolSearch`，而預期拿到 JSON 的腳本卻收到 `{text: "..."}`。為兩個元工具加上 `alwaysLoad: true`，並改回傳結構化 JSON（符合 10 個以下工具時內嵌 `inputSchema`）後，這多餘的一步就消失了。
3. **圖片與 UI 繪製工具必須維持直接呼叫。** 將輸出精簡為 JSON 的腳本橋接會剝除二進位圖片（截圖），也會將個別呼叫隱藏在單一筆 `run_script` 紀錄底下。凡是直接呼叫時會在對話紀錄繪製 UI 的工具，例如任務建議膠囊（`spawn_task`）與行內 HTML 小工具（`show_widget`），從腳本內部皆無法呈現。Yardlet 會將它們從 `search_yardlet_tools` 排除，並在 `callTool()` 內拒絕執行，讓模型一律改用直接呼叫。

## 如何在兩者間做選擇

兩種模式誰也無法完全取代對方：

| 情境 | 較合適的模式 |
| --- | --- |
| 單次動作、需明確確認的外部寫入、截圖或 UI 繪製工具 | **Direct Tool Calling** |
| 跨越雜訊偏高快照、日誌、郵件或 Slack 討論串的多步驟讀取-篩選-再讀取鏈路 | **Code Mode** |
| 主程式 CLI 已內建原生 code mode（Codex、OpenCode、Pi） | **直接 / 原生模式**（避免層層套疊包裝） |
| 主程式 CLI 會即時全量載入 MCP Schema（Antigravity ACP、Kimi Code），或在延遲載入 CLI 上接了 30+ 個連結器工具 | **Code Mode**（搭配代理層逐次內部呼叫核准） |

這正是 Yardlet 的 `Settings > General > Tasks > MCP Code Mode`（`CodeModePreference`）預設為 **`Auto`** 而非全域開關的原因：對 Codex 與 Pi 為 **Off**，對 Claude Code 在連結器工具達到 30+ 個時轉為 **On**，對 Antigravity 及其他 Harness 則從第一個連結器起即為 **On**。完整實作已於 [Yardlet](https://github.com/zzunkie/yardlet)（[yardlet.app](https://yardlet.app)）開源。
