---
title: "Was dein Claude-Code-Limit verbraucht: Jede Token-Art einzeln gemessen"
slug: claude-code-subscription-limit-tokens-measured
date: 2026-12-26
keywords: "Claude Code Rate-Limit, Claude Code Wochenlimit, Claude Code Prompt-Cache-Read-Limit, Opus 5.6 vs Sonnet 5.6 Abo-Limit, Claude Code utilization_precise, Claude Code Token-Gewichtung"
description: "Wir haben frischen Input, 1-Stunden-Cache-Writes, Cache-Reads und Output-Tokens für Claude Opus 5.6 und Sonnet 5.6 in 0.1%-Schritten getrennt gemessen. Cache-Reads zählen mit, 1-Stunden-Cache-Writes verbrauchen fast so viel wie 5-Minuten-Writes, und Sonnet braucht ~0.65x bis 0.74x von Opus pro Token."
---

Öffentliche Ratschläge zum Wochenlimit von Claude Code widersprechen sich. Manche Beiträge behaupten, Prompt-Cache-Reads würden beim Abo-Limit kaum ins Gewicht fallen. Andere nehmen an, das Limit folge eins zu eins den API-Listenpreisen, oder schreiben, Opus verbrauche das Wochenkontingent 2x bis 11x schneller als Sonnet.

Anthropic veröffentlicht keine Gewichtungen für Abo-Rate-Limits, und aus gemischten Coding-Logs lassen sie sich nicht sauber trennen. Am 26. Dezember 2026 führten wir kontrollierte Lasttests mit `claude 2.1.358` auf `claude-opus-5-6` und `claude-sonnet-5-6` durch. Dabei verbrauchten wir immer nur eine Token-Art pro Lauf (frischer Input, 1-Stunden-Cache-Writes, Cache-Reads und Output) und notierten das Sieben-Tage-Limit vor und nach jedem Block.

Cache-Reads zählen auf das Wochenlimit mit, allerdings mit rund 45% zusätzlichem Rabatt gegenüber dem API-Listenpreis. Das Lesen von `140.8M` gecachten Tokens auf Opus 5.6 hob die Sieben-Tage-Anzeige um `+0.5%`, und `176.5M` auf Sonnet 5.6 hoben sie ebenfalls um `+0.5%`. Bei Opus entspricht das pro Token rund `0.027x` von ungecachtem Input. Das ist leichter als das API-Listenverhältnis von `0.05x`, macht sich in langen Sitzungen aber deutlich bemerkbar.

Einstündige Cache-Writes verbrauchten Kontingent nahe am 5-Minuten-Tarif. Ungecachter Input und Output folgten ihrem 1:5-API-Listenverhältnis (`~$3.0` pro `0.1%` auf Opus 5.6). Einstündige Cache-Writes stehen in der API-Preisliste mit `2.0x`, verbrauchten im Limit aber nur `1.16x` bis `1.29x` von ungecachtem Input (`~$5.2` pro `0.1%` auf Opus) und lagen damit beim `1.25x`-Faktor für 5-Minuten-Cache-Writes.

Der Wechsel von Opus 5.6 auf Sonnet 5.6 senkte den Kontingentverbrauch pro Token um rund `26%` bis `35%`, obwohl Sonnet 5.6 auf der API-Preisliste nur die Hälfte kostet (`0.50x`). Über alle vier Token-Arten hinweg verbrauchte Sonnet 5.6 pro Token rund `0.65x` bis `0.74x` so viel Kontingent wie Opus 5.6. Pro `1%` Wochenkontingent lieferte Opus 5.6 damit rund `1.3x` bis `1.5x` mehr Listenpreis-Gegenwert als Sonnet 5.6.

## Messen mit 0.1%-Auflösung

Die Anzeige von `/usage` rundet den Tarifverbrauch auf ganze Prozentpunkte auf und verdeckt kleine Sprünge. Die interne Steueranfrage `get_usage` von Claude Code (derselbe lokale Aufruf, den `/usage` ohne Modell-Turn absetzt) liefert dagegen `seven_day.utilization_precise` in `0.1%`-Schritten zusammen mit einem Server-Zeitstempel `as_of`, der alle 60 bis 90 Sekunden aktualisiert wird.

