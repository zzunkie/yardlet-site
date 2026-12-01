---
title: "編碼代理桌面應用程式，實際上替 Claude Code 與 Codex 加了什麼"
slug: what-agent-apps-add
date: 2026-11-13
kind: "解析"
description: "同時執行多個代理的應用程式，必須知道每個代理正在工作、等待你，還是已經完成。九款應用程式分別用全域 hooks、指令包裝器、終端機訊號或代理自身的協定來解決，有些還會在系統提示詞中加入自己的文字。截至 11 月 13 日，各款工具做了什麼、在你的 Mac 留下什麼，以及閒置記憶體用量。"
---

我開發了 [Yardlet](https://github.com/zzunkie/yardlet)，這是一款免費、開源的 Mac 應用程式，可以在單一視窗中並行執行 Claude Code 與 Codex 等編碼代理。也就是說，這篇文章裡其中一款應用程式是我做的，閱讀時請把這點放在心上。我將文中的每一項敘述都連結到該應用程式截至 2026 年 11 月 13 日的固定 commit 程式碼或官方文件。查不到的地方，我也會直接說明。

同時執行多個代理的應用程式，必須知道每個代理此刻的狀態：正在工作、等待你回應，還是已經完成。Claude Code 與 Codex 原本都是為了直接操作而設計的，因此每款桌面應用程式都挑選了自己的偵測方式。這個選擇決定了應用程式會對代理加上什麼，以及在你停止使用後，你的 Mac 上會留下什麼。

除了 Yardlet 之外，本文列出的每一款都是商業產品，或是 GitHub 上至少擁有 10,000 顆星的開源專案成員。

## 應用程式如何得知代理正在做什麼

**寫進代理自身設定檔的 Hooks。** Claude Code 與 Codex 都允許你在工作階段的特定時機執行註冊好的指令：回合結束、代理需要權限、或送出通知時。兩者都將這項機制列為官方擴充點。Claude Code 會從每個專案共用的 `~/.claude/settings.json`、專案內的 `.claude/settings.json` 以及其他幾個位置讀取 hooks（[文件](https://code.claude.com/docs/en/hooks)）；Codex 則從 `~/.codex/hooks.json` 或 `~/.codex/config.toml` 的 `[hooks]` 區塊讀取，並在執行前要求你檢視並信任該 hook（[文件](https://learn.chatgpt.com/docs/hooks)）。寫在這裡的 hook 可以精準告知應用程式回合何時結束或何時跳出權限請求，即使代理是以原本的終端機介面執行也沒問題，而且任何支援 hooks 的代理都能套用。代價在於它的存放位置：放在全域設定裡的 hook 會在該代理的每一個工作階段執行——包括你在應用程式關閉時從終端機自行啟動的工作階段——而且就算你把應用程式拖進垃圾桶，除非有工具替你清掉，它依然會留在原地。Orca 與 Paradev（10 月前名為 Superset）就是採用這種做法，兩者都會讓自己的 hooks 在離開自家終端機時立刻結束退出。

**僅限單一進程的 Hooks。** 終端機應用程式可以在自己開啟的 shell 裡，透過 shell 函式或排在 `PATH` 前方的腳本，將自家的 `claude` 與 `codex` 放在真正的執行檔之前。包裝器接著只為那個進程注入 hooks：Claude Code 透過 `--settings <file>` 接收額外設定（[CLI 參考](https://code.claude.com/docs/en/cli-reference)），Codex 透過 `-c` 覆寫設定。cmux 就是這麼做的，不會動到你的設定檔。代價是你輸入的指令不再完全等同於實際執行的指令。今年 5 月，有個 cmux 版本在每次啟動 `claude` 時加上了 `--allow-dangerously-skip-permissions`，方便稍後按按鈕切換到略過權限模式。這個旗標本身不會開啟略過模式（Yardlet 也有傳入，見下文註 25），但在終端機介面裡卻讓普通的 `claude` 啟動流程走進了 Claude Code 的危險模式分支，詳見[這筆修正](https://github.com/manaflow-ai/cmux/pull/3564)。使用者在發布約一小時後[回報了問題](https://github.com/manaflow-ai/cmux/issues/3547)，維護者也在當天將它移除。

**來自終端機的訊號。** Claude Code 2.1.295 [加入了](https://github.com/anthropics/claude-code/blob/6e1e44f6433bfa17d198e932bff53373aa229eea/CHANGELOG.md#L1547-L1550) Program Status Protocol，這是一組終端機跳脫序列（OSC 7501），讓程式直接通知終端機目前是在工作中、等待使用者還是已完成；Codex 自 10 月合併的一筆變更起[也會回報這個訊號](https://github.com/openai/codex/pull/52725)。讀取這個訊號的終端機應用程式不需要在任何地方安裝額外東西。Herdr 應用程式完全只靠它；cmux 與 Orca 則是在 hooks 之外也同步讀取它（[cmux](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Sources/Workspace+ProgramStatus.swift#L8-L25)、[Orca](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L1-L14)）。限制在於只有較新版本的代理支援，且傳達的資訊比 hook 少：Claude Code 會送出狀態加一行簡短說明（例如等待核准的內容），而 Codex 目前只送出狀態本身（[Orca 的筆記](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L40-L50)）。

**代理自身的協定。** Claude Code 能以讀寫 JSON 事件的進程模式執行（`-p --input-format stream-json --output-format stream-json`），這也是 Claude Agent SDK 驅動它的方式。Codex 提供使用 JSON-RPC 的 [App Server](https://learn.chatgpt.com/docs/app-server)，也就是它自家 VS Code 擴充套件所用的介面。許多其他代理則支援 [Agent Client Protocol](https://agentclientprotocol.com)。透過這類協定驅動代理的應用程式能直接拿到結構化的回合、工具呼叫與核准請求資料，因此既不需要 hook，也不需要包裝器。T3 Code、Paseo、Vibe Kanban 與 Yardlet 走的是這條路，Orca 與 Paradev 的對話檢視也使用它。代價落在應用程式這一端：它必須自己繪製整個對話介面，而非直接呈現代理的終端機介面；它只能支援具備協定的代理，而且協定尚未開放的能力就只能等待上游補上。

## 除此之外還會夾帶什麼

掌握代理狀態只是其中一部分。有些應用程式還會把自己的文字加進系統提示詞，讓代理知道自己正跑在這個應用程式裡面：例如怎麼連結 Pull Request、怎麼把工作交給另一個代理。這樣確實可行，但也意味著你對話的對象已經不完全是它在官方應用程式裡的樣子。有些則會把 skills 安裝進代理的全域 skills 資料夾；有些會把自己的資料夾標成信任路徑寫進代理的設定檔。

## 九款應用程式比較（截至 11 月 13 日）

下表聚焦於 Claude Code 與 Codex；其中多數應用程式也支援其他代理。

| 應用程式 | 偵測代理狀態的方式 | 寫入代理自身設定檔的內容 | 在系統提示詞中加入自家文字 | 閒置記憶體[^1] |
|---|---|---|---|---:|
| cmux 0.65.2.2 | 包裝器為各進程傳入 hooks[^2]，以及 OSC 7501 | 預設不寫入[^3] | 否[^4] | 193 MiB |
| Conductor | 未公開文件 | 未公開文件[^5] | 是[^6] | 153 MiB |
| Herdr app 0.1.15 | OSC 7501 | 無[^7] | 否 | 77 MiB |
| Orca 1.4.257 | 全域設定檔中的 hooks，以及 OSC 7501 | Hooks、狀態列與信任清單項目[^8] | 否[^9] | 675 MiB |
| Paradev 2.0.8（原 Superset） | 全域設定檔中的 hooks | Hooks 與 skills[^10] | 否[^11] | 259 MiB |
| Paseo 0.15.4 | Agent SDK 與 App Server 事件 | 若保留導覽預設，會寫入 skills[^12] | 否[^13] | 537 MiB |
| T3 Code 0.1.9 | Agent SDK 與 App Server 事件 | 無[^14] | 是，每個工作階段皆加入[^15] | 532 MiB |
| Vibe Kanban 0.1.44 | stream-json 與 App Server 事件 | 預設不寫入[^16] | 否[^17] | 未量測 |
| Yardlet 0.11.11 | stream-json 與 App Server 事件 | 無 | 其 MCP 伺服器的說明文字[^18] | 53 MiB |

[^1]: 首次啟動後的閒置記憶體，出自[我 11 月 9 日與 10 日的量測](/blog/agent-apps-memory-cpu.html)，測試機器為同一台 MacBook Pro（M1 Pro，16 GB），當時版本為 cmux 0.65.2、Herdr 0.1.14、Orca 1.4.254、Superset 2.0.6、Paseo 0.15.3、T3 Code 0.1.7 與 Yardlet 0.11.10。Conductor 與 Superset 停在登入畫面。細節見下文。
[^2]: 在 cmux 的終端機裡，`claude` 是一個 shell 函式，`codex` 則是排在 `PATH` 前方的 shim（[函式](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/shell-integration/cmux-zsh-integration.zsh#L558-L596)、[shims](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Packages/macOS/CmuxTerminal/Sources/CmuxTerminal/Spawn/TerminalSurfaceAgentCommandShimDefinition.swift#L20-L29)）。Claude 包裝器會在 `~/.cmuxterm/claude-settings/` 下寫入設定檔並以 `--settings` 傳入（[資料夾](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L1218-L1234)、[啟動](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2434-L2448)）；Codex 包裝器以 `-c` 傳入每個 hook，並加上 `--dangerously-bypass-hook-trust`，這只會略過 Codex 對這些 hooks 的信任審查，並非略過指令核准（[原始碼](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+CodexFireAndForgetHooks.swift#L169-L220)）。在 cmux 之外執行時包裝器會直接透傳。
[^3]: 只有在你主動執行 `cmux hooks codex install` 時，它才會寫入 `~/.codex/hooks.json` 並在 `config.toml` 開啟 hooks（[原始碼](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+AgentHookCatalog.swift#L7-L27)）。啟動 Claude 與 Codex 時也會附上 cmux 的 Computer Use MCP 伺服器，除非你設定 `CMUX_COMPUTER_USE_MCP_DISABLED=1`（[Claude](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2394-L2411)、[Codex](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-codex-wrapper#L360-L382)）。透過 Settings › Automation 可以關閉 Claude 與 Codex 整合。
[^4]: 只有 `cmux claude-teams` 指令會附加一段簡短提示（[原始碼](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+ExecutableResolution.swift#L287-L318)）。
[^5]: Conductor 為閉源軟體。其文件未說明是否會寫入 `~/.claude` 或 `~/.codex`；它自身的設定放在 `~/.conductor/`（[設定文件](https://www.conductor.build/docs/reference/settings/reference)）。它內建了一份自己的 Claude Code 與 Codex，但也能改用你本機安裝的版本（[harnesses](https://www.conductor.build/docs/reference/harnesses)）。
[^6]: 「Conductor 會注入系統提示詞，向代理說明它正在 Conductor 內部執行」（[FAQ](https://www.conductor.build/docs/faq)）。儲存庫也可以透過 `prompts.general` 自行新增。
[^7]: 它的核心「不會從螢幕文字猜測，也不會辨識代理品牌。沒有主動回報狀態的程式就沒有狀態」（[herdr-core](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/README.md#L136-L142)），因此 Claude Code 需為 2.1.295 或更新版本。它會在每個終端機裡設定幾個自己的環境變數（[原始碼](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/crates/herdr-core/src/api/run.rs#L211-L249)）。獨立的 Herdr TUI 另外提供選用整合，會加入一個 `SessionStart` hook 並附有移除指令（[文件](https://herdr.dev/docs/integrations/)）。
[^8]: 會在 `~/.claude/settings.json` 與 `~/.codex/hooks.json` 寫入 hooks（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-service.ts#L186-L228)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/reconciliation/codex-real-home-hook-install.ts#L129-L190)）；若你原本沒有設定，會加上 Claude 的 `statusLine`（[原始碼](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/statusline-install.ts#L15-L39)）；在 `~/.codex/config.toml` 寫入對自家 hook 的信任項目，避免 Codex 要求你審查（[原始碼](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/installation/codex-hook-local-install.ts#L120-L134)）；以及在 `~/.claude.json` 與 Codex 設定檔裡替自家工作區寫入資料夾信任（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/claude-folder-trust-file.ts#L86-L98)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/trust/toml/config-toml-project-trust.ts#L17-L30)）。這些 hooks 在 Orca 外部也會觸發，但會立刻退出（[腳本](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-script.ts#L97-L105)）。關閉 Settings › Agents › Agent status hooks 會將它們移除（[文件](https://orca.dev/docs/agents/hooks-memory)）。
[^9]: 它的對話檢視保留 Claude Code 原本的系統提示詞，也不會對 Codex 傳送 developer instructions（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/structured/launch/claude-structured-launch-resolution.ts#L79-L87)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/structured/turns/codex-structured-turn-start.ts#L121-L130)）。
[^10]: 每次啟動都會把 hooks 寫入 `~/.claude/settings.json`、`~/.codex/hooks.json` 以及它支援的其他代理設定檔（[初始化](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/main/index.ts#L665-L680)、[hooks](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-claude-codex-opencode.ts#L85-L100)），並將 skills 寫入 `~/.claude/skills/superset/` 與 `~/.agents/`（[原始碼](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/managed-skills.ts#L9-L35)）。每個 hook 在未設定 `SUPERSET_HOME_DIR` 時不會執行任何動作（只有它自己的終端機才會設定該變數，見[防護](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-common.ts#L37-L43)），而 Settings › Agents 中針對各代理的「Paradev hooks」開關可將其移除（[開關](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/lib/trpc/routers/settings/index.ts#L1296-L1325)）。Claude 的 hooks 原本就有這道防護；這個開關與其他代理缺少的防護是在 8 月有[使用者發現 hooks 在一般終端機裡執行](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/plans/done/20260729-1500-agent-hooks-guard-and-per-agent-setting.md#L5-L16)後補上的。Skills 在其 Plugins 畫面中有獨立開關。它的 `claude` 與 `codex` 包裝器放在 `~/.paradev/bin`，僅在自家 shell 裡排在 `PATH` 最前方（[原始碼](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/shell-wrappers.ts#L135-L322)）。
[^11]: 未發現附加的系統提示詞。在 Paradev 終端機中，有個 Claude hook 會攔截工作階段中第一次發布 Artifact，改為建議使用 Paradev Page（[原始碼](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/templates/artifact-guard.template.sh#L6-L38)）。
[^12]: 它的導覽流程預設全部勾選，按下 Continue 會把 Paseo 的 skills 複製進 `~/.claude/skills` 與 `~/.agents/skills`（[導覽](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/app/src/onboarding/internal/orchestration-setup.ts#L33-L43)、[路徑](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/orchestration-skills/internal/paths.ts#L17-L24)）。在它終端機裡執行代理所用的 hooks 預設關閉，在外部不作用，關閉時也會移除（[預設值](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L681)、[防護](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/agent-hook-installer.ts#L136-L142)、[移除](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/terminal-agent-hook-setting.ts#L15-L41)）。
[^13]: 它自帶的提示詞設定預設為空（[原始碼](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L522-L524)）；開啟語音模式時會加入一段文字。保留導覽預設時，它也會將自己的 MCP 伺服器掛載到每個工作階段（[原始碼](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/agent/runtime-mcp-config.ts#L29-L58)）。
[^14]: 一切皆按單一工作階段傳入：Claude 透過 SDK 選項，Codex 透過執行緒設定（[Claude](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2043-L2111)、[Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L1416-L1474)）。
[^15]: Claude 工作階段會收到執行環境備註與 Pull Request 規則，在正常掛載 T3 MCP 伺服器的情況下還會加上委派規則（[原始碼](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2092-L2106)、[文字內容](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/runtimeInstructions.ts#L2-L4)）。Codex 每輪都會以 context 形式拿到相同內容，ACP 代理的提示詞則會包在 `<t3_code_instructions>` 裡（[Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L813-L826)、[ACP](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/orchestrationInstructions.ts#L76-L105)）。我沒有找到可以關閉它的設定。
[^16]: 它的 hooks 是進程內部的回呼函式（[原始碼](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L209-L259)）。你在 MCP 設定頁按儲存時會改寫 `~/.claude.json` 或 `~/.codex/config.toml`（[原始碼](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/server/src/routes/config.rs#L327-L398)）。它透過 `npx` 執行鎖定版本，而不是你本機安裝的 CLI（[Claude](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L149-L197)、[Codex](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/codex.rs#L446-L459)）。背後的公司已於[四月停止營運](https://www.vibekanban.com/blog/shutdown)，目前由社群維護。
[^17]: 有一項預設開啟的設定會在回合留下未提交變更時提醒代理 commit，另一項會在開啟 Pull Request 時請它撰寫說明（[文字](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/mod.rs#L9-L23)、[預設值](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/versions/v8.rs#L56-L63)）。
[^18]: 約 900 字元，Claude Code 與 Codex 會連同工具描述一併交給模型，再加上你自己在 Yardlet 指令中寫的文字（預設為空）。詳見下一節。

應用程式附加的 MCP 伺服器也會把文字放進代理的上下文，包括工具描述與部分伺服器說明：cmux 的 Computer Use 伺服器、T3 Code、保留導覽預設時的 Paseo，以及 Yardlet 都是如此。

文中程式碼連結指向所列版本，而 T3 Code、Paseo 與 Vibe Kanban 指向 11 月 12 日的 `main`；我已核對過所引用的預設值、啟動旗標與提示詞文字與標註版本一致。

有幾件事值得留意。那些會在全域設定寫入 hooks 的應用程式，也各自補上了還原方式：Paradev 在收到使用者回報後新增了開關並補齊缺少的防護、Orca 在關閉時會移除 hooks、Paseo 的終端機 hooks 則是預設關閉直到你主動啟用。而 cmux 證明了 hooks 其實根本不必寫進你的設定檔。

## 用同一套標準檢視 Yardlet

Yardlet 以 `--print --input-format stream-json --output-format stream-json` 執行 Claude Code，以 `app-server --stdio` 執行 Codex；OpenCode、Antigravity、Kimi Code、Grok Build 與 Hermes 則走 ACP（[Claude](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)、[Codex](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProcessTransport.swift#L86)）。它不註冊任何 hooks，也不會寫入 `~/.claude`、`~/.claude.json` 或 `~/.codex`。它的終端機面板啟動你的登入 shell 時只設定四個變數（`TERM`、`COLORTERM`，以及將 `PAGER` 與 `GIT_PAGER` 設為 `cat`），不會在代理指令前面塞任何包裝（[原始碼](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Runtime/ShellLaunchEnvironment.swift#L20-L28)）。

以下是 Yardlet 實際上會加進去的東西：

- **自家的 MCP 伺服器。** Yardlet 啟動的每個 Codex、Claude Code 與 ACP 工作階段都會透過該工作階段專屬選項掛上 `yardlet-mcp`，我在[先前的文章](/blog/mcp-server-without-settings.html)有詳細說明。代理因此會看到伺服器的說明文字——約 900 字元，說明如何使用瀏覽器與任務工具（[文字](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/YardletAgentTools/AgentToolCatalog.swift#L84-L100)）——以及最多 46 個內建工具的描述（其中 21 個屬於瀏覽器，見[清單](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L319-L334)），再加上你登入的任何連結器工具。
- **關閉工具的選項。**「設定 › General › Agent browser tools」可將瀏覽器工具（20 個，若有已存密碼則是 21 個）從後續啟動的工作階段中移除（[設定](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/YardletSettings.swift#L316-L319)）；關閉「Share the terminal with agents」可再少 1 個；連結器也能針對單一任務關閉。其餘 24 個工具與說明文字仍會保留：目前還沒有完全不掛載該伺服器的開關（[原始碼](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L151-L152)）。
- **Claude Code 的啟動選項。** Yardlet 自己的任務、工作階段與設定工具會透過 `--allowedTools` 預先核准，因此 Claude Code 呼叫它們前不會逐次詢問（[原始碼](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L35-L39)）。除非你在設定中開啟，否則 claude.ai 帳號內建的連結器會保持關閉，因為 Yardlet 的連結器是所有帳號共用的（[原始碼](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L172-L178)）。此外，若某個 Yardlet 連結器連線到與你自訂 MCP 伺服器相同的位址，該伺服器會透過 `--settings` 在該進程中被排除（[原始碼](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L58-L62)）。
- **權限模式。** Yardlet 會為每個 Codex 執行緒設定模式，除非你改選其他模式，否則預設為 Ask for approval；因此你 `config.toml` 裡的預設值只有在選擇 Custom 時才會生效（[執行緒](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProtocol.swift#L74-L89)、[選項值](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/CodexCapabilities.swift#L108-L150)）。對 Claude Code 則會傳入 `--allow-dangerously-skip-permissions`，以便你稍後將工作階段切到 Bypass；工作階段啟動時仍是 Claude Code 的預設模式（[原始碼](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)）。
- **Yardlet 指令。** 你在設定中寫的文字會送給支援單次工作階段額外指令的代理（Claude Code、Codex、Grok Build、Pi 與 Antigravity），分別附加到 Claude Code 的系統提示詞，或作為 Codex 的 developer instructions。除非你自己寫內容，否則這裡是空的，Yardlet 不會在裡面私自加字（[原始碼](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/YardletInstructions.swift#L181-L184)）。唯一例外是預設關閉的選用功能「每日路由評估（daily routing evaluation）」，開啟後會加上一段簡短說明，建議哪種工作該派給哪個代理與模型（[預設值](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/RoutingEvaluation.swift#L120)）。

走協定路線在這裡一樣有代價。Cursor Agent、Pi 與 Muse Code 沒有辦法在單一工作階段接收 MCP 伺服器，因此它們在 Yardlet 裡的任務沒有這些工具。此外，Yardlet 呈現的是自己繪製的對話介面，而不是 Claude Code 或 Codex 原生的終端機 UI。

## 閒置記憶體

表格的最後一欄取自[我 11 月 11 日發布的文章](/blog/agent-apps-memory-cpu.html)，量測於 11 月 9 日與 10 日、同一台 MacBook Pro（M1 Pro，16 GB，macOS 15.6.1）。每款應用程式都在空白家目錄下首次開啟，靜置一分鐘後採樣兩分鐘；記憶體為 macOS 歸帳給該應用程式的所有進程之 `phys_footprint` 總和，也就是「活動監視器」顯示的數字。代理 CLI 是替身腳本且不計入總量，因此沒有包含 Yardlet 啟動時開啟的 Codex App Server。Conductor 與 Superset（現為 Paradev）量測於登入畫面，cmux 當時正播放歡迎影片（第二次啟動時為 168 MiB）。Vibe Kanban 未納入那次測試。

十個任務同時串流時，Yardlet 用掉 214 MiB、T3 Code 為 867 MiB、Paseo 為 987 MiB；其餘幾款未跑負載測試。那篇文章裡有每輪完整數據、Yardlet 表現較差之處，以及數字沒有涵蓋的部分。

## 檢查你自己的 Mac

如果你試用過上面幾款應用程式，以下指令可以查出它們留下了什麼：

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

應用程式寫入的 hook 通常會檢查只有自家終端機才會設定的環境變數，所以查到它並不代表它在你其他工作階段有做什麼事。如果想清掉，在該應用程式仍有提供開關的前提下，透過它自己的開關移除會是最安全的做法。

## 本文未涵蓋的部分

這篇主要是閱讀原始碼與官方文件；除了先前記憶體量測時實際跑過的紀錄外，我並沒有逐一執行每款應用程式去觀察磁碟寫入。我無法檢視 Conductor 的原始碼，而且各應用程式在刪除後如何處理這些檔案也查不到文件說明，因此未列入表格。這裡每一款應用程式幾乎隔幾天就發新版。如果文中有任何錯誤或過時之處，歡迎[開一個 Issue](https://github.com/zzunkie/yardlet/issues)，我會在文中加註日期更正。
