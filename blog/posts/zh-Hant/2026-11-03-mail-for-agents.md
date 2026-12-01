---
title: "把信件交給編碼代理處理，但把「寄出」留給自己"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8 新增了支援 Gmail、Outlook 與 IMAP 帳號的信箱。代理透過帳號的連結器閱讀信件串並撰寫回信草稿，而每一次寄出都會經過代理的核准流程。"
---

我開發了 [Yardlet](https://github.com/zzunkie/yardlet)，這是一款免費、開源的 Mac 應用程式，可以在單一視窗中並行執行 Codex 與 Claude Code 等編碼代理。

我以前都用 Apple Mail 處理信件。這週換到新 Mac 時，原本的信箱帳號沒有一起移過來；重新設定到一半時我才發現，我已經好一陣子沒有在 Apple Mail 裡看信或回信了。在 Yardlet 裡的代理會透過 Gmail 與 Outlook 連結器直接讀完信件串，然後把回信寫成草稿。郵件應用程式早就不再是我處理信件的地方了，所以信箱應該直接放進工作台，就在代理旁邊。

Yardlet 0.11.8 新增了信箱功能，預設為關閉。從「設定 › General › Mailbox」開啟後，側邊欄就會在 Tasks 與 Personal agents 旁邊多出 Mail。這篇文章會說明它保存哪些資料、信件串如何交給代理、誰來按下「寄出」，以及為什麼 Naver Mail 需要 IMAP。

## 直接讀取服務，幾乎不留存本機資料

信箱沿用連結器既有的登入狀態。Gmail 透過 Gmail API 使用連結器原本請求的 `gmail.modify` 權限範圍讀取，Outlook 則透過 Microsoft Graph 使用 `Mail.ReadWrite` 與 `Mail.Send`。不會額外請求其他權限，連結器與信箱共用同一組 token。

信件本身留在原本的服務上。信箱只有在顯示時才抓取清單並保存在記憶體中：每個收件匣的第一頁、視窗開啟過的資料夾，以及最近 30 封信件串。寫入磁碟的每個帳號只有一項資訊，就是目前讀到收件匣歷史的哪個位置（Gmail 的 history ID、Graph 的 delta link、IMAP 收件匣的下一個 UID），好讓 Yardlet 關閉期間寄達的信件依然能發出通知。任何主旨、寄件地址或內文都不會寫進磁碟或日誌。

新信檢查每分鐘執行一次：Gmail 呼叫 `users.history.list`（僅消耗 2 個配額單位），Outlook 使用收件匣的 delta 查詢，IMAP 則執行 `STATUS`。完全不經過模型。落在 Gmail「主要」分頁或 Outlook「焦點」收件匣的新信會觸發通知。

HTML 信件在繪製時會停用腳本、不提供 Cookie 或儲存空間，並套用內容規則封鎖所有 `http` 與 `https` 載入，直到我針對該封信按下 **Show images**，因此追蹤像素不會回傳任何資訊。如果規則編譯失敗，該信件會直接改以純文字顯示。

## 把信件串交給代理

在信件串上按下 **Ask an agent**，就會開啟一段新對話，並在輸入列預填該信件串的資訊：

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

接著我只要寫下想請它做的事。信件內文不會直接貼進輸入列，而是由代理透過那一行指定的連結器工具去讀取，這樣它看到的就是帳號裡最新的完整內容，而陌生人的文字也不會直接混進我的指令裡。

之後代理就會照常透過連結器工具作業：搜尋帳號、翻閱其他信件串確認脈絡，再用 `create_draft` 寫好回信。草稿會存進帳號自己的「草稿」資料夾，因此除了會以橘色 **Draft** 標記出現在信箱的該信件串底下，在任何其他讀取此帳號的郵件程式中也看得到。

## 誰來按下「寄出」

在信箱裡看到草稿時，我會有 **Send**、**Edit** 與 **Discard** 三個選項。Send 會將草稿原封不動寄出，因此代理寫好的 HTML 回信會照原樣送出。Edit 則會帶著收件人、密件副本與附件，改以純文字繼續編輯。我自己按下 Send 後會等待五秒鐘，這段期間按 **Undo** 可以把信拉回來。

代理也能寄信，但無法擅作主張。寄信工具（`send_draft` 與 `send_message`）列在每次呼叫都必須經過代理核准的清單上。在 Claude Code 裡，這類請求卡片不會提供「永遠允許（Always allow）」選項。針對 Gmail 與 Outlook，卡片會顯示收件人、主旨以及內文前 1,200 個字元；當代理以 ID 寄送 Gmail 草稿時，Yardlet 會先從 Gmail 抓出草稿內容顯示出來，而不是只顯示一串 ID。Codex 則依該任務的核准設定與工具註記來決定，ACP 代理使用各自的 MCP 核准流程。Yardlet 本身不維護額外的核准規則。如果任務是以略過權限檢查模式執行，這些工具也會像其他工具一樣不再跳出詢問。

## Naver Mail 沒有 API

Gmail 與 Outlook 都有 API。韓國有大量信件放在 Naver、Daum 或 Kakao，而它們全都沒有可供 Yardlet 讀信的 API。它們共同提供的是搭配應用程式密碼的 IMAP 與 SMTP，也就是 Apple Mail 與 Thunderbird 加入帳號的方式。這成了第三種帳號類型：設定 › Connectors › Add connector › **Mail (IMAP)**。

輸入電子郵件地址後，系統會依地址自動帶出服務商設定：IMAP 與 SMTP 伺服器、使用者名稱（iCloud 則為 `@` 之前的部分），以及需要先在該服務網站上完成的步驟，每一步都附有連結。通常包括開啟兩步驟驗證、產生應用程式密碼，以及在 Naver、Daum、Kakao 與 Zoho 上啟用 IMAP。清單中也收錄了 NAVER WORKS、iCloud、Yahoo、AOL、Fastmail 與 Proton Mail Bridge，也可以透過 **Other IMAP server** 手動填入伺服器資訊。

按下 **Connect** 後，會分別登入 IMAP 與 SMTP 伺服器各一次隨即登出，期間不讀取也不寄送任何內容。只有當兩邊都接受這組密碼時，帳號才會被加入。應用程式密碼只會存入鑰匙圈，不會出現在任何檔案、日誌或指令列參數中。伺服器位址與信箱地址並非機密，因此保存在連結器的紀錄裡。所有連線皆從第一個位元組就採用 TLS，或在登入前透過 STARTTLS 升級加密，並驗證憑證是否與伺服器名稱相符；兩者皆不支援的伺服器不會被使用。

相較於 API，IMAP 把更多細節留給客戶端處理。它本身沒有信件串概念，所以每封信各占一行。資料夾是透過 special-use 旗標，或是各服務使用的英文與韓文名稱（보낸편지함、임시보관함、스팸편지함、휴지통）來辨識，且資料夾名稱採用 IMAP 的修改版 UTF-7 編碼。讀取信件時使用 `BODY.PEEK`，因此除非我在信箱裡親自點開，否則不會把信件標為已讀。草稿是附加到「草稿」資料夾、帶有自身 `From`、`Date` 與 `Message-ID` 的信件。寄信時會透過 SMTP 傳給每位收件人（移除 Bcc 標頭行），若伺服器未自動留存備份（透過 `Message-ID` 檢查），客戶端就會將副本放進「寄件備份」。

針對這類帳號，代理會取得五個與 Outlook 命名一致的工具：`search_messages`、`get_message`、`list_folders`、`create_draft` 與 `send_draft`。沒有刪除工具，而 `send_draft` 在每次呼叫前都會請求核准。

## 關閉信箱

關閉信箱後，輪詢檢查會停止、開啟中的畫面會關閉、所有清單與信件串以及編輯中的草稿會從記憶體清除，磁碟上的歷史進度標記也會刪除。連結器與它們的鑰匙圈項目則會保留，因為它們歸屬於「設定 › Connectors」，在那裡移除 IMAP 帳號時才會一併刪除對應的密碼。應用程式密碼本身在服務端仍會維持有效，直到你到該服務的網站上撤銷它為止。

信箱的詳細文件見 [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md)，連結器端則見 [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md)。