Alle Läufe nutzten am 26. Dezember 2026 ein einzelnes persönliches Claude-Abo (ausschließlich `seven_day`-Fenster, `five_hour: null`, `Claude Code` mit 100% Anteil in der Verbrauchsaufschlüsselung, `claude 2.1.358`). Die an diesem Tag von Anthropic veröffentlichten API-Listenpreise stimmten bis auf die siebte Nachkommastelle mit dem von der CLI gemeldeten `total_cost_usd` überein:

| Modell | Frischer Input (`/1M`) | 5m Cache-Write (`/1M`) | 1h Cache-Write (`/1M`) | Cache-Read (`/1M`) | Output (`/1M`) |
|---|---|---|---|---|---|
| `claude-opus-5-6` | `$4.00` | `$5.00` | `$8.00` | `$0.20` | `$20.00` |
| `claude-sonnet-5-6` | `$2.00` | `$2.50` | `$4.00` | `$0.10` | `$10.00` |

Um jede Token-Kategorie sauber zu isolieren, starteten wir vier Workloads über `/opt/homebrew/bin/claude -p --output-format stream-json --strict-mcp-config --no-session-persistence` und warteten vor und nach jedem Block auf einen frischen `as_of`-Messwert.

Für frischen Input (`in`) setzten wir `DISABLE_PROMPT_CACHING=1`, sodass `cache_creation_input_tokens` und `cache_read_input_tokens` bei `0` blieben. Anschließend schickten wir eindeutige synthetische Prompts mit 565K Tokens (`12` Turns auf Opus, `24` Turns auf Sonnet) und baten um `"OK"` (4 Output-Tokens).

Für einstündige Cache-Writes (`cc_1h`) ließen wir das Standard-Caching aktiv (Claude-Code-Abos nutzen automatisch 1-Stunden-Ephemeral-Caching) und schickten eindeutige Prompts in frischen Sitzungen in zwei Größen (`160K` unterhalb von 200K und `554K` darüber). Dadurch landeten `99.8%+` der Listenkosten in `ephemeral_1h_input_tokens`.

Für Cache-Reads (`cr`) öffneten wir eine persistente `stream-json`-Sitzung, wärmten einmal einen Korpus mit `687K` Tokens auf, warteten nach dem Aufwärmen auf eine frische `as_of`-Basislinie, um den Schreibvorgang auszuschließen, und sendeten danach `200` (Opus) beziehungsweise `250` (Sonnet) aufeinanderfolgende Turns mit `"Ping N: reply with only OK"`. So stammten `99.7%` der Kosten nach dem Aufwärmen aus `cache_read_input_tokens`.

Für Output (`out`) starteten wir `14` parallele frische Sitzungen, die `~50K` Output-Tokens pro Turn erzeugten (`1` Turn pro Worker auf Opus = `705K` Output; `2` Turns pro Worker auf Sonnet = `1.39M` Output). Dabei lagen `85%` bis `88%` der Listenkosten in `output_tokens`, und den festen Cache-Write von `17K` für den System-Prompt pro Turn rechneten wir heraus.

Ein 54-minütiger Leerlauf-Kontrolllauf ohne Anfragen blieb unverändert (`10.1% -> 10.1%`, `+0.0%`). Da `seven_day.utilization_precise` in Schritten von `0.1%` springt, trägt jedes Delta eine Rundungsunschärfe von `+-0.05%` (rund `+-10%` bei einem Lauf mit `+0.5%` und `+-5%` bei `+0.9%` bis `+1.2%`). Außerdem prüften wir für jedes Messfenster die lokalen JSONL-Dateien in `~/.claude/projects`, um parallelen Hintergrundverbrauch auf demselben Konto auszuweisen. Tarifstufen, Regionen, Spitzenlasten oder künftige Änderungen auf Anthropics Servern können sowohl die absoluten Dollarbeträge pro `1%` als auch die relativen Gewichtungen verschieben.

## Ergebnisse aller 10 Läufe

