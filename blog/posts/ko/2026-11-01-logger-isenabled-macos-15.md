---
title: "macOS 15에서 Logger.isEnabled(type:) 심볼 누락으로 앱이 바로 종료되는 문제"
slug: logger-isenabled-macos-15
date: 2026-11-01
updated: 2026-11-05
description: "Xcode 27.1 SDK에는 Logger.isEnabled(type:)를 macOS 11부터 쓸 수 있다고 선언돼 있지만, macOS 15.6.1의 libswiftos에는 이 심볼이 없습니다. 이 때문에 앱이 실행 직후 종료된 원인과 OSLog로 우회한 방법, 배포 전에 누락 심볼을 찾는 스크립트를 정리했습니다."
---

첫 공개 릴리스를 내고 나흘 동안, macOS 15에서는 앱이 켜지자마자 종료되고 있었습니다. 문제가 된 앱은 코딩 에이전트 여러 개를 함께 실행하는 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)입니다. 최소 사양을 macOS 15 이상이라고 적어 두고도 그동안 전혀 몰랐습니다.

## 크래시 리포트에 남은 심볼

10월 31일, 성능 비교 테스트를 준비하려고 회사 MacBook을 꺼냈습니다. 아직 macOS 15.6.1을 쓰는 Mac이었습니다. Yardlet을 실행하니 창도 뜨지 않고 바로 꺼졌고, 크래시 리포트만 남았습니다. 처음에는 회사 Mac이 너무 오래된 탓인가 했습니다.

```text 크래시 리포트
Termination Reason: DYLD, Symbol missing
Symbol not found: _$s2os6LoggerV9isEnabled4typeSbSo0a5_log_E2_ta_tF
Expected in: /usr/lib/swift/libswiftos.dylib
```

없다고 나온 심볼은 `os` 모듈의 `Logger.isEnabled(type:)`였습니다. 디버그 로그를 보는 사람이 없을 때 텍스트 선택용 디버그 문자열을 만들지 않으려고 딱 한 곳에서 호출하던 메서드입니다.

이미 배포한 0.11.0, 0.11.4, 0.11.5 디스크 이미지를 내려받아 `nm -u`로 확인했더니 세 버전 모두 이 심볼을 임포트하고 있었습니다. 첫 공개 릴리스인 0.11.0은 10월 27일에 나갔습니다. 개발용 Mac은 macOS 27이라 같은 문제를 겪을 일이 없었습니다.

## 컴파일 오류가 나지 않은 이유

배포 타깃(deployment target)이 macOS 15이므로, 그보다 나중에 나온 API를 호출하면 가용성(availability) 오류가 나야 합니다. 그런데 Xcode 27.1 SDK에는 `Logger`가 macOS 11부터 지원된다고 선언돼 있고, `isEnabled(type:)`에는 별도의 가용성 표기가 없습니다. 해당 부분만 줄여서 옮기면 다음과 같습니다.

```swift
@available(macOS 11.0, iOS 14.0, watchOS 7.0, tvOS 14.0, *)
public struct Logger : @unchecked Sendable {
  // ...
  public func isEnabled(type: OSLogType) -> Bool
```

컴파일러는 이 선언대로 `isEnabled(type:)`도 macOS 11부터 있다고 판단합니다. 하지만 Command Line Tools에 포함된 macOS 15.5 SDK의 `libswiftos.tbd`에는 이 심볼이 없습니다. macOS 27 SDK에는 들어 있지만, macOS 15.6.1의 `libswiftos.dylib`는 이 심볼을 내보내지 않습니다. macOS 26은 글을 쓰는 시점에 직접 확인하지 못했습니다.

