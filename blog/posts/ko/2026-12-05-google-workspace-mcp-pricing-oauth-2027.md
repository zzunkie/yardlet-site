---
title: "Google Workspace MCP 실전 정리: 요금제, Personal Mode OAuth, 무상태 승인(Elicitation), 2027년 AI 약관"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, Google Workspace MCP 요금제, Personal Mode OAuth, is_agentic, Workspace AI Tools Addendum 2027, Form Elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "Google 공식 Workspace MCP 서버 9종 GA 이후 1차 출처로 정리한 실전 가이드. 무료 하루 5,000단위가 Gmail 검색 500번인 이유, Scaled Tier 과금과 CASA, Personal Mode OAuth 제약, 무상태 Form Elicitation 함정, 2027년 2월 AI 약관까지."
---

2026년 11월 24일 Google이 공식 Google Workspace MCP 서버 9종과 공식 CLI(`gwscli`)를 정식 출시(GA)했다. 발표 블로그만 보면 하루 5,000건 무료, Personal Mode 1페이지 설정, OAuth 검증 간소화까지 깔끔해 보인다.

하지만 로컬 데스크톱 에이전트 앱을 공식 MCP로 전환하고 팀 단위 에이전트 연동 구조까지 함께 뜯어보면서 1차 공식 문서(`workspace.google.com/terms/ai-tools/`, `quota-pricing`, `gmail/api/guides/quotas`)와 실시간 `/mcp/v1` 응답을 대조해 보니, 구현 전에 모르면 아키텍처를 통째로 다시 짜야 하는 제약 여섯 가지가 숨어 있었다.

```diagram gws-mcp-tracks
공용 External OAuth 앱:
  is_agentic 클라이언트 -> Standard Tier (일 5,000단위 = 전 세계 Gmail 검색 500회) -> Scaled Tier (MCP 무료 0건, 검색 1천 회당 $5 + 매년 CASA)

계정별 Personal Mode + 인간 UI 분리:
  인간 UI (Standard ID, Calendar REST / IMAP) -> 계정별 Personal Mode (is_agentic=true, 계정당 일 5,000단위 무료) -> 무상태 /mcp/v1 + Form Elicitation (연 $0, CASA 면제)
```

## 공식 GA MCP 서버 9종과 개인 `@gmail.com` 지원 범위

2026년 11월 28일 기준 모든 공식 GA 엔드포인트에 직접 `POST /mcp/v1`(`tools/list`)과 `/.well-known/oauth-protected-resource/mcp/v1`을 호출해 확인한 현황이다.

| 서비스 | 공식 엔드포인트 | `/mcp/v1` 도구 수 | `/mcp/v1self` 도구 수 | 개인 `@gmail.com` 지원 |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | 지원 |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | 지원 |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | 지원 |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | 지원 |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | 지원 |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | 지원 |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | 읽기만 가능 (쓰기 4종은 유료 Workspace 필수) |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | 지원 |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | 미제공 | 프로필·개인 연락처 (`search_directory_people`만 Workspace 필수) |

초반에 시간을 아껴 주는 세 가지 확인 사실이 있다.

- **People 호스트 이름이 규칙과 다르다.** `peoplemcp.googleapis.com`은 404이며 공식 주소는 `people.googleapis.com/mcp/v1`이다.
- **아직 Developer Preview인 서버는 둘뿐이다.** Classroom(`classroommcp.googleapis.com`)과 통합 검색(`workspacemcp.googleapis.com`)만 Preview 가입이 필요하다.
- **일반 `@gmail.com` 개인 계정도 거의 전부 동작한다.** 유료 Google Workspace 조직이 없어도 Gmail, Calendar, Drive, Docs, Sheets, Slides, Tasks, 개인 연락처, Chat 읽기를 쓸 수 있다. 유료 Workspace 계정이 필수인 도구는 Chat 쓰기 4종(`send_message`, `mark_as_read`, `mark_as_unread`, `update_notification_settings`)과 조직 디렉터리 검색(`search_directory_people`) 1종뿐이다.

