---
title: "「Code Mode」とは何か？10のコーディングエージェントCLIに見るDirect Tool Callingとサンドボックススクリプト"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
keywords: "Code Mode とは, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, Direct Tool Calling, コーディングエージェント CLI, ToolSearch, Codex, OpenCode, トークン効率, Yardlet"
description: "AnthropicはClaude Code（v2.1.323）に実験的なCode Modeを追加した。一方、Codex・OpenCode・Piはすでに標準搭載している。Code Modeの本質、10のコーディングエージェントCLIにおけるMCPツールの扱い、そしてYardletでの本番4,459回実行の計測結果を解説する。"
---

11月中旬、AnthropicはClaude Codeに実験的な**Code Mode**を追加した（`v2.1.323`、`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`で有効化）。モデルがターンごとにツールを1つずつ呼ぶ代わりに、JavaScriptを書いて複数のツール呼び出しを一度に実行できる仕組みだ。Codex、OpenCode、Piはすでに独自実装をデフォルトで備えている。

では、Code Modeとは実際には何なのか。コーディングエージェントがMCP経由で外部ツール（ブラウザ、メール、Slack、課題管理ツール、データベースなど）とやり取りするとき、ツールを呼び出して結果を受け取る方式は今や大きく2つに分かれている。**Direct Tool Calling**と**Code Mode**だ。

どちらの方式も、よく同じ課題を中心に語られる。「何百ものツールスキーマが1ターン目からコンテキストウィンドウを圧迫する」という問題だ。しかし、現行の10のコーディングエージェントCLIがMCPツールを実際にどう読み込んでいるかを調べ、本番環境での4,459回のサンドボックススクリプト実行を計測してみると、見えてくるものは違う。現代のCLIの多くは、1ターン目のスキーマ肥大化をすでに解決している。両者の本質的な分かれ目は、**中間のツール実行結果をどこに置くか、そして複数ステップの読み込みがコンテキストウィンドウをどう通過するか**にある。

```diagram tool-calling-modes
Direct Tool Calling（1ターン1呼び出し、生の結果がそのままLLMコンテキストに入る）
  Model -> callTool(A) -> [12 KBの生の結果がコンテキストへ] -> Model -> callTool(B) -> [生の結果がコンテキストへ] -> 回答

Code Mode（サンドボックス内で複数回呼び出し、抽出した結果だけをLLMコンテキストに渡す）
  Model -> run_script(JS) -> [Sandbox: callTool(A) -> filter -> callTool(B) -> distill] -> [650 BのJSONがコンテキストへ] -> 回答
```

## Direct Tool Calling と Code Mode の比較

| 観点 | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **実行ループ** | モデルが1ターンにつき構造化されたツール呼び出しを1件出力し、ホストが実行して生の結果をコンテキストへ返す | モデルが短いスクリプトを書き、サンドボックスが`callTool()`を連鎖実行して抽出したJSON値を1つ返す |
| **中間データの置き場所** | LLMのコンテキストウィンドウ内（後続の全ターンで再読み込みされる） | サンドボックスメモリ内（スクリプト終了時に破棄される） |
| **スキーマ読み込み** | 1ターン目に全スキーマを即時読み込み（eager）、または`ToolSearch` / `tool_load`による遅延読み込み（deferred） | 2つの軽量なメタツール（`search` + `run_script`）が何百ものスキーマを代替する |
| **承認の粒度** | ホストCLI側でツール単位のネイティブ承認が可能 | ツールブローカー側で*内部*呼び出し単位の承認が必要。外側のラッパー承認だけでは粗すぎる |
| **画像・UI描画ツール** | ネイティブ対応（スクリーンショット、提案チップ、インラインウィジェットを直接描画できる） | 相性が悪い（スクリプトは抽出したJSONを返し、内部呼び出しを1行に畳んでしまう） |
| **向いている用途** | 単発アクション、明確な確認が必要な外部書き込み、スクリーンショット、UI描画ツール | 複数ステップの読み込み・絞り込み・再読み込み連鎖、ノイズの多いスナップショット、サービス横断の集計 |

さらに**Direct Tool Calling**のクライアントは、1ターン目にすべてのMCPツールスキーマを注入する**eager loading（即時読み込み）**と、モデルが必要とするまでオンデマンド検索ツールの裏にスキーマを隠しておく**deferred loading（遅延読み込み）**に分かれる。

## 10のコーディングエージェントハーネスにおけるMCPツールの扱い

