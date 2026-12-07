---
title: "ACP vs. MCP vs. 独自プロトコル：10のコーディングエージェントCLIはエディタやデスクトップアプリとどう通信しているか"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, コーディングエージェント CLI プロトコル, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, MCP セッション単位注入, Yardlet"
description: "「MCPはツール用、ACPはエディタ用」で終わる解説が多い。本番環境で10のコーディングエージェントCLIを調べると、通信プロトコルは4系統に分かれ、ACP実装どうしでもMCP注入や権限処理の挙動が食い違っていた。ユーザー設定を書き換えずにツールを繋ぐ方法までまとめる。"
---

**ACP（Agent Client Protocol）**と**MCP（Model Context Protocol）**を比べる解説の多くは、きれいな二層図で止まる。MCPはエージェントとツール・データを繋ぎ、ACPはコードエディタやデスクトップアプリとエージェント本体を繋ぐ、という整理だ。

机の上では筋が通る。ところが、各CLIの設定ファイルを書き換えずに10のコーディングエージェントCLIを1つのネイティブデスクトップアプリに組み込んでみると、実態はずっと入り組んでいる。10本のうちACPを話すのは6本だけで、利用者の多い上位2本（**Claude Code**と**Codex**）は独自のJSONプロトコルを使う。しかもACP対応の6本どうしでも、セッション単位のMCP注入、ツールの遅延読み込み、権限承認、計画更新の挙動が少しずつ違い、仕様どおりに組んだだけのクライアントはすぐつまずく。

```diagram protocol-layers
Desktop App / Editor (UI, approvals, session list, worktrees)
  |
  |-- Host-to-Agent Protocol (4 wire families in production)
  |     1. ACP (JSON-RPC/stdio): OpenCode, Antigravity, Kimi, Grok, Hermes, Kiro
  |     2. Codex App Server (JSON-RPC/stdio): codex app-server --stdio
  |     3. Stream-JSON NDJSON: Claude Code, Cursor Agent (--print)
  |     4. Pi RPC (JSON-RPC/stdio): pi --mode rpc
  |
  v
Coding Agent CLI (owns model loop, sign-in, local session store)
  |
  |-- Agent-to-Tool Protocol: MCP (stdio / HTTP / 2026-07-28 stateless)
  v
External & Local Tools (browsers, GitHub, Slack, Google Workspace, databases)
```

## なぜ端末スクレイピングから構造化プロトコルへ移ったのか

初期のマルチエージェント向けワークスペースは、各CLIを擬似端末（PTY）内で起動し、ANSI画面出力をパースしていた。PTYラッパーは試作が速い反面、ホストアプリ側でネイティブの差分ビュー、構造化された承認カード、ターンごとのトークン使用量、チェックリストの進捗を出そうとした瞬間に破綻する。各CLIは端末レイアウトを頻繁に変えるうえ、PTYのストリームからツール引数・権限オプション・アシスタント本文をきれいに分離できない。

構造化stdioプロトコルはこの境目をはっきり分ける。ホストアプリは手元にインストールされたCLIバイナリを機械可読フラグ付きで起動し、`stdin`と`stdout`でJSONフレームをやり取りして、`stderr`を診断ログに残す。ログイン状態、モデルループ、ネイティブのセッション保存はエージェント側が持ち、ホスト側はテキストの差分、ツール呼び出し、権限要求、計画ステップを型付きイベントとして受け取る。

## 10のコーディングエージェントCLIがホストと通信する仕組み

