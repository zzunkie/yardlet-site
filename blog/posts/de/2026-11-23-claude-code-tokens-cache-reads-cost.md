---
title: "98 % unserer Claude-Code-Tokens waren Cache-Reads – aber nur 52 % der Kosten"
slug: claude-code-tokens-cache-reads-cost
date: 2026-11-23
description: "Über 8 Tage Claude-Code-Transkripte auf meinem Mac machten Cache-Reads 98 % der Tokens aus, aber nur 52 % der API-Vergleichskosten – während Cache-Writes und Output bei 35 % und 13 % lagen."
---

Am 3. November um 18:39 Uhr (koreanischer Zeit) schrieb ich meiner Koordinations-Sitzung (einer Agent-Sitzung, die Arbeit an die übrigen Sitzungen verteilt) auf Koreanisch: „Es sieht so aus, als würden Leute gern Dinge wie den Token-Verbrauch im Blick behalten. Sollen wir das auf den Startbildschirm packen oder an eine passende Stelle?“ Um 18:49 Uhr schrieb ich hinterher: „Schauen wir nach, was gut ankommt, und vergleichen es.“

[Yardlet](https://github.com/zzunkie/yardlet) ist eine kostenlose, quelloffene Mac-App, die ich entwickle und die Coding-Agents wie Claude Code und Codex nebeneinander in einem Fenster ausführt. Eine Sitzung sah sich die Nutzungsseiten in den eigenen Apps der Agents sowie die Community-Tools an, die dieselbe Lücke schließen. Die eigenen Seiten der Agents stellen das Tariflimit (verbrauchte Prozente im 5-Stunden- und Wochenfenster) und den Rücksetzzeitpunkt in den Vordergrund. Sie lassen weg, welche Aufgabe oder welches Projekt die Tokens verbraucht hat, wann ein Limit beim aktuellen Tempo erschöpft ist und wie hoch die API-Vergleichskosten sind – genau das decken die Community-Tools ab.

Vier Entscheidungen kamen zurück: ein Verbrauchsband auf dem Startbildschirm, dort ebenfalls die API-Vergleichskosten zu zeigen, das Zählen standardmäßig zu aktivieren und die Daten ein Jahr lang aufzubewahren. Ich überließ sie dem Koordinator, der jeweils die empfohlene Option nahm.

## Was 8 Tage Transkripte zeigten

Bevor eine Zeile Code entstand, las die Sitzung 8 Tage Claude-Code-Transkripte auf meinem Mac rein lesend aus, vom 27. Oktober bis zum 3. November.

In diesen 8 Tagen waren 98 % der Claude-Code-Tokens Cache-Reads, die aber nur 52 % der API-Vergleichskosten ausmachten. Cache-Writes lagen bei 2 % der Tokens und 35 % der Kosten, Output bei 0,2 % der Tokens und 13 % der Kosten, und neuer (nicht gecachter) Input lag bei beiden unter 0,01 %. Am 17. November zählte eine Sitzung dieselben 8 Tage mit der ausgelieferten Funktion erneut durch und kam auf dieselben Anteile. In den folgenden zwei Wochen, vom 4. bis 16. November, ergab dieselbe Zählung 98 % der Tokens und 49 % der Kosten für Cache-Reads, 35 % der Kosten für Cache-Writes und 16 % für Output.

| Art | Anteil an den Tokens | Anteil an den API-Vergleichskosten |
| --- | --- | --- |
| Cache-Reads | 98 % | 52 % |
| Cache-Writes | 2 % | 35 % |
| Output | 0,2 % | 13 % |
| Neuer Input | unter 0,01 % | unter 0,01 % |

Claude Opus 5.5 machte 99,6 % dieser Tokens aus. Laut Anthropics öffentlicher Preisseite (wie am 3. November in Yardlet übernommen) liegen die Preise pro Million Tokens bei 4 $ für Input, 5 $ für einen 5-Minuten-Cache-Write oder 8 $ für einen 1-Stunden-Cache-Write, 0,20 $ für einen Cache-Read und 20 $ für Output. Ein Cache-Read kostet also 1/20 von neuem Input, ein Cache-Write das 25- bis 40-Fache eines Cache-Reads und Output das 100-Fache.

Diese Dollarbeträge sind API-Äquivalente. Ein Abo zahlt sie nicht; es rechnet in Tariflimits ab, und die App beschriftet den Wert mit „API-Äquivalent“. Im Startbildschirm-Band und auf der Nutzungsseite zeichnen wir die Balken nach API-Vergleichskosten statt nach Tokens und zeigen bei der Aufschlüsselung nach Art zwei Balken übereinander – Tokens über Kosten –, damit beide Bilder direkt vergleichbar sind.

## Wo das Zählen schiefging

Claude Code schreibt pro Inhaltsblock einer Antwort eine Transkriptzeile, und jede dieser Zeilen trägt die Nutzungsdaten der Antwort, während der Output auf seinen Endstand wächst. Jede Antwort (`message.id`) wird deshalb genau einmal gezählt, mit ihrem jeweils höchsten Output-Wert.

Eine geforkte oder verzweigte Unterhaltung kopiert frühere Antworten in eine neue Datei. Unsere erste Idee, Kopien anhand der Erstellungszeit der Datei zu erkennen, funktionierte nicht. Von den Dateien der letzten 3 Tage hatten 94 von 222 eine erste Antwort, die älter war als die Erstellungszeit der Datei – etwa weil Konto-Ordner aufgeräumt wurden. Stattdessen speichern wir die Response-IDs der letzten 14 Tage in einer kleinen SQLite-Datei, und eine erneut gesehene ID ergänzt nur den noch nicht gezählten Output. Dieselbe ID tauchte 152-mal in zwei Dateien auf, bei rund 79.000 Antworten insgesamt.

Codex schreibt laufende Summen; jeder Wert ist also die Differenz zum vorherigen, und die Datei eines Codex-Subagents spielt zunächst den Verlauf seiner Elternsitzung ab, den wir überspringen.

## Tariflimits auslesen

Wir schätzen Tariflimits niemals aus lokalen Tokens, sondern zeigen ausschließlich die Limit-Werte, die der Anbieter selbst zurückgibt. Unsere Angabe „erschöpft in“ entsteht aus zwei eigenen Abfragen desselben Fensters beim Anbieter, mindestens 15 Minuten auseinander innerhalb der letzten Stunde. Das Abrufen der Limits alle 5 Minuten bei offenem Startbildschirm startete die CLIs von drei Konten 36-mal pro Stunde – wir haben das Intervall daher auf 15 Minuten umgestellt.

Die Zählung wurde mit Yardlet 0.11.9 standardmäßig aktiv ausgeliefert; schaltest du sie aus, wird der Zählordner (`~/.yardlet/usage/`) gelöscht.
