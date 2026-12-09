---
title: "「Code Mode」とは何か？10のコーディングエージェントCLIに見るDirect Tool Callingとサンドボックススクリプト"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
updated: 2026-12-09
keywords: "Code Mode とは, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, Direct Tool Calling, コーディングエージェント CLI, ToolSearch, Codex, OpenCode, トークン効率, Yardlet"
description: "AnthropicはClaude Code（v2.1.323）に実験的なCode Modeを追加した。一方、Codex・OpenCode・Piはすでに標準搭載している。Code Modeの仕組み、10のコーディングエージェントCLIにおけるMCPツールの扱い、Yardletでの本番4,459回実行の計測結果をまとめる。"
---

11月中旬、AnthropicはClaude Codeに実験的な**Code Mode**を追加した（`v2.1.323`、`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`で有効化）。モデルがターンごとにツールを1つずつ呼ぶ代わりに、JavaScriptを書いて複数のツール呼び出しをまとめて実行できる仕組みだ。Codex、OpenCode、Piはすでに独自実装をデフォルトで積んでいる。

では、Code Modeとは具体的にどういうものなのか。コーディングエージェントがMCP経由で外部ツール（ブラウザ、メール、Slack、課題管理ツール、データベースなど）とやり取りするとき、ツールを呼んで結果を受け取る方式は今大きく2つに分かれている。**Direct Tool Calling**と**Code Mode**だ。

どちらもよく同じ課題を引き合いに出して語られる。「何百ものツールスキーマが1ターン目からコンテキストウィンドウを圧迫する」という話だ。ところが現行の10のコーディングエージェントCLIがMCPツールを実際どう読み込んでいるか調べ、本番環境で4,459回のサンドボックススクリプト実行を測ってみると、違う景色が見えてきた。最近のCLIの多くは、1ターン目のスキーマ肥大化をすでに解決している。実際に差がつくのは、**中間のツール実行結果をどこに置くか、そして複数ステップの読み込みがコンテキストウィンドウをどう通過するか**だ。