| Lauf | Modell | Token-Art | Haupt-Tokens | Listenkosten | Hintergrund auf Konto | `7d precise`-Delta | Liste `$` pro `0.1%` | Kontingent pro `1M` Tokens |
|---|---|---|---|---|---|---|---|---|
| 1 | Opus 5.6 | Frischer Input (`565K x 12`) | `6.786M` | `$27.15` | `$0.25` | `12.9 -> 13.8` (`+0.9%`) | `$3.02` | `0.1326%` |
| 2 | Opus 5.6 | 1h Cache-Write (`554K x 6`) | `3.321M` | `$26.59` | `$0.00` | `7.3 -> 7.8` (`+0.5%`) | `$5.32` | `0.1505%` |
| 3 | Opus 5.6 | 1h Cache-Write (`160K x 20`) | `3.206M` | `$25.70` | `$0.80` | `10.9 -> 11.4` (`+0.5%`) | `$5.14` | `0.1560%` |
| 4 | Opus 5.6 | Cache-Read (`700K x 200`) | `140.820M` | `$28.26` | `$0.73` | `7.9 -> 8.4` (`+0.5%`) | `$5.65` | `0.0036%` |
| 5 | Opus 5.6 | Output (`50K x 14`) | `0.705M` | `$16.09` (`$14.11` out) | `$2.98` | `11.4 -> 11.9` (`+0.5%`) | `~$3.3` (netto out) | `~0.61%` |
| 6 | Sonnet 5.6 | Frischer Input (`565K x 24`) | `13.581M` | `$27.17` | `$0.64` | `13.8 -> 15.0` (`+1.2%`) | `$2.26` | `0.0884%` |
| 7 | Sonnet 5.6 | 1h Cache-Write (`554K x 12`) | `6.649M` | `$26.61` | `$1.55` | `8.5 -> 9.3` (`+0.8%`) | `$3.33` | `0.1203%` |
| 8 | Sonnet 5.6 | 1h Cache-Write (`160K x 40`) | `6.426M` | `$25.75` | `$0.79` | `10.2 -> 10.9` (`+0.7%`) | `$3.68` | `0.1089%` |
| 9 | Sonnet 5.6 | Cache-Read (`706K x 250`) | `176.509M` | `$17.71` | `$3.37` | `15.8 -> 16.3` (`+0.5%`) | `~$4.1` (netto cr) | `~0.0024%` |
| 10 | Sonnet 5.6 | Output (`50K x 28`) | `1.387M` | `$15.89` (`$13.87` out) | `$6.09` | `15.0 -> 15.7` (`+0.7%`) | `~$2.6` (netto out) | `~0.39%` |

*(Bei den Läufen 5, 9 und 10 zieht die Spalte „netto“ den festen System-Prompt-Cache-Write sowie den Hintergrundverbrauch des Kontos zum gemessenen Opus-Cache-Satz ab. Die fünf kurzen Kernläufe 1, 2, 3, 6 und 8 hatten `$0.00` bis `$0.80` Hintergrundverbrauch, also unter `0.02%` Kontingent. Die Rohwerte zeigen bei jeder Token-Art in dieselbe Richtung.)*

```diagram claude-limit-weights
Opus 5.6 (Kontingent pro 1M Tokens, normiert auf frischen Input = 1.00x)
  Frischer Input $4.00/M -> 0.133% / 1M  (1.00x gemessen | 1.00x API-Liste)
  Output        $20.00/M -> ~0.61% / 1M  (~4.6x gemessen | 5.00x API-Liste)
  1h Write       $8.00/M -> 0.153% / 1M  (1.16x gemessen | 2.00x API-Liste -> ~5m-Satz)
  Cache-Read     $0.20/M -> 0.0036%/ 1M  (0.027x gemessen| 0.05x API-Liste -> ~45% Extra-Rabatt)

Sonnet 5.6 vs Opus 5.6 (gleicher API-Listenwert = ~$26)
  Frischer Input $27.15 Opus -> +0.9% | $27.17 Sonnet -> +1.2% (Sonnet = 0.67x/Tok)
  1h Write       $25.70 Opus -> +0.5% | $25.75 Sonnet -> +0.7% (Sonnet = 0.70-0.74x/Tok)
  Cache-Read     $28.26 Opus -> +0.5% | $17.71 Sonnet -> +0.5% (Sonnet = ~0.68x/Tok)
```

