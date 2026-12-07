---
title: "ACP vs. MCP vs. native Protokolle: Wie 10 Coding-Agent-CLIs mit Editoren und Desktop-Apps sprechen"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, Coding-Agent-CLI-Protokoll, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, MCP-Injektion pro Sitzung, Yardlet"
description: "Die meisten Erklärungen enden bei „MCP ist für Tools, ACP für Editoren“. Eine Prüfung von 10 Coding-Agent-CLIs im Produktiveinsatz zeigt vier Protokollfamilien, wo ACP-Implementierungen bei MCP-Injektion und Freigaben abweichen und wie sich Tools ohne Eingriff in Nutzerkonfigurationen anbinden lassen."
---

Die meisten Erklärungen, die **ACP (Agent Client Protocol)** und **MCP (Model Context Protocol)** vergleichen, hören bei einem sauberen Diagramm auf: MCP verbindet einen Agenten mit Tools und Daten, während ACP einen Code-Editor oder eine Desktop-App mit dem Agenten selbst verbindet.

Auf dem Papier stimmt diese Trennung. Sobald man aber zehn Coding-Agent-CLIs in einer nativen Desktop-App zusammenführt, ohne die Konfigurationsdateien der einzelnen CLIs zu verändern, wirkt die Praxis deutlich uneinheitlicher. Nur sechs der zehn CLIs sprechen ACP, die beiden meistgenutzten CLIs (**Claude Code** und **Codex**) verwenden stattdessen eigene JSON-Protokolle, und selbst unter den sechs ACP-Implementierungen verhalten sich sitzungsbezogene MCP-Injektion, verzögertes Laden von Tools, Freigaben und Plan-Updates so unterschiedlich, dass ein naiver Client daran scheitert.

```diagram protocol-layers
Desktop App / Editor (UI, approvals, session list, worktrees)
  |
  |-- Host-to-Agent Protocol (4 wire families in production)
  |     1. ACP (JSON-RPC/stdio): OpenCode, Antigravity, Kimi, Grok, Hermes, Kiro
  |     2. Codex App Server (JSON-RPC/stdio): codex app-server --stdio
  |     3. Stream-JSON NDJSON: Claude Code, Cursor Agent (--print)
  |     4. Pi RPC (JSON-RPC/stdio): pi --mode rpc
  |
  v
Coding Agent CLI (owns model loop, sign-in, local session store)
  |
  |-- Agent-to-Tool Protocol: MCP (stdio / HTTP / 2026-07-28 stateless)
  v
External & Local Tools (browsers, GitHub, Slack, Google Workspace, databases)
```

## Warum strukturierte Protokolle das Terminal-Scraping abgelöst haben

Frühe Multi-Agent-Workspaces starteten jedes CLI in einem Pseudo-Terminal (PTY) und werteten die ANSI-Bildschirmausgabe aus. Ein PTY-Wrapper lässt sich schnell als Prototyp bauen, stößt jedoch an seine Grenzen, sobald eine Host-App native Diff-Ansichten, strukturierte Freigabekarten, Token-Verbrauch pro Turn oder Checklisten-Fortschritt darstellen soll. Jedes CLI baut sein Terminal-Layout regelmäßig um, und ein PTY-Datenstrom trennt Tool-Argumente, Freigabeoptionen und Antworttext des Modells nicht sauber voneinander.

Strukturierte stdio-Protokolle lösen dieses Problem. Die Host-App startet das installierte CLI-Binary des Nutzers mit einem maschinenlesbaren Flag, tauscht JSON-Nachrichten über `stdin` und `stdout` aus und reserviert `stderr` für Diagnosemeldungen. Der Agent behält seine eigene Anmeldung, seine Modellschleife und seinen nativen Sitzungsspeicher, während der Host typisierte Events für Text-Deltas, Tool-Aufrufe, Freigabeanfragen und Planschritte erhält.

## Wie 10 Coding-Agent-CLIs tatsächlich mit einem Host sprechen

