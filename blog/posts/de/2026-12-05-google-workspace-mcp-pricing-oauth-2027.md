---
title: "Google Workspace MCP im Detail: Preise, Personal-Mode-OAuth, Form Elicitation und die AI-Bedingungen 2027"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, Google Workspace MCP Preise, Google Workspace MCP Personal Mode, Google Workspace MCP OAuth, is_agentic, Workspace AI Tools Addendum 2027, MCP Form Elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "Auswertung der offiziellen GA-Workspace-MCP-Server von Google anhand der Primärquellen: warum 5,000 tägliche Einheiten nur 500 Gmail-Suchen bedeuten, wie Scaled Tier und CASA funktionieren, Grenzen von Personal-Mode-OAuth, zustandslose Form Elicitation und das AI Tools Addendum ab Februar 2027."
---

Am 24. November 2026 hat Google neun offizielle Workspace-Server für das Model Context Protocol (MCP) sowie die Workspace-CLI (`gwscli`) allgemein verfügbar (General Availability) gemacht. In der Ankündigung stechen drei Punkte hervor: ein kostenloses Kontingent von 5,000 täglichen Anfragen, eine einseitige Personal-Mode-OAuth-Einrichtung und eine vereinfachte OAuth-Prüfung.

Als wir einen lokalen Desktop-Agenten-Client migriert und geprüft haben, wie Mehrbenutzer-Agenten-Apps an Google Workspace anbinden, zeigten die Primärdokumente (`workspace.google.com/terms/ai-tools/`, `developers.google.com/workspace/guides/quota-pricing`, `gmail/api/guides/quotas`) zusammen mit direkten `/mcp/v1`-Abfragen sechs architektonische Einschränkungen. Wer sie übersieht, merkt es meist erst mitten in der Umsetzung.

```diagram gws-mcp-tracks
Gemeinsame öffentliche OAuth-App:
  is_agentic-Client -> Standard Tier (5,000 Einheiten/Tag = 500 Gmail-Suchen global) -> Scaled Tier (0 kostenlose MCP-Einheiten, $5/1k Suchen auf Entwicklerkarte + jährliches CASA)

Personal Mode pro Konto + getrennte Nutzer-UI:
  Nutzer-UI (Standard-ID, Calendar REST / IMAP) -> Personal Mode pro Konto (is_agentic=true, 5,000 kostenlose Einheiten/Nutzer) -> Zustandsloses /mcp/v1 + Form Elicitation ($0/Jahr, kein CASA)
```

## Die neun GA-Workspace-MCP-Server und Unterstützung für persönliche `@gmail.com`-Konten

Am 28. November 2026 haben wir sämtliche offiziellen GA-Endpunkte direkt abgefragt (`POST /mcp/v1`, `tools/list` und `/.well-known/oauth-protected-resource/mcp/v1`).

| Dienst | Offizieller Endpunkt | `/mcp/v1`-Tools | `/mcp/v1self`-Tools | Persönliches `@gmail.com` |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | Unterstützt |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | Unterstützt |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | Unterstützt |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | Unterstützt |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | Unterstützt |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | Unterstützt |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | Nur Lesezugriff (4 Schreib-Tools erfordern Workspace) |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | Unterstützt |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | Nicht verfügbar | Profil & Kontakte (`search_directory_people` erfordert Workspace) |

Drei kleine Details sparen Stunden beim Debugging:

- **Der Hostname von People weicht vom Muster ab.** `peoplemcp.googleapis.com` liefert 404; der aktive Host lautet `people.googleapis.com/mcp/v1`.
- **Zwei Dienste bleiben in der Developer Preview.** Classroom (`classroommcp.googleapis.com`) und Universal Search (`workspacemcp.googleapis.com`) verlangen weiterhin eine Preview-Freischaltung.
- **Normale `@gmail.com`-Konten funktionieren fast überall.** Für Workspace MCP ist keine kostenpflichtige Google-Workspace-Domain mehr nötig. Nur fünf Tools setzen ein kostenpflichtiges Workspace-Konto voraus: die vier Chat-Schreib-Tools (`send_message`, `mark_as_read`, `mark_as_unread`, `update_notification_settings`) und `search_directory_people`.

## Preise und Kontingente: warum „5,000 Anfragen/Tag“ nur 500 Gmail-Suchen sind

