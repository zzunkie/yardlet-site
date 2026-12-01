---
title: "Meine E-Mails an Coding-Agents übergeben – und das Senden für mich behalten"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8 bringt ein Postfach für Gmail, Outlook und IMAP mit. Agents lesen einen Thread und schreiben die Antwort über den Konnektor des Kontos als Entwurf; jedes Absenden läuft über die Freigabe des Agents."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, die Coding-Agents wie Codex und Claude Code in einem Fenster ausführt.

Früher habe ich meine E-Mails in Apple Mail erledigt. Als ich diese Woche auf einen neuen Mac umzog, kamen meine Konten nicht mit, und beim erneuten Einrichten fiel mir auf, dass ich dort schon eine ganze Weile weder E-Mails gelesen noch Antworten geschrieben hatte. Agents in Yardlet lasen die Threads über die Gmail- und Outlook-Konnektoren und legten Antworten als Entwürfe ab. Das Mail-Programm war nicht mehr der Ort, an dem ich mit E-Mails arbeitete – also gehörten E-Mails in die Werkbank, direkt neben die Agents.

Yardlet 0.11.8 ergänzt ein Postfach. Es ist standardmäßig deaktiviert. Unter Einstellungen › Allgemein › Postfach lässt es sich einschalten, und in der Seitenleiste erscheint Mail neben Aufgaben und Persönlichen Agents. Dieser Beitrag erklärt, was gespeichert wird, wie ein Thread beim Agent landet, wer auf Senden drückt und warum Naver Mail IMAP brauchte.

## Es liest den Dienst und speichert fast nichts

Das Postfach nutzt das Login, das der Konnektor bereits besitzt. Gmail wird über die Gmail-API mit dem Scope `gmail.modify` gelesen, den der Konnektor angefordert hat, Outlook über Microsoft Graph mit `Mail.ReadWrite` und `Mail.Send`. Zusätzliche Rechte werden nicht verlangt, und Konnektor sowie Postfach teilen sich einen Token.

Die E-Mails bleiben beim Anbieter. Das Postfach lädt beim Öffnen eine Liste und hält sie im Arbeitsspeicher: die erste Seite jedes Posteingangs, die in einem Fenster geöffneten Ordner, die letzten 30 Threads. Auf die Festplatte schreibt es genau einen Wert pro Konto – wie weit die Historie des Posteingangs gelesen wurde (eine Gmail-History-ID, ein Graph-Delta-Link, die nächste UID eines IMAP-Posteingangs) –, damit Nachrichten, die bei geschlossenem Yardlet ankamen, trotzdem gemeldet werden. Kein Betreff, keine Adresse und keine Zeile einer Nachricht landet auf der Platte oder im Log.

Nach neuen E-Mails wird einmal pro Minute geprüft: `users.history.list` bei Gmail (kostet 2 Quota-Einheiten), die Delta-Abfrage des Posteingangs bei Outlook, `STATUS` bei IMAP. Ein Modell ist daran nicht beteiligt. Nachrichten, die in Gmails Haupt-Tab oder Outlooks Relevanz-Posteingang landen, lösen eine Benachrichtigung aus.

HTML-Mails werden ohne Skripte, ohne Cookies oder Speicher und mit einer Inhaltsregel dargestellt, die sämtliche `http`- und `https`-Anfragen blockiert, bis ich für diese Nachricht **Bilder anzeigen** wähle – ein Tracking-Pixel hat also nichts zu melden. Lässt sich die Regel nicht kompilieren, zeigt die App die Nachricht als reinen Text.

## Einen Thread an einen Agent übergeben

**Agent fragen** in einem Thread öffnet einen neuen Chat und setzt die Daten des Threads in die Eingabezeile:

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

Darunter schreibe ich, was getan werden soll. Die Nachricht selbst wird nicht eingefügt. Der Agent liest sie über das Konnektor-Tool in dieser Zeile, sieht also den aktuellen Stand im Postfach, und fremder Text landet nicht dort, wo meine Anweisungen stehen.

Von dort arbeitet der Agent wie gewohnt mit den Tools des Konnektors weiter. Er kann das Konto durchsuchen, andere Threads für Kontext lesen und mit `create_draft` eine Antwort verfassen. Der Entwurf wird im eigenen Entwürfe-Ordner des Kontos abgelegt, erscheint im Thread des Postfachs unter einem orangefarbenen **Entwurf** und ist genauso in jeder anderen Mail-App sichtbar.

## Wer auf Senden drückt

Bei einem Entwurf im Postfach habe ich **Senden**, **Bearbeiten** und **Verwerfen**. Senden schickt den Entwurf genau so ab, wie er gespeichert wurde – eine vom Agent geschriebene HTML-Antwort geht unverändert raus. Bearbeiten öffnet ihn als reinen Text samt Empfängern, Blindkopien und Anhängen. Mein eigenes Senden wartet fünf Sekunden, in denen **Rückgängig** die Nachricht zurückholt.

