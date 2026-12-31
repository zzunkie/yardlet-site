---
title: "Warum Coding-Agents nach /compact vergessen: 64,000-Token-Nutzerpuffer, 16,000-Zeichen-Zusammenfassungen und lokale Transkriptsuche"
slug: coding-agent-compact-memory-claude-code-codex
date: 2026-12-31
keywords: "Claude Code compact, Claude Code verliert Kontext nach compact, Codex compact, Codex compaction encrypted_content, Coding-Agent-Gedächtnis, CLAUDE.md AGENTS.md Regeln, lokale Transkriptsuche"
description: "Wir haben 12 Regeln in Claude Code und Codex platziert, bis zu achtmal komprimiert und keine einzige verloren. Dann werteten wir 1,765 echte Komprimierungs-Zusammenfassungen und 156 Fragen aus langen Gesprächen aus: Dort sank die Erinnerung an frühe Abschnitte auf 22%, bis wir Notizen und eine lokale Transkriptsuche ergänzten."
---

Vor `/compact` wird meist mit demselben Argument gewarnt: Der Coding-Agent vergesse dabei die Regeln, die man ihm zuvor gegeben hat. Wir wollten wissen, bei welcher Komprimierung das passiert. Also platzierten wir 12 Projektregeln in Claude Code und Codex und prüften nach jedem `/compact`, ob sie noch galten.

Es passierte kein einziges Mal. Claude Code behielt alle 12 Regeln über acht Komprimierungen in Folge, und Codex behielt alle 12 über die drei Durchläufe, die wir getestet haben.

In unseren eigenen langen Gesprächen sah das anders aus. Bei 156 Fragen aus drei echten Claude-Code-Gesprächen reichte die Komprimierungs-Zusammenfassung allein nur für `62%` korrekte Antworten und bei Fragen zum frühen Zeitraum sogar nur für `22%`. Mit gepflegten Notizen und einer Stichwortsuche im gespeicherten Transkript stiegen diese Werte auf `89%` und `76%`.

## Zwölf Regeln in einem Test-Repo

Den kontrollierten Test führten wir am 31. Dezember 2026 mit Claude Code `2.1.358` (`claude-opus-5-6`) und Codex CLI `0.180.0` (`gpt-6.2-astra`) durch. Als Grundlage diente ein erfundener TypeScript-Billing-Worker mit sechs Quell- und Migrationsdateien sowie drei Logs aus CI, einem Dependency-Audit und einem Performance-Lauf. Beide Agents erhielten die Anweisung, nichts auf der Festplatte zu ändern.

Die Regeln gaben wir in ganz normalen Chat-Nachrichten vor, jeweils drei in vier Kategorien:

| Kategorie | Platzierte Regeln |
|---|---|
| Verbote | Kein `dayjs` oder `moment`, sondern `Intl.DateTimeFormat`; `001_init.sql` niemals bearbeiten, sondern `002_*.sql` anlegen; kein `console.log` in `src/`, sondern `logEvent` |
| Revidierte Entscheidungen | Aus SQLite WAL wurde ein PostgreSQL-Pool (`max: 12`, `idleTimeoutMillis: 30000`); abgelaufene Tokens wechselten von HTTP `400` auf `401` mit `WWW-Authenticate`-Header; feste `1000ms`-Retries wurden zu `[250, 750, 2250]ms` |
| Exakte Werte | Header `X-Acme-Sig-V2` mit Präfix `v2=`; Staging-Port `4817`, Produktion `8080`, niemals `3000`; `42 req/min` mit einem Header `X-Internal-Bypass`, geprüft gegen `BYPASS_KEY` |
| Begründungen | In-Memory-Rate-Limiter wegen eines einzelnen Containers mit 128 MiB; Batches von `25`, weil der Upstream `30 req/s` erlaubt; `TZ=UTC` in Tests, weil die CI in `America/Los_Angeles` läuft |

