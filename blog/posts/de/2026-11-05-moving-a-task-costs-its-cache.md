---
title: "Was es kostet, eine Claude-Code-Aufgabe auf ein anderes Konto zu verschieben"
slug: moving-a-task-costs-its-cache
date: 2026-11-05
description: "Eine Aufgabe, die auf ein anderes Konto wechselt, lässt ihren Prompt-Cache zurück, und die nächste Anfrage schreibt die gesamte Unterhaltung neu. Ich habe das an 381.700 Anfragen aus meinen eigenen Transkripten gemessen, und Yardlet verschiebt Aufgaben jetzt nur noch, wenn es nichts kostet oder ein Limit sie ohnehin gestoppt hat."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, die Coding-Agents wie Codex und Claude Code in einem Fenster ausführt.

Im [letzten Beitrag](https://yardlet.app/blog/accounts-with-room-left.html) habe ich beschrieben, dass Yardlet jede neue Aufgabe auf dem Konto mit dem meisten freien Kontingent startet. Was ich nicht erwähnt habe, ist die Folge für einen geplanten Lauf, der eine bestehende Claude-Code-Aufgabe fortsetzt: War das Konto der Aufgabe fast erschöpft – 10 % oder weniger im Fenster übrig –, verschob der Lauf die Aufgabe zuerst auf ein anderes Konto. Die Aufgabe behält dabei ihre Unterhaltung, weil die Konto-Ordner von Yardlet den Verlauf von Claude Code teilen. Ich war davon ausgegangen, dass der Wechsel kostenlos sei. Das ist er nicht – und bevor ich die Regel behielt, wollte ich wissen, wie viel er kostet.

## Der Cache bleibt zurück

Claude Code schickt seine Anfragen mit einem Prompt-Cache. In meinen Transkripten wird die Hauptunterhaltung seit Mitte Oktober mit einer Lebensdauer von einer Stunde gecacht, während Subagents den Fünf-Minuten-Cache nutzen. Der Cache gehört dem Workspace, der ihn geschrieben hat; ein Konto kann also nicht lesen, was ein anderes gecacht hat. Wechselt eine Aufgabe das Konto, schreibt ihre erste Anfrage auf dem neuen Konto die gesamte Unterhaltung erneut in den Cache.

Bei Opus 5.5 kostet Input 4 $ pro Million Tokens, ein Ein-Stunden-Cache-Write das Doppelte und ein Cache-Read ein Zwanzigstel davon, also 0,20 $. Dieselben Tokens zu schreiben kostet rund vierzigmal so viel wie sie zu lesen. Ein Teil überlebt den Wechsel: Claude Code versieht den ersten Block seines System-Prompts mit einem globalen Cache-Scope, und dieser Block liest auf dem neuen Konto weiterhin aus dem Cache. In den Wechseln, die ich untersucht habe, waren das 26.000 bis 41.000 Tokens; unten rechne ich mit 30.000. Alles danach wird neu geschrieben.

Ein einmaliger Wechsel kostet also etwa `(context - 30,000) × $7.80 per million tokens`:

- 100.000 Tokens Kontext: rund 0,55 $
- 300.000: rund 2,10 $
- 500.000: rund 3,70 $
- 900.000: rund 6,80 $

Bei den Aufgaben, die ich mir angesehen habe, kostet diese eine Anfrage so viel wie rund dreißig gewöhnliche Anfragen derselben Aufgabe.

## Was 381.700 Anfragen zeigten

Claude Code legt jede Unterhaltung als JSONL unter `~/.claude/projects` ab, und jede Assistant-Zeile enthält `message.usage` mit Input-Tokens, Cache-Writes nach Lebensdauer, Cache-Reads und Output. Seit Anfang Oktober tragen die meisten Zeilen außerdem `cache_miss_reason` – die Angabe der API, warum eine Anfrage nicht aus dem Cache las. `previous_message_not_found` innerhalb einer Stunde werte ich als Kontowechsel. Ich habe jede Gesprächsdatei ausgewertet, die seit dem 1. Oktober angefasst wurde: 3.472 Dateien und 381.700 Anfragen nach dem Entfernen von Duplikaten. Kein Modellzug, kein Login angefasst.

Ein Cache-Verlust nach meiner Zählung, nur in Hauptunterhaltungen: Die vorherige Anfrage hatte mindestens 30.000 Tokens Kontext, diese las weniger als die Hälfte davon, das Modell blieb gleich, und der Kontext schrumpfte nicht. Die verlorenen Tokens sind das Minimum aus dem, was diese Anfrage schrieb, und dem, was die vorherige gecacht hatte; die Zusatzkosten sind diese Tokens zum Write-Preis minus Read-Preis.

- Kontowechsel: 44 Stück, 164 $ API-Äquivalent, 0,4 % der 41.099 $, auf die sich diese fünf Wochen summieren.
- Caches, die schlicht abliefen, weil die Aufgabe länger als eine Stunde ruhte: 5.632 $, also 13,7 %.
- Ein Neustart der CLI auf demselben Konto erhält den Cache. Von 460 Neustarts innerhalb einer Stunde nach der vorherigen Anfrage lasen 374 den Cache, als wäre nichts gewesen; 18 waren Kontowechsel, und 67 verloren ihn, weil sich System-Prompt, Nachrichten oder Tools geändert hatten.

Yardlet selbst hatte nur sechs Wechsel protokolliert – jene, die geplante Läufe ausgelöst hatten –, und drei davon betrafen Aufgaben, die fünf bis neun Stunden geruht hatten, deren Cache vor dem Wechsel also ohnehin weg war. Die übrigen 41 fand ich über die Diagnosefelder. Einer der protokollierten Fälle war genau das Szenario, vor dem ich Sorge hatte: Am 2. November um 23:25 Uhr griff ein geplanter Lauf eine Aufgabe 2,4 Minuten nach ihrer letzten Anfrage auf, verschob sie, und die nächste Anfrage schrieb 390.000 Tokens – 3,02 $, das 33-Fache einer normalen Anfrage dieser Aufgabe.

Von den 15 Wechseln nach einem Limit stand bei 8 ein Reset in 15 bis 50 Minuten bevor. Abwarten hätte den Cache am Leben gehalten. Bei den anderen 7 lag der Reset Stunden entfernt oder es war ein Wochenlimit. Das neue Konto zahlte zwar das Neuschreiben, aber beim Warten auf dem alten Konto wäre die Stunde abgelaufen und der Cache ohnehin verfallen – der Wechsel verlor also nichts, was Warten gerettet hätte.

Die automatische Komprimierung von Claude Code lief in diesen Wochen 167-mal und drückte im Median 970.000 Tokens Kontext auf 90.000 herunter; die erste Anfrage danach schreibt den Cache auf jedem Konto frisch. Eine frisch komprimierte Aufgabe ließe sich kostenlos verschieben, auch wenn Yardlet das noch nicht nutzt: Die Komprimierung passiert innerhalb eines Zugs, und ein Wechsel greift nie in einen laufenden Zug ein. Nicht hilfreich ist dagegen das Warten auf das Ende eines Zugs: Der Cache läuft ab der letzten Anfrage, nicht ab dem Zugende.

## Was Yardlet jetzt tut

Unter Einstellungen › Konten gibt es den standardmäßig aktiven Schalter „Aufgaben auf ein Konto mit Spielraum verschieben“, der eine Claude-Code-Aufgabe nur dann verschiebt, wenn es nichts kostet oder sie am bisherigen Ort nicht weiterkommt:

- Eine ruhende Aufgabe auf einem fast erschöpften Konto wechselt erst, wenn ihr Cache abgelaufen ist – eine Stunde nach der letzten Anfrage –, ohne ihre CLI zu starten.
- Eine durch ein Limit gestoppte Aufgabe wechselt und läuft auf einem Konto mit Spielraum weiter, es sei denn, das Limit setzt noch am selben Tag zurück und bevor ihr Cache abläuft. Dann bleibt sie dort und setzt nach dem Reset fort. Eine Karte, die ich selbst scharfgeschaltet habe, hält ihre Aufgabe ebenfalls an Ort und Stelle.
- Eine Aufgabe mit aktivem Cache bleibt auf ihrem Konto, bis ein Limit sie stoppt oder die Stunde um ist. Ein geplanter Lauf, der eine solche Aufgabe fortsetzt, belässt sie auf ihrem Konto.

Ein Wechsel unterbricht niemals einen laufenden Zug. Ein zweiter Schalter daneben, „Bei Nutzungslimit automatisch fortsetzen“, ist ebenfalls standardmäßig an: Eine Claude-Code-Aufgabe, die an einem noch am selben Tag zurücksetzenden Limit stoppt, läuft nach dem Reset von selbst weiter – genau wie die CLI im Terminal –, statt darauf zu warten, dass ich auf der Karte einen Schalter umlege. Beide greifen ineinander: Eine Aufgabe, deren Limit erst nach Ablauf des Caches zurücksetzt, wechselt sofort auf ein Konto mit Spielraum; eine mit baldigem Reset wartet.

Das liegt auf `main` und kommt mit dem nächsten Release.

## Was sich daraus nicht ablesen lässt

Die Dollarbeträge sind API-Äquivalente. Im Abo wird nichts pro Token abgerechnet; ein Wechsel verbraucht stattdessen einen Teil eines Limit-Fensters, und nach meiner groben Schätzung liegt ein 500.000-Token-Wechsel unter einem Prozent eines Fünf-Stunden-Fensters und weit darunter beim Wochenfenster.

Die 41 nicht protokollierten Wechsel sind aus den Diagnosefeldern abgeleitet; ein Cache, den der Server vorzeitig verworfen hat, sähe genauso aus. Und Codex-Aufgaben verschiebt Yardlet nicht zwischen Konten, weshalb ich dafür nichts gemessen habe.

Die Regel ist in [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md) („Moving tasks to an account with room“) festgehalten.
