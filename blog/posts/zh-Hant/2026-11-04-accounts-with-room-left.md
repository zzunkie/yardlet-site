---
title: "讓每個代理任務都從剩餘額度最多的帳號啟動"
slug: accounts-with-room-left
date: 2026-11-04
description: "我在 Claude Code 與 Codex 上都同時有工作與個人帳號。Yardlet 會直接從 CLI 讀取每個帳號的剩餘額度，自動在空間最多的帳號上啟動任務，不再每次都要我手動挑選。"
---

我開發了 [Yardlet](https://github.com/zzunkie/yardlet)，這是一款免費、開源的 Mac 應用程式，可以在單一視窗中並行執行 Codex 與 Claude Code 等編碼代理。

兩個代理我都各自有不只一個帳號（工作用與個人用），平常手上通常同時跑著十個左右的工作階段。11 月 1 日那天，我的工作階段撞上額度上限三次：清晨 5 點 21 分遇到一次五小時上限、晚上 9 點 27 分跳出「You've hit your weekly limit · resets 3am」，10 點 57 分又撞到另一次五小時上限。每一次要面對的問題都一樣：現在哪個帳號還有額度？

## 直接從 CLI 讀取每個帳號的額度

「設定 › Accounts」會列出每個登入帳號的五小時與每週配額視窗，以及各自的重置時間。Yardlet 不會拿自己的 token 去呼叫供應商。它直接向各個 CLI 以該 CLI 既有的登入狀態查詢：Claude Code 透過不消耗模型回合的 `get_usage` 控制請求、Codex 透過 App Server 的速率限制讀取介面、Antigravity CLI 則透過 `agy --print /usage`。CLI 沒有回報的額度會顯示為不可用，絕不會顯示成零。

## 由任務自動挑選帳號

除非我手動指定，否則新任務的帳號選單預設是 Automatic。由代理啟動的任務（子任務或子代理）、我接受的建議任務，或是我以 Automatic 啟動的新任務，都會指派給剩餘額度最多的帳號；同時啟動的多個任務也會分散到各帳號。任務卡片會標示最後選了哪個帳號以及原因：

```text Task card
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

帳號在任務啟動時就會綁定存下來，因此之後接續這個任務時，用的仍是同一個帳號。

排程任務在執行前也會先檢查。如果原本要用的帳號在某個配額視窗裡剩餘 10% 以下，該次執行就會改用剩餘空間最多的帳號；要是所有帳號都快用盡，則選最早重置的那一個。排程紀錄裡的那一行會註明這次改用哪個帳號、取代了原本的哪個帳號。

另外還有兩個小改動，都是我自己撞上限時衍生出來的。從 0.11.7 開始，Claude 的額度上限卡片在配額重置後會提供 Resume 按鈕，我回來時就不用自己打「continue」。從 0.11.8 開始，在任務執行中切換到另一個帳號，會在當前回合結束時生效，這段期間我送出的訊息也會送到新帳號；在此之前，執行中切換帳號會直接被忽略，沒有任何提示。

## 哪些代理可以同時保留多個帳號

- **Claude Code：** 可以，每個帳號各自使用一個 `CLAUDE_CONFIG_DIR` 資料夾。由 Yardlet 建立的資料夾會共用預設資料夾的對話紀錄，因此任務可以移到另一個帳號同時保留對話。
- **Codex：** 可以，每個帳號各自使用一個 `CODEX_HOME`。每個資料夾各自儲存對話紀錄，所以額外帳號只有在我明確勾選納入時才會參與自動分配。
- **Kimi Code 與 Grok Build：** 可以，透過 `KIMI_CODE_HOME` 與 `GROK_HOME`，運作方式與 Codex 相同。
- **Cursor Agent 與 Antigravity CLI：** 不行。兩者都將登入狀態存放在單一固定的鑰匙圈項目裡。

## 它不會做的事

每一個帳號都是我自己用該代理的 CLI 登入的。Yardlet 不會建立帳號、不會把登入憑證從一個資料夾複製到另一個資料夾，也不會中途搬動正在執行中的回合。它只負責決定下一個任務該從哪裡啟動。

完整規則記錄在 [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md)（「Automatic account assignment」）與 [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md)。