```diagram tool-calling-modes
Direct Tool Calling（1ターン1呼び出し、生のテキストがそのままLLMコンテキストに入る）
  Model -> callTool(A) -> [生のテキスト全文がコンテキストへ] -> Model -> callTool(B) -> [生の結果がコンテキストへ] -> 回答

Code Mode（サンドボックス内で複数回呼び出し、抽出したJSONだけをLLMコンテキストに渡す）
  Model -> run_script(JS) -> [Sandbox: callTool(A) -> filter -> callTool(B) -> distill] -> [中央値534 BのJSONがコンテキストへ] -> 回答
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

**Direct Tool Calling**のクライアントはさらに2つに分かれる。1ターン目にすべてのMCPツールスキーマを注入する**eager loading（即時読み込み）**と、モデルが必要とするまでオンデマンド検索ツールの裏にスキーマを隠しておく**deferred loading（遅延読み込み）**だ。

## 10のコーディングエージェントハーネスにおけるMCPツールの扱い

MCPサーバーやワークスペース側でCode Modeを足すべきか決める前に、CLI自身がすでに何をしているか確かめておく必要がある。2026年11月下旬時点で10のコーディングエージェントハーネスのソースコード、インストール済みバイナリ、ドキュメントを調べたところ、**10製品中8製品がすでにデフォルトでMCPスキーマの即時読み込みを避けており**、大きく3つのグループに分かれていた。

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

AntigravityのACP周りの仕様は、実際のセッションが壊れるまで気づきにくい。20,000トークンの共有予算をスキル、ワークフロー、サブエージェント、MCPサーバー全体で分け合っており、切り詰め処理は最も大きい項目から順に落とす。以前、パラメータ説明に数百バイト足しただけでコアツールが残り予算を超え、エラーも出ないまま最大サイズの12ツール（`create_task`、`create_scheduled_task`、`spawn_task`、`run_agent`、`browser_snapshot`、`list_tasks`ほか6つ）が黙って消えたことがあった。

> **2026年12月9日追記** 上の表で例外だった2つのCLIはいずれもその後、デフォルトが遅延読み込みに切り替わった。**Antigravity CLI 1.5.26**からはACP `session/new`経由のMCPサーバーもデフォルトで`call_mcp_tool`による遅延読み込みになり、即時読み込みが必要なサーバーだけを`_meta.antigravity.eagerMcpServers`で明示指定できる。**Kimi Code CLI 2.9.0**（12月3日リリース）も同様にMCPツールをデフォルトでオンデマンド読み込みに変更した（[Kimi Code CLI変更履歴](https://www.kimi.com/code/docs/en/kimi-code-cli/changelog)）。現在では表の10種すべてがデフォルトで遅延読み込みまたはネイティブCode Modeで動作する。

## YardletのMCP Code Modeと9日間の計測結果

複数のCLIを並べて動かせる無料・オープンソースのネイティブMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)では、Yardlet自身のブラウザ・セッション・スケジューリング用ツールと並べて、ローカルやリモートのMCPサービスをワークスペースに繋げる。Anthropicの実験的Code Modeは対話ターミナルセッション限定で、`stream-json`やデスクトップアプリ経由のセッションでは動かない。Antigravity CLIやKimi CodeのようにネイティブCode Modeを持たないハーネスもある。そこでMCPサーバー層にCode Modeを実装した（`CodeModeToolCatalog.swift`と`CodeModeRunner.swift`）。

- `search_yardlet_tools`は構造化JSON（`{count, groups, tools}`）を返す。一致件数が10件以下なら完全な`inputSchema`を載せ、それより多ければ短い1行要約を返す。
- `run_yardlet_script`はモデルが書いたJavaScriptを独立したmacOS `JavaScriptCore`サンドボックス内で走らせる。同期型の`callTool(name, args)`ブリッジを備え、ファイルシステムやネットワークAPIは持たず、呼び出し上限は20回、デフォルトタイムアウトは30秒（最大60秒）にしている。

Code Modeが有効なとき、`tools/list`上のコネクタツール群はこの2つのメタツールに置き換わる。一方、Yardletのコアツールは直接リストに残る（なお、`callTool()`からはコアツールもコネクタツールも両方呼べる）。

### 1ターン目のトークンはほとんど減らない

9つの連携サービス（Gmail、Calendar、Drive/Docs/Sheets/Slides、Mail、Slack、Linear、Notion、GitHub、Stripe）を繋ぎ、コネクタツール280個＋コアツール58個という構成でCode Modeをオンにすると、`tools/list`のサイズは**644.3 KB**（約160k〜184kトークン）から**65.3 KB**へと**89.9%削減**された。

ところが、Code Modeのオン・オフ前後で条件を揃えたセッションを比べてみると（シンボリックリンク経由のトランスクリプト経路を`realpath`で重複排除）、実際の1ターン目入力トークン数はほとんど動かなかった。

| ハーネス | `tools/list`サイズ（9サービス） | 1ターン目入力トークン中央値（OFF -> ON） | 理由 |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%、cache create 34,825 -> 32,579) | ネイティブの`ToolSearch`がすでに338個中336個のスキーマを保留していたため、Code Modeで削れたのは遅延リストの名前行だけだった |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220（削減0%） | すでに独自のネイティブCode Modeを持ち、MCPスキーマを遅延読み込みしている |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | スキーマ削減なし | コネクタはすでに2ツールのゲートウェイ背後に畳まれていた |

先の10 CLI調査の結果とぴったり合う。ホストCLI側ですでにスキーマを遅延読み込みしているなら、Code Modeを入れても1ターン目のトークンは劇的には減らない。

### 会話途中の効き目（4,459回の実行と2.6〜3.9倍小さいテキストペイロード）

本当に効いたのは1ターン目ではなく、会話の*途中*だった。私のMac Studio上の9日間の本番トランスクリプト（11月24日 19:35 KSTから12月3日まで、`realpath`と`tool_use.id`で重複排除）を集計したところ、サンドボックススクリプトは**4,459回**実行されていた。

| ハーネス（11月24日〜12月3日） | `run_yardlet_script`呼び出し数 | `search_yardlet_tools`呼び出し数 | Code Modeを使ったセッション数 |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

Claude Codeの実行（12月3日終日までのメインセッション3,555回）の中身を見ると、こうなっていた。

- **60.0%（3,548回中2,130回）** が、1ターン内で2回以上の`callTool()`呼び出しを繋ぐかループを回していた（静的な内部呼び出し総数は`6,577`回。スクリプト応答から実行時の`toolCalls`数を集計すると**実際の内部呼び出しは9,756回**にのぼり、**1スクリプトあたり平均2.74回**、ループを含むものが27.8%だった）。
- エラー率は**2.4%**（3,555件のツール結果中86件）。
- **同一ツール同士のテキスト比較でペイロードは61.7%〜74.4%縮小（2.6〜3.9倍小さい）。** `run_yardlet_script`の戻り値は合計**6.56 MB**（平均**1,844 B**、中央値**534 B**）だった。実行時の内部呼び出し9,756回をそれぞれ同じツールの実測テキスト応答サイズ（Code Modeが返せないbase64スクリーンショットは除外）に置き換えると、**17.1 MB**（ツール中央値基準）から**25.6 MB**（ツール平均値基準）がコンテキストに入っていた計算になる。

ここでスクリーンショットを除外することには意味がある。同じ期間の直接`mcp__yardlet__*`呼び出し58,774回では、生の応答バイト数の95.2%をbase64スクリーンショット画像（`browser_screenshot`、`browser_batch`、`simulator_screenshot`）が占めていた。テキストのみの直接呼び出しに限ると、中央値は145 B、平均は690 B（4.8倍）になる。クリックや短い待機は極小の応答しか返さない一方、`list_tasks`（平均12.8 KB）、`read_task`（9.7 KB）、`wait_tasks`（6.3 KB）、`browser_snapshot`（1.3〜5.3 KB）といった重い読み込みツールがコンテキスト膨張の主因になっている。

**セッション全体のトークンコストに与えた影響**を見ると、減らせたターン数（3,602〜6,214ターン削減）とコンパクションまでの後続ターンで避けられたコンテキスト再読み込みから、単独の`search_yardlet_tools`検索ターン443回（総削減効果の10%〜15%を相殺）を差し引いた結果は、作業内容の比率に大きく左右された。

- `run_yardlet_script`を呼んだ**全137のClaude Codeセッション**（総計`126,424`ターン、そのうち97.2%は通常のコーディングと進行調整）では、セッション全体の純コスト削減は**2.1%〜3.8%**（標準の0.1倍キャッシュ読み込み単価では`2.6%〜4.5%`）だった。
- **MCP・ブラウザ中心のセッション**（`run_yardlet_script`が全ターンの15%以上を占めた18セッション）では、セッション全体の純削減率が**26.6%〜33.1%**（セッション別中央値**14.7%〜24.2%**）まで上がった。
- これは条件の揃った定期実行タスクの前後比較（同一プロンプト・同一モデル、11月24日以前`n=10`と以後`n=34`）とも一致する。1実行あたりのターン数は**20.0%〜24.3%減**（中央値5から4）、1実行あたりのコンテキスト増加量は**26.8%〜33.2%減**、同じ開始コンテキストに正規化したウォームセッションのコストは**21.1%〜23.3%減**となった。

なお、これらのセッション全体コストの推計は、統制されたA/Bベンチマークではなく、開発者1名のMac Studioにおける本番ログの再構成と定期タスクの自然な前後比較に基づくものだ。

もう1つ面白かったのは、Claude Codeが`run_yardlet_script`の中で*どの*ツールを選んで呼んでいたかだ。

| `run_yardlet_script`内の内部ツール接頭辞 | 静的`callTool()`呼び出し回数（Claude Code、9日間） |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*`（タスク、プロジェクト、スケジュール） | **662** |
| `send_*`（タスク間メッセージ） | **466** |
| `read_*`（タスク、ターミナル） | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | 合計 **280** |