MCPサーバーやワークスペース側でCode Modeを追加すべきか判断する前に、CLI自身がすでに何をしているかを確認しておく必要がある。2026年11月下旬時点で10のコーディングエージェントハーネスのソースコード、インストール済みバイナリ、ドキュメントを調査したところ、**10製品中8製品がすでにデフォルトでMCPスキーマの即時読み込みを回避しており**、大きく3つのグループに分かれていた。

| ハーネス | デフォルトのMCPモード | その他の対応方式 | 主な仕様・制約 |
| --- | --- | --- | --- |
| **Codex** | **ネイティブCode Mode** + 遅延読み込み（`tool_search`） | 独自の`exec`ランタイム内での直接MCP呼び出し | ネイティブでツール呼び出しを連鎖できるため、外部のCode Modeラッパーを足すと二重にネストする |
| **OpenCode** (2.4.1) | **ネイティブCode Mode**（`execute` + 約2kトークンのカタログ） | ユーザー設定でサーバー別に`codemode: false`を指定して直接公開 | カタログが溢れるとグローバルな`search(...)`にフォールバック。ACP経由では`codemode: false`を渡せない |
| **Pi** (1.6.1) | **ネイティブCode Mode**（`searchTools()`） | 設定・拡張機能による`deferred`（`tool_search`）および直接モード | デフォルトではシステムプロンプトにMCPサーバーごとに1行しか追加しない |
| **Claude Code** | **遅延Direct**（`ToolSearch`） | 実験的なローカルCode Mode（`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`、`v2.1.323+`、対話ターミナル限定）、`anthropic/alwaysLoad: true`、外部MCP Code Modeサーバー | ローカルCode Modeはデフォルトでオフ。標準/SDKセッションでは`alwaysLoad`指定ツールのみ1ターン目に完全スキーマを読み込む |
| **Grok Build** (1.0.92) | **遅延Direct**（`search_tool` / `use_tool`） | ローカルモードでは常時有効。サーバーの`instructions`要約を注入 | BM25上位5件のスキーマ検索。`alwaysLoad`メタデータフラグは未対応 |
| **Hermes** (0.21.2) | **遅延Direct**（`tool_search: auto`） | `config.yaml`で無効化可能（eagerにフォールバック） | 遅延インデックスの上限は4,000トークンまたはコンテキストの5%のうち小さい方 |
| **Kiro CLI** (3.6.1, V3) | **遅延Direct**（`tool_load` / `tool_call`） | ユーザー設定の`toolSearch.neverDefer`で特定ツールを固定 | デフォルトでMCPツールスキーマをオンデマンド読み込み。`_meta`の`alwaysLoad`は参照しない |
| **Cursor Agent** | **遅延Direct**（`get_mcp_tools` / `call_mcp_tool`） | 設定ファイルMCP（`mcp.json`）およびACP `session/new` | プロジェクトのMCPフォルダ配下にツールスキーマJSONファイルを書き出す |
| **Antigravity CLI** (1.5.17) | **設定ファイルは遅延、ACP `session/new`は即時（Eager）** | `mcp_config.json`のサーバーに対して`call_mcp_tool`遅延読み込みと`antigravity/alwaysLoad`に対応 | ACPサーバーは強制的に即時読み込みとなり、スキルやサブエージェントと20,000トークンの`customization-token-budget`を共有。超過時は*最も大きい*項目からサイレントに削られる |
| **Kimi Code** (0.36.0) | **即時Direct（Eager Direct）** | オプトインの実験的`tool-select`（`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`） | 実験フラグとプロバイダ機能が有効でない限り、毎ターン全MCPツールスキーマを送信する |

AntigravityのACPに関する仕様は、実際のセッションが壊れるまで見落としやすい。20,000トークンの共有予算はスキル、ワークフロー、サブエージェント、MCPサーバー全体で分け合っており、切り詰め処理は最も大きい項目から順に落とす。以前、パラメータ説明に数百バイト追記しただけでコアツールが残り予算を超え、エラーも出ないまま最大サイズの12ツール（`create_task`、`create_scheduled_task`、`spawn_task`、`run_agent`、`browser_snapshot`、`list_tasks`ほか6つ）がサイレントに消えたことがある。

## YardletのMCP Code Modeと9日間の計測結果

複数のCLIを並べて動かせる無料・オープンソースのネイティブMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)では、Yardlet自身のブラウザ・セッション・スケジューリング用ツールと並んで、ローカルおよびリモートのMCPサービスをワークスペースに接続できる。Anthropicの実験的Code Modeは対話ターミナルセッションに限定されており、`stream-json`やデスクトップアプリ経由のセッションでは動作しない。また、Antigravity CLIやKimi CodeのようにネイティブCode Modeを持たないハーネスもある。そこで私たちは、MCPサーバー層にCode Modeを実装した（`CodeModeToolCatalog.swift`および`CodeModeRunner.swift`）。

