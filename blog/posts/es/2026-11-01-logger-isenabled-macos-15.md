---
title: "Un símbolo de Logger que falta en macOS 15 impedía que mi app para Mac arrancara"
slug: logger-isenabled-macos-15
date: 2026-11-01
updated: 2026-11-05
description: "Durante cuatro días, Yardlet se cerraba nada más abrirse en macOS 15. El SDK marca Logger.isEnabled(type:) como disponible desde macOS 11, pero la biblioteca libswiftos de macOS 15.6.1 no lo incluye."
---

Desarrollo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto para ejecutar agentes de programación como Codex y Claude Code en una sola ventana. Pide macOS 15 o posterior. Durante cuatro días se cerró al arrancar en macOS 15 sin que yo lo supiera.

## Cómo lo descubrí

El 31 de octubre estaba preparando el MacBook de mi empresa para una comparativa de rendimiento. Ese Mac sigue en macOS 15.6.1. Yardlet se cerró en cuanto lo abrí: ni rastro de la ventana, solo un informe de fallo. Lo primero que pensé fue que el Mac de la empresa era simplemente demasiado antiguo.

```text Crash report
Termination Reason: DYLD, Symbol missing
Symbol not found: _$s2os6LoggerV9isEnabled4typeSbSo0a5_log_E2_ta_tF
Expected in: /usr/lib/swift/libswiftos.dylib
```

Ese símbolo es `Logger.isEnabled(type:)` del módulo `os`. Lo usaba en un solo sitio, para no construir mensajes sobre la selección de texto cuando nadie está leyendo los registros de depuración.

Descargué las imágenes de disco públicas de 0.11.0, 0.11.4 y 0.11.5 y las comprobé con `nm -u`. Las tres lo importan. La 0.11.0, la primera versión pública, salió el 27 de octubre. Mi Mac lleva macOS 27, así que nunca lo vi.

## Por qué compiló

El objetivo de despliegue es macOS 15, así que esperaba un error de disponibilidad si llamaba a algo más reciente. En el SDK de Xcode 27.1, `Logger` está marcado como disponible desde macOS 11, e `isEnabled(type:)` no declara disponibilidad propia (resumido):

```swift
@available(macOS 11.0, iOS 14.0, watchOS 7.0, tvOS 14.0, *)
public struct Logger : @unchecked Sendable {
  // ...
  public func isEnabled(type: OSLogType) -> Bool
```

Por eso el compilador lo trata como presente desde macOS 11. Sin embargo, el SDK de macOS 15.5 que viene con las Command Line Tools no incluye ese símbolo en `libswiftos.tbd`; el SDK 27 sí lo incluye, y `libswiftos.dylib` en macOS 15.6.1 no lo exporta. No he probado macOS 26.

> **Actualización, 5 de noviembre:** Quinn, de Apple Developer Technical Support, comprobó después macOS 26. El símbolo falta en 26.2 y está presente en 26.7.1, y los informes de errores de Apple apuntan a que llegó en 26.4. También abrió un informe de fallo por el desajuste de disponibilidad. [Su respuesta en los Apple Developer Forums](https://developer.apple.com/forums/thread/855301?answerId=914801022#914801022).

## La solución

`OSLog` tiene su propio `isEnabled(type:)`, que llama a la función en C `os_log_type_enabled`, presente desde macOS 10.12. Así que guardo un handle de `OSLog`, creo el `Logger` a partir de él y hago la comprobación sobre ese handle:

```swift
static let logHandle = OSLog(subsystem: bundleID, category: "conversation-selection")
static let log = Logger(logHandle)

guard logHandle.isEnabled(type: .debug) else { return }
```

## Comprobar el resto de importaciones

No quería descubrir el siguiente fallo de la misma manera. En el Mac con macOS 15.6.1 listé los símbolos que el ejecutable importa sin enlazado débil y comprobé uno por uno si su biblioteca del sistema en ese Mac los exporta. Aquí va una versión rápida del script (sin comprobar códigos de salida):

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

Sigue las reexportaciones directas, ya que SwiftUI reexporta SwiftUICore en macOS 15. Con 0.11.5, que tiene 4,261 importaciones fuertes, imprimió una sola línea: `libswiftos os.Logger.isEnabled(type: __C.os_log_type_t) -> Swift.Bool`.

La 0.11.6 salió esa misma noche. Antes de publicarla copié la imagen de disco notarizada al Mac con macOS 15.6.1. El script no imprimió nada para sus 4,291 importaciones, y la app se mantuvo abierta al arrancarla con una carpeta de usuario vacía.

## Qué cambió

Ahora cada versión pasa por esta comprobación y por un arranque en ese Mac con macOS 15 antes de publicarse. Tengo previsto montar un trabajo de CI que abra la app en el macOS más antiguo compatible, pero todavía no está listo.

Daba por hecho que el compilador haría respetar el objetivo de despliegue. En realidad solo aplica lo que declara el SDK, y aquí el SDK decía macOS 11.
