---
title: "에이전트 설정을 건드리지 않고 코딩 에이전트에 MCP 서버 넘겨주기"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet은 Codex, Claude Code, ACP 에이전트에 세션 단위로 MCP 서버를 전달한다. 하나는 실행 인자로, 나머지는 요청 필드로 넘기며 에이전트 설정 파일에는 아무것도 쓰지 않는다."
---

나는 Codex와 Claude Code 같은 코딩 에이전트를 하나의 창에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다. Yardlet 안에서 돌아가는 에이전트는 도구를 몇 개 더 받는다. 내가 지켜보는 앞에서 에이전트가 조작하는 브라우저 패널, 다른 작업을 들여다보는 기능, 한 번만 로그인해 두면 되는 커넥터다. 모두 앱 번들에 든 작은 MCP 서버 `yardlet-mcp`가 제공한다.

에이전트에 MCP 서버를 붙일 때는 보통 에이전트 설정에 등록한다. Claude Code라면 `claude mcp add`를 쓰고, Codex라면 `config.toml`에 `mcp_servers` 항목을 적는다. Yardlet은 그렇게 하지 않는다. 세션을 시작할 때마다, 에이전트마다 그 세션 하나에만 적용되는 경로로 서버를 넘긴다.

## 설정 파일에 쓰지 않는 이유

처음에는 Yardlet의 존재감을 더 키우는 기능도 고민했다. 승인을 가로채는 훅이나 턴마다 성능 수치를 보내는 기능 같은 것이다. 모두 버렸다. Yardlet은 각 에이전트의 실제 CLI를 실행하고, 세션에 맞춰 바꿀 것은 실행 인자나 환경 변수로 넘겨 그 프로세스 안에서만 적용한다. 지키고 싶은 원칙은 두 가지였다.

- Yardlet이 더하는 기능은 Yardlet 설정에서 끌 수 있어야 하고, 켜든 끄든 에이전트 자체 파일은 바뀌지 않아야 한다.
- Yardlet을 종료하거나 휴지통에 버려도 에이전트와 로그인, 세션 기록은 모두 그대로 남아야 한다.

에이전트 설정에 서버를 등록하면 두 번째 원칙이 깨진다. Yardlet 밖에서 실행한 세션도 매번 서버를 띄운다. Yardlet이 꺼져 있어도 브라우저 도구가 목록에 뜨고, 부를 때마다 오류가 난다. 앱을 지워도 이미 없는 명령을 가리키는 설정 항목은 그대로 남는다.

## 에이전트별로 세션 단위로 넘기는 방법

**Claude Code**는 `--mcp-config <file>` 옵션을 받는다. Yardlet은 세션마다 파일을 하나 만들어 서버 정보를 적고, 세션 토큰은 그 안의 환경 변수에 넣는다.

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

JSON 문자열을 인자로 바로 넘길 수도 있지만, 그러면 프로세스 목록에 토큰이 드러난다. 그래서 파일은 이번 Yardlet 실행의 임시 디렉터리 아래, 사용자 본인만 열 수 있는 폴더에 둔다. Yardlet을 종료할 때 이 파일을 지우고, 비정상 종료로 남은 파일은 다음 실행 때 정리한다. `--mcp-config`는 값을 여러 개 받기 때문에, 뒤에 오는 인자를 설정 값으로 잘못 읽지 않도록 명령 맨 끝에 붙인다. 사용자가 직접 등록한 서버를 무시하게 하는 `--strict-mcp-config`는 넘기지 않으므로 기존 서버도 Yardlet 서버와 함께 로드된다. 예외는 사용자가 등록한 Claude 서버와 같은 주소에 Yardlet 커넥터가 이미 연결된 경우 하나다. 이때는 에이전트에게 같은 서비스가 두 번 보이지 않도록 `--settings` 실행 인자로 그 프로세스에서만 해당 서버를 뺀다.

**Codex**는 App Server로 실행되며, `thread/start`, `thread/resume`, `thread/fork` 요청에서 그 스레드에만 쓸 `config` 객체를 받을 수 있다.

