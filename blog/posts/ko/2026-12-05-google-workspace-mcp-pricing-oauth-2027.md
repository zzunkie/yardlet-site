---
title: "Google Workspace MCP 실전 정리: 요금제, Personal Mode OAuth, 무상태 승인(Elicitation), 2027년 AI 약관"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, Google Workspace MCP 요금제, Personal Mode OAuth, is_agentic, Workspace AI Tools Addendum 2027, Form Elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "Google 공식 Workspace MCP 서버 9종을 직접 호출하고 약관·요금 문서를 대조했습니다. 무료 하루 5,000단위로는 Gmail 검색을 500번까지만 할 수 있고, Scaled Tier에서는 MCP 무료 허용량이 0건입니다. CASA와 Personal Mode의 제약, 무상태 Form Elicitation, 2027년 2월 발효되는 AI 약관도 함께 정리했습니다."
---

2026년 11월 24일 Google이 공식 Google Workspace MCP 서버 9종과 CLI(`gwscli`)를 정식 출시(GA)했습니다. 로컬 데스크톱 에이전트 앱을 공식 MCP로 옮기고 팀 단위 연동 구조까지 검토하면서 1차 공식 문서(`workspace.google.com/terms/ai-tools/`, `quota-pricing`, `gmail/api/guides/quotas`)와 실제 `/mcp/v1` 응답을 대조했습니다. 무료 로컬 앱이나 멀티유저 에이전트 제품이라면 구현 전에 확인해야 할 제약이 여럿 있었습니다.

```diagram gws-mcp-tracks
공용 External OAuth 앱:
  is_agentic 클라이언트 -> Standard Tier (일 5,000단위 = 전 세계 Gmail 검색 500회) -> Scaled Tier (MCP 무료 0건, 검색 1천 회당 $5 + 매년 CASA)

계정별 Personal Mode + 인간 UI 분리:
  인간 UI (Standard ID, Calendar REST / IMAP) -> 계정별 Personal Mode (is_agentic=true, 계정당 일 5,000단위 무료) -> 무상태 /mcp/v1 + Form Elicitation (연 $0, CASA 면제)
```

## 공식 GA MCP 서버 9종과 개인 `@gmail.com` 지원 범위

2026년 11월 28일 모든 공식 GA 엔드포인트에 직접 `POST /mcp/v1`(`tools/list`)과 `/.well-known/oauth-protected-resource/mcp/v1`을 호출해 확인한 결과입니다.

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

직접 호출해 보니 문서만 봐서는 놓치기 쉬운 예외도 있었습니다. People은 호스트 이름 패턴이 다른 서버와 달라 `peoplemcp.googleapis.com`으로 보내면 404가 뜹니다. 실제 주소는 `people.googleapis.com/mcp/v1`입니다. Classroom(`classroommcp.googleapis.com`)과 통합 검색(`workspacemcp.googleapis.com`)은 아직 Developer Preview 단계라 별도 가입이 필요합니다.

일반 `@gmail.com` 개인 계정으로도 대부분의 기능을 쓸 수 있습니다. 유료 Google Workspace 조직 없이 Gmail, Calendar, Drive, Docs, Sheets, Slides, Tasks, 개인 연락처, Chat 읽기가 모두 동작합니다. 유료 Workspace 계정이 필요한 도구는 Chat 쓰기 4종(`send_message`, `mark_as_read`, `mark_as_unread`, `update_notification_settings`)과 조직 디렉터리 검색(`search_directory_people`) 1종뿐입니다.

## 하루 5,000단위로 Gmail 검색은 500번

Google은 Workspace MCP 사용량을 결제 카드가 필요 없는 **Standard Tier**(무료)와 2027년 4월 1일부터 종량 과금을 시작하는 **Scaled Tier**로 나눕니다.

Standard Tier 기본 한도는 **Google Cloud 프로젝트당·제품당 하루 5,000단위(billing units)**입니다. 혼자 쓰기에는 넉넉해 보이지만, 여러 사용자가 OAuth 프로젝트 하나를 나눠 쓰면 사정이 달라집니다.

