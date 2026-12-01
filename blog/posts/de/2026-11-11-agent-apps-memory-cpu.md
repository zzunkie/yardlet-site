---
title: "Arbeitsspeicher und CPU von acht Coding-Agent-Apps auf einem Mac"
slug: agent-apps-memory-cpu
date: 2026-11-11
kind: Messung
description: "Am 9. und 10. November habe ich Yardlet 0.11.10 und sieben weitere Coding-Agent-Apps auf einem MacBook Pro gemessen: im Leerlauf nach dem ersten Start, bei zehn streamenden Aufgaben, mit zwanzig Browser-Tabs und über eine Stunde. Hier sind die Zahlen, wo Yardlet schlechter abschneidet, was die Tabelle auslässt, und die Rohdaten."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, die Coding-Agents wie Codex und Claude Code in einem Fenster ausführt.

Angefangen habe ich damit, weil die Agent-Apps, die ich nutzte, meinen Mac immer weiter auffraßen. Sobald ein paar Agents gleichzeitig liefen, fraßen die Electron-Apps immer mehr Arbeitsspeicher – also schrieb ich eine native App. Das war ein Gefühl, keine Messung. Am 9. und 10. November habe ich Yardlet gegen die Apps gemessen, die tatsächlich dafür eingesetzt werden – auf einem Mac, alle auf dieselbe Weise. Dieser Beitrag dokumentiert diese beiden Tage. Jede dieser Apps veröffentlicht häufig Updates; lies das Ganze also als datierte Momentaufnahme, nicht als Rangliste.

## Was ich gemessen habe

Acht Apps, jeweils das neueste öffentliche Release vom 9. November (bei T3 Code das neueste Nicht-Nightly), jeder Download gegen seine veröffentlichte SHA-256-Prüfsumme und Apples Notarisierung geprüft: Yardlet 0.11.10, Herdr 0.1.14 (samt seines Servers herdr-core 0.1.19), Conductor 0.93.0, cmux 0.65.2, Superset 2.0.6, T3 Code 0.1.7, Paseo 0.15.3 und Orca 1.4.254. Yardlet 0.11.11 erschien nach diesen Läufen und steht nicht in der Tabelle. Auch die Codex-App und die Claude-App fehlen: Beide starten mit einem Anmeldebildschirm, und dieser Test lief ohne Konten.

Alles lief auf einem MacBook Pro (M1 Pro, 16 GB) unter macOS 15.6.1, mit laufendem Docker Desktop, wie es auf diesem Mac üblich ist. Jede App startete in einem frischen, leeren Home-Verzeichnis ohne gespeicherte Einstellungen und ohne Login. Die Befehle `claude` und `codex` waren Attrappen: kleine Skripte, die wie die echten CLIs antworten, aber kein Modell aufrufen – so verließ nichts den Rechner, und jede App erhielt dieselbe Art von gestreamter Ausgabe im gleichen Tempo, etwa 30 Fragmente pro Sekunde.

Arbeitsspeicher ist die Summe von `phys_footprint` – der Zahl, die die Aktivitätsanzeige als Speicher zeigt – über jeden Prozess, den macOS der App zurechnet: ihre eigenen Prozesse, Web-Renderer, GPU-Helfer, die System-WebKit-Dienste ihrer Webviews sowie die von ihr gestarteten Shells und Server. Herdr führt seine Agents über einen separaten Server aus, herdr-core, den macOS der App nicht zurechnet, also habe ich ihn bei Herdr addiert. Die CLI-Attrappen sind aus allen Summen ausgenommen. CPU ist der Durchschnitt über das Messfenster, einmal pro Sekunde gesampelt; 100 % entspricht einem vollen Kern.

## Im Leerlauf beim ersten Start

Jede App wurde zum ersten Mal geöffnet, 60 Sekunden in Ruhe gelassen und anschließend 120 Sekunden gemessen. Drei Durchläufe in rotierender Reihenfolge; angegeben ist der Median-Lauf.

| App | Speicher | CPU | Erster Bildschirm |
|---|---:|---:|---|
| Yardlet 0.11.10 | 53 MiB | 0,5 % | Startbildschirm |
| Herdr 0.1.14 | 77 MiB | 0,9 % | Hauptfenster, ohne Login |
| Conductor 0.93.0 | 153 MiB | 6,0 % | Leeres Fenster vor Registrierung |
| cmux 0.65.2 | 193 MiB | 28,9 % | Begrüßungsvideo |
| Superset 2.0.6 | 259 MiB | 0,2 % | Anmeldung |
| T3 Code 0.1.7 | 532 MiB | 1,2 % | Onboarding |
| Paseo 0.15.3 | 537 MiB | 6,1 % | Einrichtung |
| Orca 1.4.254 | 675 MiB | 17,2 % | Onboarding |

