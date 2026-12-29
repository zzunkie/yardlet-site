---
title: "코딩 에이전트 앱 9종 비교: Claude Code·Codex 상태 감지 방식과 설정 변경"
slug: what-agent-apps-add
date: 2026-11-13
kind: "해설"
description: "Claude Code와 Codex를 실행하는 데스크톱 앱 9종이 에이전트 상태를 어떻게 감지하고 어떤 설정 파일을 바꾸는지 코드와 문서로 확인했습니다. 전역 훅, 명령 래퍼, 터미널 시그널, 전용 프로토콜의 장단점과 시스템 프롬프트 추가 여부, 대기 메모리를 비교합니다."
---

에이전트를 여러 개 실행하는 앱은 어느 에이전트가 작업 중이고, 사용자 응답을 기다리고, 일을 마쳤는지 알아야 합니다. 그런데 Claude Code와 Codex는 원래 사람이 터미널에서 직접 실행하는 도구라서 데스크톱 앱마다 상태를 알아내는 방법이 다릅니다. 어떤 방법을 쓰느냐에 따라 앱이 에이전트에 추가하는 내용과 앱을 지운 뒤 Mac에 남는 설정도 달라집니다.

비교 대상 중 하나인 [Yardlet](https://github.com/zzunkie/yardlet)은 제가 만드는 무료 오픈 소스 Mac 앱이니 이 점을 감안해 읽어 주시기 바랍니다. Yardlet을 제외한 앱은 모두 상용 제품이거나 GitHub 스타가 10,000개 이상인 오픈 소스 프로젝트입니다. 각 설명에는 2026년 11월 13일 기준으로 커밋을 고정한 코드 링크나 공식 문서 링크를 달았고, 확인하지 못한 부분은 따로 표시했습니다.

## 에이전트 상태를 감지하는 네 가지 방식

### 에이전트 설정에 훅(hook) 등록

Claude Code와 Codex에는 턴 종료, 권한 요청, 알림 발생 같은 시점에 등록된 명령을 실행하는 훅 기능이 있습니다. 두 에이전트 모두 공식 문서에서 확장 기능으로 안내합니다. Claude Code는 전역 `~/.claude/settings.json`, 프로젝트의 `.claude/settings.json` 등 몇 곳에서 훅을 읽습니다([문서](https://code.claude.com/docs/en/hooks)). Codex는 `~/.codex/hooks.json`이나 `~/.codex/config.toml`의 `[hooks]` 테이블에서 읽고, 실행 전에 사용자에게 훅을 검토하고 신뢰할지 묻습니다([문서](https://learn.chatgpt.com/docs/hooks)).

훅을 쓰면 에이전트를 일반 터미널 UI로 실행해도 턴 종료와 권한 요청 시점을 정확히 알 수 있고, 훅을 지원하는 에이전트라면 어디에나 적용할 수 있습니다. 대신 전역 설정에 등록한 훅은 앱이 꺼져 있을 때 일반 터미널에서 시작한 세션에서도 실행됩니다. 따로 지우지 않으면 앱을 휴지통에 버린 뒤에도 남습니다. Orca와 Paradev(10월까지 Superset)가 이 방식을 쓰며, 두 앱 모두 자기 터미널 밖에서는 훅이 바로 종료되도록 해 두었습니다.

### 실행할 때만 적용하는 명령 래퍼

터미널 앱은 자기가 여는 셸의 `PATH` 앞쪽에 스크립트를 두거나 셸 함수를 정의해 `claude`와 `codex` 명령을 자체 래퍼로 감쌀 수 있습니다. 래퍼는 해당 프로세스에만 적용되는 훅을 에이전트에 전달합니다. Claude Code는 `--settings <file>`로 추가 설정을 받고([CLI 레퍼런스](https://code.claude.com/docs/en/cli-reference)), Codex는 `-c`로 설정을 덮어씁니다.

cmux가 이 방식을 쓰며 사용자의 설정 파일은 건드리지 않습니다. 대신 입력한 명령과 실제로 실행되는 명령이 조금 달라집니다. 지난 5월 cmux 릴리스는 나중에 버튼 하나로 우회(bypass) 모드로 바꿀 수 있도록 모든 `claude` 실행에 `--allow-dangerously-skip-permissions`를 추가했습니다. 이 플래그만으로 우회 모드가 켜지지는 않습니다(Yardlet도 이 플래그를 전달합니다. 아래 Yardlet 항목 참고). 하지만 [수정 PR](https://github.com/manaflow-ai/cmux/pull/3564)에 따르면 터미널 UI에서는 평범한 `claude` 실행이 Claude Code의 위험 모드 경로로 들어가는 문제가 생겼습니다. 릴리스 약 한 시간 뒤 [사용자가 제보](https://github.com/manaflow-ai/cmux/issues/3547)했고, 메인테이너가 그날 바로 플래그를 뺐습니다.

### 터미널 시그널

Claude Code 2.1.295에는 작업 중, 사용자 대기, 완료 상태를 이스케이프 시퀀스(OSC 7501)로 터미널에 알리는 Program Status Protocol이 [추가](https://github.com/anthropics/claude-code/blob/6e1e44f6433bfa17d198e932bff53373aa229eea/CHANGELOG.md#L1547-L1550)됐습니다. Codex도 10월에 병합된 변경부터 이 시그널을 [보냅니다](https://github.com/openai/codex/pull/52725). 터미널 앱은 시그널을 읽기만 하면 되므로 따로 설치할 것이 없습니다. Herdr 앱은 이 방식만 쓰고, cmux와 Orca는 훅과 함께 사용합니다([cmux](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Sources/Workspace+ProgramStatus.swift#L8-L25), [Orca](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L1-L14)).

다만 최신 버전 에이전트가 필요하고 훅보다 정보가 적습니다. Claude Code는 상태와 함께 승인 요청 내용 같은 짧은 문구 한 줄을 보내고, Codex는 현재 상태 값만 보냅니다([Orca 메모](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L40-L50)).

### 에이전트 전용 프로토콜

Claude Code는 JSON 이벤트를 주고받는 프로세스(`-p --input-format stream-json --output-format stream-json`)로 실행할 수 있고, Claude Agent SDK도 이 방식을 씁니다. Codex에는 VS Code 확장이 쓰는 JSON-RPC 기반 [App Server](https://learn.chatgpt.com/docs/app-server)가 있습니다. 다른 에이전트 상당수는 [Agent Client Protocol](https://agentclientprotocol.com)을 지원합니다.

이 방식을 쓰는 앱은 턴, 도구 호출, 승인 요청을 구조화된 데이터로 받으므로 훅이나 래퍼가 필요 없습니다. T3 Code, Paseo, Vibe Kanban, Yardlet이 여기에 해당하고, Orca와 Paradev도 채팅 화면에서는 이 방식을 씁니다. 대신 에이전트의 터미널 UI를 그대로 쓸 수 없어 대화 화면을 직접 만들어야 합니다. 이런 프로토콜이 있는 에이전트만 지원할 수 있고, 프로토콜에 아직 없는 기능은 추가될 때까지 기다려야 합니다.

## 시스템 프롬프트와 스킬도 추가합니다

일부 앱은 에이전트가 앱 안에서 실행 중이라는 사실을 알 수 있도록 시스템 프롬프트에 문구를 추가합니다. 풀 리퀘스트를 연결하는 방법이나 다른 에이전트에 일을 넘기는 방법도 여기에 적습니다. 잘 동작하지만, 이렇게 실행한 에이전트는 공식 앱의 에이전트와 조건이 완전히 같지는 않습니다. 에이전트의 전역 스킬 폴더에 스킬을 설치하는 앱도 있고, 에이전트 설정의 신뢰(trusted) 목록에 자기 작업 폴더를 등록하는 앱도 있습니다.

## 11월 13일 기준 아홉 개 앱 비교

아래 표는 Claude Code와 Codex를 기준으로 정리했습니다. 대부분 다른 에이전트도 지원합니다.

| 앱 | 에이전트 상태 파악 방식 | 에이전트 설정에 쓰는 항목 | 시스템 프롬프트에 자체 문구 추가 | 대기 메모리[^1] |
|---|---|---|---|---:|
| cmux 0.65.2.2 | 래퍼가 프로세스마다 넘기는 훅[^2], OSC 7501 | 기본값 없음[^3] | 아니오[^4] | 193 MiB |
| Conductor | 문서화되지 않음 | 문서화되지 않음[^5] | 예[^6] | 153 MiB |
| Herdr app 0.1.15 | OSC 7501 | 없음[^7] | 아니오 | 77 MiB |
| Orca 1.4.257 | 전역 설정 훅, OSC 7501 | 훅, statusLine, 신뢰 항목[^8] | 아니오[^9] | 675 MiB |
| Paradev 2.0.8 (구 Superset) | 전역 설정 훅 | 훅과 스킬[^10] | 아니오[^11] | 259 MiB |
| Paseo 0.15.4 | Agent SDK 및 App Server 이벤트 | 온보딩 기본값 유지 시 스킬[^12] | 아니오[^13] | 537 MiB |
| T3 Code 0.1.9 | Agent SDK 및 App Server 이벤트 | 없음[^14] | 예, 모든 세션[^15] | 532 MiB |
| Vibe Kanban 0.1.44 | stream-json 및 App Server 이벤트 | 기본값 없음[^16] | 아니오[^17] | 미측정 |
| Yardlet 0.11.11 | stream-json 및 App Server 이벤트 | 없음 | 자체 MCP 서버의 지침[^18] | 53 MiB |

[^1]: 첫 실행 후 대기 상태의 메모리입니다. MacBook Pro(M1 Pro, 16 GB) 한 대에서 진행한 [11월 9~10일 측정 글](/blog/agent-apps-memory-cpu.html)의 수치이며 당시 버전은 cmux 0.65.2, Herdr 0.1.14, Orca 1.4.254, Superset 2.0.6, Paseo 0.15.3, T3 Code 0.1.7, Yardlet 0.11.10이었습니다. Conductor와 Superset은 로그인 화면에서 측정했습니다. 자세한 조건은 아래에 적었습니다.
[^2]: cmux 터미널에서 `claude`는 셸 함수, `codex`는 `PATH` 앞쪽에 둔 심(shim)입니다([함수](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/shell-integration/cmux-zsh-integration.zsh#L558-L596), [심](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Packages/macOS/CmuxTerminal/Sources/CmuxTerminal/Spawn/TerminalSurfaceAgentCommandShimDefinition.swift#L20-L29)). Claude 래퍼는 `~/.cmuxterm/claude-settings/` 아래에 설정 파일을 만들어 `--settings`로 전달합니다([폴더](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L1218-L1234), [실행](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2434-L2448)). Codex 래퍼는 `-c`로 각 훅을 지정하고, Codex의 훅 검토 단계를 건너뛰는 `--dangerously-bypass-hook-trust`를 함께 전달합니다. 이 옵션을 써도 명령 승인은 그대로 거칩니다([소스](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+CodexFireAndForgetHooks.swift#L169-L220)). cmux 밖에서는 래퍼가 원래 명령을 그대로 실행합니다.
[^3]: `cmux hooks codex install`을 직접 실행한 경우에만 `~/.codex/hooks.json`을 쓰고 `config.toml`에서 훅을 켭니다([소스](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+AgentHookCatalog.swift#L7-L27)). `CMUX_COMPUTER_USE_MCP_DISABLED=1`을 설정하지 않으면 Claude와 Codex를 실행할 때 cmux의 Computer Use MCP 서버도 연결합니다([Claude](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2394-L2411), [Codex](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-codex-wrapper#L360-L382)). Settings › Automation에서 Claude와 Codex 연동을 끌 수 있습니다.
[^4]: `cmux claude-teams` 명령에서만 짧은 안내 문구를 추가합니다([소스](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+ExecutableResolution.swift#L287-L318)).
[^5]: Conductor는 비공개 소스입니다. 문서에는 `~/.claude`나 `~/.codex`에 쓴다는 언급이 없고, 자체 설정은 `~/.conductor/`에 둡니다([설정](https://www.conductor.build/docs/reference/settings/reference)). Claude Code와 Codex를 앱에 포함해 배포하며, 사용자가 설치한 버전을 쓰도록 바꿀 수 있습니다([하네스](https://www.conductor.build/docs/reference/harnesses)).
[^6]: "Conductor는 에이전트가 Conductor 안에서 실행 중임을 설명하는 시스템 프롬프트를 주입한다"([FAQ](https://www.conductor.build/docs/faq)). 저장소에서 `prompts.general`로 문구를 더 넣을 수도 있습니다.
[^7]: 코어는 "화면 텍스트로 추측하거나 에이전트 브랜드를 인식하지 않는다. 상태를 보고하지 않는 프로그램은 상태가 없다"고 설명합니다([herdr-core](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/README.md#L136-L142)). 따라서 Claude Code 2.1.295 이상이 필요합니다. 각 터미널에는 자체 환경 변수 몇 개를 설정합니다([소스](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/crates/herdr-core/src/api/run.rs#L211-L249)). 별도의 Herdr TUI에서는 `SessionStart` 훅 하나를 추가하는 연동을 선택할 수 있고, 제거 명령도 있습니다([문서](https://herdr.dev/docs/integrations/)).
[^8]: `~/.claude/settings.json`과 `~/.codex/hooks.json`에 훅을 씁니다([Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-service.ts#L186-L228), [Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/reconciliation/codex-real-home-hook-install.ts#L129-L190)). 설정된 값이 없으면 Claude `statusLine`도 추가합니다([소스](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/statusline-install.ts#L15-L39)). Codex가 훅 검토를 묻지 않도록 `~/.codex/config.toml`에 훅 신뢰 항목을 넣고([소스](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/installation/codex-hook-local-install.ts#L120-L134)), `~/.claude.json`과 Codex 설정에 워크스페이스 폴더 신뢰 항목을 기록합니다([Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/claude-folder-trust-file.ts#L86-L98), [Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/trust/toml/config-toml-project-trust.ts#L17-L30)). 이 훅들은 Orca 밖에서도 호출되지만 바로 종료됩니다([스크립트](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-script.ts#L97-L105)). Settings › Agents › Agent status hooks를 끄면 제거됩니다([문서](https://orca.dev/docs/agents/hooks-memory)).
[^9]: 채팅 화면에서는 Claude Code의 원래 시스템 프롬프트를 유지하고 Codex에도 별도 developer instructions를 보내지 않습니다([Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/structured/launch/claude-structured-launch-resolution.ts#L79-L87), [Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/structured/turns/codex-structured-turn-start.ts#L121-L130)).
[^10]: 실행할 때마다 `~/.claude/settings.json`, `~/.codex/hooks.json`과 지원하는 다른 에이전트의 설정 파일에 훅을 쓰고([초기화](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/main/index.ts#L665-L680), [훅](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-claude-codex-opencode.ts#L85-L100)), `~/.claude/skills/superset/`과 `~/.agents/`에 스킬을 설치합니다([소스](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/managed-skills.ts#L9-L35)). 각 훅은 Paradev 터미널에서만 설정되는 `SUPERSET_HOME_DIR`이 없으면 아무 일도 하지 않습니다([가드](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-common.ts#L37-L43)). Settings › Agents의 에이전트별 "Paradev hooks" 스위치로 제거할 수 있습니다([스위치](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/lib/trpc/routers/settings/index.ts#L1296-L1325)). Claude 훅에는 처음부터 가드가 있었고, [일반 터미널에서 훅이 실행되는 현상을 사용자가 제보한 뒤](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/plans/done/20260729-1500-agent-hooks-guard-and-per-agent-setting.md#L5-L16) 8월에 스위치와 나머지 에이전트용 가드가 추가됐습니다. 스킬은 Plugins 화면에 별도 스위치가 있습니다. `claude`와 `codex` 래퍼는 `~/.paradev/bin`에 있으며 Paradev가 여는 셸에서만 `PATH` 맨 앞에 놓입니다([소스](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/shell-wrappers.ts#L135-L322)).
[^11]: 추가하는 시스템 프롬프트는 찾지 못했습니다. Paradev 터미널에서는 Claude 훅 하나가 세션의 첫 Artifact 발행을 막고 대신 Paradev Page를 제안합니다([소스](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/templates/artifact-guard.template.sh#L6-L38)).
[^12]: 온보딩에서는 모든 항목이 켜져 있고, Continue를 누르면 Paseo 스킬을 `~/.claude/skills`와 `~/.agents/skills`에 복사합니다([온보딩](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/app/src/onboarding/internal/orchestration-setup.ts#L33-L43), [경로](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/orchestration-skills/internal/paths.ts#L17-L24)). 터미널 에이전트용 훅은 기본으로 꺼져 있습니다. 켜더라도 앱 밖에서는 동작하지 않고, 다시 끄면 제거됩니다([기본값](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L681), [가드](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/agent-hook-installer.ts#L136-L142), [제거](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/terminal-agent-hook-setting.ts#L15-L41)).
[^13]: 자체 프롬프트 설정은 기본으로 비어 있고([소스](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L522-L524)), 음성 모드를 켜면 안내 블록을 추가합니다. 온보딩 기본값을 유지하면 세션마다 자체 MCP 서버도 연결합니다([소스](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/agent/runtime-mcp-config.ts#L29-L58)).
[^14]: 모든 설정을 세션 단위로 전달합니다. Claude에는 SDK 옵션, Codex에는 스레드 config를 사용합니다([Claude](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2043-L2111), [Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L1416-L1474)).
[^15]: Claude 세션에 런타임 안내와 풀 리퀘스트 규칙을 넣고, 일반적인 사용 환경처럼 T3 MCP 서버가 연결되면 위임 규칙도 추가합니다([소스](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2092-L2106), [문구](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/runtimeInstructions.ts#L2-L4)). Codex에는 같은 내용을 매 턴 컨텍스트로 보내고, ACP 에이전트에는 프롬프트를 `<t3_code_instructions>`로 감싸 전달합니다([Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L813-L826), [ACP](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/orchestrationInstructions.ts#L76-L105)). 이를 끄는 설정은 찾지 못했습니다.
[^16]: 훅은 프로세스 내부 콜백으로 처리합니다([소스](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L209-L259)). 다만 MCP 설정 페이지를 저장하면 `~/.claude.json`이나 `~/.codex/config.toml`을 다시 씁니다([소스](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/server/src/routes/config.rs#L327-L398)). 사용자가 설치한 CLI 대신 `npx`로 고정 버전을 실행합니다([Claude](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L149-L197), [Codex](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/codex.rs#L446-L459)). 개발사는 [4월에 운영을 종료](https://www.vibekanban.com/blog/shutdown)했고 현재 커뮤니티가 유지보수합니다.
[^17]: 턴이 끝난 뒤 미커밋 변경이 남아 있으면 커밋하라고 알리는 설정이 기본으로 켜져 있습니다. PR을 열 때 설명을 작성하도록 요청하는 설정도 있습니다([문구](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/mod.rs#L9-L23), [기본값](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/versions/v8.rs#L56-L63)).
[^18]: Claude Code와 Codex가 모델에 전달하는 약 900자의 지침과 도구 설명, 사용자가 직접 작성하는 Yardlet 지침(기본값은 비어 있음)이 해당합니다. 다음 섹션에서 자세히 설명합니다.

앱이 연결하는 MCP 서버의 도구 설명도 모델에 전달되며, 서버 지침이 함께 들어가기도 합니다. cmux의 Computer Use 서버, T3 Code 서버, 온보딩 기본값을 유지한 Paseo의 서버, Yardlet 서버가 여기에 해당합니다.

코드 링크는 표에 적은 릴리스를 기준으로 했고, T3 Code·Paseo·Vibe Kanban은 11월 12일 `main`을 기준으로 했습니다. 인용한 기본값, 실행 플래그, 프롬프트 문구가 해당 릴리스와 같은지도 확인했습니다.

전역 설정에 훅을 등록하는 앱에도 이제 이를 끄거나 제거하는 방법이 있습니다. Paradev는 사용자 제보를 받고 스위치와 빠져 있던 가드를 추가했습니다. Orca는 스위치를 끄면 훅을 지우고, Paseo의 터미널 훅은 사용자가 켜기 전까지 꺼져 있습니다. cmux처럼 전역 설정을 바꾸지 않고 훅을 쓰는 방법도 있습니다.

## Yardlet이 추가하는 항목

Yardlet은 Claude Code를 `--print --input-format stream-json --output-format stream-json`으로, Codex를 `app-server --stdio`로 실행합니다. OpenCode, Antigravity, Kimi Code, Grok Build, Hermes는 ACP로 연결합니다([Claude](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177), [Codex](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProcessTransport.swift#L86)). 훅은 등록하지 않고 `~/.claude`, `~/.claude.json`, `~/.codex`에도 아무것도 쓰지 않습니다. 터미널 패널은 환경 변수 네 개(`TERM`, `COLORTERM`, 그리고 `cat`으로 지정한 `PAGER`와 `GIT_PAGER`)만 설정해 로그인 셸을 띄우며, 에이전트 명령을 래퍼로 감싸지 않습니다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Runtime/ShellLaunchEnvironment.swift#L20-L28)).

대신 Yardlet에서 시작하는 Codex, Claude Code, ACP 세션에는 모두 세션별 옵션으로 자체 MCP 서버인 `yardlet-mcp`를 연결합니다([이전 글 참고](/blog/mcp-server-without-settings.html)). 에이전트는 브라우저와 작업 도구 사용법을 적은 약 900자의 서버 지침([문구](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/YardletAgentTools/AgentToolCatalog.swift#L84-L100)), 자체 도구 최대 46개의 설명([목록](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L319-L334)), 로그인해 둔 커넥터의 도구를 받습니다. 자체 도구 중 21개는 브라우저용입니다.

일부 도구는 끌 수 있습니다. Settings › General › Agent browser tools를 끄면 이후 시작하는 세션에서 브라우저 도구 20개가 빠지고, 저장된 비밀번호가 있으면 21개가 빠집니다([설정](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/YardletSettings.swift#L316-L319)). Share the terminal with agents를 끄면 1개가 더 빠집니다. 커넥터는 작업마다 끌 수 있습니다. 나머지 24개 도구와 지침은 남으며, 서버 없이 세션을 시작하는 옵션은 아직 없습니다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L151-L152)).

Claude Code를 실행할 때는 Yardlet의 작업·세션·설정 도구를 매번 승인하지 않아도 되도록 `--allowedTools`로 미리 허용합니다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L35-L39)). Yardlet 커넥터는 모든 계정이 함께 쓰므로 claude.ai 계정의 커넥터는 기본으로 끄고, 설정에서 따로 켤 수 있게 했습니다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L172-L178)). 사용자가 등록한 MCP 서버 중 Yardlet 커넥터와 주소가 같은 것이 있으면 `--settings`로 해당 프로세스에서만 제외합니다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L58-L62)).

권한 모드도 세션마다 지정합니다. Codex 스레드는 따로 고르지 않으면 Ask for approval로 시작하고, Custom을 선택했을 때만 `config.toml`의 기본값을 따릅니다([스레드](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProtocol.swift#L74-L89), [값](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/CodexCapabilities.swift#L108-L150)). Claude Code에는 나중에 세션을 Bypass로 바꿀 수 있도록 `--allow-dangerously-skip-permissions`를 넘기지만, 세션은 Claude Code 기본 모드로 시작합니다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)).

사용자가 설정에 적은 Yardlet 지침은 세션별 추가 지침을 지원하는 에이전트(Claude Code, Codex, Grok Build, Pi, Antigravity)에 전달합니다. Claude Code에는 시스템 프롬프트 끝에, Codex에는 developer instructions로 들어갑니다. 기본값은 비어 있고 Yardlet이 임의로 문구를 넣지 않습니다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/YardletInstructions.swift#L181-L184)). 예외는 기본으로 꺼져 있는 일일 라우팅 평가 기능 하나입니다. 이 기능을 켜면 어떤 작업에 어느 에이전트와 모델을 쓸지 정리한 짧은 메모를 추가합니다([기본값](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/RoutingEvaluation.swift#L120)).

프로토콜 방식이라 생기는 제약도 있습니다. Cursor Agent, Pi, Muse Code는 세션 단위로 MCP 서버를 넘길 방법이 없어 Yardlet 도구 없이 실행합니다. 대화 화면도 Claude Code나 Codex의 터미널 UI 대신 Yardlet에서 직접 만든 화면을 씁니다.

## 대기 메모리 측정 조건

표의 마지막 열은 11월 9~10일 MacBook Pro(M1 Pro, 16 GB, macOS 15.6.1) 한 대에서 측정해 [11월 11일에 올린 글](/blog/agent-apps-memory-cpu.html)의 수치입니다. 각 앱을 빈 홈 폴더에서 처음 열고 1분 기다린 뒤 2분 동안 측정했습니다. macOS가 그 앱의 사용량으로 집계하는 모든 프로세스의 `phys_footprint`를 더했으며, 활성 상태 보기에 나오는 값과 같은 항목입니다.

에이전트 CLI는 대역 스크립트로 바꾸고 합계에서 뺐습니다. Yardlet이 켜질 때 실행하는 Codex App Server도 여기에 포함됩니다. Conductor와 Superset(현 Paradev)은 로그인 화면에서 측정했고, cmux는 첫 실행 환영 영상을 재생하는 중이었습니다(두 번째 실행에서는 168 MiB). Vibe Kanban은 측정하지 않았습니다.

10개 작업이 동시에 스트리밍할 때는 Yardlet 214 MiB, T3 Code 867 MiB, Paseo 987 MiB였습니다. 나머지 앱은 부하 테스트를 하지 않았습니다. 회차별 데이터와 Yardlet의 수치가 더 나빴던 항목, 자세한 측정 조건은 해당 글에 있습니다.

## Mac에 남은 설정 확인하기

이 앱들을 써 본 적이 있다면 아래 명령으로 남아 있는 설정을 확인할 수 있습니다.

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

앱이 등록한 훅은 대개 자기 터미널에서만 설정되는 환경 변수를 확인합니다. 항목이 남아 있어도 다른 세션에서는 아무 일도 하지 않을 수 있습니다. 훅을 지울 때 앱에 스위치가 있다면 앱 설정에서 끄는 편이 안전합니다.

## 확인하지 못한 부분

메모리 측정 때 직접 실행한 부분을 빼면 코드와 문서를 읽고 확인한 내용입니다. Conductor의 코드는 볼 수 없었습니다. 앱을 지웠을 때 설정 파일이 어떻게 되는지는 어느 앱의 문서에도 없어서 표에서 뺐습니다. 여기 나온 앱들은 모두 며칠마다 새 버전이 나옵니다. 틀렸거나 달라진 내용이 있으면 [이슈로 알려 주시기 바랍니다](https://github.com/zzunkie/yardlet/issues). 확인하는 대로 날짜를 적어 고치겠습니다.
