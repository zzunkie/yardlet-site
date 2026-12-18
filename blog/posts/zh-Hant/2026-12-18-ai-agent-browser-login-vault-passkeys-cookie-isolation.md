---
title: "AI 代理瀏覽器登入：不暴露密碼處理 2FA、通行密鑰與 Cookie"
slug: ai-agent-browser-login-vault-passkeys-cookie-isolation
date: 2026-12-18
keywords: "AI 代理瀏覽器登入不暴露密碼, Playwright MCP 登入憑證, 瀏覽器代理 Cookie 隔離, AI 代理 WebAuthn 通行密鑰, AI 瀏覽器代理 2FA CAPTCHA, CDP 虛擬驗證器, Chromium 僅限主機 Cookie"
description: "如何讓編碼代理登入真實網站，同時不讓密碼、TOTP 種子或通行密鑰私鑰進入 LLM 上下文：封鎖自動填入後的 6 條側通道外洩、暫時性 CDP WebAuthn 通行密鑰，以及 Chromium Cookie 陷阱。"
---

多數透過 Playwright MCP 替 Claude Code 或 Codex 接上瀏覽器的做法，處理登入時不外乎兩種路子：匯出一份明文 `auth.json` Cookie 檔案，權杖一輪換就失效，還以明文躺在磁碟上；或是把帳號密碼寫進提示詞與環境變數，讓憑證永久留在模型供應商的對話紀錄裡。

