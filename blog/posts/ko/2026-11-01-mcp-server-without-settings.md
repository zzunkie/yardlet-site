---
title: "에이전트 설정을 건드리지 않고 코딩 에이전트에 MCP 서버 넘겨주기"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet은 Codex, Claude Code, ACP 에이전트에 세션 단위로 MCP 서버를 전달한다. 하나는 실행 인자로, 나머지는 요청 필드로 넘기며 에이전트 설정 파일에는 아무것도 쓰지 않는다."
---

나는 Codex와 Claude Code 같은 코딩 에이전트를 하나의 창에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다. Yardlet 안에서 실행되는 에이전트는 몇 가지 도구를 추가로 받는다. 내가 지켜보는 가운데 조작하는 브라우저 패널, 다른 작업을 들여다보는 기능, 그리고 한 번만 로그인해 둔 커넥터다. 이 모든 기능은 앱 번들에 들어 있는 작은 MCP 서버 `yardlet-mcp`를 통해 제공된다.

에이전트에 MCP 서버를 붙이는 일반적인 방법은 에이전트 설정에 등록하는 것이다. Claude Code라면 `claude mcp add`, Codex라면 `config.toml`에 `mcp_servers` 항목을 적는다. Yardlet은 그렇게 하지 않는다. 세션이 시작될 때마다 각 에이전트가 단일 세션용으로 받아들이는 경로를 통해 서버를 넘긴다. 이 글에서는 왜 이 방식을 택했는지, 그리고 각 에이전트가 어떤 방식을 지원하는지 정리한다.

## 설정 파일에 쓰지 않는 이유

초기에는 Yardlet의 존재감을 더 키우는 기능도 고민했다. 승인을 가로채는 훅이나 매 턴마다 성능 수치를 보내는 기능 같은 것들이었다. 모두 버렸다. Yardlet은 각 에이전트의 실제 CLI를 실행하고, 세션을 위해 바꾸는 부분은 실행 인자나 환경 변수로 그 프로세스 안에서만 적용한다. 나는 두 가지 원칙이 깨지지 않기를 바랐다.

- Yardlet이 추가하는 기능은 Yardlet 설정에서 끌 수 있어야 하며, 켜든 끄든 에이전트 자체 파일은 바뀌지 않아야 한다.
- Yardlet을 종료하거나 휴지통에 버리면 에이전트와 로그인, 세션 기록이 모두 원래 상태 그대로 남아야 한다.

에이전트 설정에 서버를 등록하면 두 번째 원칙이 무너진다. Yardlet 밖에서 실행한 세션까지 매번 서버를 띄우게 된다. Yardlet이 꺼져 있는데도 브라우저 도구가 목록에 뜨고 호출할 때마다 오류가 난다. 앱을 삭제해도 이미 사라진 명령을 가리키는 설정 항목이 그대로 남는다.

## 각 에이전트가 세션 단위로 받아들이는 방식

**Claude Code**는 `--mcp-config <file>` 옵션을 받는다. Yardlet은 세션마다 서버 정보와 세션 토큰을 환경 변수에 담은 파일을 하나 만든다.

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

JSON 문자열을 인자로 직접 넘길 수도 있지만, 그러면 프로세스 목록에 토큰이 노출된다. 그래서 해당 Yardlet 실행의 임시 디렉터리 아래, 사용자 본인만 열 수 있는 폴더에 파일을 둔다. 이 파일은 Yardlet을 종료할 때 지워지며, 비정상 종료로 남더라도 다음 실행 때 정리된다. `--mcp-config`는 여러 값을 받을 수 있어 뒤에 오는 인자가 설정 값으로 오인되지 않도록 명령 맨 끝에 붙인다. 사용자가 직접 등록한 서버를 무시하는 `--strict-mcp-config`는 넘기지 않는다. 따라서 기존 서버들도 Yardlet 서버와 함께 로드된다. 예외가 하나 있다면, 사용자가 등록한 Claude 서버와 같은 주소에 Yardlet 커넥터가 이미 연결되어 있을 때다. 이 경우에는 에이전트에게 같은 서비스가 중복 노출되지 않도록 `--settings` 실행 인자로 해당 프로세스에서만 그 서버를 제외한다.

**Codex**는 App Server로 동작하며 `thread/start`, `thread/resume`, `thread/fork` 요청에 해당 스레드용 `config` 객체를 받을 수 있다.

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