## 요금제와 쿼터의 진짜 숫자: 왜 하루 5,000건이 Gmail 검색 500번인가

Google은 Workspace MCP 사용량을 **Standard Tier**(무료, 결제 카드 불필요)와 **Scaled Tier**(2027년 4월 1일부터 종량 과금) 둘로 나눈다.

표면상 Standard Tier 한도는 **Google Cloud 프로젝트당·제품당 하루 5,000단위(billing units)**다. 여러 사용자가 프로젝트 하나를 공유하는 순간 쿼터 문서의 두 조항 때문에 계산이 완전히 달라진다.

1. **Gmail 검색 호출은 1회당 10단위로 차감된다.** [Gmail API 및 MCP 쿼터 문서](https://developers.google.com/workspace/gmail/api/guides/quotas)에 따르면 `search_threads`와 `list_drafts`는 호출 1번에 10단위를 쓴다. 모든 사용자가 공용 프로젝트 하나를 쓰면 전 세계 합산 **하루 Gmail 검색 500번**에서 앱 전체가 `429 RESOURCE_EXHAUSTED`로 막힌다.
2. **Scaled Tier로 올리면 MCP 무료 허용량이 0건으로 사라진다.** 일반 REST API는 Scaled Tier에서도 수백만~수천만 단위의 일일 무료 허용량이 유지된다(Gmail REST 일 100만~7,000만 단위, Calendar REST 일 100만 단위). 반면 **Gmail·Calendar·Drive MCP 서버는 Scaled Tier로 전환하는 순간 일일 무료 허용량이 0건**이 되어 첫 번째 성공(`2xx`) 요청부터 과금된다(1,000단위당 `$0.10~$0.50`, `search_threads`는 1,000회당 `$5.00`).

유료 구독 SaaS라면 사용자별 호출량을 제한하고 구독료에 원가를 녹일 수 있다. 반면 서버가 없는 무료·오픈소스 데스크톱 앱이 공용 OAuth 프로젝트 하나를 모든 사용자에게 배포하면, Standard에서는 하루 500번 검색 한도에 막히고 Scaled에서는 남의 에이전트 루프 비용이 개발자 카드에 무제한 청구된다.

## OAuth, `is_agentic`, CASA, Personal Mode의 실제 제약

### 동적 클라이언트 등록(RFC 7591 / CIMD) 미지원

`accounts.google.com/.well-known/oauth-authorization-server`에는 `registration_endpoint`와 CIMD 필드가 없다. 모든 클라이언트는 Google Cloud Console에 미리 등록한 OAuth 클라이언트를 써야 한다.

### `is_agentic` 플래그 필수 및 인간 UI 클라이언트 분리 의무

Google Cloud Console OAuth 클라이언트 설정에 **Use this client for an AI-powered agent**(`is_agentic`) 항목이 추가됐다. `Desktop app`(루프백 `127.0.0.1` + PKCE, 기본 offline refresh 토큰)과 `Web application` 모두 지원한다.

- `is_agentic`이 꺼진 일반 클라이언트로 `/mcp/v1`을 호출하면 토큰 발급(`200 OK`)은 성공하는데 MCP 호출만 인증 오류(`invalid token`)로 거절된다.
- 하나의 앱이 모델 개입 없는 인간용 UI(메일함·캘린더 화면의 REST 호출)와 AI 에이전트 워크플로를 함께 쓴다면, Google 정책상 **Standard client ID(인간 UI용)와 Agentic client ID(에이전트·MCP 전용)를 반드시 분리**해야 한다.

### 공식 MCP를 써도 공개 External 앱의 CASA는 면제되지 않는다

GA 블로그의 "OAuth 검증, CASA, 기업 보안 심사를 간소화한다(streamline)"는 문구는 면제 조항이 아니다.

[Google Workspace 사용자 데이터 및 개발자 정책](https://developers.google.com/workspace/workspace-api-user-data-developer-policy)은 적용 대상에 API와 나란히 **MCPs**를 명시한다. 공개 External 앱이 제한 범위(`gmail.modify`, `drive.readonly`)를 요청하는 한 공식 MCP를 써도 OAuth 검증과 **매년 갱신하는 CASA 보안 평가**(AL1 기준 연 `$500~$675+`, 규모가 커져 AL2로 올라가면 수천 달러)가 그대로 남는다. 추가로 프롬프트 인젝션 방어(Google Cloud Model Armor 또는 사용자 위험 수용을 고지한 자체 방어 문서화) 의무가 붙는다.

OAuth 공식 FAQ의 한 줄도 놓치기 쉽다. 심사 중인 앱이 요구사항 미이행 등으로 **거절(rejected)** 되면 미검증 100명 한도로 돌아가는 것이 아니라, **미승인 민감·제한 범위에 대한 OAuth 접근 자체가 중단**된다.

### Personal Mode 1페이지 설정과 `client_user_mismatch` 제약

개인 사용자용으로 Google은 프로젝트 생성·API 및 MCP 활성화·`is_agentic` 체크·Desktop OAuth 발급을 한 화면에서 끝내는 딥링크를 연다.

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Personal Mode는 OAuth 검증, CASA, "확인하지 않은 앱" 경고, 7일 refresh 토큰 만료, 결제 카드 없이 계정당 무료 Standard Tier(제품당 하루 5,000단위)를 쓸 수 있다. 단, 제약이 뚜렷하다. **Personal Mode 클라이언트는 그 프로젝트를 만든 Google 계정 단 1개만 로그인할 수 있다.** 같은 클라이언트에 두 번째 `@gmail.com`이나 회사 계정을 붙이려 하면 Google이 즉시 `error=client_user_mismatch`로 거절한다. 한 번 Personal로 만든 프로젝트는 External·Internal로 바꿀 수 없고, 회사 Workspace 계정은 관리자가 GCP 프로젝트 생성(`resourcemanager.projects.create`)을 막아 두었다면 여전히 조직 Internal 앱이나 관리자 허용이 필요하다.

결국 여러 Google 계정을 지원하는 데스크톱 앱은 전역 OAuth 클라이언트 하나가 아니라 **계정마다 OAuth 클라이언트 ID·Secret을 따로 저장**하도록 설계해야 한다.

## 2027년 Workspace AI Tools Addendum 시행 일정과 데이터 의무

2026년 11월 24일 개정된 [Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/)의 핵심 일정은 세 날짜로 나뉜다.

| 날짜 | 단계 | 실제 영향 |
| --- | --- | --- |
| **2026-11-24** | GA 출시 | 공식 MCP 서버 9종·`gwscli` 정식 출시, Standard Tier(일 5,000단위) 적용. |
| **2027-02-01** | Addendum 발효·기술 집행 시작 | AI 에이전트와 AI 하네스는 반드시 Google MCP 또는 `gwscli`로 Workspace에 접근해야 하며 직접 REST 호출·우회를 금지한다. 에이전트성 직접 REST 호출은 Scaled 프로젝트라도 Standard 한도로 강제 제한된다. |
| **2027-04-01** | 일괄 쿼터·Scaled 과금 시작 | 미전환 프로젝트는 Standard 한도로 복귀(`403`/`429`). Scaled Tier 과금이 시작되며 Gmail·Calendar·Drive MCP의 일일 무료 허용량은 0건이다. |

전송 경로 외에 데이터 아키텍처를 건드리는 조항이 둘 있다.

- **적용 범위(`GWS Service`와 `AI Harness`).** 제1조는 Workspace 서비스(Gmail, Drive, Docs, Sheets, Slides, Calendar, Chat, Tasks, Meet, Keep, Forms)를 다루는 모든 AI 에이전트와 오케스트레이션 계층(AI Harness)을 겨냥한다. Google Analytics와 Google Ads는 Workspace 서비스가 아니라 영향이 없고, 모델이 개입하지 않는 인간용 UI 탭은 별도 Standard client ID로 REST API를 계속 쓸 수 있다.
- **파생 기술 정보 30일 보관 상한과 연결 해제 시 즉시 파기.** 제2조는 활성 상태의 사용자 승인 작업 외 데이터 저장·처리를 금지하고, 상호작용에서 파생된 기술 정보(임베딩, 메모리 인덱스, 조직 그래프 등)의 **30일 초과 보관**과 모델 학습·증류를 금지하며, **사용자가 연결을 끊거나 권한을 철회하는 즉시 데이터와 파생 정보를 파기**할 것을 요구한다.

개발자 입장에서 제2조는 실제로 애매한 회색지대를 남긴다. 사용자 대부분은 Gmail과 Drive가 도구일 뿐 안에 든 메일과 문서는 자기(또는 우리 회사) 소유라고 여기고, 에이전트가 여러 주에 걸쳐 기억하거나 색인해 두길 원한다. 반면 약관 원문은 Workspace를 거쳐 서드파티 AI 도구의 장기 메모리나 RAG 인덱스로 복제되는 구조 자체를 막고 있으며, 회사가 자기 도메인 안에서 Internal 앱으로 돌리는 사내 에이전트의 장기 기억이나 개인 Mac 디스크에 남는 코딩 에이전트 대화 기록에 대한 예외도 명시하지 않는다. Google이 경계를 따로 분명히 하기 전까지는, 앱이 직접 관리하는 캐시·인덱스·토큰에 30일 상한과 연결 해제 시 즉시 삭제를 걸고, 지속적인 백그라운드 동기화 대신 필요할 때 `/mcp/v1`로 실시간 조회(stateless pull)하는 구조가 가장 안전하다.

## `/mcp/v1` 연동에서 직접 부딪힌 프로토콜 함정 네 가지

OAuth와 요금제 구조를 정리한 뒤에도 실제 `/mcp/v1` 와이어 프로토콜을 붙여 보니 네 군데에서 걸렸다.

1. **완전 무상태 `POST` 전용 + `_meta`의 `elicitation.form` 선언 필수.** `/mcp/v1`은 `GET`을 `405`로 거절하고 `Mcp-Session-Id`를 쓰지 않으며, `MCP-Protocol-Version: 2026-07-28` 헤더와 매 `tools/call`의 `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }` 선언이 필수다. 이걸 빼먹으면 외부 메일 발송, 공유 일정 수정, 파일 휴지통 이동처럼 승인이 필요한 호출이 JSON-RPC 오류 `-32021`(`MissingRequiredClientCapability`)로 즉시 막힌다. 폴백 엔드포인트 `/mcp/v1self`는 elicitation을 안 쓰지만 Gmail에서 `send_message`, `reply`, `forward` 등 5개 도구가 아예 빠져 있다. 서버 주도 `input_required` 요청을 정책상 거절하는 멀티유저 플랫폼이라면 바로 이 트레이드오프에 부딪힌다.
2. **이중 승인 카드 충돌과 `DENY_ONCE` 응답 포맷.** `/mcp/v1`이 `resultType: "input_required"`를 돌려주면 Markdown 설명문, `requestState` 토큰, 선택지(`ALLOW_ONCE`, `DENY_ONCE`, 최대 90일 유지되는 `ALLOW_TOOL_ALWAYS`·`ALLOW_AUDIENCE_ALWAYS`·`ALLOW_RESOURCE_ALWAYS`)가 내려온다. 클라이언트가 자체 쓰기 확인 카드를 먼저 띄우면 메일 한 통에 카드가 두 번 뜨고, Google 카드의 90일 허용을 눌러도 다음 호출에서 로컬 카드에 다시 막힌다. 재전송 페이로드도 주의해야 한다. `DENY_ONCE`를 눌렀을 때도 응답 `action`은 `"accept"`이고 실제 값은 `content.approval_choice`에 넣으며, 카드를 닫았을 때만 `"action": "cancel"`을 보낸다. 2차 호출은 `requestState`가 만료되기 전에 1차와 바이트 단위로 같은 `name`·`arguments`를 다시 보내야 한다.
3. **이중 API 활성화와 `403` 50KB 스키마 덤프.** 프로젝트에서 기본 REST API(`gmail.googleapis.com`)와 동반 MCP 서비스(`gmailmcp.googleapis.com`)를 **둘 다** 켜야 한다. 하나라도 꺼져 있으면 `403` 에러 본문에 전체 `{"result":{"tools":[...]}}` 스키마가 통째로 실려 오는 경우가 있어, 그대로 로그나 에이전트 컨텍스트에 넘기면 수십 KB가 오염된다.
4. **영구 삭제 원천 차단과 얇은 Docs·Slides 도구 수.** 서드파티 에이전트의 영구 삭제는 서버에서 원천 차단되고 휴지통 이동은 항상 매 호출 승인만 된다. 기존 REST 기반 에디터 도구를 옮길 때도 도구 수를 먼저 대조해야 한다. `docsmcp`는 2개, `slidesmcp`는 4개 도구만 제공해 기존 REST API 기능과 1대1로 맞지 않는다.

## 앱 유형별 현실적인 선택지

| 앱 유형 | 권장 OAuth·전송 구조 | 핵심 트레이드오프 |
| --- | --- | --- |
| **무료·오픈소스 데스크톱 앱** | 내장 공용 OAuth에서 제한 범위(Gmail·Drive)를 빼고(필요하면 무료·무-CASA인 Calendar REST UI만 유지), 에이전트 도구는 **계정별 Personal Mode 1페이지 링크** + `/mcp/v1` Form Elicitation으로 분리한다. 메일함 UI는 IMAP 앱 비밀번호를 지원한다. | 사용자가 계정당 한 번 1페이지 설정을 거치는 대신, 연 `$0`, CASA 면제, 경고 화면 없음, 계정당 하루 5,000단위 독립 무료 쿼터를 얻는다. |
| **사내 단일 조직용 에이전트** | 회사 GCP 조직 안에 **Internal OAuth 앱 1개**(`is_agentic = true`)를 만들어 사내 계정이 공유한다. | OAuth 검증과 CASA가 면제되지만, 조직 전체 사용량이 제품당 하루 5,000단위를 넘으면 Scaled Tier 결제가 필요하고 제2조의 30일 보관·철회 시 삭제를 지켜야 한다. |
| **유료 멀티테넌트 SaaS** | 공개 External 앱에 Standard(UI)·Agentic(MCP) 클라이언트를 분리하고, 연간 CASA AL1/AL2·프롬프트 인젝션 방어·`/mcp/v1` Form Elicitation UI를 갖춘다. | 고객에게 원클릭 로그인을 제공하는 대신, 연간 CASA 비용과 2027년 4월 1일 이후 Scaled Tier 종량 원가를 구독료에 반영해야 한다. |

Claude Code, Codex, Antigravity, OpenCode 등 여러 코딩 에이전트 CLI를 한 창에서 실행하는 무료 오픈소스(MIT) 네이티브 Mac 앱 [Yardlet](https://yardlet.app/ko/)에서도 첫 번째 구조를 택했다. 내장 캘린더 화면만 무료 Standard REST 클라이언트로 남기고, 에이전트용 Google 6종 도구는 계정별 Personal Mode OAuth와 네이티브 Form Elicitation 승인 카드로 `/mcp/v1`에 직접 연결한다.
