---
title: "コーディングエージェント向けデスクトップアプリはClaude CodeとCodexに何を足しているのか"
slug: what-agent-apps-add
date: 2026-11-13
kind: "解説"
description: "複数のエージェントを動かすアプリは、各エージェントが作業中か、確認待ちか、完了したかを把握しなければならない。9つのアプリはグローバルフック、コマンドラッパー、ターミナル信号、あるいはエージェント自身のプロトコルでこれを解決しており、中にはシステムプロンプトへ独自テキストを足すものもある。2026年11月13日時点の各アプリの挙動、Mac上に残るもの、待機時メモリを整理した。"
---

Claude CodeやCodexといったコーディングエージェントを1つのウィンドウで動かせる、無料・オープンソースのMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)を作っている。つまりこの記事に登場するアプリの1つの作者なので、その前提で読んでほしい。すべての記述は2026年11月13日時点の固定コミット上のソースコードか公式ドキュメントにリンクしている。確認できなかった点はそう明記した。

複数のエージェントを同時に動かすアプリは、それぞれが今何をしているのか（作業中か、人間待ちか、終わったか）を知る必要がある。Claude CodeもCodexも本来は直接使う前提で作られているため、デスクトップアプリごとに状態把握のやり方が分かれる。そしてその選択が、エージェントに何が足されるか、アプリをやめたあとMacに何が残るかを決める。

Yardlet以外の各アプリは、商用製品か、GitHubで10,000スター以上を持つオープンソースプロジェクトに属するものを選んだ。

## アプリがエージェントの状態を知る4つの方法

