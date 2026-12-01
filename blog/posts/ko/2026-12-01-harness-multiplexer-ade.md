---
title: "\"하네스\"란 무엇인가? 코딩 에이전트 스택의 4개 계층"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "코딩 에이전트 하네스, 하네스란, 하네스 엔지니어링, 에이전트 개발 환경, ADE, 코딩 에이전트 멀티플렉서, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "사람들은 같은 작업 환경의 서로 다른 부분을 가리키며 \"하네스\", \"멀티플렉서\", \"오케스트레이터\", \"ADE\"라고 부른다. 코딩 에이전트 스택을 네 계층으로 나누어 보면 왜 용어가 충돌하는지, Layer 3 우회책이 왜 금방 수명을 다하는지, 그리고 Layer 4가 실제로 맡아야 할 역할이 무엇인지 선명해진다."
---

11월 30일, Theo Browne이 [올린 글](https://x.com/theo/status/2127339634900578580)은 이랬다. "포기했다. T3 Code도 하네스라고 불러도 된다." 코딩 에이전트 주변 용어가 얼마나 뒤섞여 있는지를 한 줄로 보여 주는 말이다. CLI 런타임도 하네스라고 부른다. 스킬, 훅, 프롬프트 규칙 묶음도 하네스라고 부른다. Claude Code와 Codex를 나란히 실행하는 데스크톱 앱은 "하네스를 위한 하네스", 오케스트레이터, 에이전트 멀티플렉서, 컨트롤 서피스, 워크벤치, 또는 ADE(Agentic Development Environment)라고 불린다.

![Theo Browne의 X 포스트: "I give up. You can call T3 Code a harness."](/blog/assets/theo-harness-tweet.png)

단어 하나가 이렇게까지 늘어나는 이유는 현대 코딩 에이전트 환경에 실제로 **네 개의 서로 다른 계층**이 존재하고, 현실에서는 이 계층들이 서로의 영역을 자주 넘나들기 때문이다.

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## 4개 계층 한눈에 보기

| 계층 | 담당 영역 | 예시 |
| --- | --- | --- |
| **Layer 1: 모델(Model)** | 가중치, 추론, 원시 토큰 생성 | Claude, GPT, Gemini, 오픈 웨이트 모델 |
| **Layer 2: 코어 하네스(Core Harness)** | 에이전트 루프: 도구 실행, 파일 편집, 셸 명령, 컨텍스트 압축, 권한 요청, 세션 기록 | 모델사 제공: Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build. 독립형: OpenCode, Pi, Hermes Agent |
| **Layer 3: 서브 하네스(Sub-Harness, 워크플로 오버레이)** | 코어 하네스 바이너리를 교체하지 않고 그 위에 얹는 모든 요소: 규칙, 스킬, 훅, 도메인 맥락, 오케스트레이션 워크플로 | `AGENTS.md`, `CLAUDE.md`, 스킬 팩, 훅, `superpowers`, `oh-my-claudecode`, `oh-my-opencode`, `gstack` |
| **Layer 4: 외부 워크스페이스(Outer Workspace)** | Layer 1~3 바깥에서 여러 세션, 계정, diff, 브라우저, 공유 MCP 커넥터, 원격 기기를 묶어 배치하는 환경 | PTY 멀티플렉서(`tmux`, `cmux`), 프로토콜 연결 워크벤치(`Yardlet`, `T3 Code`), 원격·팀 세션 브리지 |

## Layer 1과 Layer 2: 모델과 코어 하네스

**코어 하네스**는 에이전트 아키텍처 그 자체다. 루프를 돌리고, 도구를 호출하고, 컨텍스트를 압축하고, 권한을 통제하며, 세션을 디스크에 저장함으로써 언어 모델을 코딩 에이전트로 바꾸는 런타임이다.

코어 하네스는 이미 두 갈래로 뚜렷하게 나뉘어 있다.

- **모델사 제공 하네스:** 연구소나 제공사가 모델과 런타임을 함께 출시한다(Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build). 자사 모델에 맞춘 프롬프트 캐싱, 압축, 도구 로딩 개선이 이곳에 가장 먼저 들어간다.
- **독립형 하네스:** API나 기존 로그인으로 모델을 불러오고 하네스 루프를 처음부터 직접 구현한다(OpenCode, Pi, Hermes Agent). 모델을 자유롭게 바꾸거나 루프 코드를 직접 읽고 런타임을 손보고 싶은 개발자들이 선택한다.

둘 다 모델 루프를 직접 쥐고 있으므로 Layer 2에 속한다.

최근 벤치마크를 보면 프론티어 모델 전반에 통하는 단 하나의 "최고의 하네스"는 없다는 사실도 분명해졌다. Google DeepMind의 [MultiVerse 벤치마크](https://arxiv.org/abs/2611.37957)(35개 시뮬레이션 서비스와 809개 도구를 대상으로 모델 12개를 단순 기본 루프 1개와 최종 사용자 하네스 4개(OpenCode, OpenClaw, OpenHands, Hermes)에서 평가)에서 일관되게 우위를 점한 하네스는 없었다. 평균적으로 최종 사용자 하네스들은 단순 모델+도구 루프와 거의 동일한 성능을 보였고, 특정 모델·환경 조합에서는 큰 이득을 주기도 하지만 다른 조합에서는 오히려 성능을 떨어뜨렸다. 강한 모델은 마법 같은 단일 하네스에 의존하지 않으며, 한 모델을 돕는 하네스가 다른 모델에는 해가 될 수 있다.

## Layer 3: 서브 하네스(그리고 서로 다른 네 가지가 여기서 뒤섞이는 이유)

Layer 3은 전체 스택에서 가장 붐비고 빠르게 움직이는 계층이다. Layer 1 모델을 직접 학습하는 사람은 거의 없고, Layer 2 CLI 런타임을 유지하는 팀도 많지 않다. 반면 Layer 3은 대부분 일반 Markdown, 스크립트, 훅으로 이루어져 있어 매주 수많은 개발자가 새 스킬 팩, 리뷰 루프, 멀티 에이전트 구성을 GitHub에 올리며 "내 하네스"라고 부른다.

요즘 사람들이 "하네스 엔지니어링"을 이야기할 때는 대개 Layer 3을 가리킨다. 하지만 Layer 3을 파일 형식으로 분류하면 핵심이 가려진다. **무슨 문제를 풀며 수명이 얼마나 긴가**로 나누어 보는 편이 훨씬 유용하다.

| Layer 3 유형 | 해결하는 문제 | 예시 | 수명 |
| --- | --- | --- | --- |
| **1. 모델·CLI 버전 우회책** | 특정 모델 세대나 CLI 릴리스의 버릇, 버그, 누락 기능을 임시로 보완 | 모델이 일찍 멈추지 않게 막는 훅, 구버전 CLI용 서드파티 메모리·도구 검색 심, 특정 CLI 전용 프롬프트 우회책 | **가장 짧음.** 다음 모델이나 CLI 업데이트에서 수명을 다하는 경우가 많고, 최신 모델에는 오히려 해가 될 수 있음 |
| **2. 기본 성향·취향 보정** | 모델이 똑똑해져도 남아 있는 천편일률적 LLM 습관을 교정 | 문체 및 상투어 제거 스킬, UI 디자인 완성도 규칙, 코드 스타일 및 테스트 기준 | **긺.** 모델이 더 똑똑해져도 평균적인 기본 스타일로 수렴하므로 자기만의 취향은 계속 명시해야 함 |
| **3. 복잡한 워크플로·오케스트레이션** | 여러 단계 작업을 명세, 계획, 테스트, 독립 리뷰, 역할 인계로 분해 | `superpowers`, `gstack`, `oh-my-claudecode`, `oh-my-opencode`, 맞춤형 코디네이터·워커 파이프라인 | **중~장기, 형태는 계속 변함.** 범용 루프는 Layer 2로 흡수되고 팀 고유 리뷰 관문은 남음 |
| **4. 도메인 맥락과 하드 가드레일** | 어떤 모델 가중치에도 들어갈 수 없는 로컬 사실, 저장소 규칙, 안전 경계를 제공 | 저장소 `AGENTS.md`, 회사 맥락, 배포 체크리스트, 위험 명령을 차단하는 결정론적 훅 | **영구적.** 미래의 어떤 모델도 이것 없이는 비공개 코드베이스, 동료, 배포 경계를 알 수 없음 |

Layer 3의 혼란 상당수는 이 네 가지를 한 폴더에 뒤섞어 두기 때문에 생긴다. 일반 지침 파일은 Claude Code, Codex, OpenCode 사이에서 비교적 잘 이동한다. 반면 버전별 우회책, 훅 형식, 플러그인 API는 특정 코어 하네스에 단단히 묶여 있어 Layer 1이나 Layer 2가 바뀌면 빠르게 낡아 버린다.

## Layer 4: 외부 워크스페이스

여러 저장소나 계정에 걸쳐 세션을 여럿 돌리기 시작하면 이를 정리해 줄 바깥 계층이 필요해진다. Layer 4 역시 이미 최소 세 가지 형태로 갈라졌다.

- **PTY 멀티플렉서**(`tmux`, Ghostty 분할 창, `cmux` 같은 에이전트 지향 터미널). 각 하네스가 터미널 창 안에서 돌고, 외부 도구가 출력이나 OSC 이스케이프 시퀀스를 감시해 대기 상태를 파악한다. 어댑터 지연이 없고 각 CLI의 네이티브 TUI를 그대로 쓸 수 있지만, 타입이 지정된 이벤트 대신 터미널 텍스트만 다룰 수 있다.
- **프로토콜 연결 워크벤치**(구조화된 CLI 프로토콜로 직접 연결하는 데스크톱 앱). PTY 화면을 긁는 대신 각 하네스의 기계 프로토콜로 직접 통신한다. [Yardlet](https://github.com/zzunkie/yardlet)을 만들면서 우리는 6개 전송 프로토콜에 걸쳐 내장 하네스 10개를 연결했다. `codex app-server --stdio`(Codex), `stream-json`(Claude Code, Cursor Agent), ACP(OpenCode, Antigravity CLI, Kimi Code, Grok Build, Hermes Agent), MSP(Muse Code), RPC(Pi)다. 구조화된 이벤트 덕분에 네이티브 승인 카드, 휴대폰 승인, 다중 계정 한도 라우팅, 공유 패널이 가능해지지만, 상위 CLI가 바뀔 때마다 어댑터를 유지보수해야 한다.
- **세션 브리지 및 원격 인터페이스.** 완전한 데스크톱 IDE가 되려는 대신 실행 중인 CLI 세션을 휴대폰, 브라우저, 팀 채팅 스트림에 노출한다.

## 계층 사이에서 자라나는 프로토콜들

이 경계들을 이야기하기가 한결 쉬워진 이유 중 하나는 여러 구성 요소가 개별 하네스 밖으로 나와 계층 간 공유 프로토콜이나 관례로 자리 잡고 있기 때문이다.

- **MCP(Model Context Protocol)**는 Layer 2, 3, 4를 가로질러 놓인다. 에디터 생태계의 LSP처럼 더 이상 특정 하네스 하나의 전유물이 아니다. Layer 2 런타임은 이를 기본 지원하고, Layer 3 워크플로는 도구를 호출하며, Layer 4 워크스페이스는 공유 MCP 서버를 모든 CLI에 일괄 연결할 수 있다.
- **ACP(Agent Client Protocol)**는 Layer 2와 Layer 4 사이의 경계를 겨냥한다. Yardlet에 연결한 하네스 10개 중 5개(OpenCode, Antigravity CLI, Kimi Code, Grok Build, Hermes Agent)가 이미 ACP로 통신하며, 나머지는 각자 프로토콜(`app-server`, `stream-json`, MSP, RPC)을 쓴다. ACP가 성숙할수록 Layer 4에서 여러 하네스를 지원하는 어댑터 비용은 줄어든다.
- **`AGENTS.md`와 `SKILL.md`**는 통신 프로토콜은 아니지만, 저장소 지침과 재사용 스킬을 CLI마다 새로 쓰지 않고 옮길 수 있게 해 준다는 점에서 Layer 3 안에서 비슷한 역할을 한다.

이런 계층 간 표준이 자리 잡을수록 나머지를 갈아엎지 않고 한 계층만 교체하기가 훨씬 쉬워진다.

## 현실에서 계층이 흐려지고 충돌하는 이유

도표로 그리면 깔끔해 보이지만 실제 도구들은 수시로 이 경계를 넘나든다. 용어가 계속 흐려지는 가장 큰 이유도 이 겹침에 있다.

**Layer 2와 Layer 3은 끊임없이 서로를 당긴다.** Layer 3 플러그인이나 프롬프트 우회책으로 시작한 패턴(메모리 파일, 스킬 로딩, 서브에이전트 위임, 도구 검색, 라이프사이클 훅)은 곧잘 Layer 2 CLI의 내장 기능으로 흡수된다. 동시에 무거운 Layer 3 플러그인들은 훅과 주입 지침으로 Layer 2의 기본 루프를 덮어쓰기 때문에, CLI의 작은 업데이트 하나에도 하룻밤 사이 Layer 3 구성이 깨질 수 있다.

**Layer 4 도구들도 자주 Layer 2와 Layer 3 아래로 손을 뻗는다.** 세션 상태를 추적하거나 알림을 띄우거나 자체 워크플로 방식을 끼워 넣으려고 많은 외부 워크스페이스가 `~/.claude/settings.json`에 훅을 쓰고, 하네스 설정 폴더에 전역 스킬 파일을 넣으며, 공용 MCP 설정 파일을 수정한다. Layer 4 앱이 사용자의 Layer 2·Layer 3 파일을 고치기 시작하면 서브 하네스처럼 행동하게 되어 기존 규칙과 충돌하고, 다른 도구로 옮겨 갈 때 흔적을 남긴다.

## Layer 4가 실제로 맡아야 할 역할(그리고 그것이 Yardlet을 만든 방식)

내 개인 작업과 회사 업무에서도 나는 Layer 2와 Layer 3을 수시로 바꾸며 실험한다. 작업에 따라 다른 모델과 하네스를 쓰고, 오래된 버전 우회책은 지우며, 저장소 규칙은 매주 진화한다.

Layer 1, 2, 3이 계속 움직이기 때문에, Layer 4가 모든 사람을 하나의 무겁고 강한 주장을 담은 ADE에 가두려 해서는 안 된다고 생각한다. 어차피 Layer 2 위의 워크플로는 사람마다 크게 갈린다. `tmux`만으로 만족하는 개발자도 있고, 작은 독립 도구 몇 개를 조합하는 편을 좋아하는 사람도 있으며, 코딩 에이전트로 개인용 소프트웨어를 저렴하게 만들 수 있게 되면서 자기만의 외부 환경을 직접 짜는 사람도 많아질 것이다.

Layer 4에서 진짜 중요한 것은 **Layer 1, 2, 3을 자유롭게 교체할 수 있게 놔두면서도 그 주변에서 실질적인 일상 편의를 제공하는 가볍고 비침투적인 계층으로 남는 일**이다. 실제로는 실행 시점에만 임시 프로세스별 설정과 MCP 서버(`--mcp-config`, 스레드 `config`, ACP `mcpServers`)를 넘기고, `~/.claude`나 `~/.codex`에는 절대 쓰지 않으며, 편의 기능(구조화된 승인 카드, 다중 계정 한도 라우팅, 공유 diff·브라우저·시뮬레이터 패널, 휴대폰 원격 접근)을 각 CLI의 파일 바깥에 깔끔히 두는 것을 뜻한다. 다음 달에 터미널 멀티플렉서나 다른 도구가 더 잘 맞는다면, Layer 4를 지웠을 때 Layer 2 런타임과 Layer 3 규칙은 아무 손상 없이 그대로 남아 있어야 한다.

바로 이 원칙이 내가 macOS에서 매일 쓰려고 만든 오픈 소스 Swift·AppKit 워크벤치 [Yardlet](https://github.com/zzunkie/yardlet)(MIT 라이선스, 개요는 [yardlet.app](https://yardlet.app))을 빚었다. 하나의 ADE가 모든 사람에게 맞으리라고 가정하지 않는다. Layer 1, 2, 3을 방해하지 않고 가볍게 머물도록 만들었기에, 여섯 개 CLI 전송 프로토콜의 어댑터를 처음부터 직접 짜지 않고 프로토콜 수준의 편의만 얻고 싶은 사람이라면 여기서 가볍게 시작하고 언제든 깔끔하게 떠날 수 있다.
