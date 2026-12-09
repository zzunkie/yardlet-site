---
title: "Was ist „Code Mode“? Direct Tool Calling vs. Sandbox-Skripte in 10 Coding-Agent-CLIs"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
updated: 2026-12-09
keywords: "was ist code mode, MCP Code Mode, Claude Code Code Mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, Direct Tool Calling, Coding-Agent-CLI, ToolSearch, Codex, OpenCode, Token-Effizienz, Yardlet"
description: "Anthropic hat Claude Code (v2.1.323) einen experimentellen Code Mode hinzugefügt, während Codex, OpenCode und Pi ihn bereits standardmäßig mitbringen. Was Code Mode wirklich ist, wie 10 Coding-Agent-CLIs MCP-Tools handhaben und was 4,459 Produktivläufe in Yardlet gemessen haben."
---

Mitte November hat Anthropic einen experimentellen **Code Mode** zu Claude Code hinzugefügt (`v2.1.323`, hinter `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`). Damit kann das Modell JavaScript schreiben, um mehrere Tool-Aufrufe in einem Rutsch auszuführen, statt sie Turn für Turn einzeln anzustoßen. Codex, OpenCode und Pi liefern bereits standardmäßig ihre eigenen Varianten davon aus.

Wenn ein Coding-Agent über MCP mit externen Tools spricht (Browser, E-Mail, Slack, Issue-Tracker, Datenbanken), gibt es mittlerweile zwei grundlegend verschiedene Arten, diese Tools aufzurufen und ihre Ergebnisse zurückzulesen: **Direct Tool Calling** und **Code Mode**.

Beide Muster werden oft rund um dasselbe Schlagzeilenproblem diskutiert: Hunderte von Tool-Schemas, die schon im ersten Turn das Kontextfenster verstopfen. Wie 10 Coding-Agent-CLIs MCP-Tools heute tatsächlich laden und was 4,459 Sandbox-Skriptläufe im Produktivbetrieb gemessen haben, zeigt jedoch ein anderes Bild. Die meisten modernen CLIs haben den Schema-Ballast im ersten Turn längst gelöst. Die eigentliche Trennlinie verläuft anderswo: **wo Zwischenergebnisse von Tools liegen und wie mehrstufige Lesevorgänge durch das Kontextfenster wandern**.

```diagram tool-calling-modes
Direct Tool Calling (ein Aufruf pro Turn, Rohtext gelangt in den LLM-Kontext)
  Modell -> callTool(A) -> [Vollständiger Rohtext in den Kontext] -> Modell -> callTool(B) -> [Rohergebnis in den Kontext] -> Antwort

Code Mode (mehrere Aufrufe in der Sandbox, destilliertes JSON gelangt in den LLM-Kontext)
  Modell -> run_script(JS) -> [Sandbox: callTool(A) -> filtern -> callTool(B) -> destillieren] -> [534 B Median-JSON in den Kontext] -> Antwort
```

## Direct Tool Calling vs. Code Mode im Überblick

| Dimension | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **Ausführungsschleife** | Das Modell gibt pro Turn einen strukturierten Tool-Aufruf aus; der Host führt ihn aus und gibt das Rohergebnis in den Kontext zurück | Das Modell schreibt ein kurzes Skript; die Sandbox verkettet `callTool()`-Aufrufe und gibt genau einen destillierten JSON-Wert zurück |
| **Speicherort der Zwischendaten** | Im Kontextfenster des LLM (werden in jedem folgenden Turn erneut eingelesen) | Im Speicher der Sandbox (werden verworfen, sobald das Skript zurückkehrt) |
| **Schema-Laden** | Entweder sofort (alle Schemas in Turn 1) oder verzögert über `ToolSearch` / `tool_load` | Zwei kompakte Meta-Tools (`search` + `run_script`) ersetzen Hunderte von Schemas |
| **Freigabe-Granularität** | Native Freigabe pro Tool im Host-CLI | Muss pro *innerem* Aufruf im Tool-Broker liegen; eine Freigabe für den äußeren Wrapper ist zu grob |
| **Bilder & UI-Tools** | Native Unterstützung (Screenshots, Vorschlags-Chips und Inline-Widgets werden direkt gerendert) | Schlecht geeignet (Skripte liefern destilliertes JSON zurück und fassen innere Aufrufe zu einem Eintrag zusammen) |
| **Am besten geeignet für** | Einzelaktionen, externe Schreibvorgänge mit klarer Bestätigung, Screenshots, UI-Tools | Mehrstufige Lesen-Filtern-Lesen-Ketten, umfangreiche Snapshots, dienstübergreifende Aggregation |

