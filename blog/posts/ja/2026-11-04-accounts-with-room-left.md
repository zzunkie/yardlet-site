---
title: "余裕のあるアカウントで各エージェントタスクを開始する"
slug: accounts-with-room-left
date: 2026-11-04
description: "Claude CodeとCodexそれぞれに仕事用と個人用のアカウントがある。Yardletは各CLIから上限情報を読み取り、毎回人間に聞く代わりに余裕のあるアカウントでタスクを始める。"
---

CodexやClaude Codeといったコーディングエージェントを1つのウィンドウで動かせる、無料・オープンソースのMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)を作っている。

どちらのエージェントも仕事用と個人用の複数アカウントを使っていて、普段は10個ほどのセッションを同時に回している。11月1日には1日で3回も上限に当たった。朝5時21分に5時間上限、夜9時27分に「You've hit your weekly limit · resets 3am」、そして10時57分にまた5時間上限。毎回頭をよぎる疑問は同じだった。「いま一番余裕があるアカウントはどれだ？」

## すべてのアカウントの上限をCLIから読む

Settings › Accountsには、登録済みの全サインインについて5時間枠と週間枠の使用状況、リセット時刻が並ぶ。Yardlet独自のトークンでプロバイダへ聞きに行っているわけではない。各CLIがすでに持っているサインインでCLI自身に問い合わせる。Claude Codeはモデルターンを消費しない`get_usage`制御リクエスト、CodexはApp Serverのレート制限読み取り、Antigravity CLIは`agy --print /usage`だ。CLIが返さない上限はゼロと偽らず、取得不可として扱う。

## タスクが自分でアカウントを選ぶ

新規タスクのアカウントメニューは、明示的に選ばない限りAutomaticになる。エージェントが起動する子タスクやサブエージェント、承認した提案、Automaticのまま始めた新規タスクは、残り枠が最も多いアカウントに割り当てられる。同時に始めたタスクは複数アカウントへ散らされる。タスクのカードには、どのアカウントをなぜ選んだかが載る。

```text Task card
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

開始時に決まったアカウントはタスクに紐づいて保存されるため、あとから再開しても同じアカウントで続く。

スケジュール実行も開始前に残量を見る。本来使うアカウントの残り枠がいずれかのウィンドウで10%以下になっていれば、最も余裕のあるアカウントで起動する。どのアカウントもほぼ使い切っているときは、一番早くリセットされるアカウントを選ぶ。スケジュール履歴の行には、実際に割り当てたアカウントと元のアカウントの両方が残る。

自分自身が上限に当たり続けたせいで、小さな改善も2つ入った。0.11.7からは、Claudeの上限到達カードにリセット後のResumeボタンが出るようになり、戻ってきたときに「continue」と打ち直さなくて済む。0.11.8からは、実行中のタスクで別のアカウントを選ぶと現在のターン終了時に切り替わり、その間に送ったメッセージは新しいアカウント側へ渡るようになった。それ以前はターン実行中の切り替えが黙って無視されていた。

## 複数アカウントを持てるエージェント

- Claude Codeは対応している。アカウントごとに`CLAUDE_CONFIG_DIR`フォルダを分ける仕組みだ。Yardletが作るフォルダは既定フォルダの会話履歴を共有するため、別アカウントへ移しても会話をそのまま続けられる。
- Codexも対応している。アカウントごとに`CODEX_HOME`を分ける。履歴はそれぞれ独立しているため、追加アカウントは明示的に対象へ含めたときだけ自動割り当てに参加する。
- Kimi CodeとGrok BuildもCodexと同じ方式で対応しており、それぞれ`KIMI_CODE_HOME`と`GROK_HOME`を使う。
- Cursor AgentとAntigravity CLIは非対応。どちらも固定の単一キーチェーン項目にサインインを保存しているためだ。

## やらないこと

登録するアカウントはすべて、ユーザー自身がそのエージェントのCLIでサインインしたものだ。Yardletがアカウントを作ったり、フォルダ間でサインイン情報をコピーしたり、すでに動いているターンを途中で移したりはしない。受け持つのは、次のタスクをどこで始めるかの判断だけだ。

詳しいルールは[docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md)（「Automatic account assignment」）と[docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md)に書いている。
