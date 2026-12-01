---
title: "Un symbole Logger absent sur macOS 15 empêchait mon application Mac de démarrer"
slug: logger-isenabled-macos-15
date: 2026-11-01
updated: 2026-11-05
description: "Pendant quatre jours, Yardlet quittait dès le lancement sur macOS 15. Le SDK indique Logger.isEnabled(type:) comme disponible depuis macOS 11, mais libswiftos de macOS 15.6.1 ne l'exporte pas."
---

Je développe [Yardlet](https://github.com/zzunkie/yardlet), une application Mac gratuite et open source permettant d'exécuter des agents de codage comme Codex et Claude Code dans une seule fenêtre. Elle annonce nécessiter macOS 15 ou ultérieur. Pendant quatre jours, elle a quitté dès le lancement sur macOS 15 sans que je le sache.

## Comment je l'ai découvert

Le 31 octobre, je préparais mon MacBook d'entreprise pour une comparaison de performances. Ce Mac tourne encore sous macOS 15.6.1. Yardlet a quitté à l'instant même où je l'ai lancé. Aucune fenêtre, seulement un rapport de plantage. Ma première réaction a été de penser que le Mac de l'entreprise était simplement trop ancien.

```text Crash report
Termination Reason: DYLD, Symbol missing
Symbol not found: _$s2os6LoggerV9isEnabled4typeSbSo0a5_log_E2_ta_tF
Expected in: /usr/lib/swift/libswiftos.dylib
```

Ce symbole correspond à `Logger.isEnabled(type:)` issu du module `os`. Je l'utilisais à un seul endroit, pour éviter de construire des messages de débogage sur la sélection de texte lorsque personne ne lit les journaux de débogage.

J'ai téléchargé les images disque publiques des versions 0.11.0, 0.11.4 et 0.11.5 et je les ai vérifiées avec `nm -u`. Toutes les trois l'importaient. La version 0.11.0, première publication publique, était sortie le 27 octobre. Mon propre Mac tourne sous macOS 27, si bien que je ne m'en étais jamais rendu compte.

## Pourquoi cela a compilé

La cible de déploiement est macOS 15 ; je m'attendais donc à une erreur de disponibilité si j'appelais quoi que ce soit de plus récent. Dans le SDK de Xcode 27.1, `Logger` est marqué disponible depuis macOS 11, et `isEnabled(type:)` ne porte aucune annotation de disponibilité propre (version abrégée) :

```swift
@available(macOS 11.0, iOS 14.0, watchOS 7.0, tvOS 14.0, *)
public struct Logger : @unchecked Sendable {
  // ...
  public func isEnabled(type: OSLogType) -> Bool
```

Le compilateur le traite donc comme présent depuis macOS 11. Pourtant, le SDK macOS 15.5 fourni avec les Command Line Tools ne contient pas ce symbole dans `libswiftos.tbd`, le SDK 27 le contient, et `libswiftos.dylib` sur macOS 15.6.1 ne l'exporte pas. Je n'ai pas vérifié macOS 26.

> **Mise à jour du 5 novembre :** Quinn, de l'Apple Developer Technical Support, a vérifié macOS 26 depuis. Le symbole est absent sur 26.2 et présent sur 26.7.1, et les tickets internes d'Apple laissent penser qu'il est arrivé avec 26.4. Il a également ouvert un rapport de bogue au sujet de cette incohérence de disponibilité. [Sa réponse sur les Apple Developer Forums](https://developer.apple.com/forums/thread/855301?answerId=914801022#914801022).

## Le correctif

`OSLog` possède son propre `isEnabled(type:)`, qui s'appuie sur la fonction C `os_log_type_enabled`, présente depuis macOS 10.12. Je conserve donc un handle `OSLog`, je construis le `Logger` à partir de celui-ci et j'interroge le handle :

```swift
static let logHandle = OSLog(subsystem: bundleID, category: "conversation-selection")
static let log = Logger(logHandle)

guard logHandle.isEnabled(type: .debug) else { return }
```

## Vérifier les autres imports

Je ne voulais pas découvrir le prochain problème de la même manière. Sur le Mac sous macOS 15.6.1, j'ai listé tous les symboles importés par l'exécutable sans liaison faible (weak linking), puis vérifié chacun d'eux par rapport à ce que sa bibliothèque système exporte sur cette machine. Voici une version sommaire du script (elle ne contrôle pas les codes de sortie) :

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

Le script suit les réexports directs, puisque SwiftUI réexporte SwiftUICore sur macOS 15. Pour la version 0.11.5, sur 4 261 imports forts, il a affiché une seule ligne : `libswiftos os.Logger.isEnabled(type: __C.os_log_type_t) -> Swift.Bool`.

La version 0.11.6 est sortie le soir même. Avant de la publier, j'ai copié l'image disque notariée sur le Mac sous macOS 15.6.1. Le script n'a rien signalé pour ses 4 291 imports, et l'application est restée ouverte au lancement dans un dossier personnel vide.

## Ce qui a changé

Désormais, chaque version passe par cette vérification et par un lancement sur ce Mac sous macOS 15 avant d'être publiée. Une tâche CI qui lance l'application sur la plus ancienne version prise en charge de macOS est prévue, mais pas encore mise en place.

Je considérais la cible de déploiement comme une garantie imposée par le compilateur. En réalité, le compilateur ne fait respecter que ce qu'affirme le SDK — et ici, le SDK affirmait macOS 11.