Innerhalb von **Direct Tool Calling** teilen sich Clients weiter in **Eager Loading** (alle MCP-Tool-Schemas werden in Turn 1 eingespeist) und **Deferred Loading** (Schemas bleiben hinter einem On-Demand-Suchtool verborgen, bis das Modell sie anfordert).

## Wie 10 Coding-Agent-Harnesses MCP-Tools tatsächlich handhaben

Bevor ein MCP-Server oder ein Workspace Code Mode ergänzt, lohnt der Blick darauf, was die CLIs selbst bereits tun. Eine Prüfung von Quellcode, installierten Binaries und Dokumentation über 10 Coding-Agent-Harnesses hinweg (Stand Ende November 2026) zeigt: **8 von 10 vermeiden standardmäßig bereits das sofortige Laden aller MCP-Schemas**. Sie teilen sich in drei Gruppen:

| Harness | Standard-MCP-Modus | Was noch unterstützt wird | Wichtiges Detail / Einschränkung |
| --- | --- | --- | --- |
| **Codex** | **Nativer Code Mode** + verzögert (`tool_search`) | Direkte MCP-Aufrufe innerhalb der eigenen `exec`-Laufzeit | Verkettet Tool-Aufrufe bereits nativ; ein externer Code-Mode-Wrapper verschachtelt einen Modus im anderen |
| **OpenCode** (2.4.1) | **Nativer Code Mode** (`execute` + Katalog mit ~2k Tokens) | Direkte Freigabe über `codemode: false` pro Server in der Benutzerkonfiguration | Fällt auf globales `search(...)` zurück, wenn der Katalog überläuft; `codemode: false` lässt sich nicht über ACP übergeben |
| **Pi** (1.6.1) | **Nativer Code Mode** (`searchTools()`) | `deferred` (`tool_search`) und direkte Modi über Konfiguration oder Extension | Fügt standardmäßig nur eine Zeile pro MCP-Server zum System-Prompt hinzu |
| **Claude Code** | **Verzögert direkt** (`ToolSearch`) | Experimenteller lokaler Code Mode (`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, `v2.1.323+`, nur interaktives Terminal); `anthropic/alwaysLoad: true`; externe MCP-Code-Mode-Server | Lokaler Code Mode standardmäßig aus; in Standard- und SDK-Sitzungen laden nur `alwaysLoad`-Tools in Turn 1 vollständige Schemas |
| **Grok Build** (1.0.92) | **Verzögert direkt** (`search_tool` / `use_tool`) | Im lokalen Modus immer aktiv; speist die `instructions`-Zusammenfassung des Servers ein | BM25-Top-5-Schemasuche; kein `alwaysLoad`-Metadaten-Flag |
| **Hermes** (0.21.2) | **Verzögert direkt** (`tool_search: auto`) | Kann in `config.yaml` deaktiviert werden (fällt auf Eager zurück) | Der verzögerte Index ist auf den kleineren Wert aus 4,000 Tokens oder 5% des Kontexts begrenzt |
| **Kiro CLI** (3.6.1, V3) | **Verzögert direkt** (`tool_load` / `tool_call`) | Anheften einzelner Tools über `toolSearch.neverDefer` in der Benutzerkonfiguration | Lädt MCP-Tool-Schemas standardmäßig bei Bedarf; wertet `_meta` `alwaysLoad` nicht aus |
| **Cursor Agent** | **Verzögert direkt** (`get_mcp_tools` / `call_mcp_tool`) | Konfigurationsdatei-MCP (`mcp.json`) und ACP `session/new` | Schreibt JSON-Dateien für Tool-Schemas in den MCP-Ordner des Projekts |
| **Antigravity CLI** (1.5.17) | **Lazy für Konfigurationsdateien; Eager für ACP `session/new`** | `call_mcp_tool` Lazy Loading + `antigravity/alwaysLoad` bei `mcp_config.json`-Servern | ACP-Server werden zwangsweise sofort geladen und teilen sich ein `customization-token-budget` von 20,000 Tokens mit Skills und Subagents; bei Überlauf werden stillschweigend zuerst die *größten* Einträge verworfen |
| **Kimi Code** (0.36.0) | **Sofort direkt (Eager)** | Optionales experimentelles `tool-select` (`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`) | Sendet in jedem Turn jedes MCP-Tool-Schema, solange das experimentelle Flag und die Provider-Fähigkeit nicht aktiviert sind |

Dieses Detail bei Antigravity über ACP übersieht man leicht, bis es eine laufende Sitzung beschädigt. Da sein gemeinsames Budget von 20,000 Tokens Skills, Workflows, Subagents und MCP-Server zusammen abdeckt und die Kürzungsroutine zuerst die größten Einträge streicht, reichten einmal ein paar hundert zusätzliche Bytes in Parameterbeschreibungen aus, um unsere Kern-Tools über das Restbudget zu drücken. Unsere 12 größten Tools (`create_task`, `create_scheduled_task`, `spawn_task`, `run_agent`, `browser_snapshot`, `list_tasks` und sechs weitere) wurden daraufhin kommentarlos ohne Fehlermeldung entfernt.

> **Update, 9. Dezember:** Beide Ausnahmen in der Tabelle oben laden MCP-Tools inzwischen standardmäßig verzögert (lazy). Seit **Antigravity CLI 1.5.26** werden auch über ACP `session/new` übergebene MCP-Server standardmäßig über `call_mcp_tool` bei Bedarf geladen; Clients können einzelne Server bei Bedarf über `_meta.antigravity.eagerMcpServers` explizit als eager markieren. Auch **Kimi Code CLI 2.9.0** (veröffentlicht am 3. Dezember) lädt MCP-Tools nun standardmäßig on demand ([Kimi Code CLI Changelog](https://www.kimi.com/code/docs/en/kimi-code-cli/changelog)). Damit nutzen nun alle 10 CLIs in der Tabelle standardmäßig Deferred Loading oder einen nativen Code Mode.

## Yardlets MCP Code Mode und was 9 Tage Messungen gezeigt haben

In [Yardlet](https://github.com/zzunkie/yardlet) (einer kostenlosen, quelloffenen nativen Mac-App, die diese CLIs nebeneinander ausführt) kann sich ein Workspace neben Yardlets eigenen Browser-, Sitzungs- und Zeitplan-Tools auch mit lokalen und entfernten MCP-Diensten verbinden. Da Anthropics experimenteller Code Mode auf interaktive Terminalsitzungen beschränkt ist und weder in `stream-json` noch in Desktop-eingebetteten Sitzungen läuft, und Harnesses wie Antigravity CLI und Kimi Code überhaupt keinen nativen Code Mode besitzen, haben wir Code Mode auf der Ebene des MCP-Servers umgesetzt (`CodeModeToolCatalog.swift` und `CodeModeRunner.swift`):

- **`search_yardlet_tools`:** liefert strukturiertes JSON (`{count, groups, tools}`), inklusive vollständigem `inputSchema` bei 10 oder weniger Treffern und ansonsten kompakten einzeiligen Zusammenfassungen.
- **`run_yardlet_script`:** führt vom Modell geschriebenes JavaScript in einer isolierten macOS-`JavaScriptCore`-Sandbox mit einer synchronen `callTool(name, args)`-Brücke aus, ohne Dateisystem- oder Netzwerk-APIs, mit einem Limit von 20 Aufrufen und einem Standard-Timeout von 30 Sekunden (maximal 60s).

Wenn Code Mode aktiv ist, werden Connector-Tools in `tools/list` durch diese beiden Meta-Tools ersetzt, während Yardlets Kern-Tools direkt gelistet bleiben (und `callTool()` weiterhin Kern- wie Connector-Tools erreicht).

### Prompt-Tokens im ersten Turn: 90% kleineres `tools/list`, fast 0% Ersparnis in Turn 1

Mit 9 verbundenen Diensten (Gmail, Calendar, Drive/Docs/Sheets/Slides, Mail, Slack, Linear, Notion, GitHub und Stripe), die zusammen 280 Connector-Tools plus 58 Kern-Tools umfassten, schrumpfte `tools/list` durch das Einschalten von Code Mode von **644.3 KB** (~160k bis 184k Tokens) auf **65.3 KB**, ein Rückgang um **89.9%**.

Als wir jedoch vergleichbare Sitzungen vor und nach dem Einschalten von Code Mode maßen (mit Deduplizierung symbolisch verknüpfter Transkriptpfade über `realpath`), bewegten sich die tatsächlichen Eingabe-Tokens im ersten Turn kaum:

| Harness | Größe von `tools/list` (9 Dienste) | Median der Eingabe-Tokens in Turn 1 (OFF -> ON) | Grund |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%, Cache-Erstellung 34,825 -> 32,579) | Natives `ToolSearch` hielt bereits 336 von 338 Schemas zurück; Code Mode kürzte nur verzögerte Namenszeilen |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220 (0% Ersparnis) | Führt bereits seinen eigenen nativen Code Mode aus und lädt MCP-Schemas verzögert |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | Keine Schema-Reduktion | Connectoren waren dort bereits hinter einem 2-Tool-Gateway gebündelt |

Das deckt sich direkt mit dem 10-CLI-Vergleich oben: Wenn das Host-CLI Schemas bereits verzögert lädt, bringt Code Mode im ersten Turn keinen dramatischen Token-Gewinn.

### Ergebnisse im Gesprächsverlauf: 4,459 Läufe und 2.6x bis 3.9x kleinere Text-Payloads

Der eigentliche Vorteil zeigte sich *während* laufender Gespräche, nicht im ersten Turn. Über 9 Tage hinweg in Produktiv-Transkripten auf meinem Mac Studio (24. November um 19:35 KST bis 3. Dezember, dedupliziert nach `realpath` und `tool_use.id`) verzeichnete Code Mode **4,459 Sandbox-Skriptläufe**:

| Harness (24. Nov bis 3. Dez) | `run_yardlet_script`-Aufrufe | `search_yardlet_tools`-Aufrufe | Sitzungen mit Code Mode |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

Ein genauerer Blick auf die Claude-Code-Läufe (3,555 Hauptsitzungs-Läufe bis Ende des 3. Dezember):

- **60.0% (2,130 von 3,548)** verketteten zwei oder mehr `callTool()`-Aufrufe oder führten eine Schleife in einem einzigen Turn aus (`6,577` statische innere Aufrufe; die Auswertung des Laufzeitwerts `toolCalls` in den Skriptantworten ergibt **9,756 tatsächliche innere Aufrufe**, im Mittel **2.74 pro Skript**, wobei 27.8% Schleifen enthielten).
- **Die Fehlerrate lag bei 2.4%** (86 von 3,555 Tool-Ergebnissen).
- **Text-Payloads schrumpften im direkten Tool-für-Tool-Vergleich um 61.7% bis 74.4% (2.6x bis 3.9x kleiner):** `run_yardlet_script` lieferte insgesamt **6.56 MB** zurück (Mittelwert **1,844 B**, Median **534 B**). Hätte man jeden der 9,756 inneren Laufzeitaufrufe durch die empirische reine Textantwortgröße genau desselben Tools ersetzt (ohne Base64-Screenshots, die Code Mode nicht zurückgeben kann), wären **17.1 MB** (Tool-Mediane) bis **25.6 MB** (Tool-Mittelwerte) im Kontext gelandet.

Das Herausrechnen von Screenshots macht hier einen entscheidenden Unterschied. Bei 58,774 direkten `mcp__yardlet__*`-Aufrufen im selben Zeitraum stammten 95.2% der rohen Antwortbytes aus Base64-Screenshot-Bildern (`browser_screenshot`, `browser_batch`, `simulator_screenshot`). Bei reinen Textantworten direkter Aufrufe liegt der Median bei 145 B und der Mittelwert bei 690 B (4.8x), weil Klicks und kurze Wartezeiten winzige Bestätigungen zurückgeben, während umfangreiche Lesetools wie `list_tasks` (12.8 KB Mittelwert), `read_task` (9.7 KB), `wait_tasks` (6.3 KB) und `browser_snapshot` (1.3 bis 5.3 KB) das Kontextwachstum antreiben.

**Was das für die Token-Kosten ganzer Sitzungen bedeutete:** Rekonstruiert man die eingesparten Turns (3,602 bis 6,214 weniger Turns) und das vermiedene erneute Einlesen des Kontexts bis zur Komprimierung, abzüglich der 443 eigenständigen `search_yardlet_tools`-Such-Turns (die 10% bis 15% der Bruttoersparnis wieder aufzehren), hängt der Gesamteffekt stark vom Arbeitsmix ab:

- Über alle **137 Claude-Code-Sitzungen**, die `run_yardlet_script` aufriefen (`126,424` Turns insgesamt, davon 97.2% reguläres Coding und Koordination), lag die Nettoersparnis über die gesamte Sitzung bei **2.1% bis 3.8%** (`2.6% bis 4.5%` bei regulärer 0.1x-Cache-Read-Abrechnung).
- Bei **MCP- und Browser-intensiven Sitzungen** (18 Sitzungen, in denen `run_yardlet_script` mindestens 15% der Turns ausmachte) stieg die Nettoersparnis über die gesamte Sitzung auf **26.6% bis 33.1%** (Median pro Sitzung **14.7% bis 24.2%**).
- Das deckt sich mit unserem saubersten Vorher-Nachher-Vergleich einer regelmäßig geplanten Aufgabe (identischer Prompt und identisches Modell, `n=10` vor vs. `n=34` nach dem 24. November): Die Turns pro Lauf sanken um **20.0% bis 24.3%** (Median von 5 auf 4), das Kontextwachstum pro Lauf sank um **26.8% bis 33.2%**, und die auf denselben Startkontext normalisierten Kosten laufender Sitzungen gingen um **21.1% bis 23.3%** zurück.

Eine Einschränkung vorweg: Diese Schätzungen über ganze Sitzungen stammen aus der Rekonstruktion von Produktiv-Logs und einem natürlichen Vergleich einer wiederkehrenden Aufgabe auf dem Mac Studio eines Entwicklers, nicht aus einem kontrollierten A/B-Benchmark.

Noch aufschlussreicher war, *welche* Tools Claude Code innerhalb von `run_yardlet_script` aufrief:

| Inneres Tool-Präfix in `run_yardlet_script` | Statische `callTool()`-Anzahl (Claude Code, 9 Tage) |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*` (Tasks, Projekte, Zeitpläne) | **662** |
| `send_*` (Nachrichten zwischen Tasks) | **466** |
| `read_*` (Tasks, Terminal) | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | **280** zusammen |

Ursprünglich hatten wir Code Mode eingebaut, um Connector-Schemas zu verbergen. Dennoch waren **fast die Hälfte aller inneren Skriptaufrufe `browser_*`-Tools**, obwohl jedes Browser-Tool weiterhin direkt in `tools/list` sichtbar war. Mit beiden Optionen zur Auswahl leitete das Modell das Auswerten umfangreicher Snapshots und das Lesen über mehrere Tabs hinweg spontan durch JavaScript und beließ einfache Einzelaktionen bei direkten Aufrufen.

Codex rief `run_yardlet_script` in denselben 9 Tagen **0** Mal auf. Das bestätigt: Ein MCP-Code-Mode-Wrapper innerhalb eines Harness mit eigenem nativem Code Mode bringt keinen Nutzen.

## Drei strukturelle Grenzen von Code Mode

Der Produktiveinsatz von Code Mode legte außerdem drei Einschränkungen offen, die Direct Tool Calling nicht kennt:

1. **Die Autorisierung muss pro innerem Aufruf in den Broker wandern.** Bei Direct Tool Calling unterscheidet das Host-CLI `gmail_read_thread` von `gmail_send_message` und fragt entsprechend nach. Bei Code Mode sieht der Host nur `run_yardlet_script`. Erteilt ein Nutzer für ein reines Leseskript eine Sitzungsfreigabe, kann das äußere CLI spätere Lesezugriffe nicht mehr von externen Schreibvorgängen trennen. In Yardlet durchläuft daher jedes innere `callTool()` die eigene Autorisierung des Brokers: Nur-Lese-Dienste fragen einmal pro Task nach, jeder externe Schreibvorgang, jede Zeitplanänderung und jedes Ausfüllen von Zugangsdaten fragt bei jedem einzelnen Aufruf (ohne pauschale Sitzungsfreigabe), und `Plan`- / `:read-only`-Tasks blockieren schreibende innere Aufrufe selbst innerhalb eines Skripts.
2. **Doppeltes Verzögern kostet zusätzliche Turns.** Anfangs waren `search_yardlet_tools` und `run_yardlet_script` nicht mit `alwaysLoad: true` markiert, und Kategoriesuchen lieferten Klartext zurück. Claude Code verschwendete einen zusätzlichen `ToolSearch`-Turn, nur um das Suchtool zu finden, und Skripte, die JSON erwarteten, erhielten `{text: "..."}`. Das Markieren beider Meta-Tools mit `alwaysLoad: true` sowie strukturiertes JSON (mit eingebettetem `inputSchema` bei 10 oder weniger Treffern) beseitigte diesen Zusatzschritt.
3. **Bilder und UI-Tools müssen direkt bleiben.** Eine Skript-Brücke, die Ausgaben zu JSON destilliert, streift binäre Bilder (Screenshots) ab und verbirgt einzelne Aufrufe hinter einer einzigen `run_script`-Zeile. Tools, deren direkter Aufruf UI-Elemente im Transkript zeichnet, etwa Task-Vorschlags-Chips (`spawn_task`) und Inline-HTML-Widgets (`show_widget`), rendern aus einem Skript heraus nicht. Yardlet schließt sie von `search_yardlet_tools` aus und lehnt sie in `callTool()` ab, damit das Modell sie direkt aufruft.

## Die Wahl zwischen beiden Modi

Keiner der beiden Modi ersetzt den anderen:

| Situation | Bessere Wahl |
| --- | --- |
| Einzelaktion, externer Schreibvorgang mit klarer Bestätigung, Screenshot oder UI-Tool | **Direct Tool Calling** |
| Mehrstufige Lesen-Filtern-Lesen-Kette über umfangreiche Snapshots, Logs, E-Mails oder Slack-Threads | **Code Mode** |
| Host-CLI verfügt bereits über nativen Code Mode (Codex, OpenCode, Pi) | **Direkt / nativ** (keine Wrapper verschachteln) |
| Host-CLI lädt MCP-Schemas sofort (Antigravity ACP, Kimi Code) oder bindet 30+ Connector-Tools an ein verzögert ladendes CLI an | **Code Mode** (mit Broker-Freigaben pro innerem Aufruf) |

Deshalb steht Yardlets Option `Settings > General > Tasks > MCP Code Mode` (`CodeModePreference`) standardmäßig auf **`Auto`** statt auf einem globalen Schalter: **Off** für Codex und Pi, **On** ab 30+ Connector-Tools für Claude Code und **On** ab dem ersten Connector für Antigravity und die übrigen Harnesses. Die Implementierung ist Open Source in [Yardlet](https://github.com/zzunkie/yardlet) ([yardlet.app](https://yardlet.app)).