Auch der Agent kann senden, aber nicht eigenmächtig. Die Sende-Tools (`send_draft` und `send_message`) stehen auf der Liste der Werkzeuge, die jedes Mal die Freigabe des Agents durchlaufen. In Claude Code hat die Anfragekarte kein „Immer erlauben“. Für Gmail und Outlook zeigt sie Empfänger, Betreff und die ersten 1.200 Zeichen des Texts; wenn der Agent einen Gmail-Entwurf per ID senden will, liest Yardlet den Entwurf vorher aus Gmail aus und zeigt ihn statt der bloßen ID an. Codex entscheidet anhand der Freigabe-Einstellungen der Aufgabe und der Tool-Annotationen, und ACP-Agents nutzen ihre eigene MCP-Freigabe. Yardlet führt keine eigenen Freigaberegeln. Eine Aufgabe im Modus ohne Berechtigungsabfragen wird bei diesen Tools genauso wenig gefragt wie bei jedem anderen.

## Naver Mail hat keine API

Gmail und Outlook bieten APIs. Ein großer Teil der E-Mails in Korea liegt bei Naver, Daum oder Kakao, und keiner dieser Dienste hat eine API, über die Yardlet Mails lesen könnte. Was sie alle haben, sind IMAP und SMTP mit einem App-Passwort, genau wie Apple Mail oder Thunderbird sie einbinden. Das ist also die dritte Kontoart: Einstellungen › Konnektoren › Konnektor hinzufügen › **Mail (IMAP)**.

Ich tippe die Adresse ein, und sie wählt den Dienst aus: seine IMAP- und SMTP-Server, den Benutzernamen (bei iCloud den Teil vor dem `@`) und was vorher auf der Website des Anbieters eingestellt werden muss, jeden Schritt mit Link. Meist sind das Zwei-Faktor-Authentifizierung, ein App-Passwort und bei Naver, Daum, Kakao sowie Zoho das Einschalten von IMAP. NAVER WORKS, iCloud, Yahoo, AOL, Fastmail und Proton Mail Bridge stehen ebenfalls auf der Liste, und **Anderer IMAP-Server** nimmt die Serverdaten von Hand entgegen.

**Verbinden** meldet sich einmal beim IMAP- und einmal beim SMTP-Server an und direkt wieder ab, ohne etwas zu lesen oder zu senden. Erst wenn beide das Passwort akzeptieren, wird das Konto hinzugefügt. Das App-Passwort landet ausschließlich im Schlüsselbund – weder in einer Datei noch im Log oder in einer Kommandozeile. Server und Adresse sind kein Geheimnis und stehen im Datensatz des Konnektors. Jede Verbindung nutzt TLS ab dem ersten Byte oder wechselt vor der Anmeldung per STARTTLS, wobei das Zertifikat gegen den Servernamen geprüft wird; Server ohne beides werden abgelehnt.

IMAP überlässt dem Client mehr als die APIs. Es gibt keine Threads, also ist jede Nachricht eine eigene Zeile. Ordner werden anhand ihrer Special-Use-Flags gefunden oder über die englischen und koreanischen Namen, die Anbieter vergeben (보낸편지함, 임시보관함, 스팸편지함, 휴지통), kodiert in IMAPs modifiziertem UTF-7. Nachrichten werden mit `BODY.PEEK` gelesen, sodass das Abrufen sie nicht als gelesen markiert, solange ich sie nicht selbst im Postfach öffne. Ein Entwurf ist eine Nachricht mit eigenem `From`, `Date` und `Message-ID`, die an Drafts angehängt wird. Der Versand läuft per SMTP an alle Empfänger ohne Bcc-Zeile, und eine Kopie landet in Gesendet, sofern der Server nicht bereits eine mit derselben `Message-ID` abgelegt hat.

Agents bekommen für ein solches Konto fünf Tools, benannt wie bei Outlook: `search_messages`, `get_message`, `list_folders`, `create_draft` und `send_draft`. Ein Lösch-Tool gibt es nicht, und `send_draft` fragt vor jedem Aufruf nach.

## Abschalten

Schaltet man das Postfach ab, stoppt die Prüfung, offene Ansichten schließen sich, alle Listen, Threads und angefangenen Nachrichten werden verworfen, und die Verlaufsmarkierungen auf der Platte werden gelöscht. Die Konnektoren und ihre Schlüsselbund-Einträge bleiben bestehen, da sie zu Einstellungen › Konnektoren gehören; entfernt man dort ein IMAP-Konto, wird auch sein Passwort gelöscht. Das App-Passwort selbst bleibt beim Anbieter gültig, bis du es dort löschst.

Das Postfach ist in [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md) dokumentiert, die Konnektor-Seite in [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md).