## Cache-Reads zählen mit, bei rund 45% zusätzlichem Rabatt

In der API kosten Cache-Reads auf Opus 5.6 95% weniger als ungecachter Input (`$0.20/M` statt `$4.00/M`, ein Verhältnis von `0.05x`). Da die API-Limits für Input-Tokens pro Minute gecachte Tokens bei mehreren Modellen ausnehmen, übertrugen viele Artikel diese Regel auf Claude-Abos und behaupteten, Cache-Reads zählten kaum.

Sie zählen sehr wohl. 200 winzige `"OK"`-Pings auf einen aufgewärmten Kontext mit `700K` Tokens erzeugten `140.82M` Cache-Read-Tokens (`$28.26` Listenpreis) und bewegten `seven_day.utilization_precise` von `7.9%` auf `8.4%` (`+0.5%`). Derselbe Test auf Sonnet 5.6 mit 250 Pings (`176.51M` Cache-Read-Tokens, `$17.71` Listenpreis) bewegte die Anzeige von `15.8%` auf `16.3%` (`+0.5%`).

Vergleicht man `0.0036% / 1M` mit `0.1326% / 1M` für frischen Input, liegen Cache-Reads bei beiden Modellen bei rund `0.027x` von ungecachtem Input. Pro Dollar Listenpreis wiegen sie damit rund 45% leichter als frischer Input oder Output. Das erklärt, warum warme gecachte Sitzungen viel weiter reichen als kalte Prompts. Trotzdem summieren sich `0.0036%` pro Million Tokens in Agent-Schleifen spürbar: 200 Tool-Call-Turns bei einem Kontext von `500K` Tokens erzeugen `100M` Cache-Reads (`~0.36%` auf Opus) allein durch das erneute Einlesen des Verlaufs, noch bevor neue Schreibvorgänge oder generierter Code dazukommen.

## Einstündige Cache-Writes verhalten sich wie 5-Minuten-Writes

Claude-Code-Abos aktivieren standardmäßig 1-Stunden-Ephemeral-Caching (`ephemeral_1h_input_tokens`), das in der API mit `2.0x` des Basis-Inputs gelistet ist (`$8/M` auf Opus 5.6, `$4/M` auf Sonnet 5.6). Würden Abos im Wochenlimit tatsächlich `2.0x` anrechnen, müssten `3.32M` Tokens an Opus-1-Stunden-Cache-Writes (`$26.59`) rund `~0.88%` verbrauchen, also genauso viel wie `6.79M` Tokens frischer Input (`$27.15 -> +0.9%`).

Beide Läufe mit Opus-1-Stunden-Cache-Writes verbrauchten stattdessen `+0.5%`:

- Prompt-Größe `554K` (`3.321M` Tokens, `$26.59`, `$0.00` Hintergrund): `7.3% -> 7.8%` (`+0.5%`, `0.1505% / 1M`)
- Prompt-Größe `160K` (`3.206M` Tokens, `$25.70`, `$0.80` Hintergrund): `10.9% -> 11.4%` (`+0.5%`, `0.1560% / 1M`)

Teilt man `0.153% / 1M` durch die `0.1326% / 1M` von frischem Input, ergibt sich `1.16x`. Bei Sonnet 5.6 (`0.114% / 1M` gegen `0.0884% / 1M`) liegt das Verhältnis bei `1.29x`. Beide Werte landen nahe bei `1.25x`, dem API-Multiplikator für 5-Minuten-Cache-Writes (`$5/M` auf Opus, `$2.50/M` auf Sonnet).

Der Vergleich der Paare mit `160K` und `554K` zeigte keinen Aufschlag oberhalb von `200K` Input-Tokens, weder bei Opus 5.6 (`$5.14` vs `$5.32` pro `0.1%`) noch bei Sonnet 5.6 (`$3.68` vs `$3.33` pro `0.1%`).

## Sonnet 5.6 spart trotz halbem API-Preis nur ~30% Kontingent pro Token

