---
title: "不寫入設定檔，也能把 MCP 伺服器交給編碼代理"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet 以單一工作階段為單位，將內建的 MCP 伺服器交給 Codex、Claude Code 與 ACP 代理：前者透過啟動參數，後者透過請求欄位。全程不會寫入任何代理設定檔。"
---

我開發了 [Yardlet](https://github.com/zzunkie/yardlet)，這是一款免費、開源的 Mac 應用程式，可以在單一視窗中並行執行 Codex 與 Claude Code 等編碼代理。代理能從 Yardlet 取得幾項工具：可供操作且讓你即時觀看的瀏覽器面板、檢視你其他任務的能力，以及只需登入一次的連結器。這一切都透過應用程式套件內的一個小型 MCP 伺服器 `yardlet-mcp` 提供。

一般要讓代理使用 MCP 伺服器，做法是把它註冊到代理的設定檔裡：Claude Code 用 `claude mcp add`，Codex 則在 `config.toml` 加入 `mcp_servers` 項目。Yardlet 不這麼做。它在每個工作階段啟動時，透過該代理接受的單次工作階段機制把伺服器傳進去。這篇文章說明為什麼這樣設計，以及各個代理支援什麼方式。

## 為什麼不寫入設定檔

開發初期，我曾考慮過一些能讓 Yardlet 與代理綁定更深的功能：接管核准流程的 hook、每輪對話附帶的效能數據。最後我都放棄了。Yardlet 執行的是每個代理自己的 CLI，它為工作階段所做的調整只存在於該進程內，透過啟動參數或環境變數傳遞。我希望兩件事始終成立：

- Yardlet 新增的功能都能在它的設定裡關掉，而且無論開或關，代理本身的檔案都不會被改動。
- 只要退出 Yardlet 或將它拖進垃圾桶，各個代理、它們的登入狀態與對話紀錄都會維持原樣。

如果把伺服器寫進代理的設定檔，第二點就會被打破。無論是不是在 Yardlet 裡，每個工作階段都會啟動這個伺服器。當 Yardlet 關閉時，它仍然會列出瀏覽器工具，然後對每一次呼叫回傳錯誤。把應用程式刪掉後，設定項目還留在那裡，指向一個已經消失的指令。

## 各個代理接受的單次工作階段方式

**Claude Code** 支援 `--mcp-config <file>`。Yardlet 會為每個工作階段寫入一個暫存檔案，在其中指定伺服器以及該工作階段的環境變數 token：

```json claude-<session>.json
{
  "mcpServers": {
    "yardlet": {
      "type": "stdio",
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      }
    }
  }
}
```

直接傳入 JSON 字串參數雖然也行得通，但 token 會暴露在進程清單裡。因此檔案會放在該次 Yardlet 執行期的暫存目錄下，且權限僅限目前使用者開啟。Yardlet 正常結束時會將其清除；若異常當機而殘留，下次啟動時也會清掉。這個參數會放在指令列的最後面，因為它可以接受多個值，避免後面的參數被誤判成它的項目。我沒有傳入 `--strict-mcp-config`，因為那會忽略你自己註冊的伺服器。你的伺服器會與 Yardlet 的伺服器一併載入，只有一個例外：當某個 Yardlet 連結器所連的位址與你自己的 Claude 伺服器重複時，Yardlet 會透過 `--settings` 在該進程中停用重複的伺服器，避免代理同時看到兩份相同服務。這同樣是透過啟動參數傳遞。

**Codex** 以 App Server 方式執行，`thread/start`、`thread/resume` 與 `thread/fork` 都能針對該執行緒傳入一個 `config` 物件：

```json config in thread/start
{
  "mcp_servers": {
    "yardlet": {
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      },
      "tool_timeout_sec": 1800
    }
  }
}
```

Codex 會將它合併在使用者設定之上。我曾用暫存家目錄測試過，在 `config.toml` 裡放了一個自己的伺服器：`mcpServerStatus/list` 顯示兩者都有連線。這裡加上逾時設定，是因為瀏覽器工具呼叫可能需要等待網頁載入，耗時比 Codex 的預設逾時還長。

**ACP 代理**（OpenCode、Kimi Code、Grok Build、Hermes）在 `session/new` 與 `session/load` 中接受 `mcpServers` 欄位。該協定規定它們必須支援 stdio 伺服器。在暫存家目錄的測試中，OpenCode 確實依照這個欄位啟動了伺服器並查詢了工具清單。

**Cursor Agent、Antigravity CLI、Pi 與 Muse Code** 則沒有這類介面。Yardlet 與它們溝通的介面沒有針對單一工作階段指定 MCP 伺服器的欄位，它們只會從自己的設定檔載入。因此這些代理的任務在 Yardlet 裡執行時不會帶有這些工具。我寧可讓這些任務不使用工具，也不願改動代理的設定檔。

## Antigravity 載入了它，但也留下了紀錄

Antigravity 差一點就成功了。它的 CLI 會從任何透過 `--add-dir` 傳入的資料夾載入 `.agents/mcp_config.json`，所以 Yardlet 可以傳入一個自己的資料夾讓伺服器順利載入。但我接著檢查了 CLI 寫進磁碟的內容：它把那個資料夾記錄在對話的 `workspace_uris` 裡，當你在終端機繼續這段對話時，它會把那個資料夾帶回來並試圖重新載入該伺服器。這代表在 Yardlet 之外接續對話時，CLI 還是會嘗試載入 Yardlet 的伺服器。當天我就把這個改動還原了，沒有讓它進入正式版本。

從那之後，我評估的標準不再只是伺服器能不能載入，而是代理會把什麼寫進磁碟。以上三種支援的機制，伺服器都不會出現在代理的任何檔案裡。它們的對話紀錄只會保留代理呼叫工具的過程，就像其他任何工具呼叫一樣；在 Yardlet 之外接續工作階段時，單純只是不再有這些工具而已。

## 將 token 鎖定在對應的工作階段

這個伺服器本身做的事情很少。它向執行中的應用程式查詢該任務的工具清單，並透過本機 socket 轉發每一次呼叫；實際操作瀏覽器與連結器的是應用程式本身。每個工作階段都會在伺服器的環境變數中拿到一組隨機的 256-bit token。應用程式只會在以下條件全部符合時才執行呼叫：token 與任務 ID 相符，且連線的進程隸屬於 Yardlet 為該任務啟動的代理（該任務的 Claude Code 進程、Yardlet 啟動的 Codex App Server 之一，或是 ACP 代理對應的 Yardlet 本身）。同一使用者的其他進程或許能從環境讀取到 token，但無法從其他地方拿它來發起呼叫。核准機制也留在代理本身，使用 Claude 的權限卡片或 Codex 的核准原則，Yardlet 不會重複詢問。

## 移除之後會留下什麼

代理的設定檔裡什麼都不會留下。Yardlet 自己的檔案都列在 README 裡：`~/.yardlet`（任務、草稿）、`~/Library/Application Support/Yardlet`（瀏覽器設定檔）、它的日誌與快取，以及鑰匙圈中名稱帶有 Yardlet 的連結器項目。如果你開啟了「闔上螢幕蓋時維持任務運作」選項，刪除應用程式前請先關閉它，否則即使應用程式不在了，macOS 仍會保留該背景項目。
