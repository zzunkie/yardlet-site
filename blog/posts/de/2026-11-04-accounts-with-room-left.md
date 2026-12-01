---
title: "Jede Agent-Aufgabe auf dem Konto mit freiem Kontingent starten"
slug: accounts-with-room-left
date: 2026-11-04
description: "Ich nutze Arbeits- und Privatkonten für Claude Code und Codex. Yardlet liest die Limits jedes Kontos direkt aus der CLI und startet neue Aufgaben auf dem Konto mit Spielraum, statt mich jedes Mal zu fragen."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, die Coding-Agents wie Codex und Claude Code in einem Fenster ausführt.

Für beide Agents habe ich mehrere Konten – geschäftlich und privat –, und meist laufen rund zehn Sitzungen parallel. Am 1. November stießen meine Sitzungen dreimal an ein Limit: ein Fünf-Stunden-Limit um 5:21 Uhr morgens, „You've hit your weekly limit · resets 3am“ um 21:27 Uhr abends und ein weiteres Fünf-Stunden-Limit um 22:57 Uhr. Jedes Mal lautete die Frage gleich: Welches Konto hat noch Luft?

## Die Limits jedes Kontos, direkt aus der CLI gelesen

Unter Einstellungen › Konten steht jedes Login mit seinem Fünf-Stunden- und Wochenfenster samt Rücksetzzeitpunkt. Yardlet kontaktiert die Anbieter nicht mit einem eigenen Token. Es fragt jede CLI mit dem dort bereits vorhandenen Login ab: Claude Code über den Control-Request `get_usage`, der keinen Modellzug auslöst, Codex über die Rate-Limit-Abfrage seines App-Servers und Antigravity CLI über `agy --print /usage`. Ein Limit, das eine CLI nicht meldet, erscheint als nicht verfügbar – niemals als Null.

## Die Aufgabe wählt das Konto

Im Kontomenü einer neuen Aufgabe steht „Automatisch“, sofern ich keines gezielt auswähle. Eine vom Agent gestartete Aufgabe (eine Unteraufgabe oder ein Subagent), ein angenommener Vorschlag oder eine neue Aufgabe auf „Automatisch“ landet auf dem Konto mit dem meisten freien Kontingent; gleichzeitig gestartete Aufgaben verteilen sich auf die Konten. Die Karte der Aufgabe zeigt, was gewählt wurde und warum:

```text Task card
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

Das Konto wird beim Start mit der Aufgabe gespeichert, sodass sie später genau dort fortgesetzt wird.

Geplante Läufe prüfen vor dem Start. Hat das vorgesehene Konto in einem Fenster nur noch 10 % oder weniger übrig, startet der Lauf stattdessen auf dem Konto mit dem größten Spielraum – und wenn alle Konten fast leer sind, auf dem, das zuerst wieder frei wird. Der Eintrag im Verlauf des Zeitplans nennt das gewählte Konto und das ersetzte.

Zwei kleinere Änderungen entstanden direkt aus meinen eigenen Limit-Treffern. Seit 0.11.7 bietet eine Claude-Limit-Karte nach dem Zurücksetzen „Fortsetzen“ an, sodass ich bei der Rückkehr nicht mehr „continue“ tippen muss. Seit 0.11.8 greift ein Kontowechsel bei einer laufenden Aufgabe, sobald der aktuelle Zug endet, und was ich inzwischen abschicke, geht an das neue Konto. Vorher wurde diese Auswahl während eines laufenden Zugs stillschweigend ignoriert.

## Welche Agents mehr als ein Konto unterstützen

- **Claude Code:** ja, ein `CLAUDE_CONFIG_DIR`-Ordner pro Konto. Von Yardlet angelegte Ordner teilen sich den Gesprächsverlauf des Standardordners, sodass eine Aufgabe auf ein anderes Konto wechseln und ihre Unterhaltung behalten kann.
- **Codex:** ja, ein `CODEX_HOME` pro Konto. Jedes Konto hält seinen eigenen Verlauf, weshalb ein zusätzliches Konto erst an der automatischen Zuweisung teilnimmt, wenn ich es ausdrücklich aufnehme.
- **Kimi Code und Grok Build:** ja, über `KIMI_CODE_HOME` und `GROK_HOME`, genauso wie bei Codex.
- **Cursor Agent und Antigravity CLI:** nein. Beide speichern ihr Login in einem einzigen festen Schlüsselbund-Eintrag.

## Was es nicht tut

Jedes Konto ist eines, bei dem ich mich selbst in der eigenen CLI des Agents angemeldet habe. Yardlet legt keine Konten an, kopiert kein Login von einem Ordner in einen anderen und verschiebt keinen Zug, der bereits läuft. Es entscheidet lediglich, wo die nächste Aufgabe beginnt.

Die Regeln stehen in [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md) („Automatic account assignment“) und [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md).
