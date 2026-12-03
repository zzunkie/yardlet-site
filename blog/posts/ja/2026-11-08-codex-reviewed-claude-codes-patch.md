---
title: "Claude CodeのパッチをCodexに3回レビューさせた結果、本物のリグレッション2件と誤指摘1件"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "swift-winrtへ5行の修正を送る前、Claude Codeが書いたパッチをCodexに3回レビューさせた。2件は本物のリグレッションだった。3件目は誤指摘で、裏取りを追ったせいで不要な変更を2つ入れてしまった。"
---

CodexやClaude Codeといったコーディングエージェントを1つのウィンドウで動かせる、無料・オープンソースのMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)を作っている。その週の自分の運用を一言で言えば「Claude Codeが書いて、Codexがレビューする」だった。別のモデルに見せると、最初のモデルが見過ごした綻びを拾ってくれる。

10月31日、WinRT向けSwiftプロジェクションである[swift-winrt](https://github.com/thebrowsercompany/swift-winrt)の上に、SwiftとWinUI 3でWindows版Yardletを試作していた。

## `NavigationView.MenuItems`のバグ

Windows App SDK 1.7.250909003上のWinUI 3アプリで、プロジェクション経由で追加した項目を`NavigationView.MenuItems`の`IVector<Object>.IndexOf`が見つけられなかった。直前に`GetAt`が返した値そのものを渡しても見つからない。ところが`UIElementCollection`の`IndexOf`は正しく要素を見つけられる。

原因はswift-winrtのサポートコードにあった。WinRT APIが`Object`を受け取る箇所へプロジェクション済みのランタイムクラスを渡すと、その変換用に作られたSwift実装ラッパーが呼び出し先へ渡り、オブジェクト本体が渡らなかった。そのラッパーは`IUnknown`への`QueryInterface`に自分自身を返すので、変換のたびに異なるCOMアイデンティティを持ってしまい、COMアイデンティティで比較するネイティブコードが一致とみなせなかったのだ。

Claude Codeが書いた修正は5行だった。`AnyWrapper.toABI`が`WinRTClass`を`_getABI()`の返す`IInspectable`ポインタとしてそのまま渡すようにし、リポジトリの流儀に沿ったテストも足した。テストだけ入れた状態では111件中2件が落ち、修正を入れると全件通った。

## なぜ二度目のレビューを入れたか

このパッチは他人のプロジェクトへ送るものだった。その晩セッションへ送ったメモはこうだ（韓国語からの訳）。「外部に出すものだから、送る前にもう一度きちんと確認しよう」。

レビュー役に選んだのは、修正を書いていないCodex（GPT-6 Astra、推論強度extra-high）だ。Claude CodeのタスクからYardletの`run_agent`ツールでサブエージェントとして起動し、同じ会話に回答を返させた。渡したのはベースコミット、差分、プルリクエスト本文の下書き、それと「テストのみ」「修正込み」の2つのテスト結果だけで、実装側の結論は渡さなかった。毎回Codexはソースを読んだうえで、Windowsテスト自体は自分で再実行していないと断って返してきた。

## 1回目、composableサブクラスでの`GetRuntimeClassName`

最初のレビューは14:05 UTCに戻り、ブロッキング指摘が1件ついた。

overridesインターフェースを持たないcomposableクラスのSwiftサブクラス（テストコンポーネントの`BaseNoOverrides`など）では、新しい経路を通るオブジェクトが`WinRTClassWeakReference<BaseNoOverrides>`になる。共有`IInspectable` vtableの`GetRuntimeClassName`はこれを`WinRTClass`へキャストしようとして失敗し、本来のWinRTクラス名ではなく`WinRTClassWeakReference<…>`を返してしまう。変更前の古いラッパーは実体のサブクラスを持っていたので正しい名前を返せていた。ランタイムクラス名で型やXAMLメタデータを引くコードが壊れる。

このケースのテストを書いたところ、修正前のCIで落ち、修正後に通った。vtableの`GetRuntimeClassName`は弱参照の中身を辿るように直した。

## 2回目、`Resolve`でのアクセス違反

14:57 UTCの2回目レビューで、もう1件のブロッキング問題が見つかった。

サポートコードの弱参照にある`Resolve`が、`toABI`から受け取ったポインタを静的関数`AnyWrapper.queryInterface`へ渡していた。この関数はそのポインタをSwiftラッパーとして解釈する。1回目の修正後、そのポインタはネイティブのWinRTオブジェクトになり得るため、そのようなメモリレイアウトを持たない。

実際に再現した。`toABI`と`GetRuntimeClassName`の変更だけを入れてこちらを入れずに走らせると、テストプロセスは`testResolveProjectedClass`開始直後にテスト結果サマリすら出さず、`0xC0000005`（アクセス違反）で落ちた。`Resolve`は`toABI`が返すポインタ自身のvtable経由で`QueryInterface`を呼ぶように直し、テストコンポーネントに新しい`ReferenceTarget`ランタイムクラスを加えて検証した。

## 3回目、`GetWeakReference`に対する誤指摘

15:27 UTCの3回目レビューでは、3件目のブロッキング主張が上がった。`GetWeakReference`がSwift独自インターフェースに対する`QueryInterface`でオブジェクトをアンラップしているため今回の変更で失敗するはずであり、「全テスト通過」という結果はこの経路に関して怪しいのではないか、という指摘だった。

コードとCIで確認すると、これは誤りだと分かり却下した。ただ裏取りを追う途中で不要な変更が2つ入ってしまい、両方とも差し戻す羽目になった。

## 現在の状況

同日17:33 UTCにプルリクエスト["Pass projected runtime classes as themselves where WinRT takes an Object"](https://github.com/thebrowsercompany/swift-winrt/pull/272)を提出した。当初5行だったパッチは16ファイル、+179 −6に膨らんだが、大半はテストと再生成されたテストバインディングだ。GitHub ActionsのWindowsランナーでは、Swift 6.2のデバッグビルドとSwift 6.4.1のリリースビルドの両方で112テスト中1件スキップ・失敗ゼロで通っている（`main`は110テスト）。

プルリクエストには挙動変更も明記した。Swiftサブクラスではないプロジェクション済みオブジェクトでは、`Object`引数にWinRTオブジェクト本体が渡るようになるため、読み戻すと別のSwiftインスタンスになる（`===`はfalse）。一方、`==`はCOMアイデンティティを比較する。

Yardlet側に持っていたパッチもレビュー済みの版へ差し替えた。11月8日時点でこのプルリクエストにコメントやレビューはまだなく、静的スキャンだけ走っており、ビルド・テストワークフローはフォーク上では動いていない。

## 今やっている運用

変更を書いた当のエージェントにもう一度確認させても、自分の前提をなぞり直しがちだ。2つ目のエージェントはコードと結果だけから入り、実装セッションも通過したテストスイートも見落とした2つの本物のバグ（うち1つはクラッシュ）を拾った。

そのため、レビュー役のエージェントには差分とテスト結果だけ渡し、こちらの結論は渡さない。同時に、レビュー役は正しいときと同じ自信たっぷりの口調で外すこともある。ブロッキング指摘はすべて、受け入れる前にも却下する前にも再現確認かCIでの検証を挟む。3回目の誤指摘ではそれでも時間と2つの差し戻しを取られた。

## 実行の仕組み

Yardletでは両方のエージェントがそれぞれの既存サインインのまま本物のCLIとして動く。Claude Codeのタスクから`run_agent`でCodexをサブエージェント実行して同じ会話へ結果を受け取ることも、分割ビューで2つのタスクを並べることもできる。Gitリポジトリならタスクごとに専用worktreeで始められる。セットアップは[README](https://github.com/zzunkie/yardlet)を見るか、`brew install --cask zzunkie/tap/yardlet`で入れられる。
