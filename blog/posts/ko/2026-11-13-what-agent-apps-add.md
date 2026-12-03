---
title: "코딩 에이전트 데스크톱 앱은 Claude Code와 Codex에 무엇을 덧붙이는가"
slug: what-agent-apps-add
date: 2026-11-13
kind: "해설"
description: "여러 에이전트를 동시에 돌리는 앱은 각 에이전트가 작업 중인지, 대기 중인지, 끝났는지 알아야 한다. 아홉 개 앱은 전역 훅, 명령 래퍼, 터미널 시그널, 에이전트 자체 프로토콜 중 하나로 이를 해결하며, 일부는 시스템 프롬프트에 자체 문구를 넣는다. 11월 13일 기준 각 앱의 방식, Mac에 남기는 것, 대기 메모리를 정리했다."
---

나는 Claude Code와 Codex 같은 코딩 에이전트를 창 하나에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다. 이 글에 나오는 앱 하나를 내가 만들고 있다는 점을 감안하고 읽어 주면 좋겠다. 설명마다 2026년 11월 13일 기준으로 그 앱의 커밋을 고정한 코드 링크나 공식 문서 링크를 붙였고, 확인하지 못한 부분은 확인하지 못했다고 적었다.

여러 에이전트를 동시에 실행하는 앱은 각 에이전트의 상태(작업 중, 사용자 응답 대기, 완료)를 알아야 한다. Claude Code와 Codex는 원래 사람이 직접 실행해서 쓰도록 만들어졌으니 데스크톱 앱은 저마다 상태를 알아낼 방법을 따로 고른다. 이 선택에 따라 앱이 에이전트에 무엇을 덧붙이는지, 앱을 그만 쓴 뒤 Mac에 무엇이 남는지가 정해진다.

Yardlet을 빼면 모두 상용 제품이거나 GitHub 스타가 10,000개 이상인 오픈 소스 프로젝트다.

## 앱이 에이전트 상태를 알아내는 네 가지 방식

