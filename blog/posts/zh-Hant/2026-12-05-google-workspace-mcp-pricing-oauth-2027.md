---
title: "Google Workspace MCP 完整解析：定價、Personal Mode OAuth、Form Elicitation 與 2027 AI 條款"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, Google Workspace MCP 定價, Google Workspace MCP Personal Mode, Google Workspace MCP OAuth, is_agentic, Workspace AI Tools Addendum 2027, MCP form elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "依據官方一手文件與實際端點探測，拆解 Google 正式版 Workspace MCP 伺服器：為何每日 5,000 單位只夠 500 次 Gmail 搜尋、Scaled Tier 計費與 CASA 審查、Personal Mode OAuth 限制、無狀態 Form Elicitation，以及 2027 年 2 月生效的 AI Tools Addendum。"
---

2026 年 11 月 24 日，Google 將九個官方 Workspace Model Context Protocol（MCP）伺服器與 Workspace CLI（`gwscli`）推向正式版（GA）。官方公告亮出了三個誘人的重點：每天 5,000 次免費請求、單頁完成的 Personal Mode OAuth 設定，以及更精簡的 OAuth 驗證流程。

不過，當我們把一款本機桌面代理用戶端搬上官方 MCP，並檢視多使用者代理應用程式連往 Google Workspace 的整條路徑時，官方一手文件（`workspace.google.com/terms/ai-tools/`、`developers.google.com/workspace/guides/quota-pricing`、`gmail/api/guides/quotas`）加上對線上 `/mcp/v1` 端點的實測，揭露出六項很容易實作到一半才撞上的架構限制。

```diagram gws-mcp-tracks
Shared Public OAuth App:
  is_agentic Client -> Standard Tier (5,000 units/day = 500 Gmail searches globally) -> Scaled Tier (0 free MCP units, $5/1k searches on dev card + annual CASA)

Per-Account Personal Mode + Separate Human UI:
  Human UI (Standard ID, Calendar REST / IMAP) -> Per-account Personal Mode (is_agentic=true, 5,000 free units/user) -> Stateless /mcp/v1 + Form Elicitation ($0/yr, no CASA)
```

## 九個 GA Workspace MCP 伺服器與個人 `@gmail.com` 支援範圍

我們在 2026 年 11 月 28 日直接探測了所有官方 GA 端點（`POST /mcp/v1`、`tools/list` 與 `/.well-known/oauth-protected-resource/mcp/v1`）：

| 服務 | 官方端點 | `/mcp/v1` 工具數 | `/mcp/v1self` 工具數 | 個人 `@gmail.com` |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | 支援 |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | 支援 |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | 支援 |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | 支援 |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | 支援 |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | 支援 |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | 唯讀（4 個寫入工具需 Workspace） |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | 支援 |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | 未提供 | 個人資料與聯絡人（`search_directory_people` 需 Workspace） |

先留意三個小細節，能省下好幾個小時的除錯時間：

- People API 的主機名稱不照命名規則走。`peoplemcp.googleapis.com` 會回傳 404，實際運作的主機是 `people.googleapis.com/mcp/v1`。
- 仍有兩項服務留在 Developer Preview。Classroom（`classroommcp.googleapis.com`）與 Universal Search（`workspacemcp.googleapis.com`）還是必須申請預覽資格。
- 一般 `@gmail.com` 帳號幾乎能用全部工具。現在不用付費 Google Workspace 網域就能使用 Workspace MCP，只有五個工具要求付費 Workspace 帳號：Chat 的四個寫入工具（`send_message`、`mark_as_read`、`mark_as_unread`、`update_notification_settings`）與 `search_directory_people`。

## 定價與配額：為何「每天 5,000 次請求」其實只有 500 次 Gmail 搜尋

Google 將 Workspace MCP 的用量切成兩層：免費且免綁定帳單帳號的 **Standard Tier**，以及 2027 年 4 月 1 日開始按量計費的 **Scaled Tier**。

Standard Tier 帳面上的額度是**每個 Google Cloud 專案、每項產品每天 5,000 個計費單位**。只要多位使用者共用同一個 OAuth 專案，配額文件裡的兩條規定就會讓帳面數字完全改觀：

