---
title: "ACP vs. MCP vs. 네이티브 프로토콜: 코딩 에이전트 CLI 10종이 에디터·데스크톱 앱과 통신하는 법"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, 코딩 에이전트 CLI 프로토콜, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, MCP 세션별 주입, Yardlet"
description: "대부분의 설명은 'MCP는 도구용, ACP는 에디터용'에서 멈춥니다. 코딩 에이전트 CLI 10종을 실제 앱에 연동하며 확인한 4가지 프로토콜 계열, ACP 구현체끼리 갈리는 MCP 주입·권한·예산 함정, 사용자 설정을 건드리지 않고 도구를 붙이는 방법을 정리했습니다."
---

**ACP(Agent Client Protocol)**와 **MCP(Model Context Protocol)**를 비교하는 설명 글은 흔히 깔끔한 그림 하나로 끝납니다. MCP는 에이전트와 외부 도구·데이터를 잇는 규약이고, ACP는 코드 에디터나 데스크톱 앱이 에이전트 자체와 대화하는 규약이라는 식입니다.

문서 위에서는 그 구분이 맞습니다. 그런데 코딩 에이전트 CLI 10종을 사용자 설정 파일에 한 줄도 쓰지 않고 하나의 네이티브 데스크톱 앱에 직접 붙여 보면 현실은 훨씬 복잡합니다. 10종 중 ACP를 쓰는 CLI는 6종뿐이고, 가장 많이 쓰이는 **Claude Code**와 **Codex**는 각자 독자 JSON 프로토콜을 씁니다. 심지어 같은 ACP를 구현한 6종 사이에서도 세션별 MCP 주입 범위, 지연 로딩 적용 여부, 권한 요청 시점, 계획(plan) 이벤트 형식이 제각각이라 스펙만 믿고 클라이언트를 짜면 금방 어긋납니다.

```diagram protocol-layers
데스크톱 앱 / 에디터 (UI, 승인 카드, 세션 목록, worktree)
  |
  |-- 호스트-에이전트 프로토콜 (실전 4개 계열)
  |     1. ACP (JSON-RPC/stdio): OpenCode, Antigravity, Kimi, Grok, Hermes, Kiro
  |     2. Codex App Server (JSON-RPC/stdio): codex app-server --stdio
  |     3. Stream-JSON NDJSON: Claude Code, Cursor Agent (--print)
  |     4. Pi RPC (JSON-RPC/stdio): pi --mode rpc
  |
  v
코딩 에이전트 CLI (모델 루프, 로그인, 로컬 세션 저장소 보유)
  |
  |-- 에이전트-도구 프로토콜: MCP (stdio / HTTP / 2026-07-28 무상태)
  v
외부·로컬 도구 (브라우저, GitHub, Slack, Google Workspace, DB)
```

## 터미널 화면 파싱(PTY)에서 구조화 프로토콜로 넘어온 이유

초기 멀티 에이전트 작업 환경은 각 CLI를 가상 터미널(PTY) 안에서 띄우고 ANSI 출력 문자열을 긁어 화면을 그렸습니다. 프로토타입을 빨리 만들기에는 좋지만, 네이티브 diff 뷰나 구조화된 승인 카드, 턴별 토큰 사용량, 할 일 체크리스트를 그리려 들면 금방 한계가 옵니다. CLI가 터미널 출력 레이아웃을 바꿀 때마다 파서가 깨지고, PTY 바이트 스트림만으로는 도구 인자와 권한 선택지, 일반 응답 문장을 안정적으로 가를 수 없습니다.

구조화된 stdio 프로토콜을 쓰면 이 제약이 사라집니다. 호스트 앱이 사용자가 이미 설치한 CLI를 기계 판독 플래그로 실행해 `stdin`/`stdout`으로 JSON 프레임을 주고받고, `stderr`는 진단 로그로만 남깁니다. 에이전트는 자기 로그인과 모델 루프, 로컬 세션 저장소를 그대로 유지하고, 호스트 앱은 텍스트 스트리밍, 도구 호출, 권한 승인 요청, 작업 계획 이벤트를 타입이 있는 구조로 받습니다.