Das sind die Kosten des ersten Bildschirms jeder App – also dessen, was ein neuer Nutzer sieht –, nicht einer angemeldeten App mit echten Projekten. Conductor und Superset verlangen ein Konto, bevor es weitergeht. cmux spielt beim ersten Start ein Begrüßungsvideo ab; beim zweiten Start ohne Video kam cmux auf 168 MiB und 2,9 %.

## Unter Last

Die Lastszenarien brauchen eine Chat-Ansicht, die den Dummy-Agent ohne Konto akzeptiert; deshalb liefen sie nur mit drei Apps: Yardlet, T3 Code und Paseo. Klicks und Tastatureingaben waren geskriptet, für jede App identisch und bei gleicher Fenstergröße. Ein Durchlauf pro Szenario.

- **Zehn streamende Aufgaben:** Zehn Aufgaben mit jeweils langem Verlauf streamen rund sechseinhalb Minuten lang gleichzeitig; fünf Minuten werden gemessen.
- **Wechseln zwischen langen Aufgaben:** Mit diesem Verlauf wird fünf Minuten lang alle 10 Sekunden die nächste Aufgabe geöffnet und hoch- und zurückgescrollt.
- **Zwanzig Browser-Tabs:** Zwanzig echte öffentliche Seiten (GitHub-Repositories, Pull Requests und Issues; Dokumentation von Apple, Python, MDN, React, Tailwind, Next.js, Kubernetes und TypeScript; zwei Wikipedia-Artikel, Stack Overflow, Hacker News, Reddit sowie die Seiten von Vercel, Figma und MacBook Pro) im eingebauten Browser der App; eine Minute zum Einpendeln, danach zwei Minuten Messung.
- **Eine Stunde Sitzung:** In diesem Zustand – mit den zwanzig noch offenen Tabs – bekommen drei Aufgaben alle 5 Minuten einen neuen zweiminütigen Streaming-Zug, der Browser wechselt alle 30 Sekunden zum nächsten Tab, und dazwischen wird alle 10 Sekunden die nächste Aufgabe geöffnet und gescrollt.

| Szenario | Yardlet 0.11.10 | T3 Code 0.1.7 | Paseo 0.15.3 |
|---|---:|---:|---:|
| Zehn streamende Aufgaben | 214 MiB · 45 % | 867 MiB · 47 % | 987 MiB · 67 % |
| Wechseln zwischen langen Aufgaben | 275 MiB · 7 % | 774 MiB · 8 % | 845 MiB · 10 % |
| Zwanzig Browser-Tabs | 2.474 MiB · 1,6 % | kein Browser | 4.227 MiB · 90 % |
| Eine Stunde, Speicher Start → Ende | 1.793 → 1.847 MiB | 798 → 908 MiB | 4.361 → 4.362 MiB |
| Eine Stunde, CPU | 16 % | 16 % | 100 % |

Der Speicher in den ersten drei Zeilen ist der Median über das Messfenster. Die Ein-Stunden-Zeilen nennen den Speicher der ersten und letzten Minute sowie die durchschnittliche CPU-Last. Yardlet lief zwei Stunden lang; gezeigt wird die erste Stunde, und am Ende der zweiten Stunde lag es bei 1.904 MiB. Yardlet zählte in den ersten beiden Szenarien einen Prozess und 27 im Browser-Szenario; Paseo kam dort auf 56.

T3 Code hat keinen eingebauten Browser, daher enthält seine Ein-Stunden-Sitzung keine Tabs, während bei Yardlet und Paseo zwanzig offen sind. Sein geringerer Speicher dort ist also kein direkter Vergleich mit Yardlet; der Browser-Vergleich ist Yardlet gegen Paseo. Außerdem lief T3 Code mit der Claude-Code-Attrappe, weil sein Codex-Pfad ein ChatGPT-Login verlangt; Yardlet und Paseo liefen mit der Codex-Attrappe.

## Wo Yardlet schlechter abschneidet