Google teilt die Nutzung von Workspace MCP in zwei Stufen auf: **Standard Tier** (kostenlos, ohne Abrechnungskonto) und **Scaled Tier** (verbrauchsabhängige Abrechnung ab dem 1. April 2027).

Das beworbene Kontingent im Standard Tier beträgt **5,000 Abrechnungseinheiten pro Tag, pro Google-Cloud-Projekt und pro Produkt**. Sobald mehrere Nutzer ein gemeinsames OAuth-Projekt teilen, kippen zwei Klauseln in der Kontingentdokumentation die Rechnung komplett:

1. **Jede Gmail-Suche kostet 10 Einheiten.** Laut [Kontingenten für Gmail API und MCP-Server](https://developers.google.com/workspace/gmail/api/guides/quotas) verbrauchen `search_threads` und `list_drafts` jeweils 10 Abrechnungseinheiten pro Aufruf. Auf einem gemeinsam genutzten Projekt im Standard Tier teilen sich alle Nutzer zusammen **500 Gmail-Suchen pro Tag**, bevor die gesamte App in `429 RESOURCE_EXHAUSTED` läuft.
2. **Im Scaled Tier sinkt das kostenlose MCP-Kontingent auf null.** Direkte REST-APIs behalten im Scaled Tier große kostenlose Tageskontingente (etwa 1 Million bis 70 Millionen tägliche Einheiten für Gmail REST und 1 Million für Calendar REST). Sobald ein Projekt auf Scaled Tier wechselt, haben die **MCP-Server für Gmail, Calendar und Drive dagegen 0 kostenlose tägliche Einheiten**: Die verbrauchsabhängige Abrechnung startet ab dem allerersten `2xx`-Aufruf (`$0.10` bis `$0.50` pro 1,000 Abrechnungseinheiten, womit `search_threads` bei `$5.00` pro 1,000 Aufrufen liegt).

In einem kostenpflichtigen Cloud-SaaS lassen sich Mandanten drosseln und Scaled-Tier-Gebühren in die Abopreise einrechnen. Bei einer kostenlosen oder quelloffenen Desktop-App führt ein gemeinsames OAuth-Projekt in eine Sackgasse: Im Standard Tier ist nach 500 globalen Gmail-Suchen am Tag Schluss, und im Scaled Tier laufen fremde Agentenschleifen direkt über die Kreditkarte der Maintainer.

## OAuth, `is_agentic`, CASA und die Grenzen von Personal Mode

### Keine Dynamic Client Registration (RFC 7591 / CIMD)

Googles Autorisierungsserver (`accounts.google.com/.well-known/oauth-authorization-server`) stellt weder `registration_endpoint` noch CIMD bereit. Jeder MCP-Client braucht einen vorab registrierten Google-Cloud-OAuth-Client.

### Agentic- und Standard-Client-IDs müssen getrennt bleiben

In der Google Cloud Console gibt es bei OAuth-Clients jetzt die Option **Use this client for an AI-powered agent** (`is_agentic`). Sowohl `Desktop app`-Clients (Loopback `127.0.0.1` + PKCE, standardmäßig mit Offline-Refresh-Tokens) als auch `Web application`-Clients unterstützen sie.

- Wer `/mcp/v1` mit einem regulären OAuth-Client (`is_agentic = false`) aufruft, bekommt beim Token-Austausch noch `200 OK`, scheitert bei den MCP-Aufrufen aber an einem Authentifizierungsfehler (`invalid token`).
- Bietet ein Produkt sowohl eine direkt von Menschen bediente Oberfläche (etwa ein klassisches Postfach oder einen Kalender-Tab über REST-APIs) als auch KI-Agenten-Workflows, verlangt Googles OAuth-Client-Richtlinie **zwei getrennte Client-IDs**: eine Standard-Client-ID für die Nutzer-UI und eine Agentic-Client-ID ausschließlich für Agenten- und MCP-Aufrufe.

### Offizielle MCP-Server befreien öffentliche External-Apps nicht von CASA

Im GA-Blog schreibt Google, offizielle MCP-Server „vereinfachen die OAuth-Verifizierung, Cloud Application Security Assessments und Sicherheitsprüfungen in Unternehmen“. Vereinfacht heißt nicht ausgenommen.

Nach der [Google Workspace User Data and Developer Policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy) (die **MCPs** ausdrücklich neben APIs aufführt) erfordert jede öffentliche External-App mit eingeschränkten Scopes (`gmail.modify`, `drive.readonly`) weiterhin eine vollständige OAuth-Verifizierung sowie eine jährliche **CASA**-Sicherheitsprüfung (ab rund $500 bis $675+ pro Jahr auf Stufe AL1, mit höheren Kosten, falls Google die App in AL2 einstuft). Öffentliche MCP-Apps müssen Prompts und Antworten zudem auf Prompt-Injection prüfen, entweder über Google Cloud Model Armor oder über eine dokumentierte eigene Schutzschicht mit ausdrücklicher Risikoannahme der Nutzer.

Ein operatives Detail aus den OAuth-FAQ erwischt viele Teams unvorbereitet: Wird eine App in der Verifizierung **abgelehnt** (etwa wegen einer verpassten CASA-Frist), fällt Google nicht einfach auf das unverifizierte 100-Nutzer-Limit zurück. Der OAuth-Zugriff auf die nicht genehmigten sensiblen oder eingeschränkten Scopes funktioniert dann überhaupt nicht mehr.

### Personal Mode: schnelles Onboarding, eine strikte Einschränkung

Für Einzelpersonen stellt Google einen einseitigen Personal-Mode-Deep-Link bereit. Er legt ein Projekt an oder wählt ein vorhandenes aus, aktiviert Workspace-APIs und MCP-Dienste, setzt `is_agentic` und erstellt einen Desktop-OAuth-Client ohne App-Verifizierung, ohne CASA, ohne Warnbildschirm für unverifizierte Apps und ohne 7-Tage-Ablauffrist für Refresh-Tokens:

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Im Personal Mode erhält jede Person ihr eigenes kostenloses Standard-Tier-Kontingent von 5,000 Einheiten pro Tag und Produkt. Der Haken ist allerdings kompromisslos: **Ein Personal-Mode-Client akzeptiert die Anmeldung ausschließlich für genau das Google-Konto, das ihn angelegt hat.** Der Versuch, ein zweites `@gmail.com`- oder Arbeitskonto gegen denselben Client zu autorisieren, schlägt sofort mit `error=client_user_mismatch` fehl. Die Einstellung lässt sich nachträglich auch nicht umkehren (ein Personal-Projekt kann später nicht zu External oder Internal wechseln), und in Unternehmensumgebungen, in denen Admins das Anlegen von GCP-Projekten (`resourcemanager.projects.create`) sperren, bleibt weiterhin eine interne Organisations-App oder eine Admin-Freigabe nötig.

Jedes Desktop-Werkzeug, das mehrere Google-Konten unterstützt, muss OAuth-Client-Zugangsdaten daher **pro Google-Konto** speichern und nicht als eine einzige globale Client-ID.

## Zeitplan des Workspace AI Tools Addendum 2027

Das [Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/) (aktualisiert am 24. November 2026) setzt drei feste Stichtage:

| Datum | Meilenstein | Praktische Auswirkung |
| --- | --- | --- |
| **2026-11-24** | GA-Start | 9 MCP-Server und `gwscli` in GA; Standard Tier mit 5,000 Einheiten/Tag aktiv. |
| **2027-02-01** | Inkrafttreten & Durchsetzung | KI-Agenten und AI-Harnesses müssen über Google MCP oder `gwscli` auf Workspace-Dienste zugreifen (direkte REST-Aufrufe und Verschleierung sind untersagt). Agentische direkte REST-Aufrufe werden selbst in Scaled-Projekten auf Standard-Tier-Kontingente gedrosselt. |
| **2027-04-01** | Volle Kontingente & Scaled-Abrechnung | Nicht migrierte Projekte fallen auf Standard-Limits zurück (`403`/`429`). Die verbrauchsabhängige Scaled-Tier-Abrechnung beginnt mit 0 kostenlosen täglichen MCP-Einheiten für Gmail, Calendar und Drive. |

Zwei Abschnitte des Addendum greifen über die reine Transportebene hinaus in die Architektur ein:

- **Geltungsbereich von „GWS Service“ und „AI Harness“.** Abschnitt 1 erfasst jeden KI-Agenten und jede Orchestrierungsschicht („AI Harness“), die auf Workspace-Dienste zugreift (Gmail, Drive, Docs, Sheets, Slides, Calendar, Chat, Tasks, Meet, Keep, Forms). Google Analytics und Google Ads zählen nicht als Workspace-Dienste und bleiben unberührt. Rein menschlich bediente UI-Tabs ohne Modell im Ablauf dürfen über eine separate Standard-Client-ID weiterhin direkte REST-APIs nutzen.
- **30-Tage-Grenze für abgeleitete technische Daten und sofortige Löschung bei Trennung.** Abschnitt 2 verbietet es, Workspace-Nutzerdaten außerhalb aktiver, vom Nutzer freigegebener Aufgaben aufzubewahren, begrenzt abgeleitete technische Informationen (wie Embeddings, Speicherindizes und Organisationsgraphen) auf **30 Tage**, untersagt Modelltraining oder Destillation und verlangt das sofortige Löschen von Nutzerdaten und abgeleiteten technischen Informationen, sobald ein Nutzer die Verbindung trennt oder den Zugriff widerruft.

Dieser Wortlaut in Abschnitt 2 schafft eine echte Grauzone für Entwickler. Die meisten Nutzer gehen selbstverständlich davon aus, dass die E-Mails und Dateien in Gmail und Drive ihnen oder ihrem Unternehmen gehören und ein Agent sie über Wochen hinweg im Gedächtnis halten oder indexieren darf. Das Addendum zieht die Grenze jedoch dort, wo ein Drittanbieter-KI-Tool Workspace-Daten in einen dauerhaften Speicher oder einen langlebigen RAG-Index repliziert. Ausdrückliche Ausnahmen für den internen Agentenspeicher einer eigenen Organisation oder für lokale Coding-Agent-Transkripte auf dem Mac eines Nutzers nennt der Text nicht. Bis Google diese Grenzfälle klarstellt, fährt man architektonisch am sichersten, wenn jeder selbst kontrollierte Cache, Index und Token eine 30-Tage-TTL plus sofortige Löschung beim Trennen erzwingt und die App auf zustandslose On-Demand-Abrufe über `/mcp/v1` statt auf dauerhafte Hintergrundsynchronisation setzt.

## Vier Protokoll-Fallen bei `/mcp/v1`

Selbst wenn OAuth und Abrechnung stehen, tauchen im direkten Gespräch mit Googles `/mcp/v1`-Endpunkten vier Eigenheiten auf, die man besser von Anfang an abfängt.

1. **Zustandsloses reines `POST`-Protokoll und Pflichtdeklaration für Elicitation in `_meta`.** `/mcp/v1` lehnt `GET` ab (`405`), verwendet keine `Mcp-Session-Id`, erwartet `MCP-Protocol-Version: 2026-07-28` und verlangt bei jedem `tools/call` die Angabe `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }`. Fehlt diese Deklaration, bricht jeder sensible Aufruf (etwa das Senden einer externen E-Mail, das Ändern eines geteilten Termins oder das Verschieben einer Datei in den Papierkorb) sofort mit dem JSON-RPC-Fehler `-32021` (`MissingRequiredClientCapability`) ab. Ein Ausweichen auf `/mcp/v1self` umgeht Elicitation, streicht bei Gmail aber fünf Tools, darunter `send_message`, `reply` und `forward`. Mehrbenutzer-Plattformen, die servergesteuerte `input_required`-Rückfragen grundsätzlich ablehnen, stoßen genau auf diesen Zielkonflikt.
2. **Doppelte Freigabekarten und überraschende `DENY_ONCE`-Payload-Struktur.** Antwortet `/mcp/v1` mit `resultType: "input_required"`, liefert der Server einen Markdown-Hinweistext, ein `requestState`-Token und Auswahloptionen (`ALLOW_ONCE`, `DENY_ONCE`, sowie bis zu 90 Tage gültige `ALLOW_TOOL_ALWAYS`, `ALLOW_AUDIENCE_ALWAYS` und `ALLOW_RESOURCE_ALWAYS`). Blendet der eigene Client vor dem Aufruf von `/mcp/v1` schon eine eigene Schreibbestätigung ein, sieht der Nutzer pro E-Mail zwei Karten, und die lokale Rückfrage blockiert Googles 90-Tage-Freigaben. Auch beim erneuten Senden lauert ein Detail: Wer `DENY_ONCE` wählt, muss trotzdem `"action": "accept"` zusammen mit `"content": { "approval_choice": "DENY_ONCE" }` schicken; nur das Wegklicken der Karte sendet `"action": "cancel"`. Außerdem muss die zweite Anfrage exakt dieselben `name`- und `arguments`-Werte schicken, bevor `requestState` abläuft.
3. **Doppelte API-Aktivierung und der 50 KB große `403`-Schema-Dump.** In einem Google-Cloud-Projekt müssen **beide** Dienste aktiv sein: die Produkt-REST-API (`gmail.googleapis.com`) und der zugehörige MCP-Dienst (`gmailmcp.googleapis.com`). Ist einer davon deaktiviert, kann `/mcp/v1` mit HTTP `403` antworten und einen kompletten `{"result":{"tools":[...]}}`-Schema-Dump im Fehlertext mitliefern. Diesen Block sollte man vor dem Loggen oder Weiterreichen an das Modell abschneiden.
4. **Kein endgültiges Löschen und knappe Tool-Sets für Docs und Slides.** Endgültiges Löschen durch Drittanbieter-Agenten blockiert Google bereits serverseitig (der Papierkorb fragt immer einmal nach). Vor einer Migration bestehender REST-Integrationen lohnt zudem ein Abgleich des Funktionsumfangs: `docsmcp` stellt nur 2 Tools bereit und `slidesmcp` nur 4, deutlich weniger als die vollständigen Docs- und Slides-REST-APIs.

## Die passende Architektur je App-Typ

| App-Typ | Empfohlenes OAuth- und Transport-Setup | Wichtigster Kompromiss |
| --- | --- | --- |
| **Kostenlose / Open-Source-Desktop-App** | Eingeschränkte Scopes aus einer eingebauten OAuth-App streichen (nur kostenlose, CASA-freie Nutzer-UI-Scopes wie Calendar REST behalten, falls nötig). Alle Agenten-Tools für Workspace über **Personal-Mode-Links pro Konto** (`clientType=desktop&isAgent=true`) an `/mcp/v1` leiten und für ein menschliches Postfach IMAP-App-Passwörter unterstützen. | Nutzer klicken pro Konto einmal durch eine einseitige Google-Cloud-Einrichtung und erhalten im Gegenzug $0 Kosten, kein CASA, keinen Warnbildschirm und 5,000 kostenlose tägliche Einheiten je Konto. |
| **Interner Agent für ein einzelnes Unternehmen** | Einen **Internal**-OAuth-Client für Google Workspace (`is_agentic = true`) innerhalb der GCP-Organisation des Unternehmens anlegen. | Von OAuth-Verifizierung und CASA befreit, erfordert aber Scaled-Tier-Abrechnung, sobald der organisationsweite Verkehr 5,000 Einheiten/Tag/Produkt überschreitet, plus die 30-Tage-Aufbewahrungs- und Löschregeln aus Abschnitt 2. |
| **Kostenpflichtiges Multi-Tenant-Cloud-SaaS** | Öffentliche External-OAuth-App mit getrennten Standard- (UI) und Agentic-Clients (MCP), jährlichem CASA AL1/AL2, Prompt-Injection-Prüfung und `/mcp/v1`-UI für Form Elicitation. | Reibungsloser Ein-Klick-Login für Kunden, dafür jährliche CASA-Kosten und verbrauchsabhängige Scaled-Tier-MCP-Gebühren ab dem 1. April 2027. |

In [Yardlet](https://yardlet.app/de/), einer kostenlosen, MIT-lizenzierten nativen Mac-App zum parallelen Ausführen von Claude Code, Codex, Antigravity, OpenCode und anderen Coding-Agent-CLIs, haben wir die erste Architektur gewählt: Die eingebaute Kalender-UI bleibt auf einem kostenlosen Standard-REST-Client, während alle sechs Agenten-Dienste für Google Workspace über Personal-Mode-OAuth pro Konto und native Form-Elicitation-Freigabekarten direkt mit Googles `/mcp/v1`-Servern sprechen.
