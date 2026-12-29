---
title: "Claude Code가 작성한 패치를 Codex로 세 번 리뷰한 결과: 회귀 버그 두 건과 오탐 한 건"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "swift-winrt에 다섯 줄짜리 수정 PR을 올리기 전에 Claude Code가 작성한 패치를 Codex로 세 번 리뷰했습니다. 두 번은 실제 회귀 버그를 찾았지만 세 번째 지적은 틀렸고, 이를 확인하는 동안 넣은 불필요한 수정 두 개를 되돌렸습니다."
---

10월 31일, WinRT용 Swift 프로젝션인 [swift-winrt](https://github.com/thebrowsercompany/swift-winrt)를 이용해 Swift와 WinUI 3으로 [Yardlet](https://github.com/zzunkie/yardlet)의 Windows 버전을 시험 삼아 만들고 있었습니다. Yardlet은 Claude Code와 Codex 같은 코딩 에이전트를 함께 실행하는 무료 오픈 소스 Mac 앱입니다.

그 주에는 "Claude Code가 쓰고, Codex가 리뷰한다"는 방식으로 작업했습니다. 한 모델이 대수롭지 않게 넘긴 부분을 다른 모델이 잡아낼 때가 있기 때문입니다. swift-winrt에서 발견한 버그도 같은 방식으로 고쳤습니다.

## `NavigationView.MenuItems`에서 항목을 찾지 못하는 버그

Windows App SDK 1.7.250909003을 쓰는 WinUI 3 앱에서 `NavigationView.MenuItems`의 `IVector<Object>.IndexOf`가 프로젝션으로 추가한 항목을 찾지 못했습니다. 바로 앞에서 `GetAt`으로 꺼낸 값도 마찬가지였습니다. `UIElementCollection`의 `IndexOf`는 요소를 제대로 찾았습니다.

원인은 swift-winrt의 지원 코드에 있었습니다. WinRT API가 `Object`를 받는 자리에 프로젝션된 런타임 클래스를 넘기면, 실제 객체 대신 변환 과정에서 새로 만든 Swift 래퍼가 전달됐습니다. 이 래퍼는 `IUnknown`을 묻는 `QueryInterface`에 자기 자신을 돌려주므로 변환할 때마다 COM identity가 달라집니다. COM identity로 객체를 비교하는 네이티브 코드는 이를 서로 다른 객체로 판단했습니다.

Claude Code가 작성한 수정은 다섯 줄이었습니다. `AnyWrapper.toABI`가 `WinRTClass`를 넘길 때 `_getABI()`가 돌려주는 `IInspectable` 포인터를 그대로 넘기도록 고쳤습니다. 저장소 스타일에 맞춰 테스트도 추가했습니다. 테스트만 넣었을 때는 111개 중 2개가 실패했고, 수정까지 적용하자 모두 통과했습니다.

## 작성자의 결론을 빼고 리뷰를 맡겼습니다

다른 사람의 프로젝트에 올릴 패치라 한 번 더 확인하고 싶었습니다. 그날 저녁 세션에 "외부 작업이니까 올리기 전에 제대로 한 번 더 확인하자."라고 남겼습니다.

리뷰는 패치 작성에 참여하지 않은 Codex(GPT-6 Astra, extra-high reasoning effort)에 맡겼습니다. Claude Code 작업에서 Yardlet의 `run_agent` 도구로 Codex를 서브에이전트로 실행하고, 답변은 같은 대화에서 받았습니다. Codex에는 베이스 커밋, diff, PR 초안 본문과 함께 테스트만 넣었을 때와 수정까지 적용했을 때의 결과 두 가지를 전달했습니다. 작성자의 결론은 뺐습니다. Codex는 매번 소스를 직접 읽었지만 Windows 테스트를 다시 실행하지는 않았다고 밝혔습니다.

## 1차 리뷰에서 찾은 `GetRuntimeClassName` 회귀

첫 번째 리뷰는 14:05 UTC에 나왔고, 병합을 막아야 할(blocking) 문제가 하나 있었습니다.

오버라이드 인터페이스가 없는 composable 클래스의 Swift 하위 클래스가 문제였습니다. 테스트 컴포넌트의 `BaseNoOverrides`가 여기에 해당합니다. 이런 객체는 새 경로에서 `WinRTClassWeakReference<BaseNoOverrides>`로 전달됩니다. 공유 `IInspectable` vtable의 `GetRuntimeClassName`은 이를 `WinRTClass`로 캐스팅하다 실패하고, 실제 WinRT 클래스 이름 대신 `WinRTClassWeakReference<…>`을 돌려줍니다. 수정 전에는 래퍼가 실제 하위 클래스를 감싸고 있어 이름이 제대로 나왔습니다. 런타임 클래스 이름으로 타입이나 XAML 메타데이터를 찾는 코드라면 잘못된 이름을 받게 됩니다.

vtable의 `GetRuntimeClassName`이 약한 참조(weak reference)가 가리키는 객체까지 확인하도록 고쳤습니다. 이 경우를 검사하는 테스트는 CI에서 수정 전에 실패하고 수정 후에 통과했습니다.

## 2차 리뷰에서 찾은 `Resolve` 액세스 위반

14:57 UTC에 나온 두 번째 리뷰에서도 병합을 막아야 할 문제가 나왔습니다.

지원 코드의 약한 참조 구현에 있는 `Resolve`는 `toABI`에서 받은 포인터를 정적 메서드 `AnyWrapper.queryInterface`에 전달합니다. 이 메서드는 포인터를 Swift 래퍼로 읽는데, 첫 번째 수정 이후에는 네이티브 WinRT 객체의 포인터가 들어올 수 있습니다. 네이티브 객체에는 Swift 래퍼 레이아웃이 없습니다.

문제는 그대로 재현됐습니다. `toABI`와 `GetRuntimeClassName`만 고친 상태로 테스트를 실행하자 `testResolveProjectedClass`가 시작된 직후 프로세스가 액세스 위반(access violation) 코드 `0xC0000005`로 종료됐고 테스트 요약도 남지 않았습니다. `Resolve`가 `toABI`에서 받은 포인터의 vtable로 `QueryInterface`를 호출하도록 바꾸고, 테스트 컴포넌트에 런타임 클래스 `ReferenceTarget`을 추가해 이 경로를 검사했습니다.

## 3차 리뷰의 `GetWeakReference` 오탐

15:27 UTC에 나온 세 번째 리뷰는 `GetWeakReference`가 이제 실패할 것이라고 지적했습니다. 이 함수는 Swift 전용 인터페이스를 묻는 `QueryInterface`로 객체를 언래핑하므로, 이 경로에서는 "모든 테스트 통과"라는 결과가 맞을 수 없다는 주장이었습니다. 역시 병합을 막아야 한다는 의견이었습니다.

코드와 CI를 확인한 결과 틀린 지적이라 반영하지 않았습니다. 다만 확인하는 동안 필요 없는 수정이 두 개 들어가서 모두 되돌렸습니다.

## 풀 리퀘스트와 현재 상태

같은 날 17:33 UTC에 풀 리퀘스트 ["Pass projected runtime classes as themselves where WinRT takes an Object"](https://github.com/thebrowsercompany/swift-winrt/pull/272)를 올렸습니다. 다섯 줄이던 변경은 16개 파일, +179 −6으로 늘었고 대부분 테스트와 다시 생성한 테스트 바인딩입니다. GitHub Actions Windows 러너에서 디버그 모드 Swift 6.2와 릴리스 모드 Swift 6.4.1 모두 테스트 112개 중 1건 건너뜀, 실패 0건으로 통과합니다. `main`의 테스트는 110개입니다.

PR에는 달라지는 동작도 적었습니다. Swift 하위 클래스를 제외한 프로젝션 객체를 `Object` 매개변수로 넘기면 이제 WinRT 객체 자체가 전달됩니다. 따라서 값을 다시 읽으면 다른 Swift 인스턴스가 나오고(`===`는 false), `==`는 COM identity를 비교합니다.

Yardlet에 적용한 패치도 리뷰를 마친 버전으로 교체했습니다. 11월 8일 현재 PR에는 댓글과 리뷰가 없고 정적 분석만 실행된 상태입니다. 포크의 빌드·테스트 워크플로는 아직 실행되지 않았습니다.

## 리뷰를 맡길 때 지키는 기준

코드를 작성한 에이전트에게 다시 검토를 맡기면 처음에 세운 전제를 그대로 따르기 쉽습니다. 이번에는 Codex가 코드와 테스트 결과부터 읽었고, 작성 세션과 통과한 테스트 스위트가 놓친 버그 두 건을 찾았습니다. 그중 하나는 크래시였습니다.

지금은 리뷰 에이전트에게 결론을 알려 주지 않고 diff와 테스트 결과만 전달합니다. 리뷰어는 틀린 지적을 할 때도 똑같이 확신에 차 있으므로, 병합을 막는 지적은 재현하거나 CI로 확인한 뒤에 반영 여부를 정합니다. 세 번째 리뷰에서는 이를 확인하는 데 시간이 들었고 되돌릴 수정도 두 개 생겼습니다.

## Yardlet에서 실행하는 방법

Yardlet에서는 두 에이전트 모두 이미 로그인해 둔 각자의 CLI로 실행됩니다. Claude Code 작업에서 `run_agent`로 Codex를 서브에이전트로 호출해 같은 대화에서 답을 받을 수도 있고, 두 작업을 분할 화면에 나란히 띄울 수도 있습니다. Git 저장소에서는 작업마다 별도 worktree를 쓸 수 있습니다. 설정 방법은 [README](https://github.com/zzunkie/yardlet)에 있고, `brew install --cask zzunkie/tap/yardlet`으로 설치합니다.
