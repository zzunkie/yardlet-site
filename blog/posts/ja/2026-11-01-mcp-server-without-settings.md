---
title: "エージェントの設定を書き換えずにMCPサーバーを渡す方法"
slug: mcp-server-without-settings
date: 2026-11-01
description: "YardletはCodex、Claude Code、ACPエージェントへ1セッションずつMCPサーバーを渡す。起動引数で渡すものもあれば、リクエストのフィールドで渡すものもある。設定ファイルには一切書き込まない。"
---

CodexやClaude Codeといったコーディングエージェントを1つのウィンドウで動かせる、無料・オープンソースのMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)を作っている。Yardlet上で動くエージェントにはいくつか専用のツールを渡している。見守りながら操作できるブラウザパネル、他タスクの閲覧、一度サインインすれば使えるコネクタ群だ。どれもアプリバンドル内に同梱した小さなMCPサーバー`yardlet-mcp`から出している。

エージェントにMCPサーバーを繋ぐ普通のやり方は、エージェント側の設定ファイルへ書くことだ。Claude Codeなら`claude mcp add`、Codexなら`config.toml`に`mcp_servers`エントリを足す。ただYardletはそれをやらない。セッションを起動するときに、各エージェントが「1セッション限り」として受け付ける口からサーバーを渡す。なぜそう決めたのか、各エージェントが何を受け付けるのかをまとめる。

## なぜ設定ファイルに書かないのか

開発の初期には、エージェントともっと深く噛み合わせる仕組みも考えた。承認処理を引き受けるフックや、毎ターン性能数値を飛ばす仕掛けなどだ。結局すべてボツにした。Yardletは各エージェント本来のCLIをそのまま起動し、セッション向けに変えるものは引数や環境変数だけでそのプロセス内に閉じ込める。守りたかった条件は2つだけだ。

- Yardletが足す機能はYardletの設定でオン・オフでき、どちらにしてもエージェント側のファイルは一切変わらないこと
- Yardletを終了してもゴミ箱に捨てても、エージェントもサインインもセッション履歴もそのまま残ること

エージェントの設定ファイルにサーバーを書くと、2つ目が崩れる。Yardlet経由かどうかに関係なく全セッションでそのサーバーが立ち上がってしまうし、Yardletを閉じていてもブラウザツールの一覧だけが出て、呼ぶたびにエラーになる。アプリを消しても設定エントリだけが残り、存在しないコマンドを指し続ける。

## 各エージェントが1セッション単位で受け付ける指定方法

**Claude Code**は`--mcp-config <file>`を受け付ける。Yardletはセッションごとにファイルを1つ作り、サーバー定義とセッション用トークンを環境変数として書き出す。

```json claude-<session>.json
{
  "mcpServers": {
    "yardlet": {
      "type": "stdio",
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      }
    }
  }
}
```

JSON文字列を引数で直接渡す手もあるが、それだとプロセス一覧にトークンが丸見えになる。そのため実行中のYardlet用一時ディレクトリ配下に本人のみ閲覧できるフォルダを作り、そこへ置いている。Yardlet終了時に消え、クラッシュして残っても次回起動時に片づける。`--mcp-config`は複数の値を取るため、後続の引数を吸い込まないようコマンドラインの末尾に置く。ユーザーが自前で登録したサーバーまで消してしまう`--strict-mcp-config`は渡さない。自前サーバーはYardletのものと並んで読み込まれる。例外は1つだけで、Yardletのコネクタと同じアドレスを指すClaude側サーバーがあるときは、`--settings`経由でそのプロセスに限り該当サーバーを拒否し、同じサービスが二重に出ないようにしている。これも起動引数だけで完結する。

**Codex**はApp Serverとして動き、`thread/start`、`thread/resume`、`thread/fork`がスレッド単位の`config`オブジェクトを受け取る。

```json config in thread/start
{
  "mcp_servers": {
    "yardlet": {
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      },
      "tool_timeout_sec": 1800
    }
  }
}
```

Codexはこれをユーザー設定の上にマージする。一時ホームディレクトリの`config.toml`に独自サーバーを置いて試したところ、`mcpServerStatus/list`で両方とも接続済みとして出た。タイムアウトを長めにしてあるのは、ブラウザ操作でページ読み込みを待つとCodexの既定値を超えることがあるからだ。

**ACPエージェント**（OpenCode、Kimi Code、Grok Build、Hermes）は、`session/new`と`session/load`で`mcpServers`を受け取る。プロトコル仕様上、stdioサーバーの対応は必須だ。一時ホームでOpenCodeを試したところ、このフィールドからサーバーを起動してツール一覧を取得できた。

**Cursor Agent、Antigravity CLI、Pi、Muse Code**にはこの口がない。Yardletが通信に使うインターフェースにセッション単位のMCPサーバー指定欄がなく、読み込むサーバーは各設定ファイル任せになる。なのでYardlet上のタスクではこれらのツールなしで動かす。設定ファイルに書き込むくらいなら、ツールなしを選ぶ。

## Antigravityは読み込めたが、記録が残った

Antigravityは惜しいところまでいった。CLIに`--add-dir`で渡したフォルダから`.agents/mcp_config.json`を読むので、Yardlet専用のフォルダを渡せばサーバーは起動した。ところがCLIが何を書き残すか調べると、そのフォルダが会話の`workspace_uris`に記録されていた。ターミナルから同じ会話を再開すると、そのフォルダが復元されて再びサーバーを読みにいってしまう。Yardletの外で続けた会話がYardletのサーバーを探すことになる。リリース前に気づき、その日のうちに差し戻した。

それ以来、確かめる問いは「サーバーが読み込まれるか」ではなく「エージェントがそれについて何を書き残すか」になった。前の3方式では、どのエージェントの設定ファイルにもサーバーは残らない。会話ログには普通のツール呼び出しと同じく利用履歴が残るだけで、Yardletの外でセッションを再開しても単にそのツールが使えなくなるだけだ。

## トークンを該当セッションに縛り付ける

サーバー側の処理は小さい。動いているYardlet本体へそのタスク用のツール一覧を問い合わせ、呼び出しをローカルソケット経由で転送するだけだ。ブラウザやコネクタの実処理はアプリ本体が持つ。各セッションにはランダムな256-bitトークンをサーバーの環境変数として渡す。アプリ本体は、トークンとタスクIDが一致し、接続元プロセスがYardletから起動された該当エージェント配下（そのタスクのClaude Codeプロセス、Yardletが起動したCodex App Serverのいずれか、またはACPエージェントならYardlet自身）にあるときだけ実行する。同じユーザーの別プロセスが環境変数からトークンを覗いても外からは叩けない。承認はエージェント側（Claudeの権限カードやCodexの承認ポリシー）に任せ、Yardlet側で二重に聞くことはしない。

## 削除後に残るもの

エージェントの設定ファイルには何も残らない。Yardlet自身のデータはREADMEに書いた通り、`~/.yardlet`（タスクや下書き）、`~/Library/Application Support/Yardlet`（ブラウザプロファイル）、ログとキャッシュ、コネクタ用のYardletという名前のキーチェーン項目だけだ。フタを閉じてもタスクを動かし続ける設定をオンにしていた場合は、アプリを削除する前にオフにしておく必要がある。macOSはアプリを消してもバックグラウンド項目を残すからだ。