- Im Leerlauf brauchte der Anmeldebildschirm von Superset weniger CPU als Yardlet: 0,16 % gegenüber 0,48 %.
- Yardlet ist die einzige dieser Apps, die schon beim Start eine Agent-CLI startet – einen Codex-App-Server zum Auslesen des Kontos. Hier war das die Attrappe und fiel aus der Summe heraus. Der echte Prozess bringt eigenen Speicherverbrauch mit.
- Zwanzig Tabs kosten Yardlet 2,5 GB, den Großteil davon in den Web-Renderern seines Browsers. Das ist weniger als Paseos 4,2 GB für dieselben Seiten, aber der höchste Wert, den Yardlet in diesem Beitrag erreicht. Ich habe Yardlets Ein-Stunden-Sitzung nicht ohne Tabs gemessen, daher verrät die Tabelle nicht, wie viel Speicher es über eine Stunde braucht, wenn man den Browser nie öffnet.
- In der Zwei-Stunden-Sitzung war Yardlets Main-Thread 264-mal für eine Viertelsekunde oder länger beschäftigt, 122-mal davon in der ersten Stunde. Der Median lag bei 0,28 Sekunden, das Maximum bei 0,44 Sekunden. Yardlet protokolliert diese Pausen selbst; die anderen Apps tun das nicht, sodass ich sie nicht vergleichen konnte.

## Was diese Messung nicht aussagt

Die Agent-CLIs waren Attrappen. Echte Modelle, echte Agent-Ausgaben und angemeldete Apps wurden nicht gemessen, und eine echte Agent-CLI verbraucht in jeder App eigenen Arbeitsspeicher. Startzeit und gefühlte Reaktionsgeschwindigkeit wurden ebenfalls nicht gemessen.

Es war nur ein Mac. Die VM von Docker Desktop belegte darauf rund 4,8 GB, der freie Speicher war also knapp – besonders in den Lastszenarien –, und die CPU-Werte können höher ausfallen als auf einem besser ausgestatteten Mac. Jedes Lastszenario lief einmal.

Herdr, cmux und Orca wurden diesmal nur im Leerlauf gemessen. Sie zeigen Agents in einem Terminal, was ein eigener Vergleich gegenüber einer Chat-Ansicht wäre, und dafür fehlte mir die Zeit. Conductor und Superset verlangen ein Konto, bevor sie mehr anzeigen.

## Selbst nachprüfen

Alles hinter den Tabellen liegt direkt neben diesem Beitrag:

- [runs.csv](/blog/assets/agent-apps-memory-cpu/runs.csv): jeder einzelne Lauf mit Median- und Spitzen-Speicher, Durchschnitts- und 95.-Perzentil-CPU, Prozesszahl und Load-Average. Enthält auch die Zweitstarts, eine spätere Nachmessung von Yardlet neben Herdr am selben Abend sowie zwei ausgeschlossene Läufe. Diese beiden blieben an einem macOS-Dialog „Schlüsselbund nicht gefunden“ hängen, der bei einem leeren Home-Ordner erscheint und bei einem regulären Login-Schlüsselbund nie auftritt; deshalb habe ich diese Apps neu gemessen.
- [fake-codex.py](/blog/assets/agent-apps-memory-cpu/fake-codex.py) und [fake-claude.py](/blog/assets/agent-apps-memory-cpu/fake-claude.py): die verwendeten Attrappen. Sie entstanden aus den Skripten unter [scripts/perf-bench](https://github.com/zzunkie/yardlet/tree/main/scripts/perf-bench) im Yardlet-Repository, ergänzt um ein paar weitere Antworten, nach denen die Apps fragen.
- [sample-group.swift](/blog/assets/agent-apps-memory-cpu/sample-group.swift): der Sampler. Einmal pro Sekunde liest er per `proc_pid_rusage` den `phys_footprint` und die CPU-Zeit für jeden Prozess unter dem App-Bundle oder jeden Prozess, den macOS der App zurechnet.
- [Die Tabelle als einzelnes Bild](/blog/assets/agent-apps-memory-cpu/table.png).

Um die Leerlauf-Messungen auf deinem eigenen Mac zu wiederholen, lade jedes Release herunter, prüfe SHA-256 und Notarisierung, starte es mit `HOME` und `CFFIXED_USER_HOME` auf einen leeren Ordner sowie den Attrappen vorne im `PATH`, breche den Schlüsselbund-Dialog ab, falls er erscheint, warte 60 Sekunden und lass den Sampler 120 Sekunden laufen.

Falls ich das erneut messe, erscheint dazu ein neuer, datierter Beitrag statt einer Änderung an diesem hier.