- **`search_yardlet_tools`：** 構造化JSON（`{count, groups, tools}`）を返す。一致件数が10件以下なら完全な`inputSchema`を含め、それ以上ならコンパクトな1行要約を返す。
- **`run_yardlet_script`：** モデルが書いたJavaScriptを独立したmacOS `JavaScriptCore`サンドボックス内で実行する。同期型の`callTool(name, args)`ブリッジを備え、ファイルシステムやネットワークAPIは持たず、呼び出し上限は20回、デフォルトタイムアウトは30秒（最大60秒）としている。

Code Modeが有効なとき、`tools/list`上のコネクタツール群はこの2つのメタツールに置き換わる。一方、Yardletのコアツールは直接リストに残る（なお、`callTool()`からはコアツールもコネクタツールも両方呼び出せる）。

### 1ターン目のプロンプトトークン：`tools/list`は90%縮小、1ターン目の削減はほぼ0%

9つの連携サービス（Gmail、Calendar、Drive/Docs/Sheets/Slides、Mail、Slack、Linear、Notion、GitHub、Stripe）を接続し、コネクタツール280個＋コアツール58個という構成でCode Modeを有効にすると、`tools/list`のサイズは**644.3 KB**（約160k〜184kトークン）から**65.3 KB**へと**89.9%削減**された。

ところが、Code Modeのオン・オフ前後で条件を揃えたセッションを比較計測してみると（シンボリックリンク経由のトランスクリプト経路を`realpath`で重複排除）、実際の1ターン目入力トークン数はほとんど動かなかった。

| ハーネス | `tools/list`サイズ（9サービス） | 1ターン目入力トークン中央値（OFF -> ON） | 理由 |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%、cache create 34,825 -> 32,579) | ネイティブの`ToolSearch`がすでに338個中336個のスキーマを保留していたため、Code Modeで削れたのは遅延リストの名前行だけだった |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220（削減0%） | すでに独自のネイティブCode Modeを持ち、MCPスキーマを遅延読み込みしている |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | スキーマ削減なし | コネクタはすでに2ツールのゲートウェイ背後に畳まれていた |

この結果は先の10 CLI調査とそのまま一致する。ホストCLI側ですでにスキーマを遅延読み込みしているなら、Code Modeを入れても1ターン目の劇的なトークン削減は起きない。

### 会話途中の成果：4,459回の実行と5.3倍小さいペイロード

本当の効き目が現れたのは1ターン目ではなく、会話の*途中*だった。私のMac Studio上の9日間の本番トランスクリプト（11月24日 19:35 KSTから12月3日まで、`realpath`と`tool_use.id`で重複排除）を集計したところ、Code Modeは**4,459回のサンドボックススクリプト実行**を記録した。

| ハーネス（11月24日〜12月3日） | `run_yardlet_script`呼び出し数 | `search_yardlet_tools`呼び出し数 | Code Modeを使ったセッション数 |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

**Claude Codeの3,548回**を詳しく見てみると、次の特徴が浮かび上がる。

- **60.0%（3,548回中2,130回）** が、1ターン内で2回以上の`callTool()`呼び出しを連鎖させるかループを回していた（静的な内部呼び出し総数は`6,577`回）。
- **エラー率は2.4%**（3,547件のツール結果中84件）。
- **平均結果ペイロードは81.1%縮小（5.3倍小さい）：** `run_yardlet_script`の戻り値は平均**2,278バイト**（中央値**651 B**、p90 **6,462 B**）。同じ期間の直接`mcp__yardlet__*`呼び出し**79,307回**では平均**12,028バイト**（中央値**178 B**、p90 **13,328 B**）だった。

この比較には正直な注釈が1つ必要だ。直接呼び出しの中央値が178 Bと極端に小さいのは、クリックや短い待機のような単純アクションが最小限の応答しか返さないためである。コンテキスト肥大化の正体は、ブラウザのスナップショットやメールスレッド、Slackの履歴といった重いロングテールであり、これが直接呼び出しの平均を12 KB、p90を13.3 KBまで押し上げている。Code Modeはそのテールを半分に抑えつつ、複数ステップの読み込み・絞り込み・再読み込みの連鎖を1ターンに畳み込む。

さらに興味深かったのは、Claude Codeが`run_yardlet_script`の中で*どの*ツールを選んで呼び出していたかだ。

