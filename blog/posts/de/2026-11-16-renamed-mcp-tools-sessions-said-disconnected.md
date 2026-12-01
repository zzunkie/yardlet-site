---
title: "Ich habe meine MCP-Tools umbenannt – und 8 von 20 fortgesetzten Sitzungen hielten den Server für tot"
slug: renamed-mcp-tools-sessions-said-disconnected
date: 2026-11-16
description: "Nachdem ich kontobezogene MCP-Tools zu einzelnen Tools zusammengelegt hatte, meldeten 8 von 20 fortgesetzten Claude-Code-Sitzungen, der Server sei getrennt, und riefen keine Tools mehr auf – obwohl der Server nie ausgefallen war."
---

Am 8. November um 02:30 Uhr installierte ich einen neuen Build von [Yardlet](https://github.com/zzunkie/yardlet) auf meinem Mac und startete die App neu. Yardlet ist eine kostenlose, quelloffene Mac-App, die ich entwickle und die Coding-Agents wie Claude Code und Codex nebeneinander in einem Fenster ausführt. Nach dem Neustart setzten meine Claude-Code-Sitzungen ihre Arbeit fort.

Um 03:10 Uhr schrieb ich meiner Koordinations-Sitzung (einer Agent-Sitzung, die Arbeit an die anderen Sitzungen verteilt) auf Koreanisch: „Die Sitzungen melden alle, sie seien getrennt worden. Was ist da los?“ Um 03:13 Uhr schrieb ich noch einmal: „Es ist das erste Mal, dass Sitzungen so etwas beim Fortsetzen melden.“

Der Koordinator hielt es zunächst für Aufräumarbeiten nach dem Neustart, die sich von selbst erledigen würden. Kurz darauf korrigierte er sich und hielt das Release von Yardlet 0.11.10 unmittelbar vor der Veröffentlichung an, bis die Ursache geklärt war.

## Warum sich die Tool-Namen änderten

Yardlet betreibt einen eigenen MCP-Server für die gestarteten Agents, mit Konnektoren wie Gmail, Google Calendar und Google Drive. Bis zum 8. November bekam jedes Konnektor-Konto eine eigene Kopie jedes Tools, mit dem Konto im Tool-Namen. Bei mir sind 6 Google-Konten verbunden. 39 Funktionen über 6 Konten ergaben allein 234 Google-Tools – 45 % der insgesamt 517 Tools.

All diese Kopien standen im Weg, sobald ein Agent nach Tools suchte. Bei einer Tool-Suche in Codex waren 8 Trefferplätze mit kontospezifischen Kopien derselben Funktion belegt und verdrängten andere Tools, die der Agent brauchte.

Die Änderung bestand darin, pro Funktion nur noch ein einziges Tool anzubieten, mit einem Pflichtparameter `account`, statt das Konto in den Namen zu packen. Dadurch wurden aus 517 Tools 322, und die Liste der Tool-Namen, die Claude Code in jede Sitzung lädt, schrumpfte um 42 %. Der Hauptgrund war Treffsicherheit, nicht Kosten – auch wenn Berechtigungslisten und Skills mit den alten Namen angepasst werden mussten. Als meine Koordinations-Sitzung am 6. November den Umbau erklärte, antwortete ich: „Oh, der neue Weg ist viel besser.“

## Was die 20 fortgesetzten Sitzungen wirklich sahen

Nachdem das Release 0.11.10 angehalten war, ging eine separate Analyse-Sitzung alle 20 fortgesetzten Sitzungen durch. In jeder einzelnen waren alle 322 Tools vorhanden, und es gab weder fehlgeschlagene noch ausstehende MCP-Server (`failedMcpServers` und `pendingMcpServers` waren leer). Jede Sitzung, die nach der Meldung tatsächlich ein Tool aufrief, hatte Erfolg – eine Sitzung machte 88 Aufrufe.

Die verschwundenen Tools zählten genau 195 Stück, und es handelte sich ausschließlich um die alten kontospezifischen Namen, die zusammengelegt worden waren. 39 Funktionen mal 5 entfernte Kontokopien ergibt 195 – genauso wie 517 minus 322.

Die Trennungsmeldung stammte daher, wie Claude Code fehlende verzögerte Tools beim Fortsetzen beschreibt. Wenn verzögerte Tools einer fortgesetzten Sitzung nicht mehr in der Tool-Liste auftauchen, beschreibt Claude Code sie als Tools, deren „MCP server disconnected“ sei – unabhängig vom tatsächlichen Zustand des Servers. Sind es mehr als 30, verkürzt es die Liste auf `mcp__yardlet__* (195)`. Direkt neben „MCP server disconnected“ liest sich diese Zeile, als sei der gesamte Server abgestürzt.

Von den 20 fortgesetzten Sitzungen erklärten 8, sie seien getrennt, und versuchten gar keinen Aufruf. Stattdessen arbeiteten sie um Tools herum, die die ganze Zeit liefen.

Eine Koordinations-Sitzung sollte ein freigegebenes Deployment an die zuständige Sitzung übergeben. In dem Glauben, die Tools seien weg, führte sie das Deployment kurzerhand selbst aus. Das Ergebnis stimmte, nur der Ausführende hatte sich geändert. Meine Promotion-Sitzung behauptete, die Browser-Tools seien weg, und schob eine Search-Console-Prüfung auf, bis ihr eine andere Sitzung schrieb, dass die Tools weiterhin funktionierten.

## Ein zweites Problem in den Gesprächsprotokollen

Die Prüfung der Sitzungen legte noch ein zweites Problem durch die Umbenennung offen. Claude Code speichert die geladenen Tool-Definitionen einer Sitzung im Gesprächsprotokoll (`deferred_tools_record`) und verwendet sie beim Fortsetzen weiter. Sitzungen, die vor dem Update ein Google-Tool geladen hatten, besaßen noch die alte Definition ohne `account`-Parameter, weshalb ihr erster Aufruf abgewiesen wurde. Das passierte in 3 von 17 Sitzungen.

Yardlet bearbeitet die eigenen Gesprächsprotokolle der Agents nicht, um das zu beheben, weil diese Dateien dem Agent gehören. Stattdessen nennt ein abgewiesener Aufruf in seiner Fehlermeldung jetzt die gültigen `account`-Werte, sodass der nächste Versuch in einem Schritt klappt. Diese Änderung ging in [Pull Request #613](https://github.com/zzunkie/yardlet/pull/613), und Yardlet 0.11.10 erschien noch am selben Abend öffentlich. Die Release-Notes zu 0.11.10 weisen außerdem darauf hin, dass vor dem Update begonnene Claude-Code-Aufgaben einmalig melden können, Yardlets Tools seien getrennt.

Im Rückblick auf diese Nacht hat das Umbenennen eines Tools nicht nur verändert, was der Agent aufrufen konnte, sondern auch, was der Client dem Agent erzählte. Diese 8 Sitzungen vertrauten der Statuszeile statt einen einzigen Aufruf zu probieren – während bei den abgewiesenen Aufrufen eine klare Fehlermeldung mit den erwarteten Werten dafür sorgte, dass sich der Agent selbst half.
