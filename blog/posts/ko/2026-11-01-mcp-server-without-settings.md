---
title: "설정 파일 수정 없이 Claude Code와 Codex에 세션별 MCP 서버 연결하기"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Claude Code는 --mcp-config 실행 인자로, Codex와 ACP 에이전트는 세션 요청 필드로 MCP 서버를 연결할 수 있습니다. 사용자의 에이전트 설정 파일을 수정하지 않고 세션마다 서버를 넘기는 방법과, Antigravity에 적용했다가 되돌린 이유를 정리했습니다."
---

코딩 에이전트에 MCP 서버를 추가할 때는 보통 에이전트 설정에 등록합니다. Claude Code에서는 `claude mcp add`를 실행하고, Codex에서는 `config.toml`에 `mcp_servers` 항목을 적습니다.

[Yardlet](https://github.com/zzunkie/yardlet)은 이런 CLI 에이전트를 실행하는 Mac 앱인데, 여기서 돌아가는 에이전트에도 추가로 제공할 도구가 있었습니다. 화면으로 지켜볼 수 있는 브라우저 패널, 다른 작업을 읽는 기능, 한 번만 로그인하면 되는 커넥터입니다. 모두 앱 번들에 들어 있는 작은 MCP 서버 `yardlet-mcp`가 처리합니다. 다만 사용자의 에이전트 설정에는 등록하지 않고, 세션을 시작할 때마다 그 세션에만 적용되는 방법으로 전달합니다.

## 설정 파일에 등록하지 않은 이유

초기에는 승인을 가로채는 훅이나 턴마다 성능 수치를 보내는 기능처럼 에이전트 동작에 더 깊이 관여하는 방식도 검토했지만 모두 뺐습니다. Yardlet은 각 에이전트의 실제 CLI를 실행하고, 세션에 필요한 변경은 실행 인자나 환경 변수로 넘겨 해당 프로세스에만 적용합니다. 기준은 두 가지였습니다.

- Yardlet이 추가한 기능은 Yardlet 설정에서 끌 수 있어야 하고, 켜거나 꺼도 에이전트의 파일은 바뀌지 않아야 합니다.
- Yardlet을 종료하거나 휴지통에 버려도 에이전트와 로그인, 세션 기록은 그대로 남아야 합니다.

에이전트 설정에 서버를 등록하면 두 번째 기준을 지킬 수 없습니다. Yardlet 밖에서 실행한 세션도 매번 이 서버를 띄우게 되고, Yardlet이 꺼져 있으면 목록에 있는 브라우저 도구를 호출할 때마다 오류가 납니다. 앱을 지운 뒤에도 존재하지 않는 명령을 가리키는 설정이 남습니다.

## 에이전트별 연결 방법

### Claude Code: `--mcp-config`

Claude Code는 `--mcp-config <file>` 옵션을 지원합니다. Yardlet은 세션마다 설정 파일을 하나씩 만들어 서버 정보를 적고, 세션 토큰은 환경 변수로 넣습니다.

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

JSON 문자열을 인자로 바로 넘길 수도 있지만, 그러면 프로세스 목록에 토큰이 노출됩니다. 그래서 파일로 만들어 현재 실행 중인 Yardlet의 임시 디렉터리 아래, 사용자 본인만 접근할 수 있는 폴더에 둡니다. 파일은 Yardlet을 종료할 때 지우고, 비정상 종료로 남은 파일은 다음 실행 때 정리합니다.

`--mcp-config`는 값을 여러 개 받기 때문에 명령의 맨 끝에 둡니다. 뒤에 다른 인자가 있으면 그것까지 설정 값으로 읽을 수 있습니다. 사용자가 등록한 서버를 무시하는 `--strict-mcp-config`는 쓰지 않으므로 기존 서버도 함께 로드됩니다. 다만 사용자가 Claude에 등록한 서버와 같은 주소에 Yardlet 커넥터가 이미 연결돼 있으면, `--settings` 실행 인자로 해당 프로세스에서만 그 서버를 제외합니다. 에이전트에 같은 서비스가 두 번 나타나는 것을 막기 위해서입니다.

### Codex: 스레드의 `config`

Codex는 App Server로 실행합니다. `thread/start`, `thread/resume`, `thread/fork` 요청에 해당 스레드에만 적용할 `config` 객체를 넣을 수 있습니다.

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

Codex는 이 값을 사용자의 기본 설정과 병합합니다. 임시 홈 디렉터리의 `config.toml`에 다른 서버를 하나 등록하고 시험했을 때 `mcpServerStatus/list`에서 두 서버가 모두 연결된 것을 확인했습니다. 브라우저 호출은 페이지 로딩을 기다리다 Codex의 기본 타임아웃을 넘길 수 있어서 타임아웃도 길게 설정했습니다.

### ACP 에이전트: `mcpServers`

OpenCode, Kimi Code, Grok Build, Hermes 같은 ACP 에이전트는 `session/new`와 `session/load` 요청에서 `mcpServers` 필드를 받습니다. 프로토콜 명세상 stdio 서버는 반드시 지원해야 합니다. 임시 홈에서 시험했을 때 OpenCode는 이 필드에 적힌 서버를 시작하고 도구 목록을 요청했습니다.

### 세션별 연결을 지원하지 않는 에이전트

Cursor Agent, Antigravity CLI, Pi, Muse Code에는 이런 방법이 없습니다. Yardlet이 사용하는 실행 인터페이스에 세션별 MCP 서버 필드가 없고, 에이전트는 자기 설정 파일에 등록된 서버만 불러옵니다. 설정 파일을 고치기보다는 도구를 빼는 쪽을 택했기 때문에, 이 에이전트들은 Yardlet 도구 없이 실행됩니다.

## Antigravity 지원을 되돌린 이유

Antigravity에서도 서버를 불러오는 데까지는 성공했습니다. CLI가 `--add-dir`로 받은 폴더의 `.agents/mcp_config.json`을 읽기 때문에, Yardlet 전용 폴더를 넘기면 서버가 정상적으로 로드됐습니다.

문제는 CLI가 이 폴더를 대화의 `workspace_uris`에 저장한다는 점이었습니다. 나중에 터미널에서 대화를 이어 가면 저장된 폴더를 다시 불러오면서 Yardlet 서버까지 실행하려고 했습니다. Yardlet 밖에서 연 대화에도 영향을 주는 셈이라 그날 바로 되돌렸고, 릴리스에는 포함하지 않았습니다.

그 뒤로는 서버가 로드되는지 보기 전에 에이전트가 서버 정보를 어디에 기록하는지부터 확인합니다. 앞의 세 방식은 에이전트 파일에 서버 정보를 남기지 않습니다. 대화 기록에는 다른 도구와 똑같이 호출 내역만 남고, Yardlet 밖에서 세션을 이어 가면 해당 도구만 빠집니다.

## 토큰을 다른 프로세스에서 쓰지 못하게 막기

`yardlet-mcp`는 실행 중인 Yardlet 앱에 작업의 도구 목록을 요청하고, 도구 호출을 로컬 소켓으로 전달하는 일만 합니다. 실제 브라우저와 커넥터는 앱이 조작합니다.

세션마다 무작위 256비트 토큰을 만들어 서버의 환경 변수로 전달합니다. 앱은 토큰과 작업 ID가 일치하는지 확인하고, 연결한 프로세스가 해당 작업을 위해 Yardlet이 실행한 에이전트의 하위 프로세스인지도 검사합니다. 기준이 되는 상위 프로세스는 해당 작업의 Claude Code 프로세스, Yardlet이 띄운 Codex App Server 중 하나, ACP 에이전트의 경우 Yardlet 자신입니다. 같은 사용자의 다른 프로세스가 환경 변수에서 토큰을 읽어도 이 검사를 통과하지 못하면 도구를 호출할 수 없습니다.

승인은 Claude의 권한 카드나 Codex의 승인 정책처럼 각 에이전트의 기존 방식을 따릅니다. Yardlet이 추가로 묻지는 않습니다.

## 앱을 삭제한 뒤 남는 파일

에이전트 설정에는 아무것도 남지 않습니다. Yardlet이 자체적으로 만드는 파일은 README에 모두 적어 두었습니다. 작업 목록과 초안이 있는 `~/.yardlet`, 브라우저 프로필이 있는 `~/Library/Application Support/Yardlet`, 로그와 캐시, 이름에 Yardlet이 들어간 커넥터용 Keychain 항목입니다.

덮개를 닫아도 작업을 계속하는 옵션을 켰다면 앱을 삭제하기 전에 먼저 꺼야 합니다. 앱을 지워도 macOS에는 백그라운드 항목이 남기 때문입니다.
