---
title: "Codex prüfte Claude Codes Patch dreimal: zwei echte Regressionen, eine Fehleinschätzung"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "Bevor ich einen Fünf-Zeilen-Fix an swift-winrt schickte, ließ ich Codex dreimal den Patch prüfen, den Claude Code geschrieben hatte. Zwei Funde waren echte Regressionen. Der dritte war falsch – und ihm nachzugehen kostete zwei unnötige Änderungen."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, die Coding-Agents wie Claude Code und Codex in einem Fenster ausführt. Mein Setup in jener Woche, in den Worten, die ich damals benutzte: „claude code writes, codex reviews“. Ein zweites Modell fängt Dinge ab, über die das erste hinweggeht.

Am 31. Oktober probierte ich eine Windows-Version von Yardlet aus, gebaut mit Swift und WinUI 3 auf Basis von [swift-winrt](https://github.com/thebrowsercompany/swift-winrt), der Swift-Projektion für WinRT.

## Der Bug in `NavigationView.MenuItems`

In der WinUI-3-App unter Windows App SDK 1.7.250909003 fand `IVector<Object>.IndexOf` auf `NavigationView.MenuItems` kein Element, das über die Projektion angehängt worden war. Es fand nicht einmal den Wert, den `GetAt` gerade zurückgeliefert hatte. `IndexOf` auf einer `UIElementCollection` fand sein Element hingegen schon.

Die Ursache steckte im Support-Code von swift-winrt. Übergab man eine projizierte Runtime-Klasse dort, wo eine WinRT-API `Object` erwartet, erhielt der Aufgerufene einen in Swift implementierten Wrapper, der eigens für diese Konvertierung erzeugt wurde – nicht das Objekt selbst. Der Wrapper beantwortet `QueryInterface` für `IUnknown` mit sich selbst; jede Konvertierung bekam also eine eigene COM-Identität, und nativer Code, der Objekte anhand ihrer COM-Identität vergleicht, erkannte sie nicht wieder.

Der Fix, den Claude Code schrieb, umfasste fünf Zeilen: `AnyWrapper.toABI` übergibt eine `WinRTClass` als den `IInspectable`-Zeiger, den `_getABI()` liefert. Es schrieb außerdem Tests im Stil des Repositories. Mit den Tests allein schlugen 2 von 111 fehl; mit dem Fix keiner mehr.

## Warum ein zweites Review

Der Patch sollte an ein fremdes Projekt gehen. Meine Notiz an die Sitzung an jenem Abend, aus dem Koreanischen übersetzt: „Das geht nach außen, also prüfen wir es vorher noch einmal gründlich.“

Reviewer war Codex (GPT-6 Astra mit extra-hohem Reasoning-Aufwand), das den Fix nicht geschrieben hatte. Aus der Claude-Code-Aufgabe heraus startete Yardlets Tool `run_agent` es als Subagent und gab die Antwort in derselben Unterhaltung zurück. Es erhielt den Basis-Commit, den Diff, den Entwurf des Pull-Request-Texts und beide Testergebnisse – Tests allein und Tests mit Fix –, aber nicht das Fazit des Autors. Jedes Mal gab Codex an, den Quellcode gelesen, die Windows-Tests aber nicht selbst erneut ausgeführt zu haben.

## Runde 1: `GetRuntimeClassName` bei einer komponierbaren Unterklasse

Das erste Review kam um 14:05 UTC mit einem blockierenden Befund zurück.

Bei einer Swift-Unterklasse einer komponierbaren Klasse ohne Overrides-Interface – wie `BaseNoOverrides` in der Testkomponente – läuft über den neuen Pfad ein `WinRTClassWeakReference<BaseNoOverrides>`. Das `GetRuntimeClassName` der gemeinsamen `IInspectable`-Vtable castet es zu `WinRTClass`, der Cast schlägt fehl, und das Objekt meldet `WinRTClassWeakReference<…>` statt seines WinRT-Klassennamens. Vor der Änderung hielt der alte Wrapper die eigentliche Unterklasse und meldete den korrekten Namen. Code, der Typen oder XAML-Metadaten über den Runtime-Klassennamen nachschlägt, bekäme den falschen.

Ein Test für diesen Fall schlug in der CI vor dem Fix fehl und bestand danach. `GetRuntimeClassName` in der Vtable schaut jetzt durch die schwache Referenz hindurch.

## Runde 2: eine Zugriffsverletzung in `Resolve`

Das zweite Review um 14:57 UTC entdeckte ein weiteres blockierendes Problem.

`Resolve` in der Weak-Reference des Support-Codes reichte den Zeiger aus `toABI` an das statische `AnyWrapper.queryInterface` weiter, das diesen Zeiger als Swift-Wrapper interpretiert. Nach der ersten Änderung kann der Zeiger jedoch das native WinRT-Objekt sein, das dieses Speicherlayout nicht besitzt.

Das ließ sich reproduzieren. Mit den Änderungen an `toABI` und `GetRuntimeClassName`, aber ohne diese Korrektur, beendet sich der Testprozess direkt nach dem Start von `testResolveProjectedClass` ohne Zusammenfassung mit `0xC0000005` – einer Zugriffsverletzung. `Resolve` ruft `QueryInterface` jetzt über die Vtable des Zeigers auf, den `toABI` zurückgibt, und eine neue Runtime-Klasse `ReferenceTarget` in der Testkomponente deckt den Fall ab.

## Runde 3: eine Fehleinschätzung zu `GetWeakReference`

Das dritte Review um 15:27 UTC erhob einen dritten blockierenden Einwand: `GetWeakReference` würde jetzt fehlschlagen, weil es das Objekt per `QueryInterface` auf Swifts eigenes Interface entpacke, weshalb „alle Tests bestanden“ für diesen Pfad nicht stimmen könne.

Code und CI zeigten, dass die Behauptung falsch war, und sie wurde verworfen. Bei der Verfolgung des Hinweises waren allerdings zwei unnötige Änderungen entstanden. Beide wurden zurückgenommen.

## Aktueller Stand

Der Pull Request ging noch am selben Tag um 17:33 UTC online: [„Pass projected runtime classes as themselves where WinRT takes an Object“](https://github.com/thebrowsercompany/swift-winrt/pull/272). Aus den fünf Zeilen wurden 16 Dateien, +179 −6, größtenteils Tests und neu generierte Test-Bindings. Auf einem Windows-Runner in GitHub Actions führt die Test-App 112 Tests aus – 1 übersprungen, kein Fehlschlag –, unter Swift 6.2 im Debug-Build und Swift 6.4.1 im Release-Build; `main` hat 110.

Der Pull Request benennt auch eine Verhaltensänderung. Bei einem projizierten Objekt, das keine Swift-Unterklasse ist, erhält ein `Object`-Parameter jetzt das WinRT-Objekt selbst; beim Zurücklesen entsteht also eine andere Swift-Instanz (`===` ist false), und `==` vergleicht die COM-Identität.

Yardlets eigene Kopie des Patches wurde durch die geprüfte Version ersetzt. Stand 8. November hat der Pull Request noch keine Kommentare oder Reviews, und bisher lief nur ein statischer Scan; die Build- und Test-Workflows wurden auf dem Fork noch nicht ausgeführt.

## Wie ich jetzt vorgehe

Den Agent, der eine Änderung geschrieben hat, sie noch einmal prüfen zu lassen, prüft meist nur seine eigenen Annahmen noch einmal. Der zweite Agent setzte am Code und den Ergebnissen an und fand zwei echte Bugs – darunter einen Absturz –, die sowohl der schreibenden Sitzung als auch einer grünen Test-Suite entgangen waren.

Ein prüfender Agent bekommt deshalb den Diff und die Testergebnisse, nicht mein Fazit. Und ein Reviewer kann mit derselben Überzeugung danebenliegen wie richtig liegen: Jeder blockierende Befund wird erst reproduziert oder in der CI geprüft, bevor er akzeptiert oder verworfen wird. Die Fehleinschätzung in Runde drei kostete dennoch Zeit und zwei Änderungen, die wieder rückgängig gemacht werden mussten.

## Wie das abläuft

In Yardlet laufen beide Agents über ihre eigenen CLIs mit ihren vorhandenen Logins. Eine Claude-Code-Aufgabe kann Codex per `run_agent` als Subagent aufrufen und die Antwort in derselben Unterhaltung lesen, oder beide Aufgaben liegen im Split-View nebeneinander. In einem Git-Repository kann jede Aufgabe in ihrem eigenen Worktree starten. Die Einrichtung steht in der [README](https://github.com/zzunkie/yardlet), oder du installierst Yardlet per `brew install --cask zzunkie/tap/yardlet`.