元々Code Modeを入れた狙いはコネクタのスキーマを隠すことだった。ところが、すべてのブラウザツールが`tools/list`に直接出たままだったにもかかわらず、**スクリプト内部呼び出しのほぼ半数が`browser_*`ツール**だった。両方の選択肢があると、モデルはノイズの多いスナップショットの検査や複数タブの読み込みを自分からJavaScript側へ回し、単純な単発アクションだけを直接呼び出しに残す。

一方、Codexは同じ9日間で`run_yardlet_script`を**0回**しか呼ばなかった。ネイティブのCode Modeを持つハーネスの中にMCP Code Modeラッパーを重ねても意味がないことがはっきり出た。

## Code Modeの3つの限界

本番で回してみて、Direct Tool Callingにはない制約も3つ見えてきた。

1. 認可判定はブローカー側で内部呼び出し単位に行わなければならない。Direct Tool Callingなら、ホストCLIが`gmail_read_thread`と`gmail_send_message`を見分けて適切に確認を出せる。Code Modeではホストに見えるのは`run_yardlet_script`だけだ。ユーザーが読み取り専用スクリプトに対してセッション単位の許可を与えてしまうと、外側のCLIは以降の読み取りと外部書き込みを区別できなくなる。Yardletでは、すべての内部`callTool()`をブローカー独自の認可層に通している。読み取り専用サービスはタスクごとに1回確認し、外部書き込み・スケジュール変更・認証情報入力は毎回確認（セッション一括許可なし）、さらに`Plan` / `:read-only`タスクではスクリプト内部であっても状態変更を伴う呼び出しを強制拒否する。
2. 二重の遅延読み込みは余計なターンを食う。当初、`search_yardlet_tools`と`run_yardlet_script`に`alwaysLoad: true`を付けておらず、カテゴリ検索もプレーンテキストを返していた。その結果、Claude Codeは検索ツールを見つけるだけで余計な`ToolSearch`ターンを1回使い、JSONを期待したスクリプトは`{text: "..."}`を受け取ってしまった。両メタツールに`alwaysLoad: true`を付け、構造化JSON（10件以下ならインラインの`inputSchema`付き）を返すように直して、この無駄な1往復をなくした。
3. 画像とUI描画ツールは直接呼び出しのまま残す必要がある。出力をJSONに絞るスクリプトブリッジは、バイナリ画像（スクリーンショット）を落としてしまい、個別の呼び出しを1行の`run_script`の裏に隠す。タスク提案チップ（`spawn_task`）やインラインHTMLウィジェット（`show_widget`）のように、直接呼び出しによってトランスクリプト上にUIを描くツールは、スクリプト内部からは描画されない。Yardletではこれらを`search_yardlet_tools`から外し、`callTool()`内でも拒否して、モデルが必ず直接呼ぶようにしている。