Codex는 이 설정을 사용자 기본 설정 위에 병합한다. 임시 홈 디렉터리의 `config.toml`에 별도 서버를 넣어 두고 확인해 보니 `mcpServerStatus/list`에서 두 서버 모두 연결된 상태로 표시됐다. 타임아웃을 길게 잡은 이유는 브라우저 호출이 페이지 로딩을 기다리느라 Codex 기본 타임아웃을 넘길 수 있기 때문이다.

**ACP 에이전트**(OpenCode, Kimi Code, Grok Build, Hermes)는 `session/new`와 `session/load`에서 `mcpServers` 필드를 받는다. 프로토콜 명세상 stdio 서버 지원이 필수다. 임시 홈에서 테스트했을 때 OpenCode는 이 필드로 서버를 시작하고 도구 목록을 요청했다.

**Cursor Agent, Antigravity CLI, Pi, Muse Code**에는 이런 경로가 없다. Yardlet이 이들을 실행하는 인터페이스에 세션별 MCP 서버 필드가 없어 자체 설정 파일에 적힌 서버만 불러온다. 그래서 Yardlet에서 이 에이전트들의 작업은 Yardlet 도구 없이 실행된다. 에이전트 설정 파일을 수정하는 쪽보다 도구 없이 실행하는 편이 낫다.

## Antigravity는 서버를 불러왔지만 흔적을 남겼다

Antigravity는 거의 될 뻔했다. CLI가 `--add-dir`로 넘긴 폴더 안의 `.agents/mcp_config.json`을 읽기 때문에, Yardlet 전용 폴더를 넘기면 서버가 정상적으로 로드됐다. 그런데 CLI가 디스크에 무엇을 기록하는지 살펴보니 문제가 있었다. 그 폴더를 대화의 `workspace_uris`에 저장해 두었다가, 나중에 터미널에서 대화를 이어 갈 때 폴더를 다시 불러오면서 Yardlet 서버도 또 띄우려 한 것이다. Yardlet 밖에서 이어 간 대화인데도 CLI가 Yardlet 서버를 찾았다. 릴리스에 들어가기 전에 그날 바로 되돌렸다.

그 뒤로는 서버가 로드되는지가 아니라 에이전트가 그 서버에 대해 무엇을 기록하는지를 먼저 확인한다. 앞서 설명한 세 가지 방식에서는 어느 에이전트 파일에도 서버 정보가 남지 않는다. 대화 기록에는 다른 도구 호출과 마찬가지로 에이전트가 도구를 호출한 내역만 남고, Yardlet 밖에서 세션을 재개하면 그 도구들이 없을 뿐이다.

## 토큰을 해당 세션에만 묶어 두기

서버 자체는 단순하다. 실행 중인 Yardlet 앱에 해당 작업의 도구 목록을 묻고, 각 호출을 로컬 소켓으로 전달할 뿐이며 브라우저와 커넥터 조작은 앱이 맡는다. 세션마다 무작위 256비트 토큰을 서버 환경 변수로 넘긴다. 앱은 토큰과 작업 ID가 일치하고, 연결한 프로세스가 Yardlet이 해당 작업용으로 실행한 에이전트 하위 프로세스일 때만 호출을 처리한다(해당 작업의 Claude Code 프로세스, Yardlet이 띄운 Codex App Server 중 하나, 또는 ACP 에이전트의 경우 Yardlet 자신). 같은 사용자의 다른 프로세스가 환경 변수에서 토큰을 읽더라도 다른 경로에서 호출할 수는 없다. 승인 역시 Claude의 권한 카드나 Codex의 승인 정책 등 에이전트가 그대로 처리하며, Yardlet이 한 번 더 묻지 않는다.

## 앱을 지우면 남는 것

에이전트 설정에는 아무것도 남지 않는다. Yardlet 자체 파일은 README에 모두 적어 두었다. `~/.yardlet`(작업 목록, 초안), `~/Library/Application Support/Yardlet`(브라우저 프로필), 로그와 캐시, 그리고 커넥터용으로 이름에 Yardlet이 들어간 Keychain 항목들이다. 덮개를 닫아도 작업을 유지하는 옵션을 켰다면 앱을 삭제하기 전에 먼저 꺼야 한다. 앱이 사라져도 macOS가 백그라운드 항목을 남겨 두기 때문이다.