## 코딩 에이전트 CLI 10종의 실제 통신 규격

[Yardlet](https://github.com/zzunkie/yardlet)에 10종 CLI 어댑터를 직접 붙이며 설치된 바이너리, 공개 소스, 실제 동작을 대조해 본 결과(2026년 12월 초 기준) 통신 방식은 네 가지 프로토콜 계열로 나뉩니다.

| CLI (2026년 12월 확인) | 실행 명령 | 통신 프로토콜 | 설정 파일 수정 없는 세션별 MCP 주입 | 세션별 임시 시스템 지시 | 계획·체크리스트 이벤트 |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | 독자 JSON-RPC (`app-server`) | `thread/start`·`resume`·`fork`의 `config` (`mcp_servers`) | 스레드 instructions 필드 | `tools.update_plan` (`0.152.0`부터 기본 꺼짐) |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | 독자 NDJSON (`stream-json`) | `--mcp-config <비공개.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | 내장 `TaskCreate` 도구 호출 |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `session/new`·`session/load`의 `mcpServers` (`stdio`, `http`) | 파일 없이 불가 | 표준 ACP `plan` 업데이트 |
| **Antigravity CLI** (`1.5.25`) | `agy acp` (`1.4.11+`부터) | ACP (JSON-RPC / stdio) | `session/new`·`session/load`의 `mcpServers` | `systemPrompt.append` | `update_steps` 도구 호출 (ACP `plan` 미사용) |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | 임시 `session/new` `mcpServers` (`session/fork`는 무시) | 파일 없이 불가 | 표준 ACP `plan` 업데이트 |
| **Grok Build** (`1.0.104`) | `grok agent stdio` (`serve`·`headless`·`leader` 별도) | ACP (JSON-RPC / stdio) | `session/new`·`session/load`의 `mcpServers`, 프로세스별 `--plugin-dir` | `_meta.rules` (ACP) / `--rules` | 표준 ACP `plan` 업데이트 |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `session/new`·`load`·`resume`의 `mcpServers` (세션 격리) | 파일 없이 불가 | 표준 ACP `plan` 업데이트 |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `session/new`·`session/load`의 `mcpServers` | 파일 없이 불가 | 표준 ACP `plan` 업데이트 |
| **Pi** (`1.6.1`) | `pi --mode rpc` | 독자 JSON-RPC (`--mode rpc`) | `pi -e <비공개.cjs>`에서 `pi.registerMcpServer()` 호출 | `--append-system-prompt` | 확장·도구 이벤트 |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json` (숨은 `agent acp` 존재) | 독자 NDJSON (`stream-json`) + 숨은 ACP 하위 명령 | `--print` 모드 경로 없음 (`agent acp`는 `mcpServers` 수신) | `--print` 모드 불가 | 도구 스트림 이벤트 |

이 표에서 두 가지가 분명해집니다. 스키마는 달라도 **전송 계층은 JSON-RPC / NDJSON over stdio로 수렴**했습니다. 반면 **임시 시스템 지시문 전달**은 아직 절반(10종 중 5종)만 지원해서, 나머지 CLI에 앱 고유 지침을 주려면 결국 저장소나 홈 폴더에 파일을 쓰지 않고는 방법이 없습니다.

## 같은 ACP인데 구현체마다 깨지는 5가지 지점

ACP 스펙은 `initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel`, `session/request_permission`이라는 깔끔한 수명 주기를 정의하고, `mcpServers`로 stdio MCP 서버를 받도록 정합니다. 하지만 ACP CLI 6종을 나란히 돌려 보면 스펙 문서에는 나오지 않는 다섯 가지 차이가 드러납니다.

### 1. OpenCode의 폴더 단위 MCP 등록

ACP는 `session/new` 요청 안에 `mcpServers`를 넣기 때문에 당연히 세션별 격리를 기대하게 됩니다. 그러나 OpenCode `2.4.1` 소스(`sessions.ts`, `mcp/index.ts`)를 보면 서버를 세션 ID 대신 작업 폴더 단위로 등록합니다(`location: { directory: cwd }`, 내부 `overrides.set(name, config)`).

그래서 데스크톱 앱이 `opencode acp` 프로세스 하나로 같은 저장소의 작업 두 개를 동시에 돌리면, 두 번째 작업의 `session/new`가 첫 번째 작업의 `yardlet` MCP 설정과 작업 토큰을 덮어씁니다. 도구 목록도 폴더 단위로 공유돼 서버 이름만 바꿔도 서로의 도구가 노출됩니다. 호스트 쪽에서 확실히 막으려면 같은 작업 폴더에서 동시에 여는 OpenCode 작업마다 별도 프로세스를 띄워야 합니다. 전송 타입도 `stdio`와 `http`만 허용하며, `sse`가 섞이면 요청 전체가 실패합니다.

### 2. Antigravity의 ACP 지연 로딩 미적용과 2만 토큰 공유 예산

Antigravity CLI(`1.5.17`)는 `~/.gemini/config/mcp_config.json`에 등록된 서버에는 지연 로딩(`call_mcp_tool`)을 적용합니다. 하지만 ACP `session/new`로 받은 서버에는 지연 로딩이 작동하지 않아 모든 도구 스키마가 첫 턴에 통째로 올라갑니다.

동시에 Antigravity는 스킬, 워크플로, 하위 에이전트, 모든 MCP 서버를 합쳐 기본 20,000토큰의 공유 예산(`customization-token-budget`)을 두고, 예산이 넘치면 크기가 큰 항목부터 차례로 빼 버립니다. 도구 설명에 몇백 바이트만 보탰는데 전체 선언이 남은 예산을 넘으면서 `create_task`, `spawn_task`, `run_agent`, `browser_snapshot` 등 가장 큰 도구 12개가 아무 오류 없이 빠져 버린 적이 있습니다. `mcp_config.json`을 건드리지 않고 이 문제를 풀려면 ACP에 넘기는 도구 표면을 5개 관문(약 1.2k 토큰)으로 줄여야 했습니다.

### 3. Kimi Code의 `session/fork` 누락과 매 턴 전체 스키마 전송

Kimi Code(`0.36.0`)는 `session/new`의 `mcpServers`를 디스크에 남기지 않는 임시 세션 서버로 깔끔하게 처리합니다. 다만 두 가지 제약이 붙습니다. `session/fork` 호출에서는 `mcpServers`를 아예 무시하기 때문에 분기한 세션은 호스트 도구를 잃어버리고, 지연 로딩(`tool-select`)이 실험 플래그 뒤에 꺼져 있어 기본 상태에서는 50~60개 MCP 도구가 매 요청마다 약 12k~16k 토큰을 차지합니다.

### 4. 프롬프트 바깥 턴과 Bypass 권한의 프로세스 분리

`agy acp`에서는 사용자가 보낸 `session/prompt`가 스트리밍되는 동안에만 `session/request_permission`이 내려오고, 백그라운드 작업 완료 알림이나 하위 에이전트 보고로 프롬프트 사이에 시작된 자율 턴은 ACP 스트림으로 나오지 않습니다. 타임라인을 놓치지 않으려면 호스트가 프롬프트 사이 구간에서 로컬 대화 저장소를 직접 따라 읽어야 합니다. 권한 모드도 마찬가지여서, 한 세션은 승인을 묻고 다른 세션은 Bypass 권한으로 돌리려면 `agy acp`와 `agy acp --dangerously-skip-permissions`를 별도 프로세스 레인으로 나눠 띄워야 합니다.

### 5. 멀티 루트 워크스페이스 필드 부재

실무에서는 한 작업에 저장소 두세 개를 묶어 두는 일이 잦습니다. Claude Code, Cursor CLI(`agent`), 상위 `grok` 명령은 모두 `--add-dir`를 지원하고 Codex도 복수 루트를 받지만, ACP `session/new`에는 단일 `cwd` 필드만 있고 추가 루트를 넘기는 표준 필드가 없습니다. ACP 하네스에서 멀티 루트 작업을 돌리려면 추가 경로를 별도 안내로 넘겨야 합니다.

## 사용자 설정 파일을 건드리지 않고 MCP 도구를 붙이는 4가지 경로

데스크톱 래퍼 앱이 흔히 택하는 지름길은 `~/.claude.json`, `~/.codex/config.toml`, `~/.cursor/mcp.json`에 자기 MCP 서버를 써 넣는 방식입니다. 이렇게 하면 앱 밖에서 단독 CLI를 쓸 때도 설정이 꼬이고, 앱을 지워도 찌꺼기가 남으며, 작업마다 토큰을 분리하기도 어렵습니다.

10종 CLI를 점검해 보니 설정 파일을 수정하지 않고 세션 단위로 도구를 붙이는 경로는 네 가지입니다.

### Claude Code (`--mcp-config <파일>`)

명령줄 인자에 JSON을 직접 넘기면 `ps` 목록에 작업 토큰이 노출됩니다. 사용자만 읽을 수 있는(`0600`) 비공개 임시 JSON 파일에 stdio 서버와 작업 토큰을 써서 넘기고, 호스트 커넥터가 기존 원격 MCP 서버를 대신할 때는 `--settings`의 `deniedMcpServers`로 그 프로세스에서만 중복 서버를 제외합니다.

### Codex (스레드별 `config`)

`thread/start`, `thread/resume`, `thread/fork`의 `config`에 `mcp_servers`와 `tool_timeout_sec`(긴 브라우저 대기·작업 대기를 위해 기본값보다 넉넉하게 설정)를 함께 넘깁니다. Codex `0.174.0`에서 확인한 주의점이 하나 있습니다. 스레드 `config`가 사용자 `~/.codex/config.toml` 위에 덮어씌워집니다. `0.152.0`부터 기본 꺼짐으로 바뀐 `tools.update_plan`을 복구할 때도, 사용자가 `config.toml`에 직접 `enabled = false`를 적어 둔 경우를 덮어쓰지 않도록 파일을 먼저 읽고 명시적 설정이 없을 때만 `true`를 넘겨야 합니다.

### ACP (`session/new`·`session/load`의 `mcpServers`)

JSON-RPC 파라미터로 stdio 실행 정보를 직접 넘깁니다. 토큰이 디스크 파일 없이 자식 프로세스 환경 변수로만 전달됩니다.

### Pi (`pi -e <파일.cjs>`)

Pi RPC 모드에는 `mcpServers` 파라미터가 없지만 `-e` 플래그로 임시 확장 파일을 불러와 `pi.registerMcpServer(name, config)`를 호출하면 설정 파일에 저장되지 않고 그 세션에만 붙습니다. 여기서 확장자는 반드시 CommonJS(`.cjs`)여야 합니다. ES 모듈로 넘기면 Pi의 `jiti` 로더가 작업 토큰이 들어간 변환본을 공용 `$TMPDIR/jiti` 캐시에 남기기 때문입니다.

예외는 Cursor CLI(`agent`, 구 `cursor-agent`, `2026.11.22`)의 `--print --output-format stream-json` 모드입니다. 세션별 MCP 인자가 없고, `--plugin-dir`도 출력 모드의 무조건 거절 결정기에 막힙니다. 세션별 주입이 필요하면 `agent acp`로 옮겨야 하는데(상위 `agent --help` 명령 목록에는 빠져 있지만 `agent acp --help`로 ACP 서버 모드가 확인됩니다), 이 경로는 `~/.cursor/projects/` 아래에 도구 스키마 JSON 파일을 직접 남깁니다.

## 프로토콜을 넘어 화면에서 바로 드러나는 두 가지 틈: 승인과 체크리스트

전송과 MCP 주입을 끝내도 실제 UX에서는 두 지점에서 프로토콜 차이가 그대로 드러납니다.

### 도구 승인 경계

Claude Code는 `stream-json`의 `can_use_tool` 제어 요청으로, Codex는 `app-server`의 타입별 RPC 요청(`command`, `fileChange`, `mcpToolCall`)으로, ACP는 `session/request_permission`과 제공자별 옵션 ID로 승인을 묻습니다. 문제는 코드 모드 스크립트 실행기나 단일 호출 관문 같은 래퍼 MCP 도구를 도입할 때 생깁니다. CLI는 바깥 래퍼 이름 하나만 보기 때문에 사용자가 읽기 작업 한 번에 "세션 허용"을 누르면 그다음 쓰기 호출도 CLI 승인을 그대로 통과합니다. 따라서 바깥 래퍼 자체는 CLI에서 통과시키되, 안쪽 개별 도구 호출의 쓰기 승인과 읽기 전용 차단은 반드시 호스트의 MCP 브로커가 직접 판단해야 합니다.

### 작업 계획과 체크리스트

채팅창 위에 체크리스트 도크를 그리려면 네 가지 방언을 한 화면으로 모아야 합니다. 표준 ACP `plan` 알림(OpenCode·Kimi·Grok·Hermes·Kiro), Antigravity의 `update_steps` 도구 호출, Codex의 `tools.update_plan`(`0.152.0`부터 기본 꺼짐), Claude Code의 내장 `TaskCreate`입니다. 게다가 프로토콜 연결만으로는 부족했습니다. 체크리스트 도크를 붙인 뒤 닷새 동안 Claude Code 장기 세션 469개를 확인해 보니 `TaskCreate` 호출은 **0회**였고 대신 `ToolSearch`가 **745회** 불렸습니다. 평면으로 넘긴 호스트 MCP 도구 56개가 지연 목록을 채우면서 하네스 자체 내장 도구가 가려졌기 때문입니다. 호스트 MCP 도구를 52~60개에서 5개(`spawn_task`, `show_widget`, `search_yardlet_tools`, `call_yardlet_tool`, `run_yardlet_script`)로 줄이고 나서야 Claude Code의 내장 도구 탐색과 Antigravity의 2만 토큰 예산 문제가 함께 풀렸습니다.

## CLI나 호스트 앱을 만든다면 챙길 체크리스트

### 코딩 에이전트 CLI를 만든다면

- stdio 기반 ACP(`<cli> acp`)를 제공하고, `session/new`·`session/load`·`session/fork` 모두에서 `mcpServers`를 **작업 폴더 대신 세션 ID 단위**로 격리하는 편이 안전합니다.
- 설정 파일 MCP 서버에 적용하는 지연 로딩을 ACP `session/new` 서버에도 똑같이 적용해야 합니다.
- 호스트 앱이 사용자 `AGENTS.md`나 설정 파일을 건드리지 않도록 임시 시스템 지시 필드와 복수 워크스페이스 루트 전달 경로를 열어 두면 연동 품질이 크게 올라갑니다.

### 에디터 플러그인이나 데스크톱 호스트를 만든다면

- 앱 UI가 ACP·`stream-json`·`app-server`의 세부 방언에 직접 묶이지 않도록 호스트 내부 계약 층을 하나 두는 편이 관리하기 쉽습니다([Yardlet](https://github.com/zzunkie/yardlet)에서는 [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)로 분리했습니다).
- 세션별 주입 경로가 있는 CLI에서는 전역 설정 파일을 건드리지 말고, 처음부터 노출하는 MCP 도구 수는 한 자릿수로 줄여 하네스 자체 도구와 공유 토큰 예산을 압박하지 않아야 합니다.
- 래퍼나 게이트웨이 도구가 여러 내부 호출을 대리한다면 쓰기 승인 판단을 CLI에 맡기지 말고 MCP 브로커 안쪽으로 옮겨야 합니다.
