---
title: "남은 한도가 있는 계정으로 에이전트 작업 시작하기"
slug: accounts-with-room-left
date: 2026-11-04
description: "나는 Claude Code와 Codex 모두 업무용과 개인용 계정을 나눠 쓴다. Yardlet은 CLI 자체에서 계정별 한도를 읽어 매번 나에게 묻지 않고 여유가 남은 계정으로 작업을 시작한다."
---

나는 Codex와 Claude Code 같은 코딩 에이전트를 하나의 창에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다.

두 에이전트 모두 업무용과 개인용 계정을 따로 두고 있고, 보통 열 개 안팎의 세션을 동시에 돌린다. 11월 1일 하루 동안 세션이 한도에 세 번이나 걸렸다. 새벽 5시 21분에 5시간 한도, 밤 9시 27분에 "주간 한도에 도달했습니다 · 오전 3시 초기화", 그리고 10시 57분에 또 한 번 5시간 한도였다. 그때마다 매번 같은 질문이 떠올랐다. 지금 어느 계정에 여유가 남았지?

## CLI에서 직접 읽는 계정별 한도

설정 › 계정(Settings › Accounts)은 로그인된 모든 계정의 5시간 한도와 주간 한도, 그리고 각각의 초기화 시각을 함께 보여 준다. Yardlet이 자체 토큰으로 제공자 서버를 호출하는 것이 아니다. 각 CLI가 이미 가지고 있는 로그인으로 CLI에 직접 묻는다. Claude Code는 모델 턴을 쓰지 않는 `get_usage` 제어 요청으로, Codex는 App Server의 사용량 한도 조회로, Antigravity CLI는 `agy --print /usage`로 확인한다. CLI가 알려 주지 않는 한도는 0이 아니라 확인 불가로 표시한다.

## 작업이 스스로 계정을 고른다

새 작업의 계정 메뉴는 내가 직접 지정하지 않으면 자동(Automatic)으로 되어 있다. 에이전트가 시작한 작업(하위 작업이나 서브에이전트), 내가 수락한 제안 작업, 또는 자동 상태로 시작한 새 작업은 남은 한도가 가장 많은 계정으로 배정되며, 동시에 여러 작업을 시작하면 계정들에 고르게 분산된다. 작업 카드에는 어느 계정이 왜 선택됐는지 그대로 표시된다.

```text 작업 카드
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

선택된 계정은 작업 시작 시점에 함께 저장되므로 나중에 세션을 재개해도 같은 계정을 그대로 사용한다.

예약 작업도 실행 직전에 한도를 확인한다. 원래 쓰려던 계정의 구간 한도가 10% 이하로 남았으면 대신 여유가 가장 많은 계정에서 시작하고, 모든 계정이 거의 다 찼으면 가장 먼저 초기화되는 계정을 고른다. 예약 실행 이력에는 실제로 사용한 계정과 대체된 원래 계정이 함께 기록된다.

내가 직접 한도에 부딪히며 겪은 불편에서 작은 개선 두 가지도 나왔다. 0.11.7부터는 Claude 한도 카드에 한도가 초기화된 뒤 다시 누를 수 있는 재개(Resume) 버튼이 떠서 돌아왔을 때 매번 "continue"를 칠 필요가 없어졌다. 0.11.8부터는 작업이 돌아가는 중에 다른 계정을 고르면 현재 턴이 끝난 뒤 반영되고, 그사이에 보낸 메시지는 새 계정으로 넘어간다. 예전에는 턴이 실행 중일 때 계정을 바꿔도 조용히 무시됐다.

## 복수 계정을 지원하는 에이전트

- **Claude Code:** 지원한다. 계정마다 `CLAUDE_CONFIG_DIR` 폴더를 따로 둔다. Yardlet이 만든 폴더들은 기본 폴더의 대화 기록을 공유하므로 작업을 다른 계정으로 옮겨도 대화가 그대로 이어진다.
- **Codex:** 지원한다. 계정마다 `CODEX_HOME`을 따로 둔다. 각 계정이 기록을 따로 보관하므로 추가 계정은 내가 자동 배정에 포함했을 때만 선택 대상이 된다.
- **Kimi Code와 Grok Build:** 지원한다. Codex와 같은 방식으로 `KIMI_CODE_HOME`과 `GROK_HOME`을 사용한다.
- **Cursor Agent와 Antigravity CLI:** 지원하지 않는다. 둘 다 고정된 단일 Keychain 항목에 로그인을 저장하기 때문이다.

## Yardlet이 하지 않는 일

모든 계정은 내가 각 에이전트 CLI에서 직접 로그인한 계정이다. Yardlet은 계정을 새로 만들지 않고, 로그인 정보를 다른 폴더로 복사하지도 않으며, 이미 실행 중인 턴을 도중에 옮기지도 않는다. 다음 작업이 어디서 시작될지만 결정한다.

자세한 규칙은 [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md)("Automatic account assignment")와 [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md)에 정리되어 있다.