**에이전트 자체 설정의 훅(hook).** Claude Code와 Codex는 둘 다 세션의 특정 시점(턴 종료, 권한 요청, 알림 발생 등)에 등록해 둔 명령을 실행하는 기능을 공식 확장 지점으로 문서에 적어 두었다. Claude Code는 전역 `~/.claude/settings.json`, 프로젝트의 `.claude/settings.json` 등 몇 곳에서 훅을 읽고([문서](https://code.claude.com/docs/en/hooks)), Codex는 `~/.codex/hooks.json`이나 `~/.codex/config.toml`의 `[hooks]` 테이블에서 읽고, 실행하기 전에 사용자에게 훅을 검토하고 신뢰할지 묻는다([문서](https://learn.chatgpt.com/docs/hooks)). 여기에 훅을 등록하면 에이전트를 일반 터미널 UI로 실행해도 턴 종료나 권한 요청 시점을 정확히 알 수 있고 훅을 지원하는 에이전트라면 어디에나 쓸 수 있다. 문제는 저장 위치다. 전역 설정에 들어간 훅은 앱이 꺼져 있을 때 일반 터미널로 시작한 세션에서도 매번 실행되고 따로 지우지 않으면 앱을 휴지통에 버린 뒤에도 남는다. Orca와 Paradev(10월까지 Superset)가 이 방식을 쓰는데 두 앱 모두 자기 터미널 밖에서는 훅이 바로 끝나도록 해 두었다.

**단일 프로세스용 훅.** 터미널 앱은 자기가 여는 셸에서 실제 명령보다 `PATH` 앞쪽에 둔 스크립트나 셸 함수로 자체 `claude`, `codex` 래퍼를 끼워 넣을 수 있다. 래퍼는 그 프로세스에만 적용되는 훅을 에이전트에 넘긴다. Claude Code는 `--settings <file>`로 추가 설정을 받고([CLI 레퍼런스](https://code.claude.com/docs/en/cli-reference)), Codex는 `-c`로 설정을 덮어쓴다. cmux가 이 방식을 쓰고 사용자의 설정 파일은 건드리지 않는다. 대신 내가 입력한 명령과 실제로 실행되는 명령이 조금 달라진다. 지난 5월 cmux 릴리스는 나중에 버튼 하나로 우회(bypass) 모드로 바꿀 수 있도록 모든 `claude` 실행에 `--allow-dangerously-skip-permissions`를 붙였다. 이 플래그 자체로 우회 모드가 켜지지는 않지만(Yardlet도 이 플래그를 넘긴다. 아래 Yardlet 항목 참고), [수정 PR](https://github.com/manaflow-ai/cmux/pull/3564)에 따르면 터미널 UI에서는 평범한 `claude` 실행이 Claude Code의 위험 모드 경로로 빠지는 문제가 생겼다. 릴리스 약 한 시간 뒤 [사용자가 제보](https://github.com/manaflow-ai/cmux/issues/3547)했고 메인테이너가 그날 바로 뺐다.

**터미널 시그널.** Claude Code 2.1.295에서 작업 중, 사용자 대기, 완료 상태를 터미널에 알리는 이스케이프 시퀀스(OSC 7501)인 Program Status Protocol이 [추가](https://github.com/anthropics/claude-code/blob/6e1e44f6433bfa17d198e932bff53373aa229eea/CHANGELOG.md#L1547-L1550)되었고, Codex도 10월에 병합된 변경부터 이 시그널을 [보낸다](https://github.com/openai/codex/pull/52725). 이 시그널을 읽는 터미널 앱은 어디에도 아무것도 설치할 필요가 없다. Herdr 앱은 이 방식만 쓰고 cmux와 Orca는 훅과 함께 이 시그널도 읽는다([cmux](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Sources/Workspace+ProgramStatus.swift#L8-L25), [Orca](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L1-L14)). 다만 최신 버전 에이전트에서만 되고 훅보다 담긴 정보가 적다. Claude Code는 상태와 짧은 한 줄(예: 승인 요청 내용)을 보내고, Codex는 현재 상태 값만 보낸다([Orca 메모](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/agent-hooks/README.md#L40-L50)).

**에이전트 자체 프로토콜.** Claude Code는 JSON 이벤트를 주고받는 프로세스(`-p --input-format stream-json --output-format stream-json`)로 실행할 수 있고, Claude Agent SDK도 이 방식을 쓴다. Codex에는 VS Code 확장이 쓰는 JSON-RPC 기반 [App Server](https://learn.chatgpt.com/docs/app-server)가 있다. 다른 에이전트 상당수는 [Agent Client Protocol](https://agentclientprotocol.com)을 지원한다. 이 방식으로 에이전트를 돌리는 앱은 턴, 도구 호출, 승인 요청을 구조화된 데이터로 받으니 훅도 래퍼도 필요 없다. T3 Code, Paseo, Vibe Kanban, Yardlet이 이 방식을 쓰고, Orca와 Paradev도 채팅 화면에서는 이 방식을 쓴다. 대신 앱이 할 일이 늘어난다. 에이전트의 터미널 UI를 그대로 보여 줄 수 없으니 대화를 직접 그려야 하고, 이런 프로토콜이 있는 에이전트만 지원할 수 있으며, 프로토콜이 아직 열어 주지 않은 기능은 기다려야 한다.

## 그 밖에 따라오는 것들

에이전트 상태를 알아내는 것으로 끝나지 않는다. 어떤 앱은 에이전트가 자기가 앱 안에서 돈다는 것을 알도록, 풀 리퀘스트 연결 방법이나 다른 에이전트에 일을 넘기는 방법 같은 문구를 시스템 프롬프트에 덧붙인다. 잘 동작하기는 하지만, 그러면 내가 대화하는 에이전트가 공식 앱의 에이전트와 완전히 같지는 않다. 어떤 앱은 에이전트 전역 스킬 폴더에 스킬을 설치하고, 어떤 앱은 에이전트 설정에 자기 작업 폴더를 신뢰(trusted) 목록으로 등록한다.

## 11월 13일 기준 아홉 개 앱 비교

아래 표는 Claude Code와 Codex 기준이며, 대부분 다른 에이전트도 함께 지원한다.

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

[^1]: 첫 실행 대기 상태 메모리. MacBook Pro(M1 Pro, 16 GB) 한 대에서 진행한 [11월 9~10일 측정 글](/blog/agent-apps-memory-cpu.html)의 수치이며 당시 버전은 cmux 0.65.2, Herdr 0.1.14, Orca 1.4.254, Superset 2.0.6, Paseo 0.15.3, T3 Code 0.1.7, Yardlet 0.11.10이었다. Conductor와 Superset은 로그인 화면에서 측정됐다. 자세한 설명은 아래에 있다.
[^2]: cmux 터미널에서 `claude`는 셸 함수, `codex`는 `PATH` 앞단의 심(shim)이다([함수](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/shell-integration/cmux-zsh-integration.zsh#L558-L596), [심](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Packages/macOS/CmuxTerminal/Sources/CmuxTerminal/Spawn/TerminalSurfaceAgentCommandShimDefinition.swift#L20-L29)). Claude 래퍼는 `~/.cmuxterm/claude-settings/` 아래 설정 파일을 써서 `--settings`로 넘기고([폴더](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L1218-L1234), [실행](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2434-L2448)), Codex 래퍼는 `-c`로 각 훅을 넘기며 Codex의 훅 검토 단계를 건너뛰는 `--dangerously-bypass-hook-trust`를 함께 붙인다(명령 승인을 건너뛰는 옵션은 아니다, [소스](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+CodexFireAndForgetHooks.swift#L169-L220)). cmux 밖에서는 래퍼가 원래 명령을 그대로 통과시킨다.
[^3]: 직접 실행한 경우에만 `cmux hooks codex install`이 `~/.codex/hooks.json`을 쓰고 `config.toml`에서 훅을 켠다([소스](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+AgentHookCatalog.swift#L7-L27)). 또한 `CMUX_COMPUTER_USE_MCP_DISABLED=1`을 설정하지 않으면 Claude와 Codex 실행에 cmux의 Computer Use MCP 서버가 붙는다([Claude](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-claude-wrapper#L2394-L2411), [Codex](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/Resources/bin/cmux-codex-wrapper#L360-L382)). Settings › Automation에서 Claude와 Codex 연동을 끌 수 있다.
[^4]: `cmux claude-teams` 명령에서만 짧은 안내 문구를 덧붙인다([소스](https://github.com/manaflow-ai/cmux/blob/12023d89feb5425c766ba05e8d8e4cfc176e3991/CLI/CMUXCLI+ExecutableResolution.swift#L287-L318)).
[^5]: Conductor는 비공개 소스다. 문서에는 `~/.claude`나 `~/.codex`에 쓴다는 언급이 없으며 자체 설정은 `~/.conductor/`에 둔다([설정](https://www.conductor.build/docs/reference/settings/reference)). 자체 번들 Claude Code와 Codex를 포함하고 있으며 사용자 설치본을 대신 쓰게 할 수도 있다([하네스](https://www.conductor.build/docs/reference/harnesses)).
[^6]: "Conductor는 에이전트가 Conductor 안에서 실행 중임을 설명하는 시스템 프롬프트를 주입한다"([FAQ](https://www.conductor.build/docs/faq)). 저장소에서 `prompts.general`로 추가 문구를 넣을 수도 있다.
[^7]: 코어가 "화면 텍스트로 추측하거나 에이전트 브랜드를 인식하지 않는다. 상태를 보고하지 않는 프로그램은 상태가 없다"([herdr-core](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/README.md#L136-L142)). 따라서 Claude Code 2.1.295 이상이 필요하다. 각 터미널에 자체 환경 변수 몇 개를 설정한다([소스](https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/crates/herdr-core/src/api/run.rs#L211-L249)). 별도의 Herdr TUI는 `SessionStart` 훅 하나를 추가하는 선택적 연동을 제공하며 제거 명령도 함께 둔다([문서](https://herdr.dev/docs/integrations/)).
[^8]: `~/.claude/settings.json`과 `~/.codex/hooks.json`에 훅을 쓰고([Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-service.ts#L186-L228), [Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/reconciliation/codex-real-home-hook-install.ts#L129-L190)), 설정된 값이 없으면 Claude `statusLine`을 추가하며([소스](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/statusline-install.ts#L15-L39)), Codex가 훅 검토를 묻지 않도록 `~/.codex/config.toml`에 훅 신뢰 항목을 넣고([소스](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/hooks/installation/codex-hook-local-install.ts#L120-L134)), `~/.claude.json`과 Codex 설정에 워크스페이스 폴더 신뢰 항목을 기록한다([Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/claude-folder-trust-file.ts#L86-L98), [Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/trust/toml/config-toml-project-trust.ts#L17-L30)). 이 훅들은 Orca 밖에서도 호출되지만 즉시 종료한다([스크립트](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/hook-script.ts#L97-L105)). Settings › Agents › Agent status hooks를 끄면 제거된다([문서](https://orca.dev/docs/agents/hooks-memory)).
[^9]: 채팅 화면에서는 Claude Code 자체 시스템 프롬프트를 유지하고 Codex에도 별도 developer instructions를 보내지 않는다([Claude](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/claude/structured/launch/claude-structured-launch-resolution.ts#L79-L87), [Codex](https://github.com/stablyai/orca/blob/b0570d90fc9af8c9e7e3566c0fb841d0884e2462/src/main/codex/structured/turns/codex-structured-turn-start.ts#L121-L130)).
[^10]: 실행할 때마다 `~/.claude/settings.json`, `~/.codex/hooks.json` 및 지원하는 다른 에이전트 설정 파일에 훅을 쓰고([초기화](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/main/index.ts#L665-L680), [훅](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-claude-codex-opencode.ts#L85-L100)), `~/.claude/skills/superset/`과 `~/.agents/`에 스킬을 설치한다([소스](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/managed-skills.ts#L9-L35)). 각 훅은 Paradev 터미널만 설정하는 `SUPERSET_HOME_DIR`이 없으면 아무것도 하지 않으며([가드](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/agent-wrappers-common.ts#L37-L43)), Settings › Agents의 에이전트별 "Paradev hooks" 스위치로 제거할 수 있다([스위치](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/src/lib/trpc/routers/settings/index.ts#L1296-L1325)). Claude 훅에는 원래 가드가 있었고, [일반 터미널에서 훅이 실행되는 현상을 사용자가 제보한 뒤](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/apps/desktop/plans/done/20260729-1500-agent-hooks-guard-and-per-agent-setting.md#L5-L16) 8월에 스위치와 나머지 에이전트용 가드가 추가됐다. 스킬은 Plugins 화면에 별도 스위치가 있다. `claude`와 `codex` 래퍼는 `~/.paradev/bin`에 있고 자체 셸에서만 `PATH` 맨 앞에 놓인다([소스](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/src/shell-wrappers.ts#L135-L322)).
[^11]: 덧붙인 시스템 프롬프트는 찾지 못했다. Paradev 터미널 안에서 Claude 훅 하나가 세션의 첫 Artifact 발행을 막고 대신 Paradev Page를 제안한다([소스](https://github.com/ParadevAI/Paradev/blob/1282cb770925461f0d1b9ae86dc2a50690f6a6f8/packages/agent-setup/templates/artifact-guard.template.sh#L6-L38)).
[^12]: 온보딩이 모든 항목을 켠 상태로 시작하며 Continue를 누르면 Paseo 스킬을 `~/.claude/skills`와 `~/.agents/skills`에 복사한다([온보딩](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/app/src/onboarding/internal/orchestration-setup.ts#L33-L43), [경로](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/orchestration-skills/internal/paths.ts#L17-L24)). 터미널 에이전트용 훅은 기본값이 꺼짐이고 앱 밖에서는 동작하지 않으며 끄면 제거된다([기본값](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L681), [가드](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/agent-hook-installer.ts#L136-L142), [제거](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/terminal/agent-hooks/terminal-agent-hook-setting.ts#L15-L41)).
[^13]: 자체 프롬프트 설정은 기본값이 비어 있고([소스](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/config.ts#L522-L524)), 음성 모드를 켜면 안내 블록을 추가한다. 온보딩 기본값을 유지하면 세션마다 자체 MCP 서버도 연결한다([소스](https://github.com/getpaseo/paseo/blob/065c487a908171d83ce6ff48c623aea2107b9cad/packages/server/src/server/agent/runtime-mcp-config.ts#L29-L58)).
[^14]: 모든 설정이 세션 단위로 전달된다. Claude는 SDK 옵션, Codex는 스레드 config를 사용한다([Claude](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2043-L2111), [Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L1416-L1474)).
[^15]: Claude 세션에 런타임 안내와 풀 리퀘스트 규칙이 들어가며, 일반 사용처럼 T3 MCP 서버가 붙으면 위임 규칙도 함께 들어간다([소스](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts#L2092-L2106), [문구](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/runtimeInstructions.ts#L2-L4)). Codex는 매 턴 컨텍스트로 같은 내용을 받고, ACP 에이전트 프롬프트는 `<t3_code_instructions>`로 감싼다([Codex](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts#L813-L826), [ACP](https://github.com/pingdotgg/t3code/blob/4fd40e1a16e3800418b8f6a32932b68179098c8d/packages/provider-core/src/server/orchestrationInstructions.ts#L76-L105)). 이를 끄는 설정은 찾지 못했다.
[^16]: 훅은 프로세스 내부 콜백으로 처리한다([소스](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L209-L259)). 다만 MCP 설정 페이지를 저장하면 `~/.claude.json`이나 `~/.codex/config.toml`을 다시 쓴다([소스](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/server/src/routes/config.rs#L327-L398)). 사용자가 설치한 CLI 대신 `npx`로 고정 버전을 실행한다([Claude](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/claude.rs#L149-L197), [Codex](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/executors/src/executors/codex.rs#L446-L459)). 개발사는 [4월에 운영을 종료](https://www.vibekanban.com/blog/shutdown)했고 현재 커뮤니티가 유지보수한다.
[^17]: 기본값이 켜짐인 설정이 턴 종료 후 미커밋 변경이 남으면 커밋 알림을 보내고, 다른 설정은 PR을 열 때 설명 작성을 요청한다([문구](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/mod.rs#L9-L23), [기본값](https://github.com/BloopAI/vibe-kanban/blob/5f06193ef687556461589a0df89e76b111437768/crates/services/src/services/config/versions/v8.rs#L56-L63)).
[^18]: Claude Code와 Codex가 모델에 전달하는 약 900자의 지침과 도구 설명, 그리고 기본값이 비어 있는 사용자 작성 Yardlet 지침. 다음 섹션에서 자세히 다룬다.

앱이 붙이는 MCP 서버도 도구 설명을, 때로는 지침 문구까지 모델 앞에 놓는다. cmux의 Computer Use 서버, T3 Code 서버, 온보딩 기본값을 그대로 둔 Paseo 서버, 그리고 Yardlet 서버가 그렇다.

코드 링크는 표에 적은 릴리스를 가리키고 T3 Code·Paseo·Vibe Kanban은 11월 12일 `main` 기준이다. 인용한 기본값, 실행 플래그, 프롬프트 문구가 그 릴리스와 같은지 확인했다.

전역 설정에 훅을 쓰는 앱들도 이제는 되돌릴 방법을 갖췄다. Paradev는 사용자 제보 뒤 스위치와 빠져 있던 가드를 더했고 Orca는 스위치를 끄면 훅을 지우며, Paseo의 터미널 훅은 사용자가 켜기 전까지 꺼져 있다. cmux를 보면 훅을 굳이 전역 설정에 쓰지 않아도 된다.

## Yardlet의 경우

Yardlet은 Claude Code를 `--print --input-format stream-json --output-format stream-json`으로, Codex를 `app-server --stdio`로 실행한다. OpenCode, Antigravity, Kimi Code, Grok Build, Hermes는 ACP로 연결한다([Claude](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177), [Codex](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProcessTransport.swift#L86)). 훅을 등록하지 않고 `~/.claude`, `~/.claude.json`, `~/.codex` 어디에도 아무것도 쓰지 않는다. 터미널 패널은 환경 변수 네 개(`TERM`, `COLORTERM`, 그리고 `PAGER`와 `GIT_PAGER`로 `cat`)만 설정해 로그인 셸을 띄우고, 에이전트 명령 앞에 래퍼를 두지 않는다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Runtime/ShellLaunchEnvironment.swift#L20-L28)).

Yardlet이 세션에 덧붙이는 것은 이렇다.

- **자체 MCP 서버.** Yardlet이 시작하는 Codex, Claude Code, ACP 세션은 모두 세션별 옵션으로 `yardlet-mcp`를 받는다([이전 글 참고](/blog/mcp-server-without-settings.html)). 그래서 에이전트는 브라우저와 작업 도구 사용법을 담은 약 900자의 서버 지침([문구](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/YardletAgentTools/AgentToolCatalog.swift#L84-L100)), 자체 도구 최대 46개(그중 21개는 브라우저용)의 설명([목록](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L319-L334)), 그리고 로그인해 둔 커넥터의 도구들을 받는다.
- **도구 끄기.** Settings › General › Agent browser tools를 끄면 이후 시작하는 세션에서 브라우저 도구(20개, 저장된 비밀번호가 있으면 21개)가 빠지고([설정](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/YardletSettings.swift#L316-L319)), Share the terminal with agents를 끄면 1개가 더 빠진다. 커넥터는 작업마다 끌 수 있다. 나머지 24개 도구와 지침 문구는 남는다. 서버 자체 없이 세션을 시작하는 스위치는 아직 없다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolBroker.swift#L151-L152)).
- **Claude Code 실행 옵션.** Yardlet의 작업·세션·설정 도구는 Claude Code가 매번 묻지 않도록 `--allowedTools`로 미리 허용한다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L35-L39)). Yardlet 커넥터는 모든 계정이 함께 쓰므로, 설정에서 따로 켜지 않으면 claude.ai 계정의 커넥터는 끈다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L172-L178)). Yardlet 커넥터와 주소가 같은 사용자 MCP 서버가 있으면 `--settings`로 그 프로세스에서만 뺀다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/AgentToolInjection.swift#L58-L62)).
- **권한 모드.** Codex 스레드마다 권한 모드를 지정하며(따로 고르지 않으면 Ask for approval), `config.toml` 기본값은 Custom을 선택했을 때만 적용된다([스레드](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Codex/CodexProtocol.swift#L74-L89), [값](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/CodexCapabilities.swift#L108-L150)). Claude Code에는 나중에 세션을 Bypass로 바꿀 수 있도록 `--allow-dangerously-skip-permissions`를 넘기지만 세션은 Claude Code 기본 모드로 시작한다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Adapters/Claude/ClaudeProcessTransport.swift#L165-L177)).
- **Yardlet 지침.** 사용자가 설정에 직접 적은 문구는 세션 하나에 추가 지침을 넣을 수 있는 에이전트(Claude Code, Codex, Grok Build, Pi, Antigravity)에 전달되어, Claude Code 시스템 프롬프트 끝이나 Codex developer instructions로 들어간다. 사용자가 쓰지 않으면 비어 있고, Yardlet이 자기 문구를 끼워 넣지 않는다([소스](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/AgentTools/YardletInstructions.swift#L181-L184)). 예외는 기본으로 꺼져 있는 일일 라우팅 평가 기능 하나다. 이 기능을 켜면 어떤 작업에 어느 에이전트와 모델을 쓸지에 관한 짧은 메모가 붙는다([기본값](https://github.com/zzunkie/yardlet/blob/e4c1fbee798bba778bbdcf86fa27fc106993348b/Sources/NativeHarnessClient/Domain/RoutingEvaluation.swift#L120)).

프로토콜 방식에도 대가가 있다. Cursor Agent, Pi, Muse Code는 세션 단위로 MCP 서버를 넘길 방법이 없어서 Yardlet 도구 없이 실행된다. 그리고 Yardlet은 Claude Code나 Codex의 터미널 UI가 아니라 직접 그린 대화 화면을 보여 준다.

## 대기 메모리

표의 마지막 열은 11월 9~10일 MacBook Pro(M1 Pro, 16 GB, macOS 15.6.1) 한 대에서 측정해 [11월 11일에 올린 글](/blog/agent-apps-memory-cpu.html)의 수치다. 각 앱을 빈 홈 폴더에서 처음 열고 1분 기다린 뒤 2분 동안 측정했다. 활성 상태 보기에 나오는 값과 같은 `phys_footprint`를, macOS가 그 앱 몫으로 잡는 모든 프로세스에 대해 더했다. 에이전트 CLI는 대역 스크립트라서 합계에서 뺐고, Yardlet이 켜질 때 띄우는 Codex App Server도 여기에 들어간다. Conductor와 Superset(현 Paradev)은 로그인 화면에서 측정했고 cmux는 첫 실행 환영 영상을 재생하는 중이었다(두 번째 실행에서는 168 MiB). Vibe Kanban은 그때 측정하지 않았다.

10개 작업이 동시에 스트리밍할 때는 Yardlet 214 MiB, T3 Code 867 MiB, Paseo 987 MiB였고 나머지 앱은 부하 테스트를 돌리지 않았다. 회차별 데이터, Yardlet이 뒤처진 부분, 수치만으로는 안 보이는 맥락은 그 글에 모두 있다.

## 내 Mac에서 직접 확인하기

이 앱들 가운데 몇 가지를 써 봤다면 아래 명령으로 무엇이 남아 있는지 볼 수 있다.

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

앱이 등록한 훅은 대개 자기 터미널에서만 설정되는 환경 변수를 확인하므로, 항목이 보인다고 해서 다른 세션에서 무언가를 실행한다는 뜻은 아니다. 지우고 싶다면 스위치가 있는 앱은 앱 설정에서 스위치를 끄는 편이 안전하다.

## 이 글이 다루지 못한 것

메모리 측정 글에서 직접 실행해 본 부분을 빼면 이 글은 코드와 문서를 읽어 확인한 내용이다. Conductor의 코드는 볼 수 없었다. 앱을 지웠을 때 이 파일들이 어떻게 되는지는 어느 앱도 문서에 적어 두지 않아서 표에서 뺐다. 여기 나온 앱들은 모두 며칠마다 새 버전이 나온다. 틀렸거나 달라진 내용이 있으면 [이슈를 열어 알려 달라](https://github.com/zzunkie/yardlet/issues). 날짜를 붙여 바로 고치겠다.
