---
title: "メールをコーディングエージェントに任せ、送信ボタンだけは自分の手元に残す"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8でGmail、Outlook、IMAP対応のメールボックスを追加した。エージェントがコネクタ経由でスレッドを読んで返信の下書きを作り、送信は必ず承認を通る。"
---

CodexやClaude Codeといったコーディングエージェントを1つのウィンドウで動かせる、無料・オープンソースのMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)を作っている。

以前はApple Mailでメールを捌いていた。今週新しいMacへ移行した際、メールアカウントが引き継がれず設定し直していて、ふと気づいた。もうしばらくの間、メールアプリでメールを読んでも返信を書いてもいなかったのだ。Yardlet上のエージェントがGmailやOutlookのコネクタ経由でスレッドを読み、返信を下書きとして保存してくれていた。作業場所がもうメールアプリではないなら、メールもエージェントの隣に置く方がいいと思った。

Yardlet 0.11.8でメールボックスを追加した。既定ではオフになっている。Settings › General › Mailboxをオンにすると、サイドバーのTasksとPersonal agentsの横にMailが出てくる。何を保存し、スレッドをどうエージェントへ渡し、誰が送信を押すのか。そしてなぜNaver MailのためにIMAPを入れたのかを書いておく。

## サービスを直接読み、手元にはほとんど残さない

メールボックスはコネクタがすでに持っているサインインをそのまま使う。Gmailはコネクタが要求済みの`gmail.modify`スコープでGmail APIから読み、Outlookは`Mail.ReadWrite`と`Mail.Send`でMicrosoft Graphから読む。追加の権限は求めず、コネクタとメールボックスで同じトークンを共有する。

メール本文はサービス側に置いたままだ。メールボックスは開いたときに一覧を取り、メモリ上にだけ持つ（各受信トレイの1ページ目、ウィンドウで開いたフォルダ、直近30スレッド）。ディスクに書くのはアカウントごとに1つ、受信トレイの履歴をどこまで読んだかという位置情報だけだ（Gmailのhistory ID、Graphのdelta link、IMAP受信トレイのnext UID）。これでYardletを閉じていた間に届いたメールも起動時に通知できる。件名もアドレスも本文の1行も、ディスクやログには一切書かない。

新着チェックは1分に1回。Gmailはクォータ消費2の`users.history.list`、Outlookは受信トレイのdeltaクエリ、IMAPは`STATUS`を使う。AIモデルは呼ばない。GmailのメインタブやOutlookの優先受信トレイに届いたメールだけが通知対象になる。

HTMLメールはスクリプト無効、Cookieとストレージ無効の状態で描き、そのメッセージに対して**Show images**を選ぶまであらゆる`http`・`https`読み込みをブロックするコンテンツルールを掛けている。トラッキングピクセルが外へ通信する余地をなくすためだ。ルールをコンパイルできないときはテキスト表示へフォールバックする。

## スレッドをエージェントへ渡す

スレッド上の**Ask an agent**を押すと、コンポーザーにそのスレッド情報を入れた新しいチャットが開く。

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

あとはやってほしい指示を書くだけだ。メール本文そのものは貼り付けない。エージェントはその行にあるコネクタツールで本文を読みに行く。こうすればアカウント上の最新状態でスレッドを読めるし、他人が書いた文章が自分の指示欄に混ざることもない。

その先の動きは普通のコネクタ利用と同じだ。エージェントがアカウント内を検索し、経緯を追うため別スレッドを読み、`create_draft`で返信の下書きを作る。下書きはアカウント自身の「下書き」フォルダに入るため、Yardletのメールボックスのスレッド内にもオレンジ色の**Draft**ラベル付きで並び、他のメールアプリからもそのまま見える。

## 誰が送信を押すのか

メールボックス上の下書きには**Send**、**Edit**、**Discard**が出る。Sendは保存された状態のまま送るので、エージェントが書いたHTML返信も崩れずそのまま届く。Editは宛先・Bcc・添付ファイルを引き継いだプレーンテキストとして編集を続けられる。自分でSendを押した場合は5秒間の猶予があり、その間に**Undo**で止められる。

