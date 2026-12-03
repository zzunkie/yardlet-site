---
title: "남은 한도가 있는 계정으로 에이전트 작업 시작하기"
slug: accounts-with-room-left
date: 2026-11-04
description: "나는 Claude Code와 Codex 모두 업무용과 개인용 계정을 나눠 쓴다. Yardlet은 CLI 자체에서 계정별 한도를 읽어 매번 나에게 묻지 않고 여유가 남은 계정으로 작업을 시작한다."
---

나는 Codex와 Claude Code 같은 코딩 에이전트를 하나의 창에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다.

두 에이전트 모두 업무용과 개인용 계정을 따로 쓰고, 세션은 보통 열 개 안팎을 동시에 돌린다. 11월 1일에는 하루에만 세 번 한도에 걸렸다. 새벽 5시 21분에 5시간 한도, 밤 9시 27분에 "주간 한도에 도달했습니다 · 오전 3시 초기화", 10시 57분에 다시 5시간 한도였다. 그때마다 같은 생각을 했다. 지금 어느 계정에 여유가 남았지?

## CLI에서 직접 읽는 계정별 한도

설정 › 계정(Settings › Accounts)에는 로그인한 모든 계정의 5시간 한도와 주간 한도가 각각의 초기화 시각과 함께 나온다. Yardlet이 자기 토큰으로 제공자 서버를 부르지는 않는다. 각 CLI에 이미 있는 로그인을 그대로 써서 CLI에 직접 묻는다. Claude Code는 모델 턴을 쓰지 않는 `get_usage` 제어 요청으로, Codex는 App Server의 사용량 한도 조회로, Antigravity CLI는 `agy --print /usage`로 확인한다. CLI가 알려 주지 않는 한도는 0으로 적지 않고 확인 불가로 표시한다.

## 작업이 스스로 계정을 고른다

새 작업의 계정 메뉴는 내가 따로 고르지 않으면 자동(Automatic)이다. 에이전트가 시작한 작업(하위 작업이나 서브에이전트), 내가 수락한 제안 작업, 자동 상태로 시작한 새 작업은 남은 한도가 가장 많은 계정에 배정된다. 여러 작업을 한꺼번에 시작하면 계정마다 고르게 나뉜다. 작업 카드에는 어느 계정을 왜 골랐는지 그대로 나온다.

```text 작업 카드
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

고른 계정은 작업을 시작할 때 함께 저장되므로, 나중에 세션을 이어 가도 같은 계정을 쓴다.

예약 작업도 실행 직전에 한도를 확인한다. 원래 쓰려던 계정의 구간 한도가 10% 이하로 남았으면 여유가 가장 많은 계정에서 대신 시작하고, 모든 계정이 거의 다 찼으면 가장 먼저 초기화되는 계정을 고른다. 예약 실행 이력에는 실제로 쓴 계정과 원래 쓰려던 계정이 함께 남는다.

한도에 직접 부딪히면서 작게 고친 것도 두 가지 있다. 0.11.7부터 Claude 한도 카드에는 한도가 초기화된 뒤 누를 수 있는 재개(Resume) 버튼이 뜬다. 자리로 돌아와서 매번 "continue"를 칠 필요가 없어졌다. 0.11.8부터는 작업이 돌아가는 중에 다른 계정을 고르면 지금 턴이 끝난 뒤에 바뀌고, 그사이에 보낸 메시지는 새 계정으로 간다. 예전에는 턴이 실행 중일 때 계정을 바꾸면 아무 표시 없이 무시됐다.

## 복수 계정을 지원하는 에이전트

- **Claude Code:** 지원한다. 계정마다 `CLAUDE_CONFIG_DIR` 폴더를 따로 둔다. Yardlet이 만든 폴더는 기본 폴더의 대화 기록을 함께 쓰므로, 작업을 다른 계정으로 옮겨도 대화가 그대로 이어진다.
- **Codex:** 지원한다. 계정마다 `CODEX_HOME`을 따로 둔다. 기록도 계정마다 따로 보관하므로, 추가 계정은 내가 자동 배정에 넣어 둔 경우에만 고른다.
- **Kimi Code와 Grok Build:** 지원한다. Codex와 같은 방식으로 `KIMI_CODE_HOME`과 `GROK_HOME`을 사용한다.
- **Cursor Agent와 Antigravity CLI:** 지원하지 않는다. 둘 다 로그인을 정해진 Keychain 항목 하나에 저장하기 때문이다.

## Yardlet이 하지 않는 일

계정은 모두 내가 각 에이전트 CLI에서 직접 로그인한 것이다. Yardlet은 계정을 새로 만들지 않고, 로그인 정보를 다른 폴더로 복사하지 않으며, 이미 실행 중인 턴을 도중에 옮기지도 않는다. 다음 작업을 어느 계정에서 시작할지만 정한다.

자세한 규칙은 [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md)("Automatic account assignment")와 [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md)에 있다.
