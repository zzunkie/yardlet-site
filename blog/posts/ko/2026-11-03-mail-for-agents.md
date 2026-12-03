---
title: "코딩 에이전트에게 메일을 맡기되, 발송 버튼은 내가 쥔다"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8에 Gmail, Outlook, IMAP 계정용 메일함을 추가했다. 에이전트는 계정 커넥터로 스레드를 읽고 답장 초안을 작성하며, 모든 발송은 에이전트의 승인 절차를 거친다."
---

나는 Codex와 Claude Code 같은 코딩 에이전트를 하나의 창에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다.

예전에는 Apple Mail로 메일을 처리했다. 이번 주에 새 Mac으로 옮겼더니 메일 계정이 따라오지 않았다. 계정을 다시 설정하다가, 정작 Apple Mail에서 메일을 읽거나 답장을 쓴 지 한참 됐다는 걸 깨달았다. 그동안 Yardlet 안의 에이전트들이 Gmail과 Outlook 커넥터로 스레드를 읽고 답장 초안을 써 두고 있었다. 내가 메일을 처리하는 곳이 이제 메일 앱이 아니었으니, 메일함도 에이전트 바로 옆 작업대에 두는 편이 자연스러웠다.

그래서 Yardlet 0.11.8에 메일함을 넣었다. 기본값은 꺼짐이다. 설정 › 일반 › 메일함(Settings › General › Mailbox)에서 켜면 사이드바의 작업(Tasks)과 개인 에이전트(Personal agents) 옆에 메일(Mail)이 생긴다.

## 서비스에서 직접 읽고 로컬에는 거의 남기지 않는다

메일함은 커넥터에 이미 있는 로그인을 그대로 쓴다. Gmail은 커넥터가 받아 둔 `gmail.modify` 권한으로 Gmail API를 호출하고, Outlook은 `Mail.ReadWrite`와 `Mail.Send` 권한으로 Microsoft Graph를 호출한다. 권한을 더 요구하지 않고, 커넥터와 메일함이 같은 토큰을 함께 쓴다.

메일 본문은 메일 서비스에 그대로 둔다. 메일함은 화면을 열 때 목록을 읽어 메모리에만 들고 있는다. 받은편지함마다 첫 페이지, 창에서 열어 둔 폴더, 최근 스레드 30개가 전부다. 디스크에는 계정당 하나만 적는다. 받은편지함 이력을 어디까지 읽었는지 가리키는 위치(Gmail history ID, Graph delta link, IMAP 받은편지함의 다음 UID)다. Yardlet이 닫혀 있는 동안 온 메일도 알림을 놓치지 않으려고 남긴다. 제목, 주소, 본문은 한 줄도 디스크나 로그에 쓰지 않는다.

새 메일은 1분마다 확인한다. Gmail은 할당량 2단위가 드는 `users.history.list`를, Outlook은 받은편지함 delta 쿼리를, IMAP은 `STATUS`를 쓴다. 이 과정에 모델은 전혀 끼지 않는다. 알림은 Gmail 기본(Primary) 탭이나 Outlook 중요(Focused) 받은편지함에 온 메일만 띄운다.

HTML 메일은 스크립트, 쿠키, 저장소를 모두 끄고 그린다. 그 메일에서 내가 **이미지 표시(Show images)**를 누르기 전까지는 콘텐츠 규칙으로 `http`와 `https` 요청을 모두 막는다. 추적 픽셀도 밖으로 신호를 보내지 못한다. 규칙 컴파일에 실패하면 메일을 일반 텍스트로 보여 준다.

## 에이전트에게 스레드 넘기기

스레드에서 **에이전트에게 요청(Ask an agent)**을 누르면 새 대화가 열리고, 입력창에 그 스레드 정보가 채워진다.