1. **每次 Gmail 搜尋扣掉 10 個計費單位。**根據 [Gmail API 與 MCP 伺服器配額](https://developers.google.com/workspace/gmail/api/guides/quotas)，`search_threads` 與 `list_drafts` 每次呼叫都會消耗 10 個計費單位。在 Standard Tier 的共用專案下，全體使用者加總每天只有 **500 次 Gmail 搜尋**，超過後整個應用程式就會撞上 `429 RESOURCE_EXHAUSTED`。
2. **切入 Scaled Tier 後，MCP 的免費配額直接歸零。**直接呼叫 REST API 時，Scaled Tier 仍保留可觀的每日免費額度（例如 Gmail REST 每日 100 萬到 7,000 萬單位，Calendar REST 每日 100 萬單位）。反觀 MCP，專案一旦切換到 Scaled Tier，**Gmail、Calendar 與 Drive MCP 伺服器的每日免費單位全都變成 0**：從第一筆 `2xx` 呼叫就開始計費（每 1,000 個計費單位 `$0.10` 到 `$0.50`，換算下來 `search_threads` 每 1,000 次呼叫要 `$5.00`）。

若是付費雲端 SaaS，還能針對租戶限流，並把 Scaled Tier 費用攤進訂閱定價。但對免費或開源的本機桌面應用程式而言，內建單一共用 OAuth 專案幾乎走不通：待在 Standard Tier，全體使用者一天 500 次 Gmail 搜尋很快見底；轉進 Scaled Tier，別人的代理迴圈就會直接刷維護者的信用卡。

## OAuth、`is_agentic`、CASA 與 Personal Mode 的限制

### 不支援動態用戶端註冊（RFC 7591 / CIMD）

Google 的授權伺服器（`accounts.google.com/.well-known/oauth-authorization-server`）既未公開 `registration_endpoint`，也不支援 CIMD。每個 MCP 用戶端都必須使用預先註冊好的 Google Cloud OAuth 用戶端。

### Agentic 與 Standard 用戶端 ID 必須分開

Google Cloud Console 現在於 OAuth 用戶端設定中新增了核取方塊：**Use this client for an AI-powered agent**（`is_agentic`）。`Desktop app`（本機回環 `127.0.0.1` 搭配 PKCE，預設核發離線更新權杖）與 `Web application` 兩種用戶端都支援這項設定。

- 如果拿標準 OAuth 用戶端（`is_agentic = false`）呼叫 `/mcp/v1`，權杖交換本身會成功（`200 OK`），但接著呼叫 MCP 會回傳驗證錯誤（`invalid token`）。
- 如果產品同時包含人工操作的介面（例如直接呼叫 REST API 的傳統收件匣或行事曆分頁）與 AI 代理工作流程，Google 的 OAuth 用戶端政策要求準備**兩組獨立的用戶端 ID**：人工介面用 Standard 用戶端 ID，代理與 MCP 呼叫專用 Agentic 用戶端 ID。

### 使用官方 MCP 並不能讓公開 External 應用程式免除 CASA

GA 公告寫道，官方 MCP 伺服器「有助簡化 OAuth 驗證、雲端應用程式安全評估（CASA）與企業資安審查」。簡化並不等於豁免。

依照 [Google Workspace 使用者資料與開發者政策](https://developers.google.com/workspace/workspace-api-user-data-developer-policy)（條文已明確將 **MCP** 與 API 並列），任何要求受限權限範圍（`gmail.modify`、`drive.readonly`）的公開 External 應用程式，仍須通過完整的 OAuth 驗證與每年一次的 **CASA** 資安評估（AL1 起跳約每年 $500 到 $675+，若 Google 將應用程式調升到 AL2，費用還會再高）。公開 MCP 應用程式也必須檢查提示詞與回應中的提示注入風險，可採用 Google Cloud Model Armor，或提供有文件紀錄的自管防禦機制並讓使用者明確同意風險。

OAuth FAQ 中還有一條維運細節很容易讓團隊措手不及：若送審中的應用程式遭到**退件**（例如錯過 CASA 期限），Google 不會自動退回未驗證應用程式的 100 位使用者上限，而是直接完全中止未獲核准的敏感或受限權限 OAuth 存取。

### Personal Mode：設定很快，但有一條硬限制

針對個人使用者，Google 提供了單頁 Personal Mode 深層連結，一次完成建立或選取專案、啟用 Workspace API 與 MCP 服務、勾選 `is_agentic`，並核發 Desktop OAuth 用戶端，免去應用程式驗證、CASA、「未經驗證的應用程式」警告畫面，以及更新權杖 7 天過期限制：

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Personal Mode 讓每位使用者獨享每項產品每天 5,000 單位的免費 Standard Tier 配額。但代價很明確：**Personal Mode 用戶端只接受當初建立它的那一個 Google 帳號登入。**拿第二個 `@gmail.com` 或工作帳號向同一個用戶端授權，會立刻以 `error=client_user_mismatch` 失敗。這個模式也不可逆（Personal 專案之後無法轉成 External 或 Internal）；若企業 Workspace 管理員封鎖了建立 GCP 專案的權限（`resourcemanager.projects.create`），使用者仍需組織內部的 Internal 應用程式或管理員核准。

因此，凡是支援多個 Google 帳號的桌面工具，都必須**依 Google 帳號分別儲存 OAuth 用戶端憑證**，不能只存單一全域用戶端 ID。

## 2027 Workspace AI Tools Addendum 時程

[Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/)（2026 年 11 月 24 日更新）訂出三個明確日期：

| 日期 | 里程碑 | 實際影響 |
| --- | --- | --- |
| **2026-11-24** | GA 上線 | 9 個 MCP 伺服器與 `gwscli` 正式上線；每日 5,000 單位 Standard Tier 啟用。 |
| **2027-02-01** | 附加條款生效並執法 | AI 代理與 AI Harness 必須透過 Google MCP 或 `gwscli` 存取 Workspace 服務（禁止直接呼叫 REST 或刻意偽裝）。即使是 Scaled 專案，代理發出的直接 REST 請求也會被強行降回 Standard Tier 配額。 |
| **2027-04-01** | 完整配額與 Scaled 計費上路 | 未遷移專案退回 Standard 上限（`403`/`429`）。Scaled Tier 按量計費啟動，Gmail、Calendar 與 Drive 的每日免費 MCP 單位歸 0。 |

除了傳輸路徑，附加條款還有兩節直接影響系統設計：

- 「GWS Service」與「AI Harness」的適用範圍（第 1 節）。涵蓋所有接觸 Workspace 服務（Gmail、Drive、Docs、Sheets、Slides、Calendar、Chat、Tasks、Meet、Keep、Forms）的 AI 代理或編排層（「AI Harness」）。Google Analytics 與 Google Ads 不屬於 Workspace 服務，不受影響。沒有模型介入的人工操作 UI 分頁，可繼續透過獨立的 Standard 用戶端 ID 直接呼叫 REST API。
- 衍生技術資料 30 天上限與斷開即清除（第 2 節）。禁止在已授權的進行中任務以外保留 Workspace 使用者資料，將衍生技術資訊（如向量嵌入、記憶索引與組織圖譜）的保留期限限制在 **30 天**，禁止拿去訓練或蒸餾模型，且只要使用者中斷連線或撤銷權限，就必須立即刪除使用者資料與衍生技術資訊。

第 2 節的條文留下一塊不小的灰色地帶。多數使用者很自然地認為 Gmail 與 Drive 裡的信件和檔案屬於自己或公司，並期待代理能在數週的連續工作裡記住或建立索引。但附加條款把界線畫在任何第三方 AI 工具將 Workspace 資料複製進持久記憶庫或長期 RAG 索引的行為上，條文也未替企業自建 Internal 代理的記憶，或使用者 Mac 本機上的編碼代理對話紀錄檔寫出明文豁免。在 Google 釐清這些邊界案例之前，最保險的做法是針對應用程式能掌控的所有快取、索引與權杖強制套用 30 天 TTL 與斷線立即清除，並優先透過 `/mcp/v1` 做無狀態隨需讀取，避免背景持續同步。

## 在 `/mcp/v1` 傳輸協定上踩到的四個陷阱

就算搞定 OAuth 與計費，實際呼叫 Google 的 `/mcp/v1` 端點時，還有四個協定細節值得提前處理。

1. **無狀態純 `POST` 協定與必填的 `_meta` elicitation 宣告。**`/mcp/v1` 會拒絕 `GET`（`405`），不使用 `Mcp-Session-Id`，要求標頭帶上 `MCP-Protocol-Version: 2026-07-28`，且每次 `tools/call` 都必須加上 `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }`。漏掉這項宣告，任何敏感操作（寄送外部郵件、更新共用行程或將檔案移到垃圾桶）都會立即回傳 JSON-RPC 錯誤 `-32021`（`MissingRequiredClientCapability`）。改用 `/mcp/v1self` 雖能避開 elicitation，但 Gmail 的 `/mcp/v1self` 少了五個工具，包含 `send_message`、`reply` 與 `forward`。刻意拒絕伺服器端主動送出 `input_required` 提示的多使用者平台，會正面遇上這個取捨。
2. **雙重核准卡片與反直覺的 `DENY_ONCE` 負載格式。**當 `/mcp/v1` 回傳 `resultType: "input_required"` 時，會附上 Markdown 提示文字、`requestState` 權杖與選項（`ALLOW_ONCE`、`DENY_ONCE`、`ALLOW_TOOL_ALWAYS`、`ALLOW_AUDIENCE_ALWAYS`、`ALLOW_RESOURCE_ALWAYS`，最長有效 90 天）。若你的用戶端在呼叫 `/mcp/v1` 前又自己跳出寫入確認卡，使用者每寄一封信就會看到兩張卡片，本機提示也會擋住 Google 的 90 天允許選項。重試請求的格式同樣要小心：點選 `DENY_ONCE` 時，外層依然要送出 `"action": "accept"` 搭配 `"content": { "approval_choice": "DENY_ONCE" }`；直接關閉卡片才送 `"action": "cancel"`，且第二次請求必須在 `requestState` 過期前原封不動重送相同的 `name` 與 `arguments`。
3. **雙重 API 啟用與 50 KB 的 `403` Schema 傾印。**Google Cloud 專案必須**同時**啟用產品 REST API（`gmail.googleapis.com`）與對應的 MCP 服務（`gmailmcp.googleapis.com`）。只要少開其中一個，`/mcp/v1` 就可能回傳 HTTP `403`，並把整份 `{"result":{"tools":[...]}}` Schema 塞進錯誤內容裡。寫入紀錄檔或交回給模型前，務必先截斷這段負載。
4. **不支援永久刪除，且 Docs/Slides 工具集偏薄。**Google 在伺服器層直接擋下第三方代理的永久刪除操作（移至垃圾桶每次都會詢問一次）。遷移現有 REST 整合前也別忘了核對工具清單：`docsmcp` 僅開放 2 個工具、`slidesmcp` 僅開放 4 個，遠少於完整的 Docs 與 Slides REST API。

## 依應用程式類型挑選合適架構

| 應用程式類型 | 建議的 OAuth 與傳輸設定 | 主要取捨 |
| --- | --- | --- |
| **免費 / 開源桌面應用程式** | 從內建 OAuth 應用程式中移除所有受限權限範圍（若有需要，只留 Calendar REST 這類免費且免 CASA 的人工 UI 權限）。所有代理 Workspace 工具改以**依帳號設定的 Personal Mode** 連結（`clientType=desktop&isAgent=true`）直連 `/mcp/v1`，人工收件匣分頁則支援 IMAP 應用程式密碼。 | 使用者需要為每個帳號一次性跑完一頁 Google Cloud 設定，換得 $0 費用、免 CASA、無警告畫面，以及每個帳號每日 5,000 免費單位。 |
| **單一企業內部代理** | 在公司的 GCP 組織內建立單一 **Internal** Google Workspace OAuth 用戶端（`is_agentic = true`）。 | 免去 OAuth 驗證與 CASA，但全組織流量超過每產品每日 5,000 單位就得啟用 Scaled Tier 計費，同時仍須落實第 2 節的 30 天保留上限與斷線清除機制。 |
| **付費多租戶雲端 SaaS** | 公開 External OAuth 應用程式，拆分 Standard（UI）與 Agentic（MCP）兩組用戶端，搭配年度 CASA AL1/AL2、提示注入防護與 `/mcp/v1` Form Elicitation 介面。 | 客戶能享有順暢的一鍵登入體驗，但團隊要負擔年度 CASA 成本，並從 2027 年 4 月 1 日起承擔 Scaled Tier 的 MCP 按次呼叫費。 |

我們在 [Yardlet](https://yardlet.app/zh-Hant/)（一款免費、MIT 授權的原生 Mac 應用程式，用來並排執行 Claude Code、Codex、Antigravity、OpenCode 等編碼代理 CLI）中採用了第一種架構：內建行事曆介面維持使用免費的 Standard REST 用戶端，而代理存取的六項 Workspace 服務全數以依帳號隔離的 Personal Mode OAuth 搭配原生 Form Elicitation 核准卡片，直接連上 Google 的 `/mcp/v1` 伺服器。
