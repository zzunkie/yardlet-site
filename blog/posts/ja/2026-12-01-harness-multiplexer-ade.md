---
title: "「Harness」とは何か？コーディングエージェントスタックの4層構造"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "コーディングエージェント ハーネス, AI ハーネスとは, エージェント開発環境, ADE, マルチプレクサ, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "「harness」「multiplexer」「orchestrator」「ADE」という言葉が、同じ構成の別々の部分を指して飛び交っている。コーディングエージェントのスタックを4層に分けて整理すると、呼び名が衝突する理由、Layer 3の回避策がすぐ腐る理由、そしてLayer 4が本来担うべき役割が見えてくる。"
---

11月30日、Theo Browne氏がこう[投稿した](https://x.com/theo/status/2127339634900578580)。「もう諦めた。T3 Codeもharnessと呼んでいいよ」。この一言が、コーディングエージェント周りの用語がいかに混乱しているかを象徴している。CLIランタイムもharnessと呼ばれる。スキル・フック・プロンプトルールの束もharnessと呼ばれる。Claude CodeとCodexを並べて動かすデスクトップアプリは「harnessのためのharness」、orchestrator、agent multiplexer、control surface、workbench、あるいはADE（Agentic Development Environment）と呼ばれる。

![Theo Browne の X 投稿: "I give up. You can call T3 Code a harness."](/blog/assets/theo-harness-tweet.png)

1つの言葉がここまで引き伸ばされているのは、現代のコーディングエージェント構成には実際には**4つの異なる層**があり、しかも実運用では互いの境界をしょっちゅう跨いでいるからだ。

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## 4層の概要

| 層 | 担う役割 | 例 |
| --- | --- | --- |
| **Layer 1: Model** | 重み、推論、生のトークン生成 | Claude、GPT、Gemini、オープンウェイトモデル |
| **Layer 2: Core Harness** | エージェントループ本体：ツール実行、ファイル編集、シェルコマンド、コンテキスト圧縮、権限確認、セッション履歴 | プロバイダ提供型：Claude Code、Codex、Antigravity CLI、Kimi Code、Grok Build。独立系：OpenCode、Pi、Hermes Agent |
| **Layer 3: Sub-Harness（ワークフローオーバーレイ）** | Core Harnessのバイナリを置き換えずに上に載せるもの全般：ルール、スキル、フック、ドメイン知識、オーケストレーション手順 | `AGENTS.md`、`CLAUDE.md`、スキルパック、フック、`superpowers`、`oh-my-claudecode`、`oh-my-opencode`、`gstack` |
| **Layer 4: Outer Workspace** | Layer 1〜3の周りで、複数セッション、アカウント、差分、ブラウザ、共有MCPコネクタ、リモート端末などを束ねる環境 | PTYマルチプレクサ（`tmux`、`cmux`）、プロトコル接続型ワークベンチ（`Yardlet`、`T3 Code`）、リモート/チーム向けセッションブリッジ |

## Layer 1とLayer 2：モデルとCore Harness

**Core Harness**はエージェントのアーキテクチャそのものだ。ループを回し、ツールを呼び、コンテキストを圧縮し、権限を強制し、セッションをディスクへ保存することで、言語モデルをコーディングエージェントへ変えるランタイムを指す。

Core Harnessはすでに明確な2系統に分かれている。

- **プロバイダ提供型ハーネス：** 研究開発元がモデルとランタイムを一体で出荷するもの（Claude Code、Codex、Antigravity CLI、Kimi Code、Grok Build）。自社モデルに最適化したプロンプトキャッシュ、コンパクション、ツール読み込みの改善はまずここに降りてくる。
- **独立系ハーネス：** APIや既存ログイン経由でモデルを呼び、ハーネスループを一から構築するもの（OpenCode、Pi、Hermes Agent）。モデルを自由に切り替えたい、ループのコードを直接読みたい、ランタイムを改造したい開発者に選ばれる。

どちらもモデルループを所有しているため、同じくLayer 2に位置する。

最近のベンチマークも、フロンティアモデル全体に対して単一の「最強ハーネス」が存在しないことを示している。Google DeepMindの[MultiVerseベンチマーク](https://arxiv.org/abs/2611.37957)（35の模擬サービスと809ツールを舞台に、12モデルを素のループ1種とエンドユーザー向けハーネス4種：OpenCode、OpenClaw、OpenHands、Hermesで評価）では、一貫して最良となるハーネスはなかった。平均するとエンドユーザー向けハーネスは素のモデル＋ツールループとほぼ同じ成績で、特定のモデル×設定の組み合わせで大きく伸びることもあれば逆に下がることもあった。強いモデルは1つの魔法のハーネスに依存しているわけではなく、あるモデルに効くハーネスが別のモデルでは足を引っ張ることもある。

## Layer 3：Sub-Harness（そして性質の異なる4要素がここに混ざる理由）

Layer 3はスタック全体で最も人が集まり、変化が速い層だ。Layer 1のモデルを学習する人はほとんどおらず、Layer 2のCLIランタイムを保守するチームも限られる。対照的にLayer 3の大半はただのMarkdown、スクリプト、フックなので、毎週のように新しいスキルパック、レビューループ、マルチエージェント構成がGitHubに公開され、「自分のharness」と呼ばれる。

今日「harness engineering」と言うとき、たいていはLayer 3を指している。ただしLayer 3をファイル種別で分類しても本質が見えない。**何の問題を解決し、どれくらい寿命があるか**で4つに分けた方がずっと整理がつく。

| Layer 3の種類 | 解決する問題 | 例 | 寿命 |
| --- | --- | --- | --- |
| **1. モデルやCLIバージョンの回避策** | 特定世代のモデルやCLIリリース固有の癖・バグ・機能不足を補う | モデルが途中で止まるのを防ぐフック、旧CLI向けのサードパーティ製メモリ・ツール検索シム、CLI固有のプロンプト回避策 | **最も短い。** 次のモデルやCLI更新で不要になることが多く、新しいモデルには逆効果になり得る |
| **2. デフォルトの癖と好みの補正** | モデルが賢くなっても残るLLM特有の平均的な癖を押し戻す | 文体・常套句排除スキル、UIデザイン品質ルール、コードスタイルとテスト基準 | **長い。** モデルが賢くなっても既定では平均的なスタイルに寄るため、自分の好みは明示し続ける必要がある |
| **3. 複雑なワークフローとオーケストレーション** | 複数段階の作業を仕様・計画・テスト・独立レビュー・役割引き継ぎへ分解する | `superpowers`、`gstack`、`oh-my-claudecode`、`oh-my-opencode`、独自の調整役・ワーカーパイプライン | **中〜長期（形を変えながら存続）。** 汎用ループはLayer 2へ吸収され、チーム固有のレビュー関門が残る |
| **4. ドメイン知識と硬いガードレール** | モデルの重みには決して入り得ない固有の事実、リポジトリ規約、安全境界を与える | リポジトリの`AGENTS.md`、社内コンテキスト、デプロイチェックリスト、破壊的コマンドを止める決定論的フック | **恒久的。** どれだけ将来のモデルが進歩しても、社内のプライベートコードや人間関係、デプロイ境界はこれなしでは知らない |

Layer 3の消耗の多くは、この4種類をすべて同じフォルダに放り込むことから起きる。素の指示ファイルはClaude Code、Codex、OpenCodeの間でも比較的よく持ち運べる。一方、バージョン固有の回避策、フック形式、プラグインAPIは特定のCore Harnessに強く結合しており、Layer 1やLayer 2が進むとすぐ腐る。

## Layer 4：Outer Workspace

複数のリポジトリやアカウントをまたいでいくつものセッションを動かし始めると、それらを束ねる外側の層が必要になる。Layer 4自体もすでに少なくとも3つの形に分かれている。

- **PTYマルチプレクサ**（`tmux`、Ghosttyの分割、`cmux`のようなエージェント向けターミナル）。各ハーネスをターミナルペインで動かし、外側のツールが出力やOSCエスケープシーケンスから待機状態を監視する。アダプタの遅延がゼロで各CLI本来のTUIをそのまま使える一方、受け取れるのは型付きイベントではなくターミナル文字列に限られる。
- **プロトコル接続型ワークベンチ**（構造化CLIプロトコルで繋がるデスクトップアプリ）。PTYをスクレイピングする代わりに、各ハーネスの機械向けプロトコルを直接話す。[Yardlet](https://github.com/zzunkie/yardlet)を作る過程では、10個の内蔵ハーネスを6つの通信トランスポートに接続した：`codex app-server --stdio`（Codex）、`stream-json`（Claude Code、Cursor Agent）、ACP（OpenCode、Antigravity CLI、Kimi Code、Grok Build、Hermes Agent）、MSP（Muse Code）、RPC（Pi）である。構造化イベントにより、ネイティブ承認カード、スマホ承認、複数アカウントの上限ルーティング、共有パネルが実現できる一方、各CLIの進化に合わせてアダプタを保守するコストがかかる。
- **セッションブリッジとリモートサーフェス**。フル機能のデスクトップIDEを目指すのではなく、実行中のCLIセッションをスマートフォン、ブラウザ、チームチャットへ橋渡しする。

## 層の間に育ちつつあるプロトコル

これらの境界が語りやすくなってきた一因は、いくつかの要素が個別ハーネスから卒業し、層をまたぐ共通プロトコルや規約になりつつあることだ。

- **MCP（Model Context Protocol）**はLayer 2、3、4を横断して横に走る。エディタにとってのLSPのように、もはや特定ハーネスの一部ではない。Layer 2ランタイムがネイティブに話し、Layer 3ワークフローがそのツールを呼び、Layer 4ワークスペースが全CLI共通のMCPサーバーを接続できる。
- **ACP（Agent Client Protocol）**はLayer 2とLayer 4の境界を狙っている。Yardletに繋いだ10ハーネスのうち5つ（OpenCode、Antigravity CLI、Kimi Code、Grok Build、Hermes Agent）はすでにACPを話しており、残りが独自トランスポート（`app-server`、`stream-json`、MSP、RPC）を使っている。ACPが成熟すれば、Layer 4で複数ハーネスを支えるアダプタコストは下がっていく。
- **`AGENTS.md`と`SKILL.md`**は通信プロトコルではないが、Layer 3の中で似た役割を果たしている。リポジトリ指示や再利用スキルをCLIごとに書き直さず持ち運べるようにする規約だ。

こうした層間標準が落ち着いてくると、他の層を壊さずに1つの層だけ入れ替えることがずっと簡単になる。

## 実運用で層の境界が滲み、干渉し合う理由

図にするとすっきり見えるが、現実のツールはしょっちゅう境界を越える。この重なりこそが、言葉が濁り続ける最大の原因だ。

**Layer 2とLayer 3は常に綱引きしている。** Layer 3のプラグインやプロンプト回避策として始まったパターン（メモリファイル、スキル読み込み、サブエージェント委任、ツール検索、ライフサイクルフック）は、次々とLayer 2の標準CLI機能へ吸収されていく。同時に、重いLayer 3プラグインはフックや注入指示でLayer 2の既定ループを上書きするため、CLIの小さなアップデートだけでLayer 3構成が一晩で壊れることもある。

**Layer 4ツールもしばしばLayer 2やLayer 3へ手を伸ばす。** セッション状態を追うため、通知を出すため、あるいはワークフローに独自思想を混ぜるため、多くのOuter Workspaceが`~/.claude/settings.json`へフックを書き込み、ハーネスの設定フォルダへグローバルスキルを置き、共有MCP設定ファイルを書き換える。Layer 4アプリがLayer 2・Layer 3のファイルを書き換え始めると、実質的にSub-Harnessとして振る舞うことになり、自分が書いたルールと衝突し、別ツールへ乗り換えたあとも痕跡を残す。

## Layer 4は本来何のためにあるのか（そしてYardletをどう形作ったか）

私自身の個人開発でも会社の仕事でも、Layer 2とLayer 3はしょっちゅう入れ替えて試している。タスクごとに違うモデルやハーネスを使い、古いバージョン向け回避策は消し、リポジトリ規約は毎週アップデートする。

Layer 1、2、3が動き続ける以上、Layer 4が全員を1つの重く主張の強いADEへ囲い込むべきだとは思わない。そもそもLayer 2より上のワークフローは人によって大きく分かれる。`tmux`で快適に暮らす開発者もいれば、小さな独立ツールを組み合わせたい人もいる。コーディングエージェントによって個人向けソフトを安く作れるようになった今、外側の環境を自作する人も増えるだろう。

Layer 4で本当に大切なのは、**Layer 1、2、3を自由に入れ替えられる軽くて邪魔にならない層のまま、日々の実用的な便利さを周りに添えること**だ。具体的には、起動時にプロセス限り・揮発性の設定とMCPサーバー（`--mcp-config`、スレッド`config`、ACPの`mcpServers`）を渡し、`~/.claude`や`~/.codex`には一切書き込まず、利便機能（構造化承認カード、複数アカウントの上限ルーティング、共有の差分・ブラウザ・シミュレータパネル、スマホからのリモート操作）を各CLI自身のファイルの外にきれいに留めることだ。来月になってターミナルマルチプレクサや別ツールの方がしっくり来たとしても、Layer 4を外せばLayer 2のランタイムもLayer 3のルールも無傷のまま残るべきである。

まさにこの原則から生まれたのが、macOSでの自分の日常業務のために作ったオープンソースのSwift＋AppKitワークベンチ[Yardlet](https://github.com/zzunkie/yardlet)だ（MITライセンス、概要は[yardlet.app](https://yardlet.app)）。1つのADEが万人に向くとは思っていない。6つのCLIトランスポート向けアダプタを一から書かずにプロトコル水準の便利さを使いたい人がそこから始められ、いつでもきれいに離れられるよう、Layer 1、2、3の邪魔をせず軽くあり続けることを目指して作った。