```text 입력창
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

그 아래에 하고 싶은 지시를 적으면 된다. 메일 본문은 붙여 넣지 않는다. 에이전트가 그 줄에 적힌 커넥터 도구를 불러 계정에 있는 최신 스레드를 직접 읽게 하려는 것이다. 그러면 외부인이 보낸 텍스트가 내 지시에 섞여 들지 않는다.

그다음부터 에이전트는 평소처럼 커넥터 도구로 일한다. 계정을 검색하고, 맥락을 잡으려고 다른 스레드도 읽고, `create_draft`로 답장 초안을 쓴다. 초안은 계정의 임시보관함에 저장되므로 메일함 스레드에는 주황색 **초안(Draft)** 표시가 붙고, 같은 계정을 여는 다른 메일 앱에서도 그대로 보인다.

## 발송 버튼은 누가 누르는가

메일함의 초안에는 **보내기(Send)**, **편집(Edit)**, **삭제(Discard)** 버튼이 뜬다. 보내기를 누르면 저장된 초안이 그대로 나가므로 에이전트가 쓴 HTML 답장도 모양이 흐트러지지 않는다. 편집을 누르면 받는 사람, 숨은 참조, 첨부 파일은 그대로 두고 일반 텍스트로 이어서 고칠 수 있다. 내가 직접 보낼 때는 5초를 기다리므로 그 안에 **실행 취소(Undo)**로 발송을 되돌릴 수 있다.

에이전트도 메일을 보낼 수 있지만 마음대로 보내지는 못한다. 발송 도구(`send_draft`, `send_message`)는 부를 때마다 에이전트의 승인을 거치는 도구 목록에 들어 있다. Claude Code의 요청 카드에는 "항상 허용(Always allow)" 선택지가 없다. Gmail과 Outlook은 받는 사람, 제목, 본문 앞 1,200자를 함께 보여 준다. 에이전트가 Gmail 초안을 ID로 보내려 하면, ID만 보여 주지 않고 Yardlet이 Gmail에서 초안을 먼저 읽어 내용을 띄운다. Codex는 작업의 승인 설정과 도구 주석(annotations)을 보고 판단하고, ACP 에이전트는 자체 MCP 승인 절차를 따른다. Yardlet이 따로 두는 승인 규칙은 없다. 권한 확인을 건너뛰도록 설정한 작업에서는 다른 도구와 마찬가지로 이 도구들도 묻지 않고 실행된다.

## 네이버 메일에는 API가 없다

Gmail과 Outlook에는 API가 있다. 한국에서는 네이버, 다음, 카카오 메일을 쓰는 사람도 많은데, 이 중 Yardlet이 메일을 읽을 수 있는 API를 주는 곳은 없다. 대신 세 곳 모두 Apple Mail이나 Thunderbird가 연결하는 방식대로 앱 비밀번호로 IMAP과 SMTP를 쓸 수 있다. 그래서 세 번째 계정 유형인 설정 › 커넥터 › 커넥터 추가 › **Mail (IMAP)**을 넣었다.

메일 주소를 넣으면 주소를 보고 서비스를 알아서 고른다. IMAP·SMTP 서버 주소와 사용자 이름(iCloud는 `@` 앞부분)을 채우고, 연결하기 전에 그 서비스 웹사이트에서 켜 둬야 할 설정과 링크도 알려 준다. 보통은 2단계 인증 켜기와 앱 비밀번호 만들기이고, 네이버·다음·카카오·Zoho는 IMAP 사용 설정이 하나 더 있다. NAVER WORKS, iCloud, Yahoo, AOL, Fastmail, Proton Mail Bridge도 목록에 있고, **기타 IMAP 서버(Other IMAP server)**를 선택하면 서버를 직접 입력할 수 있다.

**연결(Connect)**을 누르면 IMAP 서버와 SMTP 서버에 한 번씩 로그인했다가, 아무것도 읽거나 보내지 않고 바로 로그아웃한다. 두 서버가 모두 비밀번호를 받아 줘야 계정이 추가된다. 앱 비밀번호는 Keychain에만 두고 파일, 로그, 명령줄 어디에도 남기지 않는다. 서버 주소와 메일 주소는 비밀이 아니어서 커넥터 기록에 저장한다. 연결은 모두 첫 바이트부터 TLS를 쓰거나 로그인 전에 STARTTLS로 올리고, 서버 이름과 인증서를 검증한다. 둘 다 지원하지 않는 서버에는 연결하지 않는다.

IMAP은 API보다 클라이언트가 직접 챙길 일이 많다. 스레드 개념이 없어서 메시지 하나가 한 줄로 보인다. 폴더는 special-use 플래그나 서비스마다 쓰는 영어·한국어 이름(보낸편지함, 임시보관함, 스팸편지함, 휴지통)으로 찾고, 폴더 이름은 IMAP의 modified UTF-7을 디코딩한다. 메시지는 `BODY.PEEK`으로 읽어 오므로 메일함에서 내가 직접 열기 전에는 읽음으로 바뀌지 않는다. 초안은 `From`, `Date`, `Message-ID`를 붙여 임시보관함에 넣는다. 보낼 때는 Bcc 헤더를 빼고 SMTP로 모든 수신자에게 보낸 다음, 서버가 보낸편지함에 사본을 이미 넣었는지 `Message-ID`로 확인해 없을 때만 보낸편지함에 저장한다.

이런 계정에서 에이전트는 Outlook과 이름이 같은 도구 다섯 개, `search_messages`, `get_message`, `list_folders`, `create_draft`, `send_draft`를 받는다. 삭제 도구는 없고, `send_draft`는 부를 때마다 승인을 받는다.

## 끌 때 정리되는 것

메일함을 끄면 주기적 확인을 멈추고 열려 있던 화면을 닫는다. 메모리에 있던 목록·스레드·작성 중인 메시지를 모두 비우고, 디스크에 적어 둔 이력 위치도 지운다. 커넥터와 Keychain 항목은 설정 › 커넥터에 속하므로 그대로 남고, 거기서 IMAP 계정을 지우면 비밀번호도 함께 지워진다. 앱 비밀번호는 메일 서비스에서 직접 지울 때까지 유효하다.

메일함 명세는 [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md), 커넥터 명세는 [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md)에 있다.