## どう使い分けるか

どちらの方式も、もう一方を丸ごと置き換えるものではない。

| 状況 | 向いている方式 |
| --- | --- |
| 単発アクション、明確な確認が必要な外部書き込み、スクリーンショット、UI描画ツール | **Direct Tool Calling** |
| ノイズの多いスナップショット、ログ、メール、Slackスレッドを跨ぐ複数ステップの読み込み・絞り込み・再読み込み連鎖 | **Code Mode** |
| ホストCLIがすでにネイティブCode Modeを持っている（Codex、OpenCode、Pi） | **Direct / ネイティブ**（ラッパーを二重にしない） |
| ホストCLIがMCPスキーマを即時読み込みする（Antigravity ACP、Kimi Code）、または遅延CLIに30+個のコネクタツールを接続している | **Code Mode**（ブローカー側の内部呼び出し単位承認と併用） |

そのため、Yardletの`Settings > General > Tasks > MCP Code Mode`（`CodeModePreference`）は全体オン・オフのスイッチではなく、デフォルトを**`Auto`**にしている。CodexとPiでは**Off**、Claude Codeではコネクタツールが30+個以上になった時点で**On**、Antigravityやその他のハーネスでは最初のコネクタから**On**になる。実装は[Yardlet](https://github.com/zzunkie/yardlet)（[yardlet.app](https://yardlet.app)）でオープンソース公開している。