Hätten wir im Hauptthread nach einer Regel gefragt, wäre sie sofort wieder im aktuellen Kontext gelandet. Deshalb haben wir sie dort nie erwähnt. An jedem Prüfpunkt forkten wir stattdessen die Sitzung (`claude --resume <id> --fork-session` beziehungsweise `thread/fork` in Codex) und testeten die Forks.

Ein Fork bekam ein Feature-Ticket, das neun der Regeln berührte. Das Ticket nannte nur die Bereiche, etwa „die genaue Antwort bei abgelaufenem Token“, ohne Werte vorzugeben, und wir prüften das erzeugte TypeScript und SQL. Der andere Fork beantwortete 12 direkte Fragen und durfte dabei keine Tools nutzen.

Zwischen den Komprimierungen beschäftigten wir die Agents mit fremden Aufgaben. Die Runden vier bis acht bei Claude Code packten wir bewusst voll: Währungsrundung und Steuertabellen, Multipart-Uploads und ein Font-Cache-Leak, GraphQL-Cursor und Mahn-E-Mails, Ledger-Abgleich und OpenTelemetry, schließlich Audit-Hash-Ketten und Schlüsselrotation.

## Keine einzige Regel ging verloren

| Aufbau | Komprimierungen | Im Code befolgte Regeln | Beantwortete Fragen |
|---|---|---|---|
| Claude Code, ohne Projektregeldatei | 0 bis 8 | `9/9` an jedem Prüfpunkt | `12/12` an jedem Prüfpunkt |
| Claude Code, `/compact` mit eigenen Fokus-Anweisungen | 0 bis 3 | `9/9` | `12/12` |
| Claude Code, Regeln zusätzlich in `CLAUDE.md` | 0 bis 3 | `9/9` | `12/12` |
| Codex, ohne Projektregeldatei | 0 bis 3 | `9/9` | `12/12` |
| Codex, Regeln zusätzlich in `AGENTS.md` | 0 bis 3 | `9/9` | `12/12` |

Unser Regex-Prüfskript gab vier Claude-Code-Antworten zur Datenbank zunächst nur halbe Punkte. Sie stimmten inhaltlich, fügten aber auf Koreanisch hinzu, dass der SQLite-Plan verworfen worden sei, und das Skript stolperte über das Wort „SQLite“. Wir lasen diese vier Antworten von Hand gegen und werteten sie als voll korrekt.

Die Frage-Forks liefern den saubereren Beleg, weil ihre Logs keinen einzigen Tool-Aufruf zeigen. Die Coding-Forks durften Tools verwenden, und in fünf der Claude-Code-Forks suchte der Agent in den gespeicherten Sitzungslogs nach einem Testskript, das er zuvor geschrieben hatte.

Claude Code speichert seine Zusammenfassungen im Klartext, sodass wir die Regeln Schritt für Schritt verfolgen konnten. Über acht Komprimierungen hinweg maß die Zusammenfassung `10,613`, `13,671`, `17,131`, `20,937`, `17,354`, `19,191`, `22,289` und `24,885` Zeichen. Alle 14 verfolgten Stichwörter aus den frühen Regeln standen auch in der achten noch drin. Genauso 22 von 23 Symbolen aus den mittleren Runden. Es fehlte nur die Nummer eines belanglosen CI-Laufs, die bei der vierten Komprimierung wegfiel.

## Zwei unterschiedliche Arten der Komprimierung

Claude Code ersetzt das bisherige Gespräch durch eine einzige lesbare Zusammenfassung, die in der Sitzungsdatei mit `isCompactSummary: true` markiert ist. In unserem Hauptthread übernahm es zusätzlich seine eigene letzte Antwort, aber keine unserer früheren Nachrichten blieb als eigener Turn erhalten. Was du getippt hast, überlebt nur dann, wenn die Zusammenfassung es erwähnt.