**エージェント自身の設定にフックを書く。** Claude CodeもCodexも、セッションの節目（ターン終了時、権限確認時、通知時など）に登録コマンドを実行する仕組みを持ち、公式の拡張ポイントとして文書化している。Claude Codeは全プロジェクト共通の`~/.claude/settings.json`やプロジェクトごとの`.claude/settings.json`などからフックを読み込み（[ドキュメント](https://code.claude.com/docs/en/hooks)）、Codexは`~/.codex/hooks.json`または`~/.codex/config.toml`の`[hooks]`テーブルから読み込んで実行前に確認・信頼を求める（[ドキュメント](https://learn.chatgpt.com/docs/hooks)）。ここにフックを登録すれば、通常のターミナルUIのまま動かしていてもターン終了や権限プロンプトを正確に拾え、フック対応エージェント全般に使える。難点は置き場所だ。グローバル設定に書いたフックは、そのアプリを閉じた状態でターミナルから起動したセッションでも毎回走り、明示的に消さない限りアプリをゴミ箱へ捨てたあとも残り続ける。OrcaとParadev（10月までの名称はSuperset）がこの方式で、どちらも自前のターミナル外では即座に終了するガードを入れている。

**1プロセス限りのフックを渡す。** ターミナル型アプリなら、開いたシェルの中で`claude`と`codex`の本体の前に自前のシェル関数や`PATH`先頭のスクリプトを置ける。このラッパーが、そのプロセスだけに適用されるフックをエージェントへ渡す。Claude Codeなら`--settings <file>`で追加設定を渡せ（[CLIリファレンス](https://code.claude.com/docs/en/cli-reference)）、Codexなら`-c`で設定を上書きできる。cmuxがこの方式を採っており、設定ファイルには触らない。代償は、自分が打ったコマンドがそのまま実行されるわけではないことだ。5月のあるcmuxリリースでは、あとからボタンでバイパスモードへ切り替えられるようすべての`claude`起動に`--allow-dangerously-skip-permissions`を付けた。このフラグ単体でバイパスが有効になるわけではない（Yardletもこれを渡している。下のYardletの節を参照）が、ターミナルUIでは通常の`claude`起動がClaude Codeの危険モード経路に入ってしまったと[修正PR](https://github.com/manaflow-ai/cmux/pull/3564)に記されている。リリースから約1時間後に[ユーザーから報告](https://github.com/manaflow-ai/cmux/issues/3547)が上がり、メンテナがその日のうちに外した。

**ターミナルからの信号を読む。** Claude Code 2.1.295はProgram Status Protocol（OSC 7501エスケープシーケンス）を[追加](https://github.com/anthropics/claude-code/blob/6e1e44f6433bfa17d198e932bff53373aa229eea/CHANGELOG.md#L1547-L1550)し、作業中・確認待ち・完了をターミナルへ知らせるようになった。Codexも10月にマージされた変更以降で[同様に通知する](https://github.com/openai/codex/pull/52725)。これを読むターミナルアプリはどこにも何もインストールしなくてよい。Herdrアプリはこれだけに頼っており、cmuxとOrcaはフックと併用している（[cmux](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Sources/Workspace+ProgramStatus.swift#L8-L25)、[Orca](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L1-L14)）。ただし新しいバージョンのエージェントでしか動かず、情報量もフックより少ない。Claude Codeは状態と承認内容などの短い1行を送るが、Codexは今のところ状態だけだ（[Orcaのメモ](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L40-L50)）。

**エージェント自身のプロトコルを使う。** Claude CodeはJSONイベントを入出力するプロセスとして起動でき（`-p --input-format stream-json --output-format stream-json`）、Claude Agent SDKも同じ方法で動かしている。CodexにはVS Code拡張が使うJSON-RPCの[App Server](https://learn.chatgpt.com/docs/app-server)がある。他の多くのエージェントは[Agent Client Protocol](https://agentclientprotocol.com)を話す。この方式ならターン、ツール呼び出し、承認リクエストを構造化データとして受け取れるため、フックもラッパーも要らない。T3 Code、Paseo、Vibe Kanban、Yardletがこの方式で、OrcaとParadevもチャットビューではこれを使っている。代償はアプリ側が背負う。エージェントのターミナルUIをそのまま見せる代わりに自前で会話UIを描画する必要があり、プロトコルを持つエージェントにしか対応できず、プロトコルが未公開の機能は待つしかない。

## それ以外に付いてくるもの

状態把握だけが違いではない。アプリの中にいることをエージェントへ知らせるため、システムプロンプトへ独自テキストを足すアプリもある（プルリクエストのリンク方法や別エージェントへの引き継ぎ方など）。便利ではあるが、話している相手がそのエージェント公式アプリにいるときと少し変わってくる。エージェントのグローバルなskillsフォルダへスキルを入れるものや、エージェント設定にワークスペースフォルダの信頼登録を書き込むものもある。

## 11月13日時点の9アプリ比較

表はClaude CodeとCodexについての挙動だ。多くは他のエージェントにも対応している。

| アプリ | 状態を知る方法 | エージェント設定への書き込み | システムプロンプトへの独自テキスト | 待機時メモリ[^1] |
|---|---|---|---|---:|
| cmux 0.65.2.2 | ラッパーが各プロセスへ渡すフック[^2]とOSC 7501 | 既定ではなし[^3] | なし[^4] | 193 MiB |
| Conductor | 非公開 | 非公開[^5] | あり[^6] | 153 MiB |
| Herdr app 0.1.15 | OSC 7501 | なし[^7] | なし | 77 MiB |
| Orca 1.4.257 | グローバル設定のフックとOSC 7501 | フック、ステータス行、信頼エントリ[^8] | なし[^9] | 675 MiB |
| Paradev 2.0.8（旧Superset） | グローバル設定のフック | フックとスキル[^10] | なし[^11] | 259 MiB |
| Paseo 0.15.4 | Agent SDKとApp Serverのイベント | オンボーディング既定のままならスキル[^12] | なし[^13] | 537 MiB |
| T3 Code 0.1.9 | Agent SDKとApp Serverのイベント | なし[^14] | あり（全セッション）[^15] | 532 MiB |
| Vibe Kanban 0.1.44 | stream-jsonとApp Serverのイベント | 既定ではなし[^16] | なし[^17] | 未計測 |
| Yardlet 0.11.11 | stream-jsonとApp Serverのイベント | なし | 自前MCPサーバーの指示文[^18] | 53 MiB |

[^1]: 初回起動時の待機メモリ。[11月9日・10日に1台のMacBook Pro（M1 Pro、16 GB）で行った計測](/blog/agent-apps-memory-cpu.html)から引用。当時の版はcmux 0.65.2、Herdr 0.1.14、Orca 1.4.254、Superset 2.0.6、Paseo 0.15.3、T3 Code 0.1.7、Yardlet 0.11.10。ConductorとSupersetはサインイン画面で停止。詳細は後述。
[^2]: cmuxのターミナルでは`claude`がシェル関数、`codex`が`PATH`先頭のシムになっている（[関数](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/shell-integration/cmux-zsh-integration.zsh#L558-L596)、[シム](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Packages/macOS/CmuxTerminal/Sources/CmuxTerminal/Spawn/TerminalSurfaceAgentCommandShimDefinition.swift#L20-L29)）。Claudeラッパーは`~/.cmuxterm/claude-settings/`に設定ファイルを書いて`--settings`で渡し（[フォルダ](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L1218-L1234)、[起動](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2434-L2448)）、Codexラッパーは`-c`で各フックを渡し、さらにコマンド承認ではなくフック確認だけを飛ばす`--dangerously-bypass-hook-trust`を付ける（[ソース](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+CodexFireAndForgetHooks.swift#L169-L220)）。cmux外ではラッパーは素通りする。
[^3]: `cmux hooks codex install`を自分で実行したときだけ`~/.codex/hooks.json`を書き、`config.toml`でフックを有効化する（[ソース](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+AgentHookCatalog.swift#L7-L27)）。また`CMUX_COMPUTER_USE_MCP_DISABLED=1`を設定しない限り、ClaudeとCodex起動時にcmuxのComputer Use MCPサーバーも渡される（[Claude](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2394-L2411)、[Codex](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-codex-wrapper#L360-L382)）。Settings › AutomationでClaude/Codex連携をオフにできる。
[^4]: `cmux claude-teams`コマンドだけ短い注記を追加する（[ソース](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+ExecutableResolution.swift#L287-L318)）。
[^5]: Conductorはクローズドソースである。ドキュメントには`~/.claude`や`~/.codex`へ書くとは書かれておらず、独自設定は`~/.conductor/`にある（[settings](https://www.conductor.build/docs/reference/settings/reference)）。独自のClaude CodeとCodexを同梱しており、ユーザー側バイナリを使う設定もできる（[harnesses](https://www.conductor.build/docs/reference/harnesses)）。
[^6]: 「ConductorはエージェントがConductor内で動いていることを説明するシステムプロンプトを注入する」（[FAQ](https://www.conductor.build/docs/faq)）。リポジトリごとに`prompts.general`で追加もできる。
[^7]: コアは「画面テキストから推測したりエージェント名を判別したりしない。ステータスを報告しないプログラムにはステータスがない」（[herdr-core](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/README.md#L136-L142)）ため、Claude Codeは2.1.295以降が必要。各ターミナルに独自の環境変数をいくつか設定する（[ソース](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/crates/herdr-core/src/api/run.rs#L211-L249)）。別製品のHerdr TUIには`SessionStart`フックを1つ追加する任意連携があり、アンインストールコマンドも備える（[ドキュメント](https://herdr.dev/docs/integrations/)）。
[^8]: `~/.claude/settings.json`と`~/.codex/hooks.json`にフックを書き込み（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-service.ts#L186-L228)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/reconciliation/codex-real-home-hook-install.ts#L129-L190)）、未設定ならClaudeの`statusLine`を入れ（[ソース](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/statusline-install.ts#L15-L39)）、Codexがフック確認を出さないよう`~/.codex/config.toml`に信頼エントリを書き（[ソース](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/installation/codex-hook-local-install.ts#L120-L134)）、`~/.claude.json`とCodex設定にワークスペースのフォルダ信頼も追加する（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/claude-folder-trust-file.ts#L86-L98)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/trust/toml/config-toml-project-trust.ts#L17-L30)）。フックはOrca外でも起動するが即終了する（[スクリプト](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-script.ts#L97-L105)）。Settings › Agents › Agent status hooksをオフにすると削除される（[ドキュメント](https://orca.dev/docs/agents/hooks-memory)）。
[^9]: チャットビューはClaude Code本来のシステムプロンプトを保ち、Codexにもdeveloper instructionsを送らない（[Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/structured/launch/claude-structured-launch-resolution.ts#L79-L87)、[Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/structured/turns/codex-structured-turn-start.ts#L121-L130)）。
[^10]: 起動のたびに`~/.claude/settings.json`、`~/.codex/hooks.json`、その他対応エージェントの設定へフックを書き込み（[setup](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/main/index.ts#L665-L680)、[hooks](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-claude-codex-opencode.ts#L85-L100)）、`~/.claude/skills/superset/`と`~/.agents/`にスキルを置く（[ソース](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/managed-skills.ts#L9-L35)）。各フックは自前ターミナルだけが設定する`SUPERSET_HOME_DIR`がなければ何もしない（[ガード](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-common.ts#L37-L43)）。Settings › Agentsのエージェント別「Paradev hooks」スイッチを切ると削除される（[スイッチ](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/lib/trpc/routers/settings/index.ts#L1296-L1325)）。Claudeのフックには元々ガードがあったが、スイッチと他エージェント向けガードは8月に[通常のターミナルでフックが動いたというユーザー報告](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/plans/done/20260729-1500-agent-hooks-guard-and-per-agent-setting.md#L5-L16)を受けて追加された。スキルはPluginsビューに個別スイッチがある。`claude`と`codex`のラッパーは`~/.paradev/bin`に置かれ、自前シェルでのみ`PATH`先頭に入る（[ソース](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/shell-wrappers.ts#L135-L322)）。
[^11]: システムプロンプトへの追記は見当たらなかった。Paradevのターミナル内では、Claudeフックがセッション最初のArtifact公開をブロックし、代わりにParadev Pageを提案する（[ソース](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/templates/artifact-guard.template.sh#L6-L38)）。
[^12]: オンボーディングは全項目オンで始まり、Continueを押すとPaseoのスキルが`~/.claude/skills`と`~/.agents/skills`にコピーされる（[onboarding](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/app/src/onboarding/internal/orchestration-setup.ts#L33-L43)、[paths](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/orchestration-skills/internal/paths.ts#L17-L24)）。ターミナル用フックは既定オフで、ターミナル外では何もせず、オフにすると削除される（[既定値](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L681)、[ガード](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/agent-hook-installer.ts#L136-L142)、[削除](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/terminal-agent-hook-setting.ts#L15-L41)）。
[^13]: 独自のプロンプト設定は既定で空（[ソース](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L522-L524)）。音声モードをオンにするとブロックが追加される。オンボーディング既定のままでは各セッションに自前MCPサーバーも接続する（[ソース](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/agent/runtime-mcp-config.ts#L29-L58)）。
[^14]: すべてセッション単位で渡される（ClaudeはSDKオプション、Codexはスレッドconfig）（[Claude](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2043-L2111)、[Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L1416-L1474)）。
[^15]: Claudeセッションにはランタイム注記とプルリクエスト規約が入り、通常通りT3のMCPサーバーを繋いでいれば委任ルールも入る（[ソース](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2092-L2106)、[本文](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/runtimeInstructions.ts#L2-L4)）。Codexには毎ターンのコンテキストとして同じ内容が入り、ACPエージェントのプロンプトは`<t3_code_instructions>`で囲まれる（[Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L813-L826)、[ACP](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/orchestrationInstructions.ts#L76-L105)）。これをオフにする設定は見当たらなかった。
[^16]: フックはプロセス内のコールバックで処理する（[ソース](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L209-L259)）。MCP設定ページで保存すると`~/.claude.json`や`~/.codex/config.toml`を書き換える（[ソース](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/server/src/routes/config.rs#L327-L398)）。ユーザーが入れたCLIではなく、`npx`経由で固定バージョンを実行する（[Claude](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L149-L197)、[Codex](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/codex.rs#L446-L459)）。開発元企業は[4月に事業終了](https://www.vibekanban.com/blog/shutdown)し、現在はコミュニティが維持している。
[^17]: 既定オンの設定により、ターン終了時に未コミット変更が残っていればコミットを促すリマインダーを送り、PR作成時には説明文の作成を依頼する（[本文](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/mod.rs#L9-L23)、[既定値](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/versions/v8.rs#L56-L63)）。
[^18]: Claude CodeとCodexがモデルへ見せる約900文字の指示文とツール説明、およびユーザーが書いたYardlet instructions（既定は空）。次節を参照。

アプリが接続するMCPサーバーも、ツール説明や指示文という形でエージェントへテキストを渡す。cmuxのComputer Useサーバー、T3 Code、オンボーディング既定のままのPaseo、そしてYardletがそれに該当する。

コードへのリンクは表に挙げたリリース、またはT3 Code・Paseo・Vibe Kanbanについては11月12日時点の`main`を指しているが、引用した既定値・起動フラグ・プロンプト文が記載リリースと同じであることを確認している。

調べていていくつか目に留まったことがある。グローバル設定にフックを書くアプリも、元に戻す手段をきちんと用意している。Paradevはユーザー報告を受けてスイッチと不足していたガードを追加し、Orcaはオフ時にフックを削除し、Paseoのターミナルフックはオンにするまで入らない。そしてcmuxは、フックを必ずしも設定ファイルに書かずに済ませられることを示している。

## Yardletも同様に見てみる

YardletはClaude Codeを`--print --input-format stream-json --output-format stream-json`で、Codexを`app-server --stdio`で起動する。OpenCode、Antigravity、Kimi Code、Grok Build、HermesはACP経由だ（[Claude](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)、[Codex](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProcessTransport.swift#L86)）。フックは一切登録せず、`~/.claude`、`~/.claude.json`、`~/.codex`にも何も書かない。ターミナルパネルは4つの環境変数（`TERM`、`COLORTERM`、`PAGER`と`GIT_PAGER`に`cat`）だけでログインシェルを起動し、エージェントコマンドの前に何も挟まない（[ソース](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Runtime/ShellLaunchEnvironment.swift#L20-L28)）。

Yardletが足しているものは次の通りだ。

- **自前のMCPサーバー。** Yardletが起動するCodex・Claude Code・ACPの各セッションには、そのセッション専用のオプション経由で`yardlet-mcp`が渡される（詳しくは[以前の記事](/blog/mcp-server-without-settings.html)）。その結果、エージェントにはブラウザツールとタスクツールの使い方を書いた約900文字の指示文（[本文](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/YardletAgentTools/AgentToolCatalog.swift#L84-L100)）と、最大46個の独自ツール（うち21個がブラウザ関連）の説明（[一覧](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L319-L334)）、さらにサインイン済みコネクタのツール群が見える。
- **ツールをオフにする設定。** Settings › General › Agent browser toolsを切ると、以降のセッションからブラウザツール（20個、保存パスワードありなら21個）が外れ（[設定](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/YardletSettings.swift#L316-L319)）、Share the terminal with agentsを切るとさらに1個外れ、コネクタもタスクごとにオフにできる。残る24ツールと指示文は残る。サーバー自体を付けずにセッションを起動するスイッチはまだない（[ソース](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L151-L152)）。
- **Claude Codeの起動オプション。** タスク・セッション・設定ツールは毎回確認が出ないよう`--allowedTools`で事前許可している（[ソース](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L35-L39)）。claude.aiアカウント側のコネクタはYardletのコネクタを全アカウントで共有する前提のため、Settingsでオンにしない限り無効にしている（[ソース](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L172-L178)）。またYardletのコネクタと同じアドレスを指すユーザー独自MCPサーバーは、`--settings`でそのプロセスから除外している（[ソース](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L58-L62)）。
- **権限モード。** Codexスレッドごとにモードを指定する（別の指定がなければAsk for approval）ため、`config.toml`の既定値が効くのはCustomを選んだときだけだ（[スレッド](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProtocol.swift#L74-L89)、[値](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/CodexCapabilities.swift#L108-L150)）。Claude Codeには、あとからBypassへ切り替えられるよう`--allow-dangerously-skip-permissions`を渡しているが、開始時のモードはClaude Codeの既定のままだ（[ソース](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)）。
- **Yardlet instructions。** Settingsに書いた文章は、1セッション単位の追加指示を受け付けるエージェント（Claude Code、Codex、Grok Build、Pi、Antigravity）に渡される（Claude Codeはシステムプロンプト末尾、Codexはdeveloper instructions）。何も書かなければ空であり、Yardlet側が独自の文言を混ぜることはない（[ソース](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/YardletInstructions.swift#L181-L184)）。例外は1つだけで、既定オフの日次ルーティング評価をオンにした場合のみ、どの作業にどのエージェント・モデルを使うかの短いメモが加わる（[既定値](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/RoutingEvaluation.swift#L120)）。

プロトコル方式の制約はここにも出る。Cursor Agent、Pi、Muse Codeは1セッション限りのMCPサーバーを受け取る口がないため、Yardlet上ではツールなしで動く。また表示されるのはClaude CodeやCodex本来のターミナルUIではなく、Yardletが自前で描く会話画面だ。

## 待機時メモリ

表の最後の列は[11月11日に公開した記事](/blog/agent-apps-memory-cpu.html)の数字で、11月9日・10日に1台のMacBook Pro（M1 Pro、16 GB、macOS 15.6.1）で測ったものだ。各アプリを空のホームフォルダで初めて起動し、1分放置して2分間サンプリングした。メモリはmacOSがそのアプリへ計上する全プロセスの`phys_footprint`合計（アクティビティモニタと同じ値）である。エージェントCLIは代役で合計に含めていないため、Yardletが起動時に立ち上げるCodex App Server分は入っていない。ConductorとSuperset（現Paradev）はサインイン画面での計測、cmuxはウェルカム動画再生中の値（2回目起動では168 MiB）だ。Vibe Kanbanはその計測に含まれていない。

10タスク同時ストリーミング時ではYardletが214 MiB、T3 Codeが867 MiB、Paseoが987 MiBだった（他アプリは負荷計測対象外）。各回のデータ、Yardletが劣る点、計測の限界はそちらの記事にまとめてある。

## 自分のMacを確認する

いくつかアプリを試したあと、何が残っているかは次で確認できる。

```sh
# Hooks every session runs
grep -n '"command"' ~/.claude/settings.json
cat ~/.codex/hooks.json
grep -n -A3 '^\[hooks' ~/.codex/config.toml

# Skills every session loads
ls ~/.claude/skills ~/.agents/skills

# Run in an app's terminal
type claude codex

# A running agent's flags
ps -o args= -p "$(pgrep -nx claude)"
```

アプリのフックはたいてい自前ターミナルだけが設定する環境変数を見ているため、設定に残っていても他のセッションで実害があるとは限らない。消したい場合は、アプリ側に削除スイッチがあるならそこからオフにするのが安全だ。

## この記事で扱っていないこと

コードとドキュメントを読んで調査しており、メモリ記事で触った範囲を除き各アプリを実際に動かしてファイル書き込みを監視したわけではない。Conductorのコードは確認できておらず、アプリ削除時にこれらのファイルがどう扱われるかも確認できる資料がなかったため表から外した。どのアプリも数日おきに更新される。誤りや古くなった箇所があれば[Issueを立てて](https://github.com/zzunkie/yardlet/issues)もらえれば、日付付きで修正する。
