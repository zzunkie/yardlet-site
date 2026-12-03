---
title: "Codex가 Claude Code의 패치를 세 번 리뷰했다: 실제 회귀 두 건과 오판 한 건"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "swift-winrt에 다섯 줄짜리 수정 PR을 올리기 전에 Claude Code가 쓴 패치를 Codex에게 세 번 리뷰시켰다. 두 건은 실제 회귀 버그였지만 세 번째는 틀린 지적이었고, 이를 쫓느라 불필요한 수정을 두 번 했다."
---

나는 Claude Code와 Codex 같은 코딩 에이전트를 하나의 창에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다. 그 주에 쓰던 구성은 당시 내 말 그대로 옮기면 "Claude Code가 쓰고, Codex가 리뷰한다"였다. 첫 번째 모델이 대수롭지 않게 넘긴 부분을 두 번째 모델이 잘 잡아낸다.

10월 31일에는 WinRT용 Swift 프로젝션인 [swift-winrt](https://github.com/thebrowsercompany/swift-winrt) 위에서 Swift와 WinUI 3으로 Yardlet의 Windows 버전을 시험 삼아 만들고 있었다.

## `NavigationView.MenuItems`의 버그

Windows App SDK 1.7.250909003을 쓰는 WinUI 3 앱에서 `NavigationView.MenuItems`의 `IVector<Object>.IndexOf`가 프로젝션으로 추가한 항목을 찾지 못했다. 바로 앞에서 `GetAt`으로 꺼낸 값조차 못 찾았다. `UIElementCollection`의 `IndexOf`는 요소를 제대로 찾았다.

원인은 swift-winrt의 지원 코드였다. WinRT API가 `Object`를 받는 자리에 프로젝션된 런타임 클래스를 넘기면, 호출 대상은 실제 객체 대신 변환하면서 새로 만든 Swift 래퍼를 받았다. 이 래퍼는 `IUnknown`을 묻는 `QueryInterface`에 자기 자신을 돌려주므로 변환할 때마다 COM identity가 달라졌다. 그래서 COM identity로 객체를 비교하는 네이티브 코드에서는 같은 객체로 보지 않았다.

Claude Code가 쓴 수정은 다섯 줄이었다. `AnyWrapper.toABI`가 `WinRTClass`를 넘길 때 `_getABI()`가 돌려주는 `IInspectable` 포인터를 그대로 넘기게 고쳤다. 저장소 스타일에 맞춰 테스트도 넣었다. 테스트만 넣었을 때는 111개 중 2개가 실패했고, 수정까지 넣으니 모두 통과했다.

## 두 번째 리뷰를 돌린 이유

남의 프로젝트에 올릴 패치였다. 그날 저녁 세션에 남긴 내 메모는 이랬다. "외부 작업이니까 올리기 전에 제대로 한 번 더 확인하자."

리뷰는 패치를 쓰지 않은 Codex(GPT-6 Astra, extra-high reasoning effort)가 맡았다. Claude Code 작업 안에서 Yardlet의 `run_agent` 도구로 Codex를 서브에이전트로 띄워 같은 대화에서 답을 받았다. Codex에는 베이스 커밋, diff, PR 초안 본문, 그리고 테스트만 넣었을 때와 수정까지 넣었을 때의 테스트 결과 두 가지를 넘겼다. 작성자의 결론은 넘기지 않았다. Codex는 매번 소스를 직접 읽었고, Windows 테스트를 직접 다시 돌리지는 않았다고 밝혔다.

## 1차 리뷰, composable 하위 클래스의 `GetRuntimeClassName`

첫 번째 리뷰는 14:05 UTC에 치명적(blocking) 지적을 달고 돌아왔다.

오버라이드 인터페이스가 없는 composable 클래스의 Swift 하위 클래스(예: 테스트 컴포넌트의 `BaseNoOverrides`)는 새 경로에서 `WinRTClassWeakReference<BaseNoOverrides>`로 넘어간다. 공유 `IInspectable` vtable의 `GetRuntimeClassName`은 이것을 `WinRTClass`로 캐스팅하다 실패하고, 실제 WinRT 클래스 이름 대신 `WinRTClassWeakReference<…>`을 돌려준다. 수정 전에는 기존 래퍼가 실제 하위 클래스를 감싸고 있어서 이름이 제대로 나왔다. 런타임 클래스 이름으로 타입이나 XAML 메타데이터를 찾는 코드는 엉뚱한 이름을 받는다.

이 경우를 확인하는 테스트는 고치기 전 CI에서 실패했고 고친 뒤 통과했다. vtable의 `GetRuntimeClassName`이 약한 참조(weak reference) 안쪽까지 들여다보게 고쳤다.

## 2차 리뷰, `Resolve`의 액세스 위반(access violation)

14:57 UTC의 두 번째 리뷰에서도 다른 치명적 문제가 나왔다.

지원 코드의 약한 참조 구현에 있는 `Resolve`는 `toABI`에서 받은 포인터를 정적 메서드 `AnyWrapper.queryInterface`에 넘겼고, 이 메서드는 그 포인터를 Swift 래퍼로 읽는다. 첫 번째 수정 뒤로는 그 포인터가 네이티브 WinRT 객체일 수 있는데, 네이티브 객체에는 Swift 래퍼 레이아웃이 없다.

재현도 됐다. `toABI`와 `GetRuntimeClassName` 수정만 넣고 이 부분은 그대로 둔 채 돌리자, `testResolveProjectedClass`가 시작하자마자 프로세스가 테스트 요약도 남기지 않고 액세스 위반 코드 `0xC0000005`로 죽었다. `Resolve`가 `toABI`가 돌려준 포인터의 vtable로 `QueryInterface`를 부르도록 바꿨고, 테스트 컴포넌트에 새 런타임 클래스 `ReferenceTarget`을 넣어 이 경로를 확인했다.

## 3차 리뷰, `GetWeakReference`를 잘못 짚다

15:27 UTC의 세 번째 리뷰에서 세 번째 치명적 지적이 나왔다. `GetWeakReference`는 Swift 전용 인터페이스를 묻는 `QueryInterface`로 객체를 언래핑하므로 이제 실패할 것이고, 그러니 이 경로에서는 "모든 테스트 통과"라는 결과가 맞을 수 없다는 주장이었다.

코드와 CI로 확인해 보니 틀린 주장이어서 기각했다. 그런데 그 주장을 쫓는 동안 필요 없는 수정이 두 개 들어갔고, 둘 다 되돌려야 했다.

## 현재 상태

같은 날 17:33 UTC에 풀 리퀘스트 ["Pass projected runtime classes as themselves where WinRT takes an Object"](https://github.com/thebrowsercompany/swift-winrt/pull/272)를 올렸다. 다섯 줄이던 변경은 테스트와 다시 생성한 테스트 바인딩이 붙어 16개 파일, +179 −6으로 커졌다. GitHub Actions Windows 러너에서 테스트 앱은 디버그 모드 Swift 6.2와 릴리스 모드 Swift 6.4.1 모두 112개 테스트 중 1건 건너뜀, 실패 0건으로 통과한다(`main` 기준 110개).

PR에는 동작이 어떻게 바뀌는지도 적었다. Swift 하위 클래스가 아닌 프로젝션 객체를 `Object` 매개변수로 넘기면 이제 WinRT 객체 자체가 넘어간다. 그래서 다시 읽어 오면 다른 Swift 인스턴스가 되고(`===`는 false), `==`는 COM identity를 비교한다.

Yardlet에 적용해 둔 패치도 리뷰를 마친 버전으로 바꿨다. 11월 8일 현재 PR에는 아직 댓글도 리뷰도 없고 정적 분석만 돌았다. 포크 저장소에서는 빌드·테스트 워크플로가 아직 실행되지 않았다.

## 이제 내가 일하는 방식

코드를 쓴 에이전트에게 다시 검토하라고 하면 자기가 세운 전제를 그대로 다시 확인하곤 한다. 두 번째 에이전트는 코드와 테스트 결과에서 출발했고, 작성 세션과 통과한 테스트 스위트가 놓친 실제 버그 두 건(하나는 크래시)을 찾아냈다.

그래서 이제 리뷰 에이전트에게는 내 결론을 빼고 diff와 테스트 결과만 넘긴다. 다만 리뷰어는 맞을 때와 똑같은 확신으로 틀리기도 한다. 치명적 지적은 받아들이든 기각하든 반드시 재현하거나 CI로 확인한다. 세 번째 라운드의 오판은 확인하는 데 시간이 들었고, 되돌려야 할 수정도 두 개나 남겼다.

## 실행 환경

Yardlet에서는 두 에이전트 모두 이미 로그인해 둔 각자의 CLI로 실행된다. Claude Code 작업 안에서 `run_agent`로 Codex를 서브에이전트로 불러 같은 대화에서 답을 받을 수도 있고, 두 작업을 분할 화면에 나란히 띄울 수도 있다. Git 저장소에서는 작업마다 독립된 worktree에서 시작할 수 있다. 설정 방법은 [README](https://github.com/zzunkie/yardlet)에 있고, `brew install --cask zzunkie/tap/yardlet`으로 설치한다.
