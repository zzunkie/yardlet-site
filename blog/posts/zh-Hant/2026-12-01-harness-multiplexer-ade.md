---
title: "「Harness」到底是什麼？拆解編碼代理技術堆疊的四個層級"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "程式設計代理 harness, AI harness 是什麼, 智能體開發環境, ADE, 多工器, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "大家把 harness、multiplexer、orchestrator 和 ADE 用在同一套架構的不同位置。將編碼代理堆疊拆成四個層級，能看清為什麼名詞不斷撞車、為什麼第 3 層的權宜之計會過期，以及第 4 層真正該做什麼。"
---

11 月 30 日，Theo Browne [發文說](https://x.com/theo/status/2127339634900578580)：「我放棄了，你想把 T3 Code 叫成 harness 就叫吧。」這一句話道盡了編碼代理周邊的名詞已經有多混亂。CLI 執行環境叫 harness；一組 skills、hooks 和提示詞規則叫 harness；一款把 Claude Code 和 Codex 並排跑起來的桌面應用程式，被叫成「harness 的 harness」、orchestrator、agent multiplexer、control surface、workbench，或是 ADE（Agentic Development Environment）。

![Theo Browne 的 X 貼文：「I give up. You can call T3 Code a harness.」](/blog/assets/theo-harness-tweet.png)

同一個詞不斷被拉長套用，是因為現代編碼代理的配置其實包含**四個不同的層級**，而在實務上，這些層級又常常互相跨界。

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## 四個層級一覽

| 層級 | 負責項目 | 範例 |
| --- | --- | --- |
| **Layer 1：模型（Model）** | 權重、推論、原始 token 生成 | Claude、GPT、Gemini、開放權重模型 |
| **Layer 2：核心 Harness（Core Harness）** | 代理迴圈本身：工具執行、檔案編輯、shell 指令、上下文壓縮、權限提示、對話紀錄 | 供應商自帶：Claude Code、Codex、Antigravity CLI、Kimi Code、Grok Build。獨立專案：OpenCode、Pi、Hermes Agent |
| **Layer 3：次級 Harness（Sub-Harness / 工作流覆蓋層）** | 疊加在核心 harness 之上但不替換其執行檔的一切：規則、skills、hooks、領域上下文與編排流程 | `AGENTS.md`、`CLAUDE.md`、skill 套件、hooks、`superpowers`、`oh-my-claudecode`、`oh-my-opencode`、`gstack` |
| **Layer 4：外層工作區（Outer Workspace）** | 圍繞第 1 到第 3 層，整理多個工作階段、帳號、差異檢視、瀏覽器、共用 MCP 連結器或遠端裝置 | PTY 多工器（`tmux`、`cmux`）、協定直連工作台（`Yardlet`、`T3 Code`）、遠端／團隊工作階段橋接工具 |

## 第 1 層與第 2 層：模型與核心 Harness

**核心 harness** 就是代理架構本身：這個執行期把語言模型變成編碼代理，負責推動迴圈、呼叫工具、壓縮上下文、落實權限控管，並將工作階段保存至磁碟。

核心 harness 已經分化成兩種鮮明的型態：

- **供應商自帶的 harness**，由實驗室將模型與執行期一併推出（Claude Code、Codex、Antigravity CLI、Kimi Code、Grok Build）。針對該實驗室模型調校的提示詞快取、壓縮策略與工具載入改進，往往最先在這裡上線。
- **獨立的 harness**，透過 API 或既有登入串接模型，從零建構代理迴圈（OpenCode、Pi、Hermes Agent）。開發者選用它們，是為了自由切換模型、直接檢視迴圈原始碼，或高度客製化執行環境。

這兩者都位於第 2 層，因為它們掌握的都是模型迴圈本身。

近期的基準測試也顯示，跨前沿模型並不存在單一「最強」的 harness。在 Google DeepMind 的 [MultiVerse 基準測試](https://arxiv.org/abs/2611.37957)中（涵蓋 12 個模型、35 個模擬服務與 809 個工具，分別在一個裸迴圈與四款終端使用者 harness——OpenCode、OpenClaw、OpenHands 與 Hermes——下評估），沒有任何一款 harness 始終領先。平均而言，終端使用者 harness 的表現與單純的模型加工具迴圈幾乎相同，儘管在特定「模型＋環境」組合上有明顯加分，也在另一些組合上掉分。強大的模型不依賴單一神奇 harness，而幫得到某個模型的 harness，換到另一個模型上反而可能幫倒忙。

## 第 3 層：次級 Harness（以及為什麼四種截然不同的東西混在這裡）

第 3 層是整個堆疊裡最擁擠、變動最快的層級。幾乎沒人自己訓練第 1 層模型，維護第 2 層 CLI 執行期的團隊也相對稀少。相較之下，第 3 層大多只是純 Markdown、腳本和 hooks，因此開發者每週都在 GitHub 上釋出新的 skill 套件、審查迴圈與多代理配置，並統稱為「我的 harness」。

今天大家口中的「harness engineering」，指的大多就是第 3 層。不過，如果只按檔案類型分類第 3 層，反而會掩蓋真正關鍵的差異。更有用的切法，是按**解決什麼問題以及有效期限多長**來區分：

| 第 3 層類型 | 解決的問題 | 範例 | 有效期限 |
| --- | --- | --- | --- |
| **1. 模型或 CLI 版本的權宜補丁** | 修補特定世代模型或 CLI 版本的怪癖、錯誤或缺漏功能 | 防止模型提早停下的 hooks、為舊版 CLI 補上的第三方記憶或工具搜尋 shim、針對特定 CLI 的提示詞繞道寫法 | **最短。** 往往在下一次模型或 CLI 更新就過期，甚至會反過來拖累新模型 |
| **2. 預設慣性與品味校正** | 修正即便模型更聰明依然存在的制式 LLM 習慣 | 寫作語氣與去套話 skills、UI 設計工藝規範、程式碼風格與測試標準 | **長。** 更聰明的模型仍會偏向平均風格，因此你自己的品味必須明確寫出來 |
| **3. 複雜工作流與多步驟編排** | 將多步驟任務拆解成規格、計畫、測試、獨立審查與角色交接 | `superpowers`、`gstack`、`oh-my-claudecode`、`oh-my-opencode`、自訂協調者－工作者管線 | **中至長，形態會演變。** 通用迴圈會被第 2 層吸收；團隊專屬的審查關卡會留下 |
| **4. 領域脈絡與硬性護欄** | 提供模型權重永遠不會內建的在地事實、儲存庫規則與安全邊界 | 儲存庫 `AGENTS.md`、公司背景脈絡、部署檢查表、阻擋破壞性指令的確定性 hooks | **永久。** 再強的未來模型都不會憑空知道你的私有程式碼庫、團隊成員或部署紅線 |

第 3 層之所以混亂，很大一部分是因為大家把這四類東西全塞進同一個資料夾。純文字指令檔在 Claude Code、Codex 與 OpenCode 之間還算好搬移；但版本專屬補丁、hook 格式與外掛 API 卻緊緊綁死某一款核心 harness，一旦第 1 層或第 2 層往前走，它們就會迅速腐壞。

## 第 4 層：外層工作區

當你開始跨多個儲存庫或多個帳號同時跑好幾個工作階段，就需要一個外層來整理它們。第 4 層本身也已經分化出至少三種形態：

- **PTY 多工器**（`tmux`、Ghostty 分割窗格，以及面向代理的終端機如 `cmux`）。每個 harness 跑在一個終端機窗格裡，外層工具透過監看輸出或 OSC 跳脫序列來判斷等待狀態。好處是零轉接延遲、保有各 CLI 原生 TUI；代價是只能拿到終端機純文字，而不是具備型別的事件。
- **協定直連工作台**（透過結構化 CLI 協定連線的桌面應用程式）。應用程式不靠擷取 PTY 畫面，而是直接說各個 harness 的機器協定。在開發 [Yardlet](https://github.com/zzunkie/yardlet) 的過程中，我們用 6 種傳輸協定接上了 10 個內建 harness：`codex app-server --stdio`（Codex）、`stream-json`（Claude Code、Cursor Agent）、ACP（OpenCode、Antigravity CLI、Kimi Code、Grok Build、Hermes Agent）、MSP（Muse Code）與 RPC（Pi）。結構化事件讓原生核准卡片、手機核准、多帳號額度路由與共用面板成為可能，代價則是得跟著上游 CLI 的演進持續維護轉接層。
- **工作階段橋接與遠端介面**，不試圖做成完整的桌面 IDE，而是將執行中的 CLI 工作階段延伸到手機、瀏覽器或團隊聊天串流中。

## 正在層級之間成形的協定

這些邊界之所以越來越容易說清楚，原因之一是有幾個關鍵元件正陸續從單一 harness 中畢業，變成跨層級的共通協定或慣例：

- **MCP（Model Context Protocol）** 橫跨第 2、3、4 層。就像編輯器界的 LSP，它已不再屬於任何單一 harness。第 2 層執行期原生支援它、第 3 層工作流呼叫它的工具，第 4 層工作區則能跨所有 CLI 掛載共用的 MCP 伺服器。
- **ACP（Agent Client Protocol）** 瞄準第 2 層與第 4 層的交界。我們接進 Yardlet 的十個 harness 裡，已經有五個（OpenCode、Antigravity CLI、Kimi Code、Grok Build 與 Hermes Agent）支援 ACP，其餘則仍使用各自的傳輸協定（`app-server`、`stream-json`、MSP、RPC）。隨著 ACP 日趨成熟，第 4 層支援多個 harness 的轉接成本會持續下降。
- **`AGENTS.md` 與 `SKILL.md`** 雖然不是網路傳輸協定，卻在第 3 層扮演了類似角色，讓儲存庫規範與可重用 skills 能跨不同 CLI 共用，而不必為每個工具重寫一份。

當這些跨層標準站穩腳步，單獨替換其中任何一層、不必整套重來，就會容易得多。

## 為什麼這些層級在實務上常模糊並互相干擾

乾淨的分層圖讓整個堆疊看起來井井有條，但真實世界的工具無時無刻不在跨界。正是這種重疊讓名詞始終講不清楚。

**第 2 層與第 3 層持續互相拉扯。** 最初以第 3 層外掛或提示詞繞道出現的模式（記憶檔、skill 載入、子代理委派、工具搜尋、生命週期 hooks），經常被第 2 層吸收成 CLI 內建功能。與此同時，重度第 3 層外掛又會透過 hooks 與注入指令去覆寫第 2 層的預設迴圈，結果 CLI 一個小更新就可能在一夜之間把第 3 層整套弄壞。

**第 4 層工具也常往下伸手到第 2 層與第 3 層。** 為了追蹤工作階段狀態、發送通知或塞進自己的工作流主張，許多外層工作區會把 hooks 寫入 `~/.claude/settings.json`、把全域 skill 檔案丟進 harness 設定資料夾，或改寫共用的 MCP 設定檔。一旦第 4 層應用程式動了你的第 2 層與第 3 層檔案，它就開始表現得像個次級 harness，不只會跟你自己寫的規則打架，換試其他工具時還會留下一地殘留物。

## 第 4 層真正該做的事（以及這如何形塑了 Yardlet）

無論在個人開發還是公司工作裡，我都不斷更換並實驗第 2 層與第 3 層。不同任務適合不同模型與 harness，過時的補丁會被刪掉，儲存庫規則幾乎每週都在演進。

正因第 1、2、3 層一直在動，我不認為第 4 層該試圖把所有人鎖進一款厚重、主見強烈的 ADE。第 2 層以上的工作流本來就因人而異：有人在 `tmux` 裡如魚得水，有人偏好幾個獨立的小工具，而且現在有了編碼代理、打造個人化軟體的成本大幅下降，越來越多人會為自己量身打造外層環境。

第 4 層真正重要的，是保持為一層**輕量、無侵入的外殼：讓你自由抽換第 1、2、3 層，同時在周圍提供紮實的日常便利**。落到實作上，就是在啟動時以單次進程的方式傳遞暫時設定與 MCP 伺服器（`--mcp-config`、執行緒 `config`、ACP `mcpServers`），絕不寫入 `~/.claude` 或 `~/.codex`，並把改善體驗的功能（結構化核准卡片、多帳號額度路由、共用的差異／瀏覽器／模擬器面板、手機遠端存取）乾乾淨淨地留在各 CLI 檔案之外。如果下個月你覺得終端機多工器或另一套工具更順手，移掉第 4 層時，你的第 2 層執行期與第 3 層規則都應該毫髮無傷。

正是這條原則形塑了 [Yardlet](https://github.com/zzunkie/yardlet)——我為了自己每天在 macOS 上工作所打造、以 Swift 與 AppKit 編寫的開源工作台（MIT 授權，介紹見 [yardlet.app](https://yardlet.app)）。我不預設單一 ADE 適合所有人。我把它做得輕量且不擋住第 1、2、3 層的路，讓想要協定層便利、又不想從零寫六套 CLI 傳輸轉接層的人可以直接拿來用，並且隨時都能乾脆俐落地離開。