エージェントも送信自体はできるが、勝手には送れない。送信系ツール（`send_draft`と`send_message`）は毎回承認を経る対象に入っている。Claude Codeでは確認カードに「Always allow」が出ない。GmailとOutlookでは宛先、件名、本文の先頭1,200文字を表示し、エージェントがGmailの下書きをID指定で送ろうとしたときも、Yardletが先にGmailから下書き本文を取り、IDではなく中身を見せる。Codexはタスクの承認設定とツール注釈に従って判断し、ACPエージェントは自身のMCP承認を使う。Yardlet独自の承認ルールは持たない。権限チェックをバイパスして動かしているタスクでは、他のツールと同様ここでも確認は出ない。

## Naver MailにはAPIがない

GmailとOutlookにはAPIがある。だが韓国で広く使われているNaver、Daum、Kakaoのメールには、Yardletが読めるAPIがない。代わりにどれも、Apple MailやThunderbirdと同じくアプリパスワードを使ったIMAPとSMTPに対応している。そこで3つ目のアカウント種別として、Settings › Connectors › Add connector › **Mail (IMAP)** を作った。

メールアドレスを入れると、ドメインからサービスを判定してIMAP/SMTPサーバー、ユーザー名（iCloudなら`@`より前）、事前に各サービスのWebサイトで行う手順をリンク付きで出す。たいていは2段階認証の有効化、アプリパスワードの発行、それとNaver・Daum・Kakao・ZohoではIMAPの有効化だ。NAVER WORKS、iCloud、Yahoo、AOL、Fastmail、Proton Mail Bridgeも一覧にあり、**Other IMAP server**から手動入力もできる。

**Connect**を押すとIMAPサーバーとSMTPサーバーに1回ずつサインインしてすぐ切断する。読み込みも送信もしない。両方でパスワードが通ったときだけアカウントを追加する。アプリパスワードはキーチェーンだけにしまい、ファイル、ログ、コマンドラインには一切出さない。サーバー名とメールアドレスは秘密ではないのでコネクタ記録に置く。接続はすべて最初からTLSを使うかサインイン前にSTARTTLSへ昇格し、証明書をサーバー名と照合する。どちらも出さないサーバーには繋がない。

IMAPはAPIに比べてクライアント側で面倒を見る処理が多い。スレッド概念がないので各メッセージが1行ずつ並ぶ。フォルダはspecial-useフラグ、または各サービスが英語・韓国語で付ける名前（보낸편지함、임시보관함、스팸편지함、휴지통）から見分け、フォルダ名はIMAPの修正UTF-7として扱う。メッセージ取得は`BODY.PEEK`を使うため、メールボックスで自分で開くまで既読にならない。下書きは独自の`From`、`Date`、`Message-ID`を付けてDraftsへ追加する。送信時はBcc行を除いてSMTPで全宛先へ送り、サーバーが自動保存していなければ（`Message-ID`で照合）コピーをSentへ入れる。

エージェントにはこの種別のアカウント向けに、Outlookと同じ命名の5つのツール（`search_messages`、`get_message`、`list_folders`、`create_draft`、`send_draft`）を渡している。削除ツールはなく、`send_draft`は毎回確認を求める。

## オフにしたときの挙動

メールボックスをオフにすると、新着チェックが止まり、開いていた画面が閉じて、メモリ上の一覧・スレッド・作成中メッセージをすべて破棄し、ディスク上の履歴位置マーカーも消す。コネクタ本体とキーチェーン項目はSettings › Connectorsの管轄なのでそのまま残る。そちらでIMAPアカウントを消せばパスワードも消えるが、アプリパスワード自体はメールサービス側で取り消すまで有効なままだ。

メールボックスの仕様は[docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md)、コネクタ側は[docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md)にまとめている。
