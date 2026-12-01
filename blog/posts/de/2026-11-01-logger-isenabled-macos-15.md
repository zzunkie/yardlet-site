---
title: "Ein fehlendes Logger-Symbol unter macOS 15 ließ meine Mac-App beim Start abstürzen"
slug: logger-isenabled-macos-15
date: 2026-11-01
updated: 2026-11-05
description: "Vier Tage lang beendete sich Yardlet unter macOS 15 direkt beim Start. Das SDK markiert Logger.isEnabled(type:) als verfügbar ab macOS 11, doch die libswiftos von macOS 15.6.1 enthält es nicht."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, mit der Coding-Agents wie Codex und Claude Code in einem Fenster laufen. Als Voraussetzung steht dort macOS 15 oder neuer. Vier Tage lang stürzte die App unter macOS 15 direkt beim Start ab – und ich habe es nicht bemerkt.

## Wie ich es herausfand

Am 31. Oktober machte ich mein Firmen-MacBook für einen Performance-Vergleich bereit. Auf diesem Mac läuft noch macOS 15.6.1. Yardlet beendete sich im selben Moment, in dem es startete. Kein Fenster, nur ein Absturzbericht. Mein erster Gedanke war, dass der Firmen-Mac schlicht zu alt sei.

```text Crash report
Termination Reason: DYLD, Symbol missing
Symbol not found: _$s2os6LoggerV9isEnabled4typeSbSo0a5_log_E2_ta_tF
Expected in: /usr/lib/swift/libswiftos.dylib
```

Dieses Symbol ist `Logger.isEnabled(type:)` aus dem Modul `os`. Ich hatte es an einer einzigen Stelle verwendet, um Debug-Meldungen zur Textauswahl zu überspringen, wenn niemand Debug-Logs liest.

Ich lud die öffentlichen Disk-Images von 0.11.0, 0.11.4 und 0.11.5 herunter und prüfte sie mit `nm -u`. Alle drei importieren das Symbol. 0.11.0, das erste öffentliche Release, war am 27. Oktober erschienen. Auf meinem eigenen Mac läuft macOS 27, deshalb habe ich das Problem nie gesehen.

## Warum es sich kompilieren ließ

Das Deployment-Target ist macOS 15, also erwartete ich einen Availability-Fehler, falls ich etwas Neueres aufrufe. Im SDK von Xcode 27.1 ist `Logger` als verfügbar ab macOS 11 markiert, und `isEnabled(type:)` trägt keine eigene Availability-Angabe (gekürzt):

```swift
@available(macOS 11.0, iOS 14.0, watchOS 7.0, tvOS 14.0, *)
public struct Logger : @unchecked Sendable {
  // ...
  public func isEnabled(type: OSLogType) -> Bool
```

Der Compiler geht also davon aus, dass die Methode seit macOS 11 existiert. Das macOS-15.5-SDK der Command Line Tools enthält dieses Symbol jedoch nicht in `libswiftos.tbd`, das 27er-SDK hingegen schon, und `libswiftos.dylib` unter macOS 15.6.1 exportiert es nicht. macOS 26 habe ich nicht geprüft.

> **Update, 5. November:** Quinn vom Apple Developer Technical Support hat inzwischen macOS 26 geprüft. Unter 26.2 fehlt das Symbol, unter 26.7.1 ist es vorhanden, und Apples Bug-Einträge deuten darauf hin, dass es mit 26.4 eingeführt wurde. Er hat außerdem einen Bug-Report zur falschen Availability-Angabe angelegt. [Seine Antwort im Apple Developer Forum](https://developer.apple.com/forums/thread/855301?answerId=914801022#914801022).

## Der Fix

`OSLog` besitzt ein eigenes `isEnabled(type:)`, das auf die C-Funktion `os_log_type_enabled` verweist, die seit macOS 10.12 vorhanden ist. Ich halte also ein `OSLog`-Handle, erzeuge daraus den `Logger` und frage das Handle ab:

```swift
static let logHandle = OSLog(subsystem: bundleID, category: "conversation-selection")
static let log = Logger(logHandle)

guard logHandle.isEnabled(type: .debug) else { return }
```

## Die übrigen Imports prüfen

Den nächsten Fehler dieser Art wollte ich nicht auf demselben Weg entdecken. Auf dem Mac mit macOS 15.6.1 listete ich alle nicht schwach verlinkten Symbole auf, die das Binary importiert, und glich jedes einzelne mit den Exporten der jeweiligen Systembibliothek ab. Eine grobe Fassung des Skripts (ohne Exit-Code-Prüfung):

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

Es folgt direkten Re-Exporten, da SwiftUI unter macOS 15 `SwiftUICore` re-exportiert. Bei Version 0.11.5 mit 4.261 starken Imports gab es genau eine Zeile aus: `libswiftos os.Logger.isEnabled(type: __C.os_log_type_t) -> Swift.Bool`.

0.11.6 erschien noch in derselben Nacht. Vor der Veröffentlichung kopierte ich das notarisierte Disk-Image auf den Mac mit macOS 15.6.1. Das Skript blieb bei den 4.291 Imports still, und die App startete mit leerem Home-Verzeichnis ohne Absturz.

## Was sich geändert hat

Jetzt durchläuft jedes Release vor der Veröffentlichung diese Prüfung sowie einen Starttest auf jenem macOS-15-Mac. Ein CI-Job, der die App auf der ältesten unterstützten macOS-Version startet, ist geplant, aber noch nicht eingerichtet.

Ich hatte das Deployment-Target für etwas gehalten, an das mich der Compiler verlässlich bindet. Tatsächlich bindet er mich nur an das, was im SDK steht – und dort stand macOS 11.
