---
title: "macOS 15에서 빠진 Logger 심볼 때문에 내 Mac 앱이 켜지지 않았다"
slug: logger-isenabled-macos-15
date: 2026-11-01
updated: 2026-11-05
description: "나흘 동안 Yardlet이 macOS 15에서 실행하자마자 종료됐다. SDK는 Logger.isEnabled(type:)를 macOS 11부터 지원한다고 표시하지만, macOS 15.6.1의 libswiftos에는 그 심볼이 없었다."
---

나는 Codex와 Claude Code 같은 코딩 에이전트를 하나의 창에서 실행하는 무료 오픈 소스 Mac 앱 [Yardlet](https://github.com/zzunkie/yardlet)을 만들고 있다. 최소 사양은 macOS 15 이상이라고 적어 두었다. 그런데 나흘 동안 macOS 15에서는 앱이 실행되자마자 종료되고 있었고, 나는 그 사실을 전혀 몰랐다.

## 알게 된 경위

10월 31일, 성능 비교 테스트를 준비하려고 회사 MacBook을 꺼냈다. 그 Mac은 아직 macOS 15.6.1이었다. Yardlet을 실행하자마자 앱이 곧바로 꺼졌다. 창도 뜨지 않고 크래시 리포트만 남았다. 처음에는 회사 Mac이 너무 오래된 탓인가 싶었다.

```text 크래시 리포트
Termination Reason: DYLD, Symbol missing
Symbol not found: _$s2os6LoggerV9isEnabled4typeSbSo0a5_log_E2_ta_tF
Expected in: /usr/lib/swift/libswiftos.dylib
```

그 심볼은 `os` 모듈의 `Logger.isEnabled(type:)`였다. 디버그 로그를 아무도 보고 있지 않을 때 텍스트 선택 관련 디버그 문자열을 만들지 않으려고 딱 한 곳에서 호출해 둔 메서드였다.

공개 배포된 0.11.0, 0.11.4, 0.11.5 디스크 이미지를 내려받아 `nm -u`로 확인해 보니 세 버전 모두 이 심볼을 임포트하고 있었다. 첫 공개 릴리스인 0.11.0은 10월 27일에 나갔다. 내 Mac은 macOS 27을 쓰고 있어서 그 문제를 한 번도 마주치지 못했던 것이다.

## 컴파일이 통과한 이유

배포 타깃(deployment target)이 macOS 15이므로 더 최신 API를 호출했다면 가용성(availability) 오류가 나야 정상이다. 그런데 Xcode 27.1 SDK에서 `Logger`는 macOS 11부터 사용 가능하다고 선언되어 있고, `isEnabled(type:)`에는 별도의 가용성 표기가 없다(축약본):

```swift
@available(macOS 11.0, iOS 14.0, watchOS 7.0, tvOS 14.0, *)
public struct Logger : @unchecked Sendable {
  // ...
  public func isEnabled(type: OSLogType) -> Bool
```

그래서 컴파일러는 이 메서드가 macOS 11부터 존재한다고 판단한다. 하지만 Command Line Tools에 포함된 macOS 15.5 SDK의 `libswiftos.tbd`에는 해당 심볼이 없다. macOS 27 SDK에는 들어 있고, macOS 15.6.1의 `libswiftos.dylib`는 이 심볼을 내보내지 않는다. macOS 26은 아직 직접 확인하지 못했다.

> **업데이트(11월 5일):** 이후 Apple Developer Technical Support의 Quinn이 macOS 26을 확인해 주었다. 이 심볼은 26.2에는 없고 26.7.1에는 있으며, Apple 내부 버그 기록상 26.4에서 추가된 것으로 보인다고 한다. 그는 가용성 표기 불일치에 관한 버그도 직접 등록했다. [Apple Developer Forums의 답변 보기](https://developer.apple.com/forums/thread/855301?answerId=914801022#914801022).

## 수정 방법

`OSLog`에는 자체 `isEnabled(type:)`가 있고, 이는 macOS 10.12부터 존재한 C 함수 `os_log_type_enabled`로 연결된다. 그래서 `OSLog` 핸들을 따로 두고 그 핸들로 `Logger`를 만든 뒤 핸들에 직접 묻도록 고쳤다.

```swift
static let logHandle = OSLog(subsystem: bundleID, category: "conversation-selection")
static let log = Logger(logHandle)

guard logHandle.isEnabled(type: .debug) else { return }
```

## 나머지 임포트 심볼 점검

다음 번에는 이런 방식으로 문제를 발견하고 싶지 않았다. macOS 15.6.1 Mac에서 실행 파일이 약한 링크(weak linking) 없이 임포트하는 심볼을 모두 뽑아 해당 시스템 라이브러리가 실제로 내보내는 심볼 목록과 대조했다. 아래는 그때 쓴 스크립트의 간략한 버전이다(종료 코드는 검사하지 않는다).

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

macOS 15에서는 SwiftUI가 SwiftUICore를 re-export하므로 직접 re-export까지 따라가도록 만들었다. 강한 임포트(strong import)가 4,261개였던 0.11.5에서 이 스크립트는 딱 한 줄을 출력했다: `libswiftos os.Logger.isEnabled(type: __C.os_log_type_t) -> Swift.Bool`.

그날 밤 바로 0.11.6을 냈다. 배포하기 전에 Apple 공증을 마친 디스크 이미지를 macOS 15.6.1 Mac으로 복사해 확인했다. 4,291개 임포트에서 아무 경고도 나오지 않았고, 빈 홈 폴더로 실행해도 앱이 정상적으로 켜져 있었다.

## 바뀐 점

이제 모든 릴리스는 배포 전에 이 스크립트 검사와 macOS 15 Mac에서의 실제 실행을 거친다. 지원하는 가장 오래된 macOS 버전에서 앱을 띄워 보는 CI 작업도 계획해 두었으나 아직 구축 전이다.

그동안 배포 타깃을 설정하면 컴파일러가 호환성을 지켜 준다고 생각했다. 하지만 컴파일러는 SDK가 선언한 내용만 믿고 검사할 뿐이고, 이번 경우 SDK가 적어 둔 버전은 macOS 11이었다.
