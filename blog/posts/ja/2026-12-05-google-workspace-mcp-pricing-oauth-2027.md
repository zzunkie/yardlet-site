---
title: "Google Workspace MCP完全解説：料金・Personal Mode OAuth・Form Elicitation・2027年AI規約"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, Google Workspace MCP 料金, Google Workspace MCP Personal Mode, Google Workspace MCP OAuth, is_agentic, Workspace AI Tools Addendum 2027, MCP form elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "Google公式GA版Workspace MCPサーバーを一次資料と実測で解剖する。1日5,000ユニットがGmail検索500回になる計算、Scaled Tier課金とCASA審査、Personal Mode OAuthの制約、ステートレスなForm Elicitation、2027年2月発効のAI Tools Addendumを整理した。"
---

2026年11月24日、Googleは9つの公式Workspace Model Context Protocol（MCP）サーバーとWorkspace CLI（`gwscli`）を一般提供（GA）に移行した。発表記事には魅力的な見出しが並ぶ。1日5,000リクエストの無料枠、1ページで完結するPersonal Mode OAuthセットアップ、そしてOAuth審査の簡素化だ。

ところがローカルのデスクトップエージェントクライアントを移行し、マルチユーザー対応のエージェントアプリがGoogle Workspaceへ接続する経路を調べ直すと、実装の途中で初めて気づきやすい6つの設計上の制約が見えてきた。一次資料（`workspace.google.com/terms/ai-tools/`、`developers.google.com/workspace/guides/quota-pricing`、`gmail/api/guides/quotas`）と本番`/mcp/v1`エンドポイントへの実プローブで確認した内容をまとめる。

```diagram gws-mcp-tracks
Shared Public OAuth App:
  is_agentic Client -> Standard Tier (5,000 units/day = 500 Gmail searches globally) -> Scaled Tier (0 free MCP units, $5/1k searches on dev card + annual CASA)

Per-Account Personal Mode + Separate Human UI:
  Human UI (Standard ID, Calendar REST / IMAP) -> Per-account Personal Mode (is_agentic=true, 5,000 free units/user) -> Stateless /mcp/v1 + Form Elicitation ($0/yr, no CASA)
```

## GAとなった9つのWorkspace MCPサーバーと個人`@gmail.com`対応

2026年11月28日に、すべての公式GAエンドポイントへ直接プローブ（`POST /mcp/v1`、`tools/list`、`/.well-known/oauth-protected-resource/mcp/v1`）を投げた結果が次の表だ。

| サービス | 公式エンドポイント | `/mcp/v1` ツール数 | `/mcp/v1self` ツール数 | 個人`@gmail.com` |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | 対応 |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | 対応 |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | 対応 |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | 対応 |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | 対応 |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | 対応 |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | 読み取り専用（書き込み4ツールはWorkspace必須） |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | 対応 |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | 未提供 | プロフィール・連絡先（`search_directory_people`はWorkspace必須） |

先に知っておくとデバッグ時間を何時間も削れる細かい仕様が3つある。

- People APIだけホスト名の命名規則から外れている。`peoplemcp.googleapis.com`は404を返し、稼働しているホストは`people.googleapis.com/mcp/v1`だ。
- Classroom（`classroommcp.googleapis.com`）とUniversal Search（`workspacemcp.googleapis.com`）の2サービスはDeveloper Previewのままで、引き続きプレビュー登録が必要になる。
- 通常の個人`@gmail.com`アカウントでほとんどのツールが動く。Workspace MCPを使うために有料のGoogle Workspaceドメインを用意する必要はなくなった。有料Workspaceアカウントが必須なのは5ツールだけ（Chatの書き込み4ツール`send_message`、`mark_as_read`、`mark_as_unread`、`update_notification_settings`と、`search_directory_people`）だ。

## 料金とクォータ：なぜ「1日5,000リクエスト」がGmail検索500回になるのか

GoogleはWorkspace MCPの利用枠を2つのティアに分けている。無料かつ課金アカウント不要の**Standard Tier**と、2027年4月1日から従量課金が始まる**Scaled Tier**だ。

Standard Tierの公称枠は**1日あたり5,000課金ユニット（Google Cloudプロジェクト単位、プロダクト単位）**となっている。複数ユーザーで1つのOAuthプロジェクトを共有する場合、クォータドキュメントの2つの条項で計算が根底から変わる。

