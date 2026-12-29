---
title: "코딩 에이전트에 Gmail, Outlook, IMAP 메일 연동하기: 답장 초안과 발송 승인"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8에 Gmail, Outlook, IMAP 계정을 지원하는 메일함을 추가했습니다. 에이전트가 메일 스레드를 읽고 답장 초안을 쓰는 과정, 발송 전에 승인을 받는 방식, API가 없는 네이버 메일을 IMAP과 SMTP로 연결한 방법을 설명합니다."
---

이번 주에 새 Mac으로 옮겼는데 Apple Mail의 계정이 따라오지 않았습니다. 계정을 다시 설정하다 보니 Apple Mail에서 메일을 읽거나 답장을 쓴 지 한참 됐다는 사실을 알게 됐습니다. 그동안 메일은 [Yardlet](https://github.com/zzunkie/yardlet)에서 실행한 코딩 에이전트가 처리하고 있었습니다. Gmail과 Outlook 커넥터로 스레드를 읽고 답장 초안까지 써 두는 식이었습니다.

그렇다면 메일함도 에이전트와 같은 앱에 있는 편이 편하겠다고 생각해 Yardlet 0.11.8에 추가했습니다. 기본값은 꺼짐입니다. 설정 › 일반 › 메일함(Settings › General › Mailbox)에서 켜면 사이드바의 작업(Tasks)과 개인 에이전트(Personal agents) 옆에 메일(Mail)이 나타납니다.

## 메일 본문은 디스크에 저장하지 않음

메일함은 기존 커넥터의 로그인을 그대로 사용합니다. Gmail은 `gmail.modify` 권한으로 Gmail API를 호출하고, Outlook은 `Mail.ReadWrite`와 `Mail.Send` 권한으로 Microsoft Graph를 호출합니다. 커넥터와 메일함이 같은 토큰을 쓰므로 추가로 허용할 권한은 없습니다.

메일 본문은 메일 서비스에만 저장됩니다. 메일함을 열면 받은편지함별 첫 페이지, 창에서 열어 둔 폴더, 최근 스레드 30개를 읽어 메모리에 보관합니다. 디스크에는 계정마다 받은편지함을 어디까지 읽었는지 나타내는 위치 하나만 기록합니다. Gmail history ID, Graph delta link, IMAP 받은편지함의 다음 UID가 여기에 해당합니다. Yardlet이 꺼져 있는 동안 도착한 메일도 알리려면 이 값이 필요합니다. 제목, 주소, 본문은 디스크와 로그 어디에도 쓰지 않습니다.

새 메일은 1분마다 확인합니다. Gmail은 할당량을 2단위 쓰는 `users.history.list`, Outlook은 받은편지함 delta 쿼리, IMAP은 `STATUS`를 사용하며 모델은 호출하지 않습니다. 알림은 Gmail의 기본(Primary) 탭과 Outlook의 중요(Focused) 받은편지함에 온 메일에만 보냅니다.

HTML 메일은 스크립트, 쿠키, 저장소를 모두 끈 상태로 표시합니다. 메일에서 **이미지 표시(Show images)**를 누르기 전에는 콘텐츠 규칙으로 `http`와 `https` 요청을 전부 차단하므로 추적 픽셀도 동작하지 않습니다. 규칙 컴파일에 실패하면 일반 텍스트로 표시합니다.

## 에이전트에게 답장 초안 맡기기

스레드에서 **에이전트에게 요청(Ask an agent)**을 누르면 새 대화가 열리고 입력창에 스레드 정보가 채워집니다.

```text 입력창
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

그 아래에 원하는 지시를 적으면 됩니다. 메일 본문은 입력창에 붙여 넣지 않습니다. 에이전트가 위에 적힌 커넥터 도구를 호출해 계정에 있는 최신 스레드를 직접 읽습니다. 외부인이 보낸 글이 사용자의 지시에 섞이지 않게 하려고 이렇게 만들었습니다.

이후에는 에이전트가 평소처럼 커넥터 도구를 사용합니다. 계정에서 메일을 검색하고, 맥락 파악에 필요한 다른 스레드를 읽은 뒤 `create_draft`로 답장 초안을 작성합니다. 초안은 메일 계정의 임시보관함에 저장됩니다. 메일함 스레드에 주황색 **초안(Draft)** 표시가 붙고, 같은 계정을 연결한 다른 메일 앱에서도 볼 수 있습니다.

## 직접 보낼 때와 에이전트가 보낼 때

메일함의 초안에는 보내기(Send), 편집(Edit), 삭제(Discard) 버튼이 있습니다. 보내기를 누르면 저장된 초안을 그대로 발송하므로 에이전트가 작성한 HTML 서식도 유지됩니다. 편집에서는 받는 사람, 숨은 참조, 첨부 파일을 유지한 채 본문을 일반 텍스트로 고칠 수 있습니다. 직접 보낼 때는 5초 동안 기다리며, 그 안에 실행 취소(Undo)를 누르면 발송이 취소됩니다.

에이전트도 메일을 보낼 수 있습니다. 대신 발송 도구인 `send_draft`와 `send_message`는 호출할 때마다 에이전트의 승인 절차를 거치도록 지정했습니다. Claude Code의 요청 카드에는 "항상 허용(Always allow)" 선택지가 나오지 않습니다. Gmail과 Outlook에서는 받는 사람과 제목, 본문 앞 1,200자를 카드에서 확인할 수 있습니다. 에이전트가 Gmail 초안의 ID만 넘겨 발송을 요청하면, Yardlet이 Gmail에서 초안을 읽어 내용까지 함께 표시합니다.

Codex는 작업의 승인 설정과 도구 주석(annotations)에 따라 승인 여부를 판단하고, ACP 에이전트는 자체 MCP 승인 절차를 따릅니다. Yardlet만의 승인 규칙은 따로 없습니다. 권한 확인을 건너뛰도록 설정한 작업에서는 발송 도구도 다른 도구처럼 묻지 않고 실행됩니다.

## 네이버, 다음, 카카오 메일은 IMAP으로 연결

Gmail과 Outlook에는 메일 API가 있습니다. 한국에서는 네이버, 다음, 카카오 메일도 많이 쓰지만, 세 서비스 모두 Yardlet이 메일을 읽는 데 쓸 수 있는 API가 없습니다. 대신 Apple Mail이나 Thunderbird처럼 앱 비밀번호를 이용해 IMAP과 SMTP로 연결할 수 있습니다. 그래서 설정 › 커넥터 › 커넥터 추가에 **Mail (IMAP)**을 세 번째 계정 유형으로 추가했습니다.

메일 주소를 입력하면 서비스를 판별해 IMAP·SMTP 서버 주소와 사용자 이름을 채웁니다. iCloud는 `@` 앞부분을 사용자 이름으로 씁니다. 연결 전에 서비스 웹사이트에서 바꿔야 할 설정과 해당 링크도 안내합니다. 보통은 2단계 인증을 켜고 앱 비밀번호를 만들면 되고, 네이버·다음·카카오·Zoho에서는 IMAP 사용 설정도 켜야 합니다. NAVER WORKS, iCloud, Yahoo, AOL, Fastmail, Proton Mail Bridge도 목록에 있습니다. 목록에 없는 서비스는 **기타 IMAP 서버(Other IMAP server)**를 선택해 서버를 직접 입력할 수 있습니다.

**연결(Connect)**을 누르면 IMAP과 SMTP 서버에 한 번씩 로그인한 뒤 바로 로그아웃합니다. 이때 메일을 읽거나 보내지는 않습니다. 두 서버 모두 로그인에 성공해야 계정이 추가됩니다. 앱 비밀번호는 Keychain에만 저장하고 파일, 로그, 명령줄에는 남기지 않습니다. 비밀 정보가 아닌 서버 주소와 메일 주소는 커넥터 기록에 저장합니다. 모든 연결은 처음부터 TLS를 쓰거나 로그인 전에 STARTTLS로 전환하고, 서버 이름과 인증서를 검증합니다. 두 방식을 모두 지원하지 않는 서버에는 연결하지 않습니다.

### IMAP에서 따로 처리한 부분

IMAP은 API보다 클라이언트가 처리할 일이 많습니다. 스레드 개념이 없어서 목록에는 메시지가 하나씩 따로 표시됩니다. 폴더는 special-use 플래그나 서비스별 영어·한국어 이름(보낸편지함, 임시보관함, 스팸편지함, 휴지통)으로 찾고, 이름은 IMAP의 modified UTF-7에서 디코딩합니다.

메시지는 `BODY.PEEK`으로 읽기 때문에 사용자가 메일함에서 열기 전까지 읽지 않은 상태로 남습니다. 초안을 저장할 때는 `From`, `Date`, `Message-ID`를 넣습니다. 발송할 때는 Bcc 헤더를 제거하고 SMTP로 모든 수신자에게 보냅니다. 서버가 보낸편지함에 사본을 자동으로 저장하는 경우도 있어서, `Message-ID`로 먼저 찾아보고 없을 때만 직접 저장합니다.

IMAP 계정에서 에이전트가 쓰는 도구는 `search_messages`, `get_message`, `list_folders`, `create_draft`, `send_draft` 다섯 개이며, 이름은 Outlook 도구와 같습니다. 삭제 도구는 없고, `send_draft`는 호출할 때마다 승인을 받습니다.

## 메일함을 껐을 때

메일함을 끄면 새 메일 확인을 멈추고 열려 있던 화면을 닫습니다. 메모리에 있던 목록, 스레드, 작성 중인 메시지를 비우고 디스크에 기록한 위치도 지웁니다. 커넥터와 Keychain 항목은 설정 › 커넥터에서 관리하므로 그대로 남습니다. 거기서 IMAP 계정을 삭제하면 비밀번호도 Keychain에서 지워지지만, 앱 비밀번호 자체는 메일 서비스에서 폐기할 때까지 유효합니다.

메일함 명세는 [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md), 커넥터 명세는 [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md)에 있습니다.