只要代理開始接觸工作後台、測試環境與多因素登入，這兩種捷徑很快就會碰壁。在替編碼代理打造內嵌 Chromium 主程式（[Yardlet](https://github.com/zzunkie/yardlet)）的過程中，我們撞上了所有瀏覽器代理架構都會面對的三個問題：封鎖自動填入後的側通道外洩、在不碰硬體金鑰的前提下支援通行密鑰，以及避免並行的代理登入把跨工作階段 Cookie 弄壞。

## 代理與人工介入的界線該畫在哪裡

團隊常依「模型做不做得到」來切分瀏覽器自動化，把 CAPTCHA 與通行密鑰留給人。這條線很快會過時。前沿模型已經能辨識許多圖片與文字 CAPTCHA，代理也能透過 Chrome DevTools Protocol（CDP）完成軟體通行密鑰簽章。改以「密鑰由誰保管」與「帳號停權風險」來劃分邊界，經得起時間考驗得多。

```diagram browser-auth-boundary
AI 代理 (Claude Code、Codex 等)
  |  看得到的內容: 無障礙快照 (機密值顯示為 <redacted>)、URL、電子郵件/簡訊驗證碼
  |  送出的請求: 請求主程式金庫自動填入，或交給人工接手
  v
主程式端本機金庫 (作業系統鑰匙圈，值絕不送進 LLM)
  |  透過隔離 DOM / CDP 直接注入，不回傳值也不透露長度:
  |    1. 網站密碼 (隔離 JS 世界、原生 value setter)
  |    2. RFC 6238 TOTP 驗證碼 (只填 30 秒動態碼，不暴露種子)
  |    3. 專用軟體通行密鑰 (暫時性 CDP WebAuthn 虛擬驗證器)
  v
人工接手
  |  依政策始終僅限本人操作:
  |    - 既有的 Touch ID / iCloud / 手機硬體通行密鑰
  |    - 付款卡片與已儲存地址
  |    - 未儲存帳號，或代理已執行過 JS 的頁面
  |    - CAPTCHA 與反機器人驗證 (帳號停權與服務條款界線)
```

為了縮小提示詞注入能碰到的範圍，有兩類機密最好一開始就排除在代理金庫之外。

第一類是 API 金鑰與 Shell 機密。瀏覽器表單只會在通過網域檢查後，將密碼送往對應的 HTTPS 來源一次；但交進編碼代理 Shell 的 API 金鑰，只要一則意外印出的 `echo` 或 `curl` 除錯輸出，就會永久留在無法修改的供應商對話紀錄中。架設本機 TLS 代理來攔截 HTTPS 雖能解掉這題，代價卻是在使用者電腦上留下一張受信任的根憑證。

第二類是整庫同步 1Password 或 Bitwarden。讓自主執行的編碼迴圈存取所有銀行登入與個人機密，單次提示詞注入就足以釀成全帳號事故。在作業系統鑰匙圈裡另外切出小範圍的委派金庫，並替敏感帳號逐筆加上生物辨識確認，才能把風險控在可承受的範圍內。

## 主程式填完密碼後得一起堵住的 6 條側通道外洩

由主程式代填密碼，再只回傳一句不含實際值的簡短確認（「已填入 github.com 的登入欄位並送出，未顯示實際值。」），確實能擋住模型直接看到輸入內容，但機密此刻已經落在 DOM 裡。除非把下面這 6 條通道一併關緊，否則遭注入的頁面或後續工具呼叫照樣能把值讀出來。

| 側通道外洩 | 封鎖方式 |
|---|---|
| JS `eval` 讀取 `.value` 或呼叫 `fetch()` | 在已填入機密的頁面以及透過 `window.opener` 連帶開啟的分頁上，一律拒絕代理執行 JS，直到主框架導覽或重新整理。若**填入前代理就已在該頁面跑過 JS**，對方可能早先埋了監聽器，此時應直接拒絕自動填入並改由人工確認。 |
| 點選「顯示密碼」後截圖 | 在已填入機密的頁面週期內同步封鎖截圖，範圍與禁止 JS 執行相同。若畫面偵測到兩步驟驗證設定 QR 碼，同樣扣下截圖，避免 TOTP 種子外流。 |
| 無障礙樹快照 | Blink 會把密碼欄的值換成等長的 `•` 圓點，直接洩漏字數。把密碼輸入欄與已填入機密的節點（包含拆成 6 格的 OTP 輸入欄）一律換成 `<redacted>`，同時藏起內容與長度。 |
| 主控台紀錄與文字工具輸出 | 丟棄已填入頁面的主控台紀錄，並在所有文字型工具輸出（URL、標題、網路紀錄、對話框、錯誤訊息）出口加上單一過濾層：將過去 30 分鐘內填過的任何機密值，連同原文、JSON 跳脫、base64、hex 以及單層/雙層百分比編碼變體全部遮蔽。 |
| URL 重新導向與 `GET` 表單送出 | 填入前先檢查表單的 `action` 與每個送出按鈕的 `formaction`，確認指向該條目允許的 HTTPS 網域，且絕不自動送出 `GET` 密碼表單（包含漏寫 `method="post"` 的表單）。在瀏覽器導覽掛鉤（`OnBeforeBrowse`）上，只要 URL 夾帶已填入的密碼，就在封包送出前攔下導覽或重新導向。 |
| 內嵌正規登入 iframe 的釣魚頁面 | 當欄位落在 iframe 內時，不採信模型傳來的 URL，直接從 CDP `Page.getFrameTree` 讀取 `securityOrigin`，沿著**一路到主框架的整條祖先鏈**逐層比對，確認每一層都落在條目的可註冊網域（`eTLD+1`）內。 |

至於填入動作本身，在 `Page.createIsolatedWorld` 中呼叫原生 HTML `value` setter，再觸發 `input` 與 `change` 事件，就能穩定寫入 React 受控輸入欄，無須退回模擬按鍵（`Input.insertText`）。這套做法會把 DOM 節點緊綁在當下頁面，萬一填入途中發生跳轉，也會乾脆地失敗，不會把密碼打到別的畫面。

## 不動硬體金鑰，讓代理使用通行密鑰

平台驗證器（Touch ID、Windows Hello、同步的 iCloud 金鑰）都要求本人在場，讓通行密鑰看起來很難配合無人值守代理。遇到通行密鑰網站就全交給人，自動化會頻頻中斷；把通行密鑰關掉，帳號防護又會變弱。

Chrome DevTools Protocol 提供的 **`WebAuthn.addVirtualAuthenticator`**，能讓主程式在使用者的硬體金鑰之外，另外維護專用的軟體通行密鑰。

1. 把個人通行密鑰與代理通行密鑰分開。既有的 Touch ID 與手機通行密鑰繼續專供本人登入。在打算交給代理無人值守的網站上，另外註冊第二把專用軟體通行密鑰：短暫掛上一組空的 CDP 虛擬驗證器，點選網站的「新增通行密鑰」，透過 `WebAuthn.credentialAdded` 與 `getCredentials` 取回新建憑證，將私鑰存進本機作業系統鑰匙圈（`attestation: "none"`、關閉可備份旗標、不同步），隨即卸除虛擬驗證器。在網站的安全性設定頁上，它會以獨立通行密鑰出現，隨時能單獨撤銷，不影響硬體金鑰。
2. 只為單次簽章暫時掛上驗證器。代理要求通行密鑰登入時，主程式先確認 RP ID 與分頁來源相符，再掛上一個暫時性的 `ctap2` 內部虛擬驗證器（開啟 resident key 與使用者驗證），裡頭只放入這一筆憑證。等待最多 60 秒收到一次 `WebAuthn.credentialAsserted` 事件後，遞增簽章計數器並立刻拆除虛擬驗證器。掛載期間，虛擬驗證器會在該分頁遮住 Touch ID 與手機通行密鑰，因此簽完立刻卸除十分重要。
3. 絕不對代理開放原始 CDP。只要代理工具不暴露原始 CDP 指令，頁面內的 JavaScript 就無法呼叫 `WebAuthn.getCredentials` 或讀出私鑰。強制要求硬體證明（attestation）的企業網站會依規格拒絕 `"none"` 證明，讓高安全等級帳號自然留在人工接手路徑上。

## 處理欄位跨網域或分步驟的真實登入畫面

為了防堵提示詞注入，嚴格的網域綁定與欄位類型檢查少不了，而大型正式網站的登入流程馬上會從三個角度撞上邊界情境。

### 1. 跨網域登入框、OOPIF 與 Public Suffix 邊界

**Apple** 把登入表單畫在嵌於 `account.apple.com` 與 `icloud.com` 裡的 `idmsa.apple.com` 跨行程 iframe（OOPIF）中。由於 OOPIF 跑在獨立的 Chromium 繪製行程與 DevTools 工作階段裡，它自己的 `Page.getFrameTree` 看不到父框架。若驗證採失敗即阻斷（fail-closed）策略，就會把它誤判成孤立框架，擋掉所有 Apple 登入。必須追蹤掛載當下的父 DevTools 工作階段，到父端的 `Page.getFrameTree` 查詢該 OOPIF 的 frame ID；碰到 Chromium 省略 `RemoteFrame` 條目時，再退回用 `DOM.getFrameOwner` 搭配 `DOM.getDocument` 反查外層頁面。

跨網域內嵌還牽涉第二個策略選擇。一般消費型密碼管理器要嘛只比對框架自身來源（Chrome，仰賴本人點選），要嘛跳視窗問使用者（Bitwarden）。換成無人值守代理，從輸入欄所在框架一路到最頂層主框架的每個來源，都必須屬於該條目明確允許的網站清單，才不會讓釣魚頁面套殼正規登入 iframe。遇到登入跨多個網域的服務，例如 `icloud.com` 內嵌 `apple.com`，或 **AWS**（依 Public Suffix List，`ap-northeast-1.signin.aws` 對應到 `signin.aws`，而 `signin.aws.amazon.com` 對應到 `amazon.com`），直接在金庫條目明列兩個網站，比從重新導向鏈推測等價關係安全得多。

### 2. 分步驟登入與多組機密的企業表單

Google、Microsoft、Apple 這類兩步驟流程常靠隱藏輸入欄絆倒單純的選擇器。第一步的 DOM 裡常藏著 `display: none` 或 `opacity: 0` 的密碼欄，第二步則把電子郵件藏在看不見的 `autocomplete="username"` 欄位裡。自動填入在第一步必須略過不可見欄位，並以分頁與網域為單位把送出的使用者名稱暫存在記憶體約 5 分鐘，第二步才接得上該填入或更新哪個帳號。

企業表單還會多出額外欄位與多個遮罩密碼欄。**AWS IAM** 登入除了 IAM 使用者名稱與密碼，還需要 Account ID 或別名；當兩個帳號都叫 `dev` 時，除非把非機密的額外欄位（`id`、`name`、`label`）連同登入資料一起儲存比對，否則會彼此打架。企業應用也常在同一頁放兩個遮罩欄位（組織密碼、使用者 ID、接著才是個人密碼）。如果看到兩個密碼欄就一律當成修改密碼畫面，就會覆蓋錯機密；把含有 `new-password` 或兩欄值相同的組合歸為改密畫面，把中間夾了一般文字欄的雙密碼表單歸為多機密登入，兩種情境就能各自處理乾淨。

### 3. 被誤判成電話欄的兩步驟驗證碼欄（`input__phone_verification_pin`）

為了避免提示詞注入把密碼或驗證碼塞進任意文字框，我們的 TOTP 比對規則會擋下電話號碼欄位。結果 LinkedIn 的兩步驟驗證每次都失敗，打開 DOM 一看原因很直白：

```html
<input id="input__phone_verification_pin" name="pin" aria-label="Enter code" />
```

因為 `id` 裡出現了 `phone`，電話欄位規則搶先命中，擋掉了正常的驗證器驗證碼欄。我們後來明確把 `"verification pin"` 認作一次性驗證碼，同時繼續擋下常用於 PIN 設定確認表單的 `"verify PIN"`。擷取使用者名稱時也有類似的 DOM 雜訊：若不排除 `type="search"`、OTP 欄、`tel-*` 輸入欄與付款/地址欄，登入表單旁邊的搜尋列動不動就會蓋掉已儲存的使用者名稱。

## 並行代理工作階段之間的 Cookie 隔離

代理登入之後，工作階段狀態就存在 Cookie 裡。同時跑多個代理任務時，該怎麼共用或隔離這些 Cookie 成了另一個難題。

多數團隊最先想到的設計，是給每項任務各自開一個 Chromium 磁碟設定檔，再把人工登入後的 Cookie 複製到所有開啟中的任務設定檔。搬到 Chromium 與 CEF 上實作後，這套做法會撞上兩個故障。

### Cookie 複製風暴與消失的多帳號工作階段

當開啟中的任務各自監聽 Cookie 變化來偵測新登入，並把變更廣播給其他任務時，很容易捲進回饋迴圈。把任務 A 的 Cookie 複製到任務 B 到 F 的當下，它們的 Cookie 摘要變動了，這些任務會把複製誤認成新登入，反過來再廣播給其他所有任務。

加上更新 Cookie 罐會先刪舊 Cookie 再寫入新 Cookie，並行讀取可能剛好撈到另一個設定檔寫到一半的空罐或殘缺罐，再把那份不完整的資料廣播出去。像 Google 這類把同一個瀏覽器裡所有已登入帳號放進同一份共用 Cookie 包的服務，只要一次空讀取，就會讓所有開啟任務裡的帳號同時登出。在 5 項任務的多帳號測試裡，新增 1 個帳號觸發了 **7 次廣播，而不是 1 次**；正式環境紀錄甚至抓到 1 分鐘內跨越 11 到 13 個設定檔的 **8 次以上**連鎖複製，Cookie 數量在 `65`、`35`、`41`、`43` 之間來回跳動。就算把迴圈攔下，拿一份缺少剛新增帳號的 Cookie 罐去覆寫其他設定檔，照樣會在毫無警告的情況下把那個帳號洗掉。

### Chromium 的僅限主機 Cookie 陷阱（`cef_cookie_t.domain`）

就算複製時機完全沒撞車，Chromium 的 Cookie 模型裡還藏著一個細微的 API 陷阱：

- Chromium 儲存**僅限主機（host-only）**Cookie 時，網域不帶開頭點號（`accounts.google.com`）。
- CEF 的 `set_cookie` 只有在 `cef_cookie_t.domain` 傳入**空字串（`""`）**時才會建立僅限主機 Cookie；如果把讀出來的 `accounts.google.com` 原樣傳回去，它會變成連子網域都比對的**網域 Cookie**（`.accounts.google.com`）。

只要複製讓僅限主機 Cookie 變成了網域 Cookie，網站伺服器就再也覆寫或刪不掉它，因為伺服器送出的 `Set-Cookie` 標頭永遠針對僅限主機 Cookie。等網站重新設定這個 Cookie 時，瀏覽器會同時送出**兩個同名 Cookie**（舊的網域 Cookie 排在前面），直接讓 Google OAuth 與帳號流程撞上 `/CookieMismatch`。在 Porkbun 上，點選「Show Password Field」會刪除僅限主機的 `npw` Cookie 並重新整理，但複製變形出來的 `.porkbun.com` 網域 Cookie 躲過了刪除，頁面就一直卡在無密碼登入畫面。

### 預設共用，需要時再延遲拆分

把 Cookie 廣播整個拿掉之後，兩個問題同時解決了。

```diagram lazy-profile-split
預設狀態 (人工瀏覽)
  任務 A、任務 B、任務 C  --->  [共用預設設定檔]
  - 人工在任何地方登入 -> 所有任務立即可用 (0 次複製)

任務 B 的代理發起自主登入
  (金庫填入、輸入密碼/OTP，或在登入頁執行 JS)
  |
  v
延遲拆分 (每項任務最多一次)
  任務 A、任務 C  --->  [共用預設設定檔] (不受影響)
  任務 B          --->  [任務 B 獨立磁碟設定檔]
                        - 依原本的僅限主機形狀 (domain == "") 複製起始 Cookie
                        - 以過期覆寫預先刪除形狀衝突的 Cookie
                        - 略過分區 CHIPS Cookie，不強行壓平
                        - 原地重新開啟一次任務 B 的分頁，再重試登入
```

所有新任務預設共用同一個瀏覽器設定檔。人工瀏覽時完全是 0 次 Cookie 複製、0 競態，也不會長出多餘的磁碟資料夾。隔離延後到代理即將自行驗證的那一刻才觸發：主程式替該任務分支出獨立磁碟設定檔，嚴格維持僅限主機語意複製起始 Cookie（略過分區 CHIPS Cookie，不破壞分區屬性），原地重新開啟一次該任務的分頁，再讓代理完成登入，完全不影響其他任務。

## 總結

如果你要替編碼代理打造瀏覽器驗證機制，先守住四條規則就能避開大多數棘手邊角。

1. 填入完成後封鎖整個頁面。光遮蔽工具輸出還不夠，JS 執行、截圖、主控台紀錄、無障礙節點（`<redacted>`）與夾帶密碼的 URL 導覽都得一併關起來。
2. 透過 DevTools 驗證完整祖先框架鏈，包含跨行程 iframe（OOPIF），只要查不到父框架就一律阻斷。
3. 把代理通行密鑰與硬體平台通行密鑰分開。透過暫時性 CDP `WebAuthn.addVirtualAuthenticator` 在指定網站跑無人值守 WebAuthn，既不碰 Touch ID 金鑰，也能單獨撤銷。
4. 不要在運作中的設定檔之間廣播 Cookie。人工瀏覽共用預設設定檔，等到代理要登入前再延遲拆分，複製 Chromium Cookie 罐時務必分清僅限主機（`domain == ""`）與網域 Cookie 的形狀。

這套設計背後的完整威脅模型、實作筆記與 Chromium QA 檢查清單均已開源，收錄於 [BROWSER_VAULT_DESIGN.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_VAULT_DESIGN.md) 與 [BROWSER_SESSION_ISOLATION.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_SESSION_ISOLATION.md)。