```json thread/start의 config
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

Codex는 이 설정을 사용자 기본 설정 위에 병합한다. 임시 홈 디렉터리의 `config.toml`에 다른 서버를 하나 넣고 확인해 보니, `mcpServerStatus/list`에 두 서버가 모두 연결된 상태로 나왔다. 타임아웃을 길게 잡은 것은 브라우저 호출이 페이지 로딩을 기다리다 Codex 기본 타임아웃을 넘길 수 있어서다.

**ACP 에이전트**(OpenCode, Kimi Code, Grok Build, Hermes)는 `session/new`와 `session/load`에서 `mcpServers` 필드를 받는다. 프로토콜 명세에서 stdio 서버 지원은 필수다. 임시 홈에서 테스트했을 때 OpenCode는 이 필드로 서버를 시작하고 도구 목록을 요청했다.

**Cursor Agent, Antigravity CLI, Pi, Muse Code**에는 이런 경로가 없다. Yardlet이 이 에이전트들을 실행할 때 쓰는 인터페이스에는 세션별 MCP 서버 필드가 없고, 에이전트는 자기 설정 파일에 적힌 서버만 불러온다. 그래서 Yardlet에서 이 에이전트들은 Yardlet 도구 없이 작업한다. 에이전트 설정 파일을 고치느니 도구 없이 돌리는 편이 낫다.

## Antigravity는 서버를 불러왔지만 흔적을 남겼다

Antigravity는 거의 될 뻔했다. CLI가 `--add-dir`로 넘긴 폴더 안의 `.agents/mcp_config.json`을 읽어서, Yardlet 전용 폴더를 넘기면 서버가 잘 로드됐다. 문제는 CLI가 디스크에 남기는 기록이었다. CLI는 그 폴더를 대화의 `workspace_uris`에 저장해 두었다가, 나중에 터미널에서 대화를 이어 가면 폴더를 다시 불러오면서 Yardlet 서버도 띄우려 했다. Yardlet 밖에서 이어 간 대화인데도 Yardlet 서버를 찾은 것이다. 릴리스에 들어가기 전, 그날 바로 되돌렸다.

그 뒤로는 서버가 로드되는지보다 에이전트가 그 서버를 두고 무엇을 기록하는지를 먼저 확인한다. 위의 세 방식으로는 어느 에이전트 파일에도 서버 정보가 남지 않는다. 대화 기록에는 다른 도구와 마찬가지로 호출 내역만 남고, Yardlet 밖에서 세션을 이어 가면 그 도구가 없을 뿐이다.

## 토큰을 해당 세션에만 묶어 두기

서버는 단순하다. 실행 중인 Yardlet 앱에 그 작업의 도구 목록을 묻고 호출을 로컬 소켓으로 넘길 뿐이고, 브라우저와 커넥터는 앱이 조작한다. 세션마다 무작위 256비트 토큰을 서버 환경 변수로 넘긴다. 앱은 토큰과 작업 ID가 맞고, 연결해 온 프로세스가 Yardlet이 그 작업을 위해 띄운 에이전트의 하위 프로세스일 때만 호출을 처리한다(해당 작업의 Claude Code 프로세스, Yardlet이 띄운 Codex App Server 중 하나, 또는 ACP 에이전트의 경우 Yardlet 자신). 같은 사용자의 다른 프로세스가 환경 변수에서 토큰을 읽더라도 다른 경로에서 호출할 수는 없다. 승인도 Claude의 권한 카드나 Codex의 승인 정책처럼 에이전트가 원래 방식대로 처리하고, Yardlet이 한 번 더 묻지 않는다.

## 앱을 지우면 남는 것

에이전트 설정에는 아무것도 남지 않는다. Yardlet 자체 파일은 README에 모두 적어 두었다. `~/.yardlet`(작업 목록, 초안), `~/Library/Application Support/Yardlet`(브라우저 프로필), 로그와 캐시, 그리고 커넥터용으로 이름에 Yardlet이 들어간 Keychain 항목들이다. 덮개를 닫아도 작업을 이어 가는 옵션을 켰다면 앱을 지우기 전에 먼저 꺼야 한다. 앱을 지워도 macOS가 백그라운드 항목을 남겨 두기 때문이다.