[Gmail API 및 MCP 쿼터 문서](https://developers.google.com/workspace/gmail/api/guides/quotas)를 보면 `search_threads`와 `list_drafts`는 한 번 호출할 때마다 **10단위**씩 차감됩니다. 모든 사용자가 공용 프로젝트 하나를 쓰면 전 세계 사용자를 합쳐 **하루 Gmail 검색 500번** 만에 앱 전체가 `429 RESOURCE_EXHAUSTED`에 걸립니다.

Scaled Tier로 올려도 문제는 풀리지 않습니다. 일반 REST API는 Scaled Tier에서도 큰 무료 구간이 유지됩니다(Gmail REST 일 100만~7,000만 단위, Calendar REST 일 100만 단위). 반면 **Gmail·Calendar·Drive MCP 서버는 Scaled Tier로 넘어가는 순간 일일 무료 허용량이 0건**이 됩니다. 첫 번째 성공(`2xx`) 요청부터 바로 요금이 과금됩니다(1,000단위당 `$0.10~$0.50`, `search_threads`는 1,000회당 `$5.00`).

유료 구독 SaaS라면 테넌트별 호출량을 제한하고 구독료에 원가를 반영할 수 있습니다. 무료·오픈소스 로컬 데스크톱 앱이 공용 OAuth 프로젝트 하나를 내장해 배포하면 사정이 다릅니다. Standard에서는 하루 500번 검색 한도에 금방 걸리고, Scaled에서는 다른 사람의 에이전트 루프 비용이 개발자 카드에 그대로 청구됩니다.

## OAuth, `is_agentic`, CASA, Personal Mode의 제약

### 동적 클라이언트 등록(RFC 7591 / CIMD) 미지원

`accounts.google.com/.well-known/oauth-authorization-server`에는 `registration_endpoint`도 CIMD 필드도 없습니다. 모든 클라이언트는 Google Cloud Console에 미리 등록한 OAuth 클라이언트를 써야 합니다.

### `is_agentic` 플래그 필수, 일반 UI 클라이언트는 분리

Google Cloud Console OAuth 클라이언트 설정에 **Use this client for an AI-powered agent**(`is_agentic`) 체크박스가 생겼습니다. `Desktop app`(루프백 `127.0.0.1` + PKCE, 기본 offline refresh 토큰)과 `Web application` 모두 지원합니다.

`is_agentic`이 꺼진 일반 클라이언트로 `/mcp/v1`을 호출하면 토큰 교환(`200 OK`)까지는 통과하고, 정작 MCP 호출 단계에서 인증 오류(`invalid token`)가 납니다. 앱 하나에 모델이 개입하지 않는 일반 UI(메일함·캘린더 화면의 REST 호출)와 AI 에이전트 기능이 함께 들어 있다면 클라이언트를 나눠야 합니다. Google 정책상 사람이 쓰는 UI용 **Standard client ID**와 에이전트·MCP 전용 **Agentic client ID**를 따로 두어야 합니다.

### 공식 MCP를 써도 공개 External 앱의 CASA는 남는다

출시 블로그에는 "OAuth 검증, CASA, 기업 보안 심사를 간소화한다(streamline)"고 적혀 있지만, 면제해 준다는 뜻은 아닙니다.

[Google Workspace 사용자 데이터 및 개발자 정책](https://developers.google.com/workspace/workspace-api-user-data-developer-policy)의 적용 대상에는 API와 나란히 **MCPs**가 적혀 있습니다. 공개 External 앱이 제한 범위(`gmail.modify`, `drive.readonly`)를 요청하면 공식 MCP를 써도 OAuth 검증과 **매년 갱신하는 CASA 보안 평가**를 받아야 합니다. CASA 비용은 AL1 기준 연 `$500~$675+`이고, 규모가 커져 AL2로 올라가면 수천 달러입니다. Google Cloud Model Armor나 자체 방어 문서화(사용자 위험 수용 고지 포함)로 프롬프트 인젝션을 방어할 의무도 있습니다.

OAuth 공식 FAQ의 경고도 주의해야 합니다. 심사 중인 앱이 요구사항 미이행 등으로 **거절(rejected)**되면 미검증 100명 한도로도 운영할 수 없습니다. 미승인 민감·제한 범위에 대한 OAuth 로그인 자체가 차단됩니다.

### Personal Mode 1페이지 설정과 `client_user_mismatch`

Google은 개인 사용자가 프로젝트 생성, API·MCP 활성화, `is_agentic` 체크, Desktop OAuth 발급을 한 화면에서 끝낼 수 있는 딥링크를 열었습니다.

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Personal Mode를 쓰면 계정마다 무료 Standard Tier(제품당 하루 5,000단위)를 받습니다. OAuth 검증, CASA, 결제 카드가 필요 없고 "확인하지 않은 앱" 경고와 7일 refresh 토큰 만료도 없습니다.

대신 **Personal Mode 클라이언트로는 그 프로젝트를 만든 Google 계정 단 1개만 로그인할 수 있습니다.** 같은 클라이언트로 두 번째 `@gmail.com`이나 회사 계정에 로그인하려 하면 Google이 바로 `error=client_user_mismatch`를 돌려줍니다. 한 번 Personal로 만든 프로젝트는 나중에 External이나 Internal로 바꿀 수 없습니다. 회사 Workspace 계정은 관리자가 GCP 프로젝트 생성(`resourcemanager.projects.create`)을 막아 두었다면 여전히 조직 Internal 앱이나 관리자 허용이 필요합니다.

그래서 여러 Google 계정을 연결하는 데스크톱 앱은 **계정마다 OAuth 클라이언트 ID·Secret을 따로 저장**하도록 설계해야 합니다. 전역 OAuth 클라이언트 하나로는 처리할 수 없습니다.

## 2027년 Workspace AI Tools Addendum 일정과 30일 보관 조항

2026년 11월 24일 개정된 [Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/)의 핵심 일정은 다음과 같습니다.

| 날짜 | 단계 | 실제 영향 |
| --- | --- | --- |
| **2026-11-24** | GA 출시 | 공식 MCP 서버 9종·`gwscli` 정식 출시, Standard Tier(일 5,000단위) 적용. |
| **2027-02-01** | Addendum 발효·기술 집행 시작 | AI 에이전트와 AI 하네스는 반드시 Google MCP 또는 `gwscli`로 Workspace에 접근해야 하며 직접 REST 호출·우회는 금지됩니다. 에이전트용 직접 REST 호출은 Scaled 프로젝트라도 Standard 한도로 강제 제한됩니다. |
| **2027-04-01** | 일괄 쿼터·Scaled 과금 시작 | 미전환 프로젝트는 Standard 한도로 복귀합니다(`403`/`429`). Scaled Tier 과금이 시작되며 Gmail·Calendar·Drive MCP의 일일 무료 허용량은 0건입니다. |

제1조는 Workspace 서비스(Gmail, Drive, Docs, Sheets, Slides, Calendar, Chat, Tasks, Meet, Keep, Forms)에 연결하는 모든 AI 에이전트와 오케스트레이션 계층(AI Harness)에 적용됩니다. Google Analytics와 Google Ads는 Workspace 서비스에 들어가지 않아 영향이 없습니다. 모델이 개입하지 않는 일반 UI 탭도 별도 Standard client ID로 REST API를 계속 쓸 수 있습니다.

제2조는 더 까다롭습니다. 활성 상태의 사용자 승인 작업 밖에서는 데이터를 저장하거나 처리할 수 없습니다. 상호작용에서 뽑아낸 파생 기술 정보(임베딩, 메모리 인덱스, 조직 그래프 등)는 **30일을 넘어 보관할 수 없습니다**. 모델 학습·증류도 금지됩니다. **사용자가 연결을 끊거나 권한을 철회하면 데이터와 파생 정보를 즉시 지워야 합니다.**

실제 제품에 적용하려면 제2조에는 애매한 부분이 남아 있습니다. 사용자 대부분은 Gmail과 Drive를 도구로 여기고, 안에 쌓인 메일과 문서는 자기나 회사 소유라고 생각합니다. 에이전트가 몇 주에 걸쳐 맥락을 기억하거나 색인해 두기를 바라기도 합니다. 반면 약관은 Workspace 데이터를 서드파티 AI 도구의 장기 메모리나 RAG 인덱스로 복제하는 구조 자체를 막고 있습니다. 회사가 자기 도메인 안에서 Internal 앱으로 돌리는 사내 에이전트의 기억이나 개인 Mac 디스크에 남는 코딩 에이전트 대화 기록에 대한 예외도 따로 적혀 있지 않습니다. Google이 이 경계를 분명히 하기 전까지는 앱이 관리하는 캐시·인덱스·토큰에 30일 상한을 두고, 연결을 해제하면 즉시 삭제하는 편이 안전합니다. 데이터도 백그라운드에서 동기화하는 대신 필요할 때 `/mcp/v1`로 바로 조회하는 편이 낫습니다.

## `/mcp/v1` 연동에서 주의할 점

OAuth와 요금제를 정리한 뒤 실제로 `/mcp/v1`을 연동해 보니 프로토콜에서도 예상하지 못한 문제가 있었습니다.

### 무상태 `POST` 전용과 `_meta`의 `elicitation.form` 선언

`/mcp/v1`은 `GET`을 `405`로 거절하고 `Mcp-Session-Id`도 쓰지 않습니다. 대신 `MCP-Protocol-Version: 2026-07-28` 헤더와 매 `tools/call`의 `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }` 선언이 필수입니다. 이 선언을 빠뜨리면 외부 메일 발송, 공유 일정 수정, 파일 휴지통 이동처럼 승인이 필요한 호출이 JSON-RPC 오류 `-32021`(`MissingRequiredClientCapability`)로 바로 거절됩니다.

폴백 엔드포인트 `/mcp/v1self`는 elicitation 없이 동작하지만, Gmail에서 `send_message`, `reply`, `forward` 등 5개 도구가 아예 빠져 있습니다. 서버가 주도하는 `input_required` 요청을 정책상 막아 둔 멀티유저 플랫폼이라면 이 도구들을 포기할지 정책을 바꿀지 정해야 합니다.

### 이중 승인 카드 충돌과 `DENY_ONCE` 페이로드

`/mcp/v1`이 `resultType: "input_required"`를 돌려주면 Markdown 안내문, `requestState` 토큰, 선택지(`ALLOW_ONCE`, `DENY_ONCE`, 최대 90일 유지되는 `ALLOW_TOOL_ALWAYS`·`ALLOW_AUDIENCE_ALWAYS`·`ALLOW_RESOURCE_ALWAYS`)가 함께 옵니다. 클라이언트가 자체 쓰기 확인 카드를 먼저 띄우면 메일 한 통에 카드가 두 번 뜹니다. Google 카드에서 90일 허용을 눌러도 다음 호출에서 로컬 카드가 다시 뜹니다.

응답 포맷도 헷갈리기 쉽습니다. `DENY_ONCE`를 골랐을 때도 응답 `action`은 `"accept"`이고 실제 선택값은 `content.approval_choice`에 넣어야 합니다. `"action": "cancel"`은 카드를 그냥 닫았을 때만 보냅니다. 2차 호출은 `requestState`가 만료되기 전에 1차와 바이트 단위로 똑같은 `name`·`arguments`를 다시 보내야 통과합니다.

### 이중 API 활성화와 `403` 50KB 스키마 덤프

Google Cloud 프로젝트에서 기본 REST API(`gmail.googleapis.com`)와 동반 MCP 서비스(`gmailmcp.googleapis.com`)를 **둘 다** 켜야 합니다. 하나라도 꺼져 있으면 `403` 에러 본문에 전체 `{"result":{"tools":[...]}}` 스키마가 통째로 실려 오는 경우가 있습니다. 잘라내지 않고 넘기면 로그나 모델 컨텍스트에 한 번에 수십 KB가 쌓입니다.

### 영구 삭제 차단과 부족한 Docs·Slides 도구

서드파티 에이전트의 영구 삭제는 서버에서 막혀 있고, 휴지통 이동은 매번 승인을 묻습니다. 기존 REST 기반 에디터 도구를 옮길 때는 지원하는 도구부터 비교해야 합니다. `docsmcp`는 2개, `slidesmcp`는 4개 도구만 열려 있어 기존 Docs·Slides REST API 기능을 그대로 옮기기에는 부족합니다.

## 앱 유형별 권장 구조

| 앱 유형 | 권장 OAuth·전송 구조 | 감수할 점 |
| --- | --- | --- |
| **무료·오픈소스 데스크톱 앱** | 내장 공용 OAuth에서 제한 범위(Gmail·Drive)를 빼고(필요하면 무료·무-CASA인 Calendar REST UI만 유지), 에이전트 도구는 **계정별 Personal Mode 1페이지 링크** + `/mcp/v1` Form Elicitation으로 분리합니다. 메일함 UI는 IMAP 앱 비밀번호를 지원합니다. | 사용자가 계정당 한 번 1페이지 설정을 거쳐야 합니다. 대신 연 `$0`, CASA 면제, 경고 화면 없음, 계정당 하루 5,000단위 독립 무료 쿼터를 얻습니다. |
| **사내 단일 조직용 에이전트** | 회사 GCP 조직 안에 **Internal OAuth 앱 1개**(`is_agentic = true`)를 만들어 사내 계정이 공유합니다. | OAuth 검증과 CASA가 면제되지만, 조직 전체 사용량이 제품당 하루 5,000단위를 넘으면 Scaled Tier 결제가 필요합니다. 제2조의 30일 보관·철회 시 삭제도 지켜야 합니다. |
| **유료 멀티테넌트 SaaS** | 공개 External 앱에 Standard(UI)·Agentic(MCP) 클라이언트를 분리하고, 연간 CASA AL1/AL2·프롬프트 인젝션 방어·`/mcp/v1` Form Elicitation UI를 갖춥니다. | 고객은 원클릭으로 로그인할 수 있습니다. 대신 연간 CASA 비용과 2027년 4월 1일 이후 Scaled Tier 종량 원가를 구독료에 반영해야 합니다. |

Mac 앱 [Yardlet](https://yardlet.app/ko/)에는 첫 번째 구조를 적용했습니다. 내장 캘린더 화면만 무료 Standard REST 클라이언트로 남기고, 에이전트용 Google 6종 도구는 계정별 Personal Mode OAuth와 네이티브 Form Elicitation 승인 카드를 써서 `/mcp/v1`에 직접 연결했습니다.