1. **Gmail検索は1回あたり10ユニット消費する。**[Gmail APIおよびMCPサーバーのクォータ](https://developers.google.com/workspace/gmail/api/guides/quotas)によると、`search_threads`と`list_drafts`は1回の呼び出しで10課金ユニットを使う。Standard Tierの共有プロジェクトでは、全ユーザー合計で**1日500回のGmail検索**に達した時点でアプリ全体が`429 RESOURCE_EXHAUSTED`で止まる。
2. **Scaled TierではMCPの無料枠がゼロになる。**直接REST APIならScaled Tierでも大きな無料枠が残る（たとえばGmail RESTは1日100万〜7,000万ユニット、Calendar RESTは1日100万ユニット）。一方、プロジェクトをScaled Tierへ切り替えると、**Gmail・Calendar・DriveのMCPサーバーは1日の無料ユニットが0になる**。最初の`2xx`レスポンスから従量課金が発生し（1,000課金ユニットあたり`$0.10`〜`$0.50`）、`search_threads`は1,000回あたり`$5.00`だ。

有料のクラウドSaaSなら、テナント別にレート制限をかけてScaled Tierの原価をサブスクリプション料金に織り込める。だが無料またはオープンソースのローカルデスクトップアプリで1つの共有OAuthプロジェクトを同梱する構成は成り立たない。Standard Tierだと全ユーザー合計で1日500回のGmail検索で頭打ちになり、Scaled Tierにすれば見知らぬユーザーのエージェントループがメンテナのクレジットカードへ直接課金される。

## OAuth、`is_agentic`、CASA、Personal Modeの制約

### Dynamic Client Registration（RFC 7591 / CIMD）は未対応

Googleの認可サーバー（`accounts.google.com/.well-known/oauth-authorization-server`）は`registration_endpoint`もCIMDも公開していない。すべてのMCPクライアントは、事前に登録したGoogle Cloud OAuthクライアントを使う必要がある。

### AgenticクライアントIDとStandardクライアントIDの分離が必須

Google Cloud ConsoleのOAuthクライアント設定に**Use this client for an AI-powered agent**（`is_agentic`）というチェックボックスが追加された。`Desktop app`（ループバック`127.0.0.1` + PKCE、デフォルトでオフラインリフレッシュトークン発行）と`Web application`のどちらでも設定できる。

- 標準のOAuthクライアント（`is_agentic = false`）で`/mcp/v1`を呼ぶと、トークン交換自体は成功（`200 OK`）するものの、MCP呼び出しで認証エラー（`invalid token`）が返る。
- 人が操作するUI（REST APIを叩く通常の受信トレイやカレンダータブなど）とAIエージェントのワークフローを1つの製品に同居させる場合、GoogleのOAuthクライアントポリシー上、**クライアントIDを2つに分ける必要がある**。人間向けUIにはStandardクライアントID、エージェントとMCP呼び出しには専用のAgenticクライアントIDを割り当てる。

### 公式MCPを使っても公開ExternalアプリのCASA審査は免除されない

GA発表ブログには、公式MCPサーバーによって「OAuth審査、Cloud Application Security Assessment（CASA）、エンタープライズ向けセキュリティレビューを効率化できる」と書かれている。効率化は免除ではない。

[Google Workspace ユーザーデータおよびデベロッパーポリシー](https://developers.google.com/workspace/workspace-api-user-data-developer-policy)（APIと並べて**MCP**を明記）のもとでは、制限付きスコープ（`gmail.modify`、`drive.readonly`など）を要求する公開Externalアプリは、これまで通り完全なOAuth審査と年次**CASA**セキュリティ評価を受けなければならない（AL1で年額およそ$500〜$675+、GoogleがアプリをAL2へ引き上げるとさらに上がる）。さらに公開MCPアプリは、Google Cloud Model Armorを使うか、明示的なユーザーリスク承諾を伴う文書化された独自対策によって、プロンプトとレスポンスのプロンプトインジェクション検査を行う義務がある。

OAuth FAQにある運用ルールも見落としやすい。審査中のアプリが**却下**された場合（たとえばCASAの期限切れ）、未審査アプリ向けの100ユーザー上限へ自動的にフォールバックはしない。未承認の機密・制限付きスコープに対するOAuthアクセスそのものが完全に停止する。

### Personal Mode：導入は速いが厳格な制約が1つある

個人ユーザー向けに、Googleは1ページで完結するPersonal Modeのディープリンクを用意した。プロジェクトの作成・選択、Workspace APIとMCPサービスの有効化、`is_agentic`のチェック、Desktop OAuthクライアントの発行までを一気に済ませられる。アプリ審査もCASAも、「このアプリはGoogleで確認されていません」の警告画面も、リフレッシュトークンの7日間失効も発生しない。

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Personal Modeを使うと、ユーザーごとにプロダクトあたり1日5,000ユニットの無料Standard Tier枠が手に入る。ただし制約が厳しい。**Personal Modeで作成したクライアントは、そのクライアントを作成したGoogleアカウント本人からのサインインしか受け付けない。**別の`@gmail.com`や仕事用アカウントで同じクライアントへ認可しようとすると、`error=client_user_mismatch`で即座に失敗する。またこの選択は元に戻せず（Personalプロジェクトを後からExternalやInternalへ変更できない）、企業のWorkspace管理者がGCPプロジェクト作成（`resourcemanager.projects.create`）をブロックしている環境では、組織内のInternalアプリか管理者の許可が別途必要になる。

そのため、複数のGoogleアカウントを扱うデスクトップツールでは、OAuthクライアント資格情報をアプリ全体で1つ持つのではなく、**Googleアカウントごとに保存する**設計が必須になる。

## 2027年 Workspace AI Tools Addendum のタイムライン

[Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/)（2026年11月24日改定）は3つの期限を明示している。

| 日付 | マイルストーン | 実務上の影響 |
| --- | --- | --- |
| **2026-11-24** | GA公開 | 9つのMCPサーバーと`gwscli`がGA。1日5,000ユニットのStandard Tierが稼働。 |
| **2027-02-01** | Addendum発効・適用開始 | AIエージェントとAIハーネスはGoogle MCPまたは`gwscli`経由でWorkspaceサービスへアクセスする義務がある（直接REST呼び出しや難読化は禁止）。エージェントによる直接REST呼び出しはScaledプロジェクトであってもStandard Tierのクォータへ強制引き下げ。 |
| **2027-04-01** | フルクォータ適用・Scaled課金開始 | 未移行プロジェクトはStandard上限へ戻り`403`/`429`を返す。Scaled Tierの従量課金が始まり、Gmail・Calendar・Driveの無料MCPユニットが1日0になる。 |

通信経路だけでなく、アーキテクチャ全体に関わる条項が2つある。

- 「GWS Service」と「AI Harness」の適用範囲（第1条）。Workspaceサービス（Gmail、Drive、Docs、Sheets、Slides、Calendar、Chat、Tasks、Meet、Keep、Forms）へ触れるすべてのAIエージェントおよびオーケストレーション層（「AI Harness」）が対象だ。Google AnalyticsとGoogle AdsはWorkspaceサービスではないため影響を受けない。モデルを介さない人間操作のUIタブは、別のStandardクライアントIDを使って直接REST APIを呼び続けられる。
- 派生技術データの30日上限と切断時の即時削除（第2条）。ユーザーが認可したアクティブなタスク外でのWorkspaceユーザーデータ保持を禁じ、派生技術情報（埋め込みベクトル、メモリインデックス、組織グラフなど）の保持期限を**30日**に制限している。モデルの学習や蒸留も禁止で、ユーザーが連携解除またはアクセス取り消しを行った時点でユーザーデータと派生技術情報を即座に削除しなければならない。

この第2条の文言は開発者にとって判断が分かれる領域を残している。多くのユーザーはGmailやDrive内のメールやファイルを自分や自社のデータだと考えており、エージェントに数週間にわたって記憶させたり索引化させたりしたいと望む。しかしAddendumは、サードパーティAIツールがWorkspaceデータを永続メモリや長期RAGインデックスへ複製する行為に線を引いており、自社内のInternalエージェントメモリや、ユーザーのMac上に残るローカルコーディングエージェントのトランスクリプトファイルに対する明示的な例外規定を置いていない。Googleがこうした境界ケースを明確にするまでは、アプリ側が管理するすべてのキャッシュ・インデックス・トークンに30日TTLと切断時の即時削除を実装し、バックグラウンドでの継続同期よりも`/mcp/v1`経由のステートレスなオンデマンド取得を優先するのが最も安全な設計になる。

## `/mcp/v1`で踏んだ4つのワイヤプロトコル上の落とし穴

OAuthと課金の設計を片付けたあと、Googleの`/mcp/v1`エンドポイントを実際に叩いてみると、先に押さえておきたいプロトコル固有の挙動が4つあった。

1. **ステートレスな`POST`専用プロトコルと必須の`_meta` elicitation宣言。**`/mcp/v1`は`GET`を拒否し（`405`）、`Mcp-Session-Id`を使わず、`MCP-Protocol-Version: 2026-07-28`を要求する。さらにすべての`tools/call`で`params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }`を送る必要がある。この宣言が抜けると、外部メール送信・共有予定の更新・ファイルのゴミ箱移動といった機密操作がJSON-RPCエラー`-32021`（`MissingRequiredClientCapability`）で即失敗する。`/mcp/v1self`へ逃げる手もあるが、Gmailの`/mcp/v1self`では`send_message`、`reply`、`forward`を含む5ツールが削られる。サーバー主導の`input_required`プロンプトをあえて拒否するマルチユーザープラットフォームは、このトレードオフに正面からぶつかる。
2. **二重の承認カードと直感に反する`DENY_ONCE`ペイロード。**`/mcp/v1`が`resultType: "input_required"`を返すと、Markdown形式の確認文、`requestState`トークン、選択肢（`ALLOW_ONCE`、`DENY_ONCE`、`ALLOW_TOOL_ALWAYS`、`ALLOW_AUDIENCE_ALWAYS`、`ALLOW_RESOURCE_ALWAYS`、最大90日間有効）が届く。クライアント側でも`/mcp/v1`呼び出し前に独自の書き込み確認カードを出していると、メール1通ごとに2枚のカードが表示され、さらにローカル確認のせいでGoogle側の90日許可オプションが活かせなくなる。再送ペイロードの形式にも注意がいる。`DENY_ONCE`を選んだ場合でも送るのは`"action": "accept"`に`"content": { "approval_choice": "DENY_ONCE" }`を載せた形であり、カードを閉じたときだけ`"action": "cancel"`を送る。2回目のリクエストでは`requestState`の期限切れ前に、まったく同じ`name`と`arguments`を再送しなければならない。
3. **2つのAPI有効化と50 KBの`403`スキーマダンプ。**Google Cloudプロジェクト側では、プロダクトのREST API（`gmail.googleapis.com`）と対になるMCPサービス（`gmailmcp.googleapis.com`）の**両方**を有効化しておく必要がある。片方が無効だと、`/mcp/v1`はエラー本文に完全な`{"result":{"tools":[...]}}`スキーマダンプを詰めたHTTP `403`を返すことがある。ログへ吐く前やモデルへエラーを返す前に、このペイロードは必ず切り詰めるべきだ。
4. **完全削除の禁止と、Docs/Slidesの少ないツール群。**Googleはサーバー側でサードパーティエージェントによる完全削除をブロックしている（ゴミ箱移動も毎回1度確認が入る）。既存のREST連携から移行する前にはツールの網羅範囲も確認しておきたい。`docsmcp`は2ツール、`slidesmcp`は4ツールしか公開しておらず、完全なDocs/Slides REST APIと比べるとできることが大幅に少ない。

## アプリ種別ごとの推奨アーキテクチャ

| アプリ種別 | 推奨するOAuth・トランスポート構成 | 主なトレードオフ |
| --- | --- | --- |
| **無料・オープンソースのデスクトップアプリ** | 組み込みOAuthアプリから制限付きスコープを外す（必要ならCalendar RESTなど無料でCASA不要の人間向けUIスコープだけ残す）。エージェントのWorkspaceツールはすべて**アカウント別Personal Mode**リンク（`clientType=desktop&isAgent=true`）で`/mcp/v1`へ繋ぎ、人間向け受信トレイタブにはIMAPアプリパスワードを使う。 | ユーザーはアカウントごとに1回だけ1ページのGoogle Cloud設定を済ませる必要がある代わりに、コスト$0・CASA不要・警告画面なし・アカウントごとに1日5,000無料ユニットを得られる。 |
| **単一企業向けの社内エージェント** | 企業のGCP組織内に**Internal**のGoogle Workspace OAuthクライアント（`is_agentic = true`）を1つ作る。 | OAuth審査とCASAは免除されるが、組織全体のトラフィックがプロダクトあたり1日5,000ユニットを超えるとScaled Tier課金が必要になり、第2条の30日保持上限と切断時即時削除の実装も求められる。 |
| **有料マルチテナントクラウドSaaS** | 公開External OAuthアプリでStandard（UI用）とAgentic（MCP用）のクライアントを分け、年次CASA AL1/AL2・プロンプトインジェクション対策・`/mcp/v1`のForm Elicitation UIを備える。 | 顧客にはワンクリックで滑らかなログインを提供できるが、年次CASA費用と2027年4月1日以降のScaled Tier従量課金を自社で負担する。 |

Claude Code、Codex、Antigravity、OpenCodeなどのコーディングエージェントCLIを並べて動かせる無料・MITライセンスのネイティブMacアプリ[Yardlet](https://yardlet.app/ja/)では、1つ目のアーキテクチャを採用した。組み込みのカレンダーUIは無料のStandard RESTクライアントのまま維持しつつ、エージェントが使う6つのWorkspaceサービスはすべてアカウント別Personal Mode OAuthとネイティブForm Elicitation承認カードでGoogleの`/mcp/v1`サーバーへ直接接続している。