[Yardlet](https://github.com/zzunkie/yardlet)の開発を通じて、2026年12月上旬時点で10のコーディングエージェントCLIのインストール済みバイナリ、ソースコード、本番アダプタを突き合わせると、単一の標準に揃っているのではなく、4つの通信プロトコル系統に分かれていた。

| CLI（2026年12月検証） | 起動コマンド | 通信プロトコル | 設定を編集しないセッション単位のMCP注入 | セッション単位のシステム指示 | 計画・チェックリストの通信イベント |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | 独自JSON-RPC (`app-server`) | `thread/start`、`resume`、`fork` の thread `config` (`mcp_servers`) | thread の instructions フィールド | `tools.update_plan`（`0.152.0` 以降はデフォルト無効） |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | 独自NDJSON (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | ネイティブの `TaskCreate` ツール呼び出し |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `session/new` と `session/load` の `mcpServers` (`stdio`, `http`) | ファイルなしでは不可 | 標準 ACP の `plan` 更新 |
| **Antigravity CLI** (`1.5.25`) | `agy acp`（`1.4.11+` から） | ACP (JSON-RPC / stdio) | `session/new` と `session/load` の `mcpServers` | `systemPrompt.append` | `update_steps` ツール呼び出し（ACP `plan` ではない） |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | 一時的な `session/new` の `mcpServers`（`session/fork` では無視） | ファイルなしでは不可 | 標準 ACP の `plan` 更新 |
| **Grok Build** (`1.0.104`) | `grok agent stdio`（`serve` / `headless` / `leader` もあり） | ACP (JSON-RPC / stdio) | `session/new` と `session/load` の `mcpServers`、プロセスごとの `--plugin-dir` | `_meta.rules` (ACP) / `--rules` | 標準 ACP の `plan` 更新 |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `session/new`、`load`、`resume` の `mcpServers`（セッション単位） | ファイルなしでは不可 | 標準 ACP の `plan` 更新 |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `session/new` と `session/load` の `mcpServers` | ファイルなしでは不可 | 標準 ACP の `plan` 更新 |
| **Pi** (`1.6.1`) | `pi --mode rpc` | 独自JSON-RPC (`--mode rpc`) | `pi.registerMcpServer()` を呼ぶ `pi -e <private.cjs>` | `--append-system-prompt` | 拡張機能・ツールイベント |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json`（隠しコマンド `agent acp` あり） | 独自NDJSON (`stream-json`) + 隠しACPサブコマンド | `--print` モードでは不可（`agent acp` は `mcpServers` に対応） | `--print` モードでは不可 | ツールストリームイベント |

この表から目立つ点が2つある。1つ目は、スキーマこそ違えど**トランスポート層ではstdio上のJSON-RPCが主流になった**こと。2つ目は、**セッション単位のシステム指示がまだ少ない**ことだ。リポジトリやホームディレクトリにファイルを置かずに一時的なシステム指示を渡せるCLIは、10本中5本しかない。

## ACP実装どうしで挙動が食い違う点

ACPは `initialize`、`session/new`、`session/load`、`session/prompt`、`session/cancel`、`session/request_permission` というすっきりした基本ライフサイクルを定め、`mcpServers` でのstdio MCPサーバー対応を求めている。ところがACP対応の6本を並べて動かすと、仕様書だけでは気づけない差が5つ出てくる。

### 1. OpenCodeはACPのMCPサーバーをセッションではなくフォルダ単位で管理する

ACPは `session/new` の中で `mcpServers` を渡す設計なので、セッションごとに隔離されるように見える。ところがOpenCode `2.4.1` の `sessions.ts` は `mcp.add({ server, location: { directory: cwd }, config })` でサーバーを登録し、上書き設定をディレクトリごとのマップにサーバー名キー（`overrides.set(name, config)`）で保持する。

デスクトップホストが同じリポジトリ内の2つのタスクに対して共有の `opencode acp` プロセスを1本だけ動かすと、2つ目のタスクの `session/new` が、1つ目のタスクの `yardlet` MCP設定とタスクトークンをエラーなしで上書きしてしまう。OpenCodeはツール一覧もディレクトリ単位で共有するため、タスクごとにサーバー名を変えても別セッションから互いのツールが見えてしまう。ホスト側で確実に防ぐには、同じワークスペースで並列実行するタスクごとに `opencode acp` プロセスを分けて起動するしかない。トランスポート種別にも注意が必要で、OpenCodeのACPサービスは `stdio` と `http` を受け付ける一方、`sse` エントリが1つでも混ざるとリクエスト全体を拒否する。

### 2. Antigravity ACPはMCPの遅延読み込みを飛ばし、共通の20kトークン上限を適用する

Antigravity CLI（`1.5.17`）は、`~/.gemini/config/mcp_config.json` に書かれたサーバーに対してMCPの遅延読み込み（`call_mcp_tool`）を使う。一方、ACPの `session/new` 経由で渡されたサーバーには遅延読み込みが働かず、1ターン目にすべてのツールスキーマが即時読み込みされる。

同時に、このCLIはスキル、ワークフロー、サブエージェント、全MCPサーバーの合算に対して共通の `customization-token-budget`（デフォルト20,000トークン）を課す。宣言の合計が予算を超えると、切り詰め処理が大きい項目から順に外していく。実際、ツール説明文を数百バイト足しただけで52ツール構成が残り予算を超え、最も大きい12ツール（`create_task`、`spawn_task`、`run_agent`、`browser_snapshot` ほか8個）がユーザーへのエラー表示もないまま欠落した。中核ツールを5ツールのゲートウェイ（約1.2kトークン）に畳んだところ、`~/.gemini/config/mcp_config.json` に触れずにこの上限問題を解消できた。

### 3. Kimi Codeは `session/fork` で `mcpServers` を落とし、スキーマを全件即時読み込みする

Kimi Code（`0.36.0`）はACPの `mcpServers` をディスクへ書き込まない一時的なセッション限定サーバーとして素直に実装している。ただ、すぐ隣に罠が2つある。`session/fork` が `mcpServers` を完全に無視するため、フォークしたセッションは別経路で繋ぎ直さない限りホスト注入のツールを失う。加えて、遅延ツール読み込み（`tool-select`）が実験フラグの裏でデフォルト無効になっている。フラットなMCPツールを50〜60個そのまま渡すと、リクエストごとに約12k〜16kトークンが毎回上乗せされる。

### 4. バックグラウンドターンとBypass権限が単一プロセスACPの前提を崩す

`agy acp` では、`session/request_permission` が流れるのは `session/prompt` リクエストが実行中の間だけで、ユーザーのプロンプトの合間に走る自律ターン（バックグラウンドタスクの復帰やサブエージェントからのコールバック）はACP上へ一切流れない。タイムラインをリアルタイムに保つため、Yardletのアダプタはプロンプトの合間にAntigravityのローカル会話ストアの追記を監視している。権限モードも同様で、あるセッションをBypass権限で動かしつつ別のセッションでは都度承認を求めるには、権限姿勢がプロセス起動時に固定されるため、ACPプロセスを系統分けして起動する必要がある（`agy acp` と `agy acp --dangerously-skip-permissions`）。

### 5. ACPにはまだマルチルート・ワークスペース用のフィールドがない

モノレポや複数リポジトリをまたぐ作業では、1つのタスクに2〜3個のフォルダを紐づける場面が多い。Claude Code、Cursor CLI（`agent`）、トップレベルのGrok Buildはいずれも `--add-dir` を持ち、Codexも複数ルートを受け取る。一方、ACPの `session/new` は依然として単一の `cwd` パスしか取らず、追加ワークスペースルート用の標準フィールドがない。ACPでマルチルートタスクを扱うには、プロンプト内の明示的なパス指定かホスト側の指示に頼るしかない。

## ユーザー設定を編集せずにMCPツールを繋ぐ方法

デスクトップラッパーでありがちな近道は、`~/.claude.json`、`~/.codex/config.toml`、`~/.cursor/mcp.json` にホスト自身のMCPサーバー設定を書き込んでしまうやり方だ。この手はすぐ破綻する。アプリ外で単体起動したCLIの挙動まで変わり、アンインストール後に古い設定が残り、全タスクで同じ固定トークンを使い回す羽目になる。

10のCLIを横断すると、設定ファイルを汚さないセッション単位の注入方式は4パターンに絞られる。

### Claude Code (`--mcp-config <file>`)

生のJSONをコマンドライン引数に渡すと `ps` でトークンが見えてしまうため、stdioサーバー定義とタスクごとのトークンを所有者のみ読み取り可能（`0600`）な一時JSONファイルへ書き出す。ホストのコネクタが重複するリモートMCPサーバーをそのプロセスだけ置き換えるときは、`--settings`（`deniedMcpServers`）を組み合わせる。

### Codex（thread単位の `config`）

`thread/start`、`thread/resume`、`thread/fork` の中で `mcp_servers` を渡し、あわせて `tool_timeout_sec` も指定する（Codexのデフォルトタイムアウトは遅いブラウザ操作やタスク間待機に対して短すぎる）。Codex `0.174.0` には細かい注意点があり、threadの `config` が `~/.codex/config.toml` を上書きする。`0.152.0` でデフォルト無効になった `tools.update_plan.enabled = true` をホスト側から戻す際は、まず `~/.codex/config.toml` を読み、ユーザーが明示的に `enabled = false` を書いていないときだけ有効にする必要があった。

### ACP（`session/new` と `session/load` の `mcpServers`）

JSON-RPCパラメータにstdioの起動記述子をそのまま渡し、トークンはディスクに書かずプロセスの環境変数に載せる。

### Pi (`pi -e <file.cjs>`)

PiのRPCモードには `mcpServers` パラメータがないため、`pi.registerMcpServer(name, config)` を呼ぶ小さな一時拡張ファイルをホスト側で生成する。拡張子は必ず `.cjs`（CommonJS）にする。ESモジュール拡張で試したとき、Piの `jiti` ローダーがタスクトークンを含んだトランスパイル済みコピーを共有の `$TMPDIR/jiti` キャッシュへ書き出していた。CommonJSならキャッシュを残さずそのまま読み込まれる。

10本の中で例外に残るのがCursor CLI（`agent`、旧 `cursor-agent`、`2026.11.22`）の `--print --output-format stream-json` モードだ。セッション単位のMCPフラグがなく、`--plugin-dir` 経路もprintモードでは常に拒否する判定ロジックに止められる。セッション単位のツールを使うには `agent acp` へ切り替える必要がある（トップレベルの `agent --help` の `Commands:` には載っていないが、`agent acp --help` でACPサーバー起動を確認できる）。ただしこの経路でも、`~/.cursor/projects/` 配下にツールスキーマのJSONファイルは書き出される。

## 承認と計画：プロトコル境界から漏れやすい2つの層

トランスポートとMCP注入が通っても、UX上の2つの機能ではプロトコルごとの癖がすぐ表に出る。

### 承認フロー

Claude Code（`--permission-prompt-tool stdio`）は `stream-json` 上に `can_use_tool` 制御リクエストを出す。Codexの `app-server` は型付きのJSON-RPC承認リクエスト（`command`、`fileChange`、`mcpToolCall`）を送る。ACPはエージェント側が決めた選択肢ID付きで `session/request_permission` を送ってくる。ここにCode Modeのスクリプトランナーや単一ゲートウェイのようなラッパーMCPツールを挟むと罠が生まれる。CLIから見えるのは外側のラッパー名だけなので、ラッパーにセッション単位の許可を出すと、内側の書き込み呼び出しに対する承認まで素通りしてしまう。ホスト側はCLI境界で外側ラッパーを自動許可しつつ、内部呼び出し単位の承認を自前のMCPブローカー内で強制する必要がある。

### チェックリストと計画

ライブ表示のチェックリストドックをホストアプリに載せるには、4つの方言を吸収しなければならない。ACP標準の `plan` 通知（OpenCode、Kimi、Grok、Hermes、Kiro）、Antigravityの `update_steps` ツール呼び出し、Codexの `tools.update_plan`（`0.152.0` 以降はオプトイン）、Claude Code組み込みの `TaskCreate` だ。ところがチェックリストドックを出した後に分かったのは、プロトコル配線だけでは足りないということだった。5日間にわたるClaude Codeの長時間セッション469件を集計すると、`TaskCreate` の発火は**0回**、一方で `ToolSearch` は**745回**呼ばれていた。フラットに並べたホスト側MCPツール56個が、遅延リストの中でClaude Code自身の組み込みツールを押し出していたためだ。MCPツールの公開数を52〜60個から5個（`spawn_task`、`show_widget`、`search_yardlet_tools`、`call_yardlet_tool`、`run_yardlet_script`）へ絞ったところ、Claude Codeでの組み込みツール探索が戻り、同時にAntigravityの即時読み込みトークン予算の問題も片づいた。

## ホストやCLIを作るときに押さえておきたいチェックリスト

**コーディングエージェントCLI**を作る場合：
- stdio上のACP（`<cli> acp`）を用意し、`session/load` と `session/fork` でも `mcpServers` を受け取り、`mcpServers` のスコープは作業ディレクトリではなく**セッションID**にする。
- 設定ファイルに書いたMCPサーバーと同じ遅延・オンデマンド読み込みを、ACPの `session/new` で渡されたサーバーにも適用する。
- ホストアプリがユーザーの `AGENTS.md` や設定ファイルを書き換えずに済むよう、一時的なセッション単位のシステム指示フィールドと複数ワークスペースルートに対応する。

**エディタプラグインやデスクトップホスト**を作る場合：
- UIがACP・`stream-json`・`app-server` の癖に直接結びつかないよう、ホストアプリ内に小さな内部契約を置く（[Yardlet](https://github.com/zzunkie/yardlet)では [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md) として文書化している）。
- セッション単位の注入経路があるCLIでは、ホストのMCPサーバーをグローバル設定に書き込まない。注入するMCPツール数も一桁に抑え、エージェント自身の組み込みツールを押し出したり、隠れた即時読み込みトークン予算を踏んだりしないようにする。
- 複数の内部アクションを仲介するラッパーやゲートウェイツールを使うときは、書き込み操作の承認判定をMCPブローカー側に置く。