Ein Blick auf installierte Binaries, Quellcode und Produktivadapter über 10 Coding-Agent-CLIs hinweg (Stand Anfang Dezember 2026, aus der Entwicklung von [Yardlet](https://github.com/zzunkie/yardlet)) zeigt vier getrennte Protokollfamilien statt eines einheitlichen Standards:

| CLI (geprüft Dez. 2026) | Startbefehl | Übertragungsprotokoll | MCP-Pfad pro Sitzung (ohne Konfigurationsänderung) | Systemanweisungen pro Sitzung | Plan- / Checklisten-Event |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | Eigenes JSON-RPC (`app-server`) | Thread-`config` (`mcp_servers`) bei `thread/start`, `resume`, `fork` | Feld für Thread-Anweisungen | `tools.update_plan` (seit `0.152.0` standardmäßig aus) |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | Eigenes NDJSON (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | Native `TaskCreate`-Tool-Aufrufe |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `mcpServers` in `session/new` und `session/load` (`stdio`, `http`) | Keine ohne Dateien | Standard-ACP-`plan`-Update |
| **Antigravity CLI** (`1.5.25`) | `agy acp` (ab `1.4.11+`) | ACP (JSON-RPC / stdio) | `mcpServers` in `session/new` und `session/load` | `systemPrompt.append` | `update_steps`-Tool-Aufrufe (kein ACP-`plan`) |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | Flüchtige `mcpServers` in `session/new` (`session/fork` ignoriert sie) | Keine ohne Dateien | Standard-ACP-`plan`-Update |
| **Grok Build** (`1.0.104`) | `grok agent stdio` (auch `serve` / `headless` / `leader`) | ACP (JSON-RPC / stdio) | `mcpServers` in `session/new` und `session/load`; `--plugin-dir` pro Prozess | `_meta.rules` (ACP) / `--rules` | Standard-ACP-`plan`-Update |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `mcpServers` in `session/new`, `load`, `resume` (pro Sitzung) | Keine ohne Dateien | Standard-ACP-`plan`-Update |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `mcpServers` in `session/new` und `session/load` | Keine ohne Dateien | Standard-ACP-`plan`-Update |
| **Pi** (`1.6.1`) | `pi --mode rpc` | Eigenes JSON-RPC (`--mode rpc`) | `pi -e <private.cjs>` mit Aufruf von `pi.registerMcpServer()` | `--append-system-prompt` | Extension- / Tool-Events |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json` (plus verstecktes `agent acp`) | Eigenes NDJSON (`stream-json`) + versteckter ACP-Unterbefehl | Keiner im `--print`-Modus (`agent acp` akzeptiert `mcpServers`) | Keine im `--print`-Modus | Tool-Stream-Events |

Zwei Dinge fallen in dieser Tabelle sofort auf. Erstens hat **JSON-RPC über stdio die Transportschicht für sich entschieden**, selbst dort, wo die Schemas voneinander abweichen. Zweitens bleiben **Systemanweisungen pro Sitzung selten**: Nur fünf der zehn CLIs erlauben einem Host, temporäre Sitzungsanweisungen mitzugeben, ohne Dateien im Repository oder im Home-Verzeichnis des Nutzers abzulegen.

## Wo ACP-Implementierungen in der Praxis auseinanderlaufen

ACP definiert einen klaren Grundablauf (`initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel` und `session/request_permission`) und verlangt stdio-MCP-Server in `mcpServers`. Betreibt man sechs ACP-CLIs nebeneinander, zeigen sich fünf konkrete Lücken, vor denen die Spezifikation allein nicht warnt.

### 1. OpenCode ordnet ACP-MCP-Server nach Ordner, nicht nach Sitzung

ACP übergibt `mcpServers` innerhalb von `session/new`, was eine Isolation pro Sitzung nahelegt. In OpenCode `2.4.1` registriert `sessions.ts` diese Server aber über `mcp.add({ server, location: { directory: cwd }, config })` und legt Überschreibungen in einer Map pro Verzeichnis ab, indiziert nach Servernamen (`overrides.set(name, config)`).

Führt ein Desktop-Host einen gemeinsamen `opencode acp`-Prozess für zwei Tasks im selben Repository aus, überschreibt das `session/new` des zweiten Tasks stillschweigend die `yardlet`-MCP-Konfiguration und das Task-Token des ersten Tasks. Da OpenCode auch Tool-Listen pro Verzeichnis teilt, sehen parallele Sitzungen selbst dann die Tools der jeweils anderen Sitzung, wenn der Server pro Task anders benannt wird. Die einzige verlässliche Lösung auf Host-Seite ist ein eigener `opencode acp`-Prozess für jeden gleichzeitigen Task im selben Workspace. Auch bei den Transporttypen ist Vorsicht geboten: Der ACP-Dienst von OpenCode akzeptiert `stdio` und `http`, lehnt aber die gesamte Anfrage ab, sobald ein `sse`-Eintrag enthalten ist.

### 2. Antigravity ACP umgeht das verzögerte Laden von MCP-Tools und erzwingt ein gemeinsames 20k-Token-Budget

Antigravity CLI (`1.5.17`) unterstützt verzögertes Laden von MCP-Tools (`call_mcp_tool`) für Server, die in `~/.gemini/config/mcp_config.json` stehen. Kommt ein Server stattdessen über ACP `session/new` herein, greift das verzögerte Laden nicht: Jedes Tool-Schema wird bereits im ersten Turn vollständig geladen.

Gleichzeitig erzwingt das CLI ein gemeinsames `customization-token-budget` (standardmäßig 20,000 Tokens) über Skills, Workflows, Subagents und alle MCP-Server hinweg. Überschreiten alle Deklarationen zusammen dieses Budget, entfernt die Kürzungsroutine zuerst die größten Einträge. Ein paar hundert zusätzliche Bytes in Tool-Beschreibungen drückten unsere 52-Tool-Fläche einmal über das verbleibende Budget und warfen kommentarlos unsere 12 größten Tools hinaus (`create_task`, `spawn_task`, `run_agent`, `browser_snapshot` und acht weitere), ohne für den Nutzer sichtbaren Fehler. Erst das Zusammenlegen der Kern-Tools auf ein 5-Tool-Gateway (etwa 1.2k Tokens) beseitigte diese Kante, ohne `~/.gemini/config/mcp_config.json` anzufassen.

### 3. Kimi Code verwirft `mcpServers` bei `session/fork` und lädt jedes Schema sofort

Kimi Code (`0.36.0`) setzt ACP-`mcpServers` sauber als flüchtige Server pro Sitzung um, die nie auf die Platte geschrieben werden. Zwei Fallen liegen direkt daneben: `session/fork` ignoriert `mcpServers` komplett (abgezweigte Sitzungen verlieren also vom Host injizierte Tools, wenn sie nicht über einen anderen Weg wieder angehängt werden), und das verzögerte Laden von Tools (`tool-select`) bleibt standardmäßig hinter einem experimentellen Flag deaktiviert. Wer 50 bis 60 flache MCP-Tools an Kimi sendet, fügt jeder einzelnen Anfrage grob 12k bis 16k Tokens hinzu.

### 4. Hintergrund-Turns und Bypass-Berechtigungen brechen die Ein-Prozess-Annahme von ACP

In `agy acp` wird `session/request_permission` nur gestreamt, solange eine `session/prompt`-Anfrage läuft. Autonome Turns, die zwischen zwei Nutzer-Prompts ausgelöst werden (etwa durch aufwachende Hintergrund-Tasks oder Rückmeldungen von Subagents), laufen gar nicht über den ACP-Stream. Um die Zeitleiste aktuell zu halten, liest unser Adapter zwischen den Prompts laufend den lokalen Konversationsspeicher von Antigravity mit. Ebenso verlangt eine Sitzung mit Bypass-Berechtigungen parallel zu einer Sitzung mit Rückfragen getrennte ACP-Prozesse (`agy acp` vs. `agy acp --dangerously-skip-permissions`), weil die Berechtigungsstufe beim Prozessstart fest gebunden wird.

### 5. ACP kennt noch kein Feld für mehrere Workspace-Wurzeln

Arbeit in Monorepos oder über mehrere Repositories hinweg bindet oft zwei oder drei Ordner an denselben Task. Claude Code, Cursor CLI (`agent`) und Grok Build auf oberster Ebene unterstützen alle `--add-dir`, und Codex akzeptiert mehrere Wurzeln. ACP `session/new` nimmt weiterhin nur einen einzelnen `cwd`-Pfad ohne Standardfeld für weitere Workspace-Ordner an. Bei einem Multi-Root-Task über ACP muss der Host daher auf explizite Pfadangaben oder eigene Anweisungen ausweichen.

## MCP-Tools anbinden, ohne Nutzerkonfigurationen zu ändern

Eine verbreitete Abkürzung bei Desktop-Wrappern besteht darin, den eigenen MCP-Server-Eintrag in `~/.claude.json`, `~/.codex/config.toml` oder `~/.cursor/mcp.json` zu schreiben. Das rächt sich schnell: Es verändert das eigenständige CLI des Nutzers außerhalb der App, hinterlässt verwaiste Konfiguration nach einer Deinstallation und teilt ein einziges statisches Token über alle Tasks hinweg.

Über die zehn CLIs hinweg funktionieren vier Muster zur Injektion pro Sitzung ganz ohne Eingriff in bestehende Konfigurationsdateien.

### Claude Code (`--mcp-config <file>`)

Der Host schreibt den stdio-Server-Eintrag und das Task-Token in eine nur für den Nutzer lesbare (`0600`) temporäre JSON-Datei, statt rohes JSON auf der Kommandozeile zu übergeben, wo das Token in `ps` sichtbar wäre. Kombiniert mit `--settings` (`deniedMcpServers`) lässt sich ein doppelter Remote-MCP-Server für genau diesen Prozess ausblenden, wenn ein Host-Connector dessen Rolle übernimmt.

### Codex (`config` pro Thread)

Der Host übergibt `mcp_servers` direkt in `thread/start`, `thread/resume` und `thread/fork`, zusammen mit `tool_timeout_sec` (das Standard-Timeout von Codex ist für langsame Browser-Aktionen oder das Warten auf andere Tasks zu kurz). Eine Feinheit in Codex `0.174.0`: Thread-`config` überschreibt `~/.codex/config.toml`. Als wir `tools.update_plan.enabled = true` wieder aktivierten (Codex hatte es in `0.152.0` standardmäßig abgeschaltet), mussten wir zuerst `~/.codex/config.toml` auslesen, damit wir den Wert nur dann setzen, wenn der Nutzer nicht ausdrücklich `enabled = false` eingetragen hat.

### ACP (`mcpServers` in `session/new` und `session/load`)

Die stdio-Beschreibung geht direkt in den JSON-RPC-Parametern mit, während das Token in Umgebungsvariablen des Prozesses bleibt, ohne eine Datei auf die Platte zu schreiben.

### Pi (`pi -e <file.cjs>`)

Der RPC-Modus von Pi kennt keinen `mcpServers`-Parameter. Der Host erzeugt daher eine kleine temporäre Extension, die `pi.registerMcpServer(name, config)` aufruft. Wichtig ist die Dateiendung `.cjs` (CommonJS). Bei Tests mit ES-Modul-Extensions legte der `jiti`-Loader von Pi transpilierte Kopien samt Task-Token im gemeinsamen `$TMPDIR/jiti`-Cache ab; CommonJS lädt direkt, ohne Kopien im Cache zu hinterlassen.

Cursor CLI (`agent`, früher `cursor-agent`, `2026.11.22`) bleibt im Modus `--print --output-format stream-json` der Ausreißer: Es bietet kein MCP-Flag pro Sitzung, und sein `--plugin-dir`-Pfad wird im Print-Modus durch eine feste Ablehnungsregel blockiert. Für sitzungsbezogene Tools muss der Host dort auf `agent acp` wechseln (in `agent --help` unter `Commands:` nicht aufgeführt, doch `agent acp --help` bestätigt den Start eines ACP-Servers), das allerdings weiterhin JSON-Dateien für Tool-Schemas unter `~/.cursor/projects/` ablegt.

## Freigaben und Pläne: die beiden Schichten, an denen Protokollgrenzen durchschlagen

Selbst wenn Transport und MCP-Injektion sitzen, legen zwei UX-Funktionen sofort die Nahtstellen der Protokolle offen.

### Freigaben

Bei Claude Code (`--permission-prompt-tool stdio`) sendet das CLI `can_use_tool`-Kontrollanfragen über `stream-json`. Bei Codex schickt `app-server` typisierte JSON-RPC-Freigabeanfragen (`command`, `fileChange`, `mcpToolCall`). Bei ACP sendet der Agent `session/request_permission` mit anbieterspezifischen Options-IDs. Die Falle schnappt zu, sobald ein MCP-Wrapper-Tool ins Spiel kommt (etwa ein Code-Mode-Skript-Runner oder ein Single-Call-Gateway): Das CLI sieht nur den Namen des äußeren Wrappers. Eine Sitzungsfreigabe auf diesem Wrapper umgeht also stillschweigend die Schreibfreigaben für innere Aufrufe. Der Host muss den äußeren Wrapper an der CLI-Grenze automatisch zulassen und die Freigabe pro innerem Aufruf im eigenen MCP-Broker durchsetzen.

### Checklisten und Pläne

Eine Host-App mit Live-Checkliste muss vier verschiedene Dialekte zusammenführen: die Standard-`plan`-Benachrichtigung von ACP (OpenCode, Kimi, Grok, Hermes, Kiro), die `update_steps`-Tool-Aufrufe von Antigravity, `tools.update_plan` von Codex (seit `0.152.0` Opt-in) und das eingebaute `TaskCreate` von Claude Code. Nach dem Ausliefern unserer Checklisten-Leiste zeigte sich, dass saubere Protokollanbindung allein nicht reicht: Über 469 lange Claude-Code-Sitzungen in fünf Tagen wurde `TaskCreate` **0 Mal** aufgerufen, während `ToolSearch` **745 Mal** lief, weil 56 flache Host-MCP-Tools die eingebauten Tools von Claude Code aus der verzögerten Liste verdrängt hatten. Erst die Reduktion unserer MCP-Fläche von 52 bis 60 Tools auf 5 (`spawn_task`, `show_widget`, `search_yardlet_tools`, `call_yardlet_tool`, `run_yardlet_script`) stellte das Auffinden der eingebauten Tools in Claude Code wieder her und entlastete zugleich das Eager-Token-Budget von Antigravity.

## Praktische Checkliste für den Bau eines Hosts oder CLIs

Wer ein **Coding-Agent-CLI** entwickelt:
- ACP über stdio ausliefern (`<cli> acp`), `session/load` und `session/fork` mit `mcpServers` unterstützen und `mcpServers` an die **Sitzungs-ID** binden, nicht an das Arbeitsverzeichnis.
- Dasselbe verzögerte Laden von MCP-Tools, das für Server aus Konfigurationsdateien gilt, auch auf Server aus ACP `session/new` anwenden.
- Ein flüchtiges Feld für Systemanweisungen pro Sitzung sowie mehrere Workspace-Wurzeln unterstützen, damit Host-Apps weder `AGENTS.md` noch Konfigurationsdateien des Nutzers ändern müssen.

Wer ein **Editor-Plugin oder eine Desktop-Host-App** baut:
- Im Host einen kleinen internen Vertrag pflegen (in [Yardlet](https://github.com/zzunkie/yardlet) dokumentiert als [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)), damit sich die UI nie direkt an Eigenheiten von ACP, `stream-json` oder `app-server` koppelt.
- Host-MCP-Server niemals in globale CLI-Konfigurationen schreiben, wenn ein Pfad pro Sitzung existiert, und die Zahl der injizierten MCP-Tools einstellig halten, damit weder eingebaute Agenten-Tools verdrängt noch versteckte Eager-Token-Budgets gesprengt werden.
- Schreibfreigaben immer dann in den eigenen MCP-Broker verlagern, wenn ein Wrapper- oder Gateway-Tool mehrere innere Aktionen weiterreicht.