> **업데이트(11월 5일):** Apple Developer Technical Support의 Quinn이 macOS 26을 확인해 주었습니다. 이 심볼은 26.2에는 없고 26.7.1에는 있으며, Apple 내부 버그 기록으로 보아 26.4에서 추가된 것 같다고 합니다. 가용성 표기가 맞지 않는 문제도 Quinn이 직접 버그로 등록했습니다. [Apple Developer Forums의 답변 보기](https://developer.apple.com/forums/thread/855301?answerId=914801022#914801022).

## OSLog로 우회하기

`OSLog`에도 `isEnabled(type:)`가 있습니다. 이 메서드는 macOS 10.12부터 있던 C 함수 `os_log_type_enabled`를 호출합니다. `OSLog` 핸들을 먼저 만들어 `Logger`를 생성할 때 전달하고, 로그가 켜져 있는지는 핸들에서 확인하도록 고쳤습니다.

```swift
static let logHandle = OSLog(subsystem: bundleID, category: "conversation-selection")
static let log = Logger(logHandle)

guard logHandle.isEnabled(type: .debug) else { return }
```

## 누락된 심볼이 더 있는지 검사하기

같은 문제가 또 있는지 확인하려고 실행 파일이 임포트하는 심볼을 전부 검사했습니다. macOS 15.6.1 Mac에서 약한 링크(weak linking)를 제외한 임포트 심볼을 뽑은 뒤, 시스템 라이브러리가 실제로 내보내는 심볼 목록과 대조하는 방식입니다. 당시 쓴 스크립트를 줄이면 다음과 같습니다. 종료 코드는 검사하지 않습니다.

```python check-imports.py
import re, subprocess, sys

def run(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout

def short(path):
    name = re.sub(r"\.dylib$", "", path.split("/")[-1])
    return re.sub(r"(\.[A-Z0-9]+)+$", "", name)

binary = sys.argv[1]
wanted = {}
for line in run("dyld_info", "-imports", binary).splitlines():
    m = re.match(r"\s+0x[0-9A-F]+\s+(_\S+)\s+(\[weak-import\]\s+)?\(from (\S+)\)", line)
    if m and not m.group(2):
        wanted.setdefault(m.group(3), set()).add(m.group(1))

for line in run("dyld_info", "-dependents", binary).splitlines():
    path = line.strip().split()[-1] if line.strip() else ""
    if not path.startswith(("/usr/lib", "/System")) or short(path) not in wanted:
        continue
    libraries = [path] + [l.split()[-1] for l in run("dyld_info", "-dependents", path).splitlines() if "re-export" in l]
    exported = set()
    for library in libraries:
        exported |= set(re.findall(r"(_\S+)", run("dyld_info", "-exports", library)))
    for symbol in sorted(wanted[short(path)] - exported):
        print(short(path), run("xcrun", "swift-demangle", "--compact", symbol).strip())
```

macOS 15에서는 SwiftUI가 SwiftUICore를 re-export합니다. 그래서 라이브러리가 직접 re-export하는 대상까지 함께 읽도록 했습니다. 강한 임포트(strong import)가 4,261개인 0.11.5를 검사했더니 `libswiftos os.Logger.isEnabled(type: __C.os_log_type_t) -> Swift.Bool` 한 줄만 나왔습니다.

그날 밤 바로 0.11.6을 냈습니다. 배포하기 전에 Apple 공증까지 마친 디스크 이미지를 macOS 15.6.1 Mac에 복사해 다시 검사했습니다. 임포트 4,291개 중 누락된 심볼은 없었고, 빈 홈 폴더로 실행해도 앱이 종료되지 않았습니다.

## 배포 절차에 추가한 확인

지금은 릴리스마다 배포 전에 이 스크립트를 돌리고 macOS 15 Mac에서 앱을 직접 실행해 봅니다. 지원하는 가장 오래된 macOS에서 앱을 띄우는 CI 작업도 계획했지만 아직 만들지 못했습니다.

그전까지는 배포 타깃만 정해 두면 호환성 문제는 컴파일러가 걸러 줄 거라고 생각했습니다. 컴파일러는 SDK에 선언된 버전을 기준으로 검사하는데, 이번에는 그 선언이 macOS 11로 잘못돼 있었습니다.