In Anthropics API-Preistabelle kostet Sonnet 5.6 in jeder Spalte genau die Hälfte von Opus 5.6 (`$2/$4/$0.10/$10` statt `$4/$8/$0.20/$20`). Wir erwarteten deshalb, dass gleiche API-Dollarbeträge (`~$26`) bei beiden Modellen denselben Prozentabzug auslösen.

In direkt aufeinanderfolgenden Vergleichsläufen im Abstand von einer Minute bei identischer Prompt-Größe von `160K` und fast gleichen Listenkosten (`$25.75` vs `$25.70`, Hintergrund `$0.79` vs `$0.80`) bewegte Sonnet 5.6 die Anzeige um `+0.7%`, Opus 5.6 dagegen nur um `+0.5%`. Dieser Abstand hielt über alle vier Token-Arten an:

| Token-Art | Opus 5.6 (`$ Liste / 1%`) | Sonnet 5.6 (`$ Liste / 1%`) | Opus / Sonnet Dollarwert pro `1%` | Sonnet / Opus Kontingent pro Token |
|---|---|---|---|---|
| Frischer Input | `$30.2` | `$22.6` | `1.34x` | `0.67x` |
| 1h Cache-Write | `$52.3` | `$35.0` | `1.49x` | `0.74x` |
| Cache-Read | `$56.5` | `~$41` | `~1.38x` | `~0.68x` |
| Output | `~$33` | `~$26` | `~1.27x` | `~0.65x` |

Anthropic nennt keinen Grund dafür, warum Sonnet 5.6 pro API-Dollar stärker aufs Kontingent schlägt als Opus 5.6 (etwa ob die Abo-Gewichtungen noch eine ältere Sonnet-Basis von `$3/$15` oder interne Betriebskosten abbilden). Unabhängig von der internen Formel senkte der Wechsel von Opus 5.6 auf Sonnet 5.6 den Kontingentverbrauch pro Token um rund `26%` bis `35%`, also weniger als die `50%` aus der Preisliste.

## So sparst du Wochenkontingent

Setze lange Sitzungen beim Aufgabenwechsel zurück oder komprimiere sie. Ein Transkript mit `500K` Tokens über Hunderte von Tool-Calls hinweg mitzuschleppen, frisst allein durch das erneute Lesen des Kontexts spürbares Wochenkontingent (`~0.36%` pro 200 Turns auf Opus). Alte Debug-Logs von gestern weiterzuführen kostet deshalb mehr als ein sauberer Neustart.

Schütze Prompt-Cache-Präfixe und halte generierten Output knapp. Ungecachter Input und Output verbrauchen pro API-Listen-Dollar rund `1.6x` bis `1.8x` schneller Kontingent als gecachte Anfragen (`~$3.0` pro `0.1%` gegen `~$5.2` bis `$5.6` pro `0.1%`). Änderungen früh im Prompt lösen Cache-Misses aus, und ausführliche Erklärungen oder vollständige Dateiausgaben treffen den teuersten Teil der Skala (`~0.61%` pro `1M` Output-Tokens auf Opus 5.6).

Wechsle nur dann auf Sonnet herunter, wenn es in ungefähr derselben Anzahl Turns fertig wird. Da Sonnet 5.6 pro Token `~30%` statt `50%` spart, verbraucht jede Aufgabe mehr Wochenkontingent, bei der Sonnet zwei zusätzliche Korrekturrunden braucht, um das zu beheben, was Opus 5.6 im ersten Durchgang löst.

Rechne verbleibendes Abo-Kontingent nicht aus API-Äquivalent-Dollar hoch. Auf diesem einzelnen Konto reichte `1%` Wochenkontingent von `$22.6` (Sonnet frischer Input) bis `$56.5` (Opus Cache-Reads), eine Spanne von `2.5x` allein abhängig von Modell und Cache-Anteil. Genau deshalb zeigen wir in der Verbrauchsansicht von [Yardlet](https://github.com/zzunkie/yardlet) lokale API-Vergleichskosten und die Live-Serverlimits aus `get_usage` getrennt an, statt das eine in das andere umzurechnen.
