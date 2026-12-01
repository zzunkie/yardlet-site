---
title: "macOS 15に存在しないLoggerシンボルが原因でMacアプリが起動しなかった話"
slug: logger-isenabled-macos-15
date: 2026-11-01
updated: 2026-11-05
description: "4日間、YardletはmacOS 15で起動直後に終了していた。SDK上ではLogger.isEnabled(type:)がmacOS 11から利用可能と記されているが、macOS 15.6.1のlibswiftosには存在しなかった。"
---

CodexやClaude Codeといったコーディングエージェントを1つのウィンドウで動かせる、無料・オープンソースのMacアプリ[Yardlet](https://github.com/zzunkie/yardlet)を作っている。対応環境はmacOS 15以降としている。ところが4日間、YardletはmacOS 15で起動した瞬間に落ちていた。しかも、そのことに気づいていなかった。

## 発覚の経緯

10月31日、性能比較のために会社のMacBookを準備していた。そのMacはまだmacOS 15.6.1だった。Yardletを起動した瞬間、ウィンドウも出ずに終了し、クラッシュレポートだけが残った。最初は会社のMacが古すぎるのかと思った。

```text Crash report
Termination Reason: DYLD, Symbol missing
Symbol not found: _$s2os6LoggerV9isEnabled4typeSbSo0a5_log_E2_ta_tF
Expected in: /usr/lib/swift/libswiftos.dylib
```

このシンボルは`os`モジュールの`Logger.isEnabled(type:)`である。デバッグログを誰も見ていないときにテキスト選択のデバッグメッセージ生成を省くため、1か所だけ使っていた。

公開済みの0.11.0、0.11.4、0.11.5のディスクイメージをダウンロードして`nm -u`で確認したところ、3つともこのシンボルをインポートしていた。最初の公開リリースである0.11.0を出したのは10月27日だ。手元の開発用MacはmacOS 27で動かしているため、まったく踏まなかった。

## なぜコンパイルが通ったのか

デプロイターゲットはmacOS 15に設定しているので、それより新しいAPIを呼べば可用性（availability）エラーになるはずだと思っていた。しかしXcode 27.1のSDKでは、`Logger`全体がmacOS 11以降で利用可能とされており、`isEnabled(type:)`自身には個別の可用性注釈がついていない（抜粋）。

```swift
@available(macOS 11.0, iOS 14.0, watchOS 7.0, tvOS 14.0, *)
public struct Logger : @unchecked Sendable {
  // ...
  public func isEnabled(type: OSLogType) -> Bool
```

そのため、コンパイラはmacOS 11から存在するものとして扱う。ところがCommand Line Tools付属のmacOS 15.5 SDKの`libswiftos.tbd`にはこのシンボルが存在せず、27 SDKには存在し、macOS 15.6.1の`libswiftos.dylib`もこれをエクスポートしていない。macOS 26については未確認だった。

> **2026年11月5日追記:** Apple Developer Technical SupportのQuinn氏がmacOS 26を確認してくれた。26.2にはシンボルがなく26.7.1には存在しており、Appleのバグ記録からすると26.4で追加された可能性が高いという。可用性注釈の不一致についてもバグを起票してくれた。[Apple Developer Forumsでの回答はこちら](https://developer.apple.com/forums/thread/855301?answerId=914801022#914801022)。

## 修正方法

`OSLog`には独自の`isEnabled(type:)`があり、これはmacOS 10.12から存在するC関数`os_log_type_enabled`に結びついている。そこで`OSLog`ハンドルを保持し、そこから`Logger`を生成して、有効判定はハンドル側に尋ねる形に改めた。

```swift
static let logHandle = OSLog(subsystem: bundleID, category: "conversation-selection")
static let log = Logger(logHandle)

guard logHandle.isEnabled(type: .debug) else { return }
```

## 他のインポートもすべて調べる

次に同じ踏み方をしたくなかった。macOS 15.6.1のMac上で、実行バイナリが弱リンクなしでインポートしているシンボルを列挙し、それぞれのシステムライブラリがその環境で実際にエクスポートしているシンボルと突き合わせた。そのときの簡易スクリプトは次の通り（終了コードのチェックは省いている）。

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

macOS 15ではSwiftUIがSwiftUICoreを再エクスポートしているため、直接のre-exportも辿るようにしている。0.11.5の強いインポート4,261件に対して、このスクリプトが出力したのは1行だけだった：`libswiftos os.Logger.isEnabled(type: __C.os_log_type_t) -> Swift.Bool`。

同じ夜に0.11.6をリリースした。公開前に公証済みのディスクイメージをmacOS 15.6.1のMacへコピーし、4,291件のインポートに対してスクリプトの出力が空であることを確認したうえで、空のホームフォルダで起動して落ちないことを確かめた。

## その後変えたこと

現在は毎回のリリース前に、この検査とmacOS 15実機での起動確認を必ず行うようにしている。対応する最古のmacOSでアプリを起動するCIジョブも計画しているが、まだ構築していない。

デプロイターゲットを設定しておけばコンパイラが守ってくれると思っていた。だがコンパイラが守るのはSDKに書かれた宣言までであり、今回の宣言はmacOS 11だった。