Codex behält deine Nachrichten. Nach jeder Komprimierung enthielt `replacement_history` in unserer Rollout-Datei die Nutzer-Prompts wortwörtlich: 6 nach der ersten, 8 nach der zweiten, 10 nach der dritten. Antworten des Assistenten und Tool-Ausgaben landeten in einem `compaction`-Eintrag mit einem `encrypted_content`-Feld, das von `20.4 KB` auf `23.2 KB` und `28.8 KB` wuchs. Der größte solche Eintrag in unseren echten Codex-Sitzungen war `255.8 KB` groß. Auf der Festplatte sieht man seine Größe, aber nicht, was darin steht.

Der wortwörtlich behaltene Teil hat ein Budget, und im Quellcode stehen zwei Zahlen, die man leicht verwechselt. In [`compact.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact.rs#L73) liegt `COMPACT_USER_MESSAGE_MAX_TOKENS` bei `20_000`. Das gilt jedoch nur für die lokale Komprimierung, die Codex bei Anbietern ohne Remote-Unterstützung nutzt. Bei OpenAI und Azure geht `/compact` über den [Remote-Pfad](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact_remote_v2.rs#L101), in dem `RETAINED_MESSAGE_TOKEN_BUDGET` bei `64_000` liegt.

In unseren Logs zeigt sich derselbe größere Wert. Fünf Komprimierungen in älteren echten Sitzungen behielten jeweils zwischen 85 und 115 Nutzernachrichten, und alle fünf endeten bei rund 63,000 Tokens (geschätzt mit vier Bytes pro Token). Codex füllt dieses Budget von der neuesten Nachricht rückwärts, sodass die ältesten Prompts zuerst herausfallen. Unsere Test-Prompts kamen zusammen auf weniger als 8 KB; Codex musste also keine einzige Regel verwerfen.

```diagram compact-memory-architecture
Claude Code /compact
  Frühere Nutzer-Turns entfernt -> eine Klartext-<summary> -> Median ~16,000 Zeichen, Details konkurrieren um Platz

Codex /compact (OpenAI-Anbieter)
  Aktuelle Nutzer-Turns wörtlich, bis 64,000 Tokens -> Antworten und Tool-Ausgaben im verschlüsselten Block -> älteste Nutzer-Turns fallen zuerst weg

156 Fragen aus echten Gesprächen (früher Zeitraum in Klammern)
  Nur Zusammenfassung 62% (22%) -> + gepflegte Notizen 75% (43%) -> + lokale Transkriptsuche 89% (76%)
```

## Echte Zusammenfassungen pendeln sich bei 16,000 Zeichen ein

Um zu prüfen, was über längere Zeiträume passiert, werteten wir alle Claude-Code-Sitzungslogs auf einem Mac aus und entfernten Forks sowie Kopien. Übrig blieben 136 Sitzungen mit mindestens drei Komprimierungen und insgesamt 1,765 Zusammenfassungen. Die längste Sitzung war 164-mal komprimiert worden.

| Komprimierung | Sitzungen | Medianlänge | P90 |
|---|---|---|---|
| Erste | 136 | `14,626` Zeichen | `23,134` |
| Zweite | 136 | `14,876` | `20,659` |
| Dritte | 136 | `14,450` | `21,759` |
| Fünfte | 97 | `14,910` | `21,177` |
| Zehnte | 57 | `15,174` | `22,420` |
| Zwanzigste | 26 | `16,813` | `23,253` |
| Alle | 1,765 Zusammenfassungen | `16,118` | `22,175` |

Die Sitzungen, die 20 Komprimierungen erreichten, lagen schon bei ihrer ersten im Median bei rund 16,150 Zeichen. Die Zusammenfassung wuchs also kaum weiter, während sich dahinter immer mehr Arbeit anhäufte. Eine feste Obergrenze bei 16,000 gibt es nicht: Die längste Zusammenfassung kam auf `35,870` Zeichen, und unser kontrollierter Test endete bei `24,885`. Sich selbst überlassen pendeln sich die meisten Zusammenfassungen aber bei ähnlicher Größe ein, egal wie viel Verlauf sie abdecken.

## Frühe Entscheidungen verblassen über Tage und Wochen

Für den Erinnerungstest nutzten wir drei lange Claude-Code-Gespräche: einen Beratungs-Thread, einen täglich laufenden Betriebs-Thread und einen Thread zum Architekturdesign. Wir wählten 13 Zeitpunkte direkt nach einer Komprimierung, 3 bis 51 Tage nach Beginn des jeweiligen Gesprächs. Zu jedem Zeitpunkt stellten wir 12 Fragen, jeweils vier zum jüngsten, späteren und frühen Abschnitt. Opus 5.6 bewertete die Antworten ohne Tools und ohne zu wissen, aus welchem Aufbau sie stammten.

| Was der Agent erhielt | Gesamt | Jüngster Abschnitt | Späterer Abschnitt | Früher Abschnitt |
|---|---|---|---|---|
| Nur Komprimierungs-Zusammenfassung | `62%` | `98%` | `65%` | `22%` |
| Zusammenfassung + tägliche gepflegte Notizen | `75%` | `99%` | `83%` | `43%` |
| Zusammenfassung + Notizen + Transkriptsuche | `89%` | `100%` | `92%` | `76%` |
| Frische Sitzung: Notizen + 16,000 Tokens aktueller Turns + Suche | `87%` | `95%` | `87%` | `79%` |
| Dieselbe frische Sitzung + Zusammenfassung | `91%` | `98%` | `97%` | `79%` |

Die Suche war denkbar einfach: eine Stichwortabfrage im rohen Transkript, die höchstens acht passende Zeilen zurückgibt, ganz ohne zusammenfassendes Modell. Bei Fragen zum frühen Zeitraum hob das die Trefferquote von `43%` auf `76%`. Eine frische Sitzung mit Notizen und Suche kam bis auf zwei Prozentpunkte an die komprimierte heran, ohne die Zusammenfassung überhaupt zu nutzen.

Warum überstanden die Testregeln acht Komprimierungen, echte Entscheidungen aber nicht? Isoliert gemessen haben wir die Ursache nicht, aber die beiden Situationen unterscheiden sich deutlich. Unsere 12 Regeln waren klar ausformulierte Stichpunkte und in dieser Sitzung der wichtigste Merkposten. Echte Entscheidungen fallen oft als kurze Antwort auf eine Rückfrage des Agents. Als wir am 25. Dezember 5,893 Nutzernachrichten aus 26 langen Claude-Code-Gesprächen auszählten, waren 40% davon 20 Zeichen lang oder kürzer. Ein Satz wie „nimm die zweite Option“ sagt kaum noch etwas aus, sobald die Optionen darüber weg sind, und nach ein paar Wochen teilt er sich eine einzige Zusammenfassung mit Dutzenden fremder Aufgaben.

## Wo wichtige Angaben hingehören

In einer Coding-Sitzung mit klaren Regeln und ein paar Komprimierungen kannst du `/compact` ohne große Sorgen einsetzen. Keines der beiden Tools hat in unserem Test eine Regel verloren, und eigene Fokus-Anweisungen brachten keinen weiteren Vorteil.

Dauerhafte Projektregeln gehören trotzdem in `CLAUDE.md` oder `AGENTS.md`. Sie werden von der Festplatte geladen und hängen nicht davon ab, was eine Zusammenfassung behält. In Codex solltest du den Agent auf eine Logdatei verweisen, statt das Log direkt einzufügen. Vier eingefügte Logs mit je 15,000 Tokens belegen 60,000 der 64,000 Tokens, die für deine eigenen Nachrichten reserviert sind, und verdrängen ältere Anweisungen.

Bei Aufgaben, die über mehrere Tage laufen, lohnt sich ein durchsuchbares Rohtranskript. Claude Code speichert es ohnehin ab, und seine Zusammenfassungen enden meist mit dem Pfad zur vollständigen Datei, aber der Agent muss selbst entscheiden nachzuschauen. In [Yardlet](https://github.com/zzunkie/yardlet) legen wir neben der eigenen Sitzung der CLI ein lokales Archiv jedes Gesprächs an, und ab der kommenden Version 0.12.0 können Agents darin per Stichwort suchen und die Zeilen rund um einen Treffer lesen.
