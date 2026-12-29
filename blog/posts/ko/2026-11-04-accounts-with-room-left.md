---
title: "Claude Code와 Codex 복수 계정, 한도가 남은 계정으로 자동 배정하기"
slug: accounts-with-room-left
date: 2026-11-04
description: "Claude Code와 Codex 계정을 업무용과 개인용으로 나눠 쓰면 어느 계정에 한도가 남았는지 매번 확인해야 합니다. CLI에서 계정별 사용량 한도를 읽어 여유가 가장 많은 계정에 새 작업을 배정하는 방식과 에이전트별 복수 계정 지원 여부를 정리했습니다."
---

11월 1일에는 하루 동안 사용량 한도에 세 번 걸렸습니다. 새벽 5시 21분에 5시간 한도, 밤 9시 27분에 "주간 한도에 도달했습니다 · 오전 3시 초기화", 10시 57분에 다시 5시간 한도였습니다. Claude Code와 Codex 모두 업무용과 개인용 계정을 따로 두고 세션을 열 개 안팎으로 동시에 돌리다 보니, 한도에 걸릴 때마다 어느 계정에 여유가 남았는지 찾아봐야 했습니다.

이 확인을 대신하도록 [Yardlet](https://github.com/zzunkie/yardlet)에 계정 자동 배정 기능을 넣었습니다. Yardlet은 여러 코딩 에이전트의 세션을 함께 관리하려고 만든 무료 Mac 앱이며, 소스도 공개돼 있습니다.

## 계정별 한도는 CLI에서 조회

설정 › 계정(Settings › Accounts)에서 로그인한 모든 계정의 5시간 한도와 주간 한도, 초기화 시각을 볼 수 있습니다. Yardlet이 별도 토큰으로 제공자 서버를 호출하지는 않습니다. 각 CLI에 이미 로그인된 상태를 이용해 CLI에 직접 요청합니다.

Claude Code에는 모델 턴을 쓰지 않는 `get_usage` 제어 요청을 보내고, Codex에서는 App Server의 사용량 한도 조회를 사용합니다. Antigravity CLI는 `agy --print /usage`로 확인합니다. CLI가 알려 주지 않는 한도는 0으로 채우지 않고 확인 불가로 표시합니다.

## 새 작업을 배정하는 기준

새 작업의 계정 메뉴는 기본값이 자동(Automatic)입니다. 이 상태로 시작한 작업은 남은 한도가 가장 많은 계정에 배정됩니다. 에이전트가 시작한 하위 작업과 서브에이전트, 사용자가 수락한 제안 작업도 마찬가지입니다. 여러 작업을 한꺼번에 시작하면 계정마다 고르게 나눕니다. 어떤 계정이 왜 선택됐는지는 작업 카드에 나옵니다.

```text 작업 카드
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

선택한 계정은 작업과 함께 저장하므로 나중에 세션을 이어 갈 때도 같은 계정을 씁니다.

예약 작업은 실행 직전에 한도를 다시 확인합니다. 원래 지정한 계정의 구간 한도가 10% 이하로 남았으면 여유가 가장 많은 계정에서 시작합니다. 모든 계정이 거의 찼다면 가장 먼저 초기화되는 계정을 고릅니다. 예약 실행 이력에는 실제로 쓴 계정과 원래 지정한 계정을 함께 기록합니다.

## 한도에 걸린 뒤의 동작도 수정

직접 한도에 걸려 보면서 불편했던 점 두 가지도 고쳤습니다. 0.11.7부터는 한도가 초기화되면 Claude 한도 카드의 재개(Resume) 버튼으로 작업을 이어 갈 수 있습니다. 전에는 자리로 돌아와 매번 "continue"를 입력해야 했습니다.

0.11.8부터는 턴이 실행되는 중에도 다른 계정을 선택할 수 있습니다. 계정은 현재 턴이 끝난 뒤 바뀌고, 그사이에 보낸 메시지는 새 계정으로 전달됩니다. 이전 버전에서는 턴 실행 중에 계정을 바꾸면 아무 안내 없이 무시됐습니다.

## 에이전트별 복수 계정 지원

- Claude Code는 계정마다 `CLAUDE_CONFIG_DIR` 폴더를 따로 둡니다. Yardlet이 만든 폴더는 기본 폴더와 대화 기록을 공유하므로 작업을 다른 계정으로 옮겨도 대화를 이어 갈 수 있습니다.
- Codex는 계정마다 `CODEX_HOME`을 따로 두고 기록도 별도로 보관합니다. 추가 계정은 사용자가 자동 배정에 포함한 경우에만 선택합니다.
- Kimi Code와 Grok Build는 각각 `KIMI_CODE_HOME`과 `GROK_HOME`을 사용하며, 동작은 Codex와 같습니다.
- Cursor Agent와 Antigravity CLI는 로그인을 정해진 Keychain 항목 하나에 저장하기 때문에 복수 계정을 지원하지 않습니다.

## 로그인 정보는 복사하지 않음

자동 배정에는 사용자가 각 에이전트 CLI에서 직접 로그인한 계정만 사용합니다. Yardlet은 새 계정을 만들거나 로그인 정보를 다른 폴더로 복사하지 않습니다. 이미 실행 중인 턴을 도중에 다른 계정으로 옮기지도 않습니다. 다음 작업을 시작할 계정만 정합니다.

자세한 규칙은 [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md)("Automatic account assignment")와 [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md)에 있습니다.