| `run_yardlet_script`内の内部ツール接頭辞 | 静的`callTool()`呼び出し回数（Claude Code、9日間） |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*`（タスク、プロジェクト、スケジュール） | **662** |
| `send_*`（タスク間メッセージ） | **466** |
| `read_*`（タスク、ターミナル） | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | 合計 **280** |

私たちが元々Code Modeを導入したのは、コネクタのスキーマを隠すためだった。ところが、すべてのブラウザツールが`tools/list`に直接公開されたままだったにもかかわらず、**スクリプト内部呼び出しのほぼ半数が`browser_*`ツール**だった。両方の選択肢を与えられたモデルは、ノイズの多いスナップショットの検査や複数タブの読み込みを自発的にJavaScript側へ回し、単純な単発アクションだけを直接呼び出しに残したのだ。

一方、Codexは同じ9日間で`run_yardlet_script`を**0回**しか呼ばなかった。ネイティブのCode Modeを持つハーネスの中にMCP Code Modeラッパーを重ねても意味がないことが裏付けられた。

## Code Modeの3つの構造的な限界

本番環境でCode Modeを運用したことで、Direct Tool Callingにはない3つの制約もはっきり見えた。

1. **認可判定はブローカー側で内部呼び出し単位に行う必要がある。** Direct Tool Callingでは、ホストCLIが`gmail_read_thread`と`gmail_send_message`を区別して適切に確認を求められる。Code Modeではホストに見えるのは`run_yardlet_script`だけだ。ユーザーが読み取り専用スクリプトに対してセッション単位の許可を与えてしまうと、外側のCLIは以降の読み取りと外部書き込みを区別できなくなる。Yardletでは、すべての内部`callTool()`をブローカー独自の認可層に通している。読み取り専用サービスはタスクごとに1回確認し、外部書き込み・スケジュール変更・認証情報入力は毎回確認（セッション一括許可なし）、さらに`Plan` / `:read-only`タスクではスクリプト内部であっても状態変更を伴う呼び出しを強制拒否する。
2. **二重の遅延読み込みは余計なターンを消費する。** 当初、`search_yardlet_tools`と`run_yardlet_script`に`alwaysLoad: true`を付けておらず、カテゴリ検索もプレーンテキストを返していた。その結果、Claude Codeは検索ツールを見つけるだけで余計な`ToolSearch`ターンを1回使い、JSONを期待したスクリプトは`{text: "..."}`を受け取ってしまった。両メタツールに`alwaysLoad: true`を指定し、構造化JSON（10件以下ならインラインの`inputSchema`付き）を返すように改めたことで、この無駄な1往復を解消できた。
3. **画像とUI描画ツールは直接呼び出しのまま残す必要がある。** 出力をJSONに抽出するスクリプトブリッジは、バイナリ画像（スクリーンショット）を落としてしまい、個別の呼び出しを1行の`run_script`の裏に隠す。タスク提案チップ（`spawn_task`）やインラインHTMLウィジェット（`show_widget`）のように、直接呼び出しによってトランスクリプト上にUIを描画するツールは、スクリプト内部からは描画されない。Yardletではこれらを`search_yardlet_tools`から除外し、`callTool()`内でも拒否して、モデルが必ず直接呼び出すようにしている。

## どう使い分けるか

どちらの方式も、もう一方を完全に置き換えるものではない。

| 状況 | 向いている方式 |
| --- | --- |
| 単発アクション、明確な確認が必要な外部書き込み、スクリーンショット、UI描画ツール | **Direct Tool Calling** |
| ノイズの多いスナップショット、ログ、メール、Slackスレッドを跨ぐ複数ステップの読み込み・絞り込み・再読み込み連鎖 | **Code Mode** |
| ホストCLIがすでにネイティブCode Modeを持っている（Codex、OpenCode、Pi） | **Direct / ネイティブ**（ラッパーを二重にしない） |
| ホストCLIがMCPスキーマを即時読み込みする（Antigravity ACP、Kimi Code）、または遅延CLIに30+個のコネクタツールを接続している | **Code Mode**（ブローカー側の内部呼び出し単位承認と併用） |

そのため、Yardletの`Settings > General > Tasks > MCP Code Mode`（`CodeModePreference`）は全体オン・オフのスイッチではなく、デフォルトで**`Auto`**にしている。CodexとPiでは**Off**、Claude Codeではコネクタツールが30+個以上になった時点で**On**、Antigravityやその他のハーネスでは最初のコネクタから**On**になる。実装は[Yardlet](https://github.com/zzunkie/yardlet)（[yardlet.app](https://yardlet.app)）でオープンソース公開している。
