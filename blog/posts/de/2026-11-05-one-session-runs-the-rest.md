---
title: "Ich spreche mit einer Sitzung, und sie steuert die übrigen"
slug: one-session-runs-the-rest
date: 2026-11-05
description: "Andrej Karpathy schrieb, er rede nur noch mit Claude und habe drei Dinge von Hand erledigt. Die Entwicklung von Yardlet selbst läuft seit Wochen genauso: eine langlebige Sitzung, mit der ich spreche, Unteraufgaben, die sie startet, und einige wenige Stellen, an denen ich noch Ja sage. Fast nichts von dem, was bei mir landet, sind Freigaben – das meiste ist Lesen."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, die Coding-Agents wie Codex und Claude Code in einem Fenster ausführt.

Letzte Woche hat Andrej Karpathy an einem Vormittag [HackerTube gebaut](https://karpathy.bearblog.dev/hacker-tube/) und dazu notiert, wie er heute arbeitet: „I don't actually do anything resembling traditional engineering anymore (read/write code, run commands in a terminal, or etc.), I only talk to Claude and have it do everything.“ Die Handarbeit bei diesem Projekt bestand aus drei Dingen: einem API-Schlüssel aus einer Google-Cloud-Maske, einem VPS und einer Domain. Das kam mir bekannt vor. Genau so arbeite ich seit einigen Wochen an Yardlet selbst – also ließ ich eine Sitzung beide Arbeitsweisen vergleichen und herausarbeiten, wo sie sich unterscheiden.

## Eine Sitzung, mit der ich spreche

In Yardlet habe ich jederzeit rund zehn Aufgaben offen. Eine davon ist eine koordinierende Sitzung für das Yardlet-Projekt, die seit Mitte Oktober läuft. Ich gebe ihr keinen Code. Ich sage ihr Dinge wie „die Mail-Liste sollte bei mehreren Konten eingeklappt starten“ oder „wird die Freigabe langer Befehle am Smartphone gerade repariert?“, und sie startet Unteraufgaben – jede als eigene Sitzung in ihrem eigenen Worktree –, prüft, was sie zurückmelden, bringt ihre Pull Requests auf `main`, erstellt einen signierten Build und stellt ihn als Update auf meinen Macs bereit.

Zwei Zahlen aus meinen eigenen Logs zeigen, wie viel meiner Kommunikation über diese eine Sitzung läuft. Vom 16. bis 31. Oktober habe ich 128 Nachrichten vom Smartphone an Aufgaben auf dem Mac geschickt. 45 davon – 35 % – gingen an die koordinierende Sitzung; die zweitaktivste Aufgabe bekam 13. In diesen zwei Wochen habe ich vom Smartphone aus null Freigabeanfragen und null Rückfragen beantwortet.

Die letzte Nacht ist ein gutes Beispiel für einen normalen Tag. Zwischen meinem „Ich habe das Update installiert“ und „archiviere die fertigen“ brachte die koordinierende Sitzung eine Reihe Pull Requests unter, baute und verteilte einen signierten Build und schickte zwei Fehler, die ihre Unteraufgaben gemeldet hatten, an neue Unteraufgaben weiter. Was an jenem Tag zu mir zurückkam, war: den SSH-Schlüssel dieses Macs auf einen Windows-PC kopieren, nachsehen, ob eine Benachrichtigung wirklich auf dem Bildschirm erschien, eine Test-E-Mail freigeben, den Build installieren. Karpathys Liste bestand aus einem API-Schlüssel, einem Server und einer Domain. Beide Listen laufen auf Dinge hinaus, die meine eigenen Hände oder meine eigenen Konten brauchen – erledigt, während der Agent arbeitet.

## Wo die Unterschiede liegen

**Eine Sitzung, die wochenlang lebt.** HackerTube dauerte etwa zwei Stunden. Meine koordinierende Sitzung trägt das Projekt seit Mitte Oktober, und was sie trägt, ist eine Übergabedatei neben dem Code, nicht das Gedächtnis der Sitzung: ein datierter Abschnitt pro Tag mit allem, was gelandet ist, welcher Build auf welchem Mac bereitsteht, was auf CI wartet und was auf mich wartet. Ein Neustart oder eine Komprimierung beginnt mit dieser Datei. Eine Sitzung so lange am Leben zu halten bedeutet vor allem, diese Datei aktuell zu halten.

**Die Worker sind eigene Sitzungen.** Karpathy ließ Claude mit der Workflow-Funktion von Claude Code Sonnet über die Hacker-News-Kommentare auffächern, wobei die Worker innerhalb der startenden Sitzung laufen. Meine Unteraufgaben sind vollständige Sitzungen mit eigenem Worktree und eigenem Verlauf. Sie erscheinen neben allem anderen in der Seitenleiste, und ich kann jede öffnen und direkt mit ihr sprechen, ohne den Umweg über den Koordinator. Das macht das Eingreifen leicht – und genau daher kommt auch der zusätzliche Leseaufwand.

**Ich habe ein paar Stellen behalten, an denen ich Ja sage.** Er gab Claude die Server-IP und ließ es deployen – das passt zu einer persönlichen Seite ohne Konten, auf der für niemanden sonst etwas kaputtgehen kann. Ich lasse die koordinierende Sitzung selbstständig mergen und bauen, aber ein Produktions-Deploy, ein öffentliches Release, alles, was andere Menschen sehen, und das Löschen von Daten warten weiter auf ein ausdrückliches Ja von mir, weil ein Fehler dort Menschen trifft, die die App nutzen oder mit mir arbeiten. Am 28. Oktober fragte ein Agent, ob ein bestimmter Satz auf die Website und in die README gehöre. Ich antwortete mit einem einzeiligen Gedankengang, der eigentlich eine Frage war; er verstand es als Ja, deployte die Website und mergte die README-Änderung. Seitdem handelt ein Agent nur noch bei einem klaren Ja oder einer eindeutigen Anweisung.

## Wie weit gehen

Beim Lesen seines Beitrags stellte sich mir vor allem die Frage, ob ich die Hände noch weiter vom Steuer nehmen sollte. Also bat ich eine Sitzung zu zählen, was eigentlich noch bei mir landete.

Es waren keine Freigaben. Zwei Wochen lang hatte ich nichts vom Smartphone freigegeben, und an jenem Morgen wartete keine einzige Aufgabe auf ein Ja von mir. Es war Lesen. Ich hatte elf ungelesene Aufgaben in der Seitenleiste, und sieben davon waren Unteraufgaben. Eine Unteraufgabe meldet sich vor dem Ende bei der Sitzung zurück, die sie gestartet hat; wenn ich sie öffnete, war ihr Ergebnis also längst beim Koordinator eingetroffen und über dessen Bericht wieder bei mir gelandet. Ich las dasselbe Ergebnis zweimal.

Die Ursache liegt darin, wie Yardlet Dinge als gelesen markiert: Die Ungelesen-Markierung einer Aufgabe verschwindet, wenn ein Fenster sie anzeigt – liest eine andere Sitzung das Ergebnis per Tool aus, bleibt sie stehen. Die Markierung zu löschen, sobald der Koordinator eine Unteraufgabe liest, hätte meine Seitenleiste aufgeräumt. Ich habe mich dagegen entschieden. Es würde für alle Yardlet-Nutzer das Verhalten ändern, ohne dass man es merkt, und wer Ergebnisse von Unteraufgaben direkt liest, würde sie verpassen. Es passt zu meiner Arbeitsweise, gefällt anderen aber womöglich nicht – also bleibt es draußen.

Der Fix landete stattdessen in meiner eigenen Anweisungsdatei: Die Sitzung, die eine Unteraufgabe gestartet hat, archiviert sie, sobald die Arbeit gelandet ist und nichts darin auf mich wartet, und nennt im Bericht, was sie archiviert hat. Die Unteraufgaben liegen weiter im Archiv, falls ich sie brauche, und fertige Unteraufgaben bleiben meiner Ungelesen-Liste fern.

Übrig bleibt das, was Karpathy beschrieben hat: eine Sitzung, mit der ich spreche, eine kurze Liste von Dingen, die nur ich erledigen kann – dazwischen abgearbeitet –, und ein Ja von mir überall dort, wo ein Fehler andere Menschen erreicht. Yardlet ist das Fenster, in dem diese Sitzungen leben, und die koordinierende Sitzung steuert die anderen über dieselben Aufgaben-Tools, die jeder Agent in Yardlet bekommt.
