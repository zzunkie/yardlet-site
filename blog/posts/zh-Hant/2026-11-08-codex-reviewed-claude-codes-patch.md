---
title: "Codex 三度審查 Claude Code 的修補：抓出兩個真正的迴歸問題，也有一次誤判"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "在把一個五行修正送往 swift-winrt 之前，我讓 Codex 三度審查 Claude Code 寫的修補。其中兩項是真正的迴歸缺陷，第三項則是誤判，追查它白白多了兩次不必要的改動。"
---

我開發了 [Yardlet](https://github.com/zzunkie/yardlet)，這是一款免費、開源的 Mac 應用程式，可以在單一視窗中並行執行 Claude Code 與 Codex 等編碼代理。我那一週的工作模式，用當時的話說就是「Claude Code 寫、Codex 審」。第二個模型能抓出第一個模型輕易帶過的問題。

10 月 31 日，我正在嘗試用 Swift 與 WinUI 3 打造 Windows 版 Yardlet，底層採用 WinRT 的 Swift 投影套件 [swift-winrt](https://github.com/thebrowsercompany/swift-winrt)。

## `NavigationView.MenuItems` 的錯誤

在這個採用 Windows App SDK 1.7.250909003 的 WinUI 3 應用程式中，對 `NavigationView.MenuItems` 呼叫 `IVector<Object>.IndexOf` 找不到透過投影附加進去的項目，甚至連剛剛用 `GetAt` 取出的值都找不到。相對地，對 `UIElementCollection` 呼叫 `IndexOf` 就能找到元素。

問題出在 swift-winrt 的支援程式碼。當 WinRT API 接收 `Object` 型別時，傳入一個投影出的執行時期類別，被呼叫端收到的是為了這次轉型而產生的 Swift 包裝物件，而不是原物件本身。該包裝物件對 `IUnknown` 的 `QueryInterface` 回傳的是自己，於是每次轉型都有各自獨立的 COM 身分（COM identity），透過 COM 身分比對物件的原生程式碼因此判定它們不相符。

Claude Code 寫出的修補只有五行：`AnyWrapper.toABI` 直接把 `WinRTClass` 以 `_getABI()` 回傳的 `IInspectable` 指標傳出去。它也按照儲存庫原本的風格補上了測試。只加測試不套用修補時，111 項測試中有 2 項失敗；套用修補後全數通過。

## 為什麼要再審一次

這個修補是要送去別人專案的。那天傍晚我對工作階段留下的指令（從韓文翻譯）是：「這是對外的貢獻，送出前我們再好好檢查一次。」

擔任審查者的是沒參與撰寫修補的 Codex（GPT-6 Astra，使用 extra-high 推論強度）。在 Claude Code 的任務裡，Yardlet 的 `run_agent` 工具把它當作子代理啟動，並將回答帶回同一段對話。它拿到的是基底 commit、diff、Pull Request 草稿文字，以及兩組測試結果（僅測試與含修補），但沒有拿到作者的結論。每一輪審查，Codex 都表明自己讀過原始碼，並未親自重跑 Windows 測試。

## 第一輪：可組合子類別上的 `GetRuntimeClassName`

第一輪審查在 14:05 UTC 回報了一項阻斷性問題。

對於沒有 overrides 介面的可組合類別的 Swift 子類別（例如測試元件中的 `BaseNoOverrides`），經過新路徑傳遞的物件會是 `WinRTClassWeakReference<BaseNoOverrides>`。共用 `IInspectable` vtable 中的 `GetRuntimeClassName` 會嘗試將其轉型成 `WinRTClass`，轉型失敗後，物件回報的會是 `WinRTClassWeakReference<…>` 而不是原本的 WinRT 類別名稱。修改前，舊的包裝物件持有真正的子類別，因此能回報正確名稱。任何依據執行時期類別名稱查詢型別或 XAML 中繼資料的程式碼都會拿到錯誤結果。

針對這個情境補寫的測試在修正前於 CI 失敗，修正後通過。現在 vtable 的 `GetRuntimeClassName` 會穿透弱參考查詢真正的物件。

## 第二輪：`Resolve` 發生記憶體存取違規

14:57 UTC 的第二輪審查又找出另一個阻斷性問題。

支援程式碼中弱參考的 `Resolve` 方法，把 `toABI` 回傳的指標交給了靜態的 `AnyWrapper.queryInterface`，而後者會將這個指標當作 Swift 包裝物件來讀取。在第一次修改之後，那個指標可能是原生的 WinRT 物件，並不具備那種記憶體佈局。

這個問題成功重現。在套用 `toABI` 與 `GetRuntimeClassName` 修正、但尚未修正此處的情況下，測試行程在 `testResolveProjectedClass` 剛開始執行時就以 `0xC0000005`（存取違規）當機退出，連測試摘要都來不及印出。現在 `Resolve` 改為透過 `toABI` 回傳指標的 vtable 呼叫 `QueryInterface`，並在測試元件裡新增 `ReferenceTarget` 執行時期類別來覆蓋此路徑。

## 第三輪：對 `GetWeakReference` 的誤判

15:27 UTC 的第三輪審查提出了第三項阻斷性說法：它認為 `GetWeakReference` 現在會失敗，因為它透過查詢 Swift 專屬介面的 `QueryInterface` 來解包物件，因此「所有測試皆通過」的結果在這條路徑上不可能正確。

核對程式碼與 CI 後確認這項說法是錯的，我們予以駁回。在追查這件事的過程中，有兩處原本不需要的改動被寫了進去，兩者最後都還原了。

## 目前進度

這個 Pull Request 在當天 17:33 UTC 送出：["Pass projected runtime classes as themselves where WinRT takes an Object"](https://github.com/thebrowsercompany/swift-winrt/pull/272)。原本的五行改動擴展成 16 個檔案、+179 −6，其中大多是測試與重新產生的測試繫結。在 GitHub Actions 的 Windows runner 上，測試應用程式跑了 112 項測試（1 項略過、0 項失敗），涵蓋 debug 模式的 Swift 6.2 與 release 模式的 Swift 6.4.1；`main` 原本是 110 項。

這份 Pull Request 也註明了一項行為改變：對於非 Swift 子類別的投影物件，`Object` 參數現在會拿到 WinRT 物件本身，因此讀回來時會得到不同的 Swift 實例（`===` 為 false），而 `==` 則比較 COM 身分。

Yardlet 自己使用的那份修補也已換成審查後的版本。截至 11 月 8 日，該 Pull Request 尚無留言或審查，僅跑過靜態掃描；建置與測試工作流程尚未在 fork 上執行。

## 我現在的做法

要求寫出改動的同一個代理再檢查一次，往往只是把原本的假設再驗證一遍。第二個代理直接從程式碼與測試結果出發，找出了兩個真正的錯誤（其中一個會直接當機），而這兩個問題是原本撰寫的工作階段和全數通過的測試套件都漏掉的。

因此，現在送給審查代理的只有 diff 與測試結果，不包含我的結論。同時，審查者講錯話時的篤定程度跟講對時毫無差別：每一項阻斷性指正都必須經過重現或 CI 驗證，才決定接受或駁回。第三輪的誤判依然花掉不少時間，還多出了兩筆得還原的改動。

## 實際運作方式

在 Yardlet 中，兩個代理都是用各自的 CLI 與既有的登入狀態執行。Claude Code 任務可以用 `run_agent` 把 Codex 當成子代理呼叫，並在同一段對話中讀回結果；或者兩個任務直接開在分割視窗中並排作業。在 Git 儲存庫裡，每個任務也都能在各自的 worktree 裡啟動。設定方式見 [README](https://github.com/zzunkie/yardlet)，或直接以 `brew install --cask zzunkie/tap/yardlet` 安裝。
