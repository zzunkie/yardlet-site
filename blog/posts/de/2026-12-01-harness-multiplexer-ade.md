---
title: "Was bedeutet „Harness“? Die 4 Schichten eines Coding-Agent-Stacks"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "Coding Agent Harness, was ist ein AI Harness, Agentic Development Environment, ADE, Agent Multiplexer, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "Begriffe wie „Harness“, „Multiplexer“, „Orchestrator“ und „ADE“ meinen oft verschiedene Teile desselben Setups. Teilt man den Coding-Agent-Stack in vier Schichten, wird klar, warum sich die Wörter beißen, warum Workarounds in Schicht 3 veralten und was Schicht 4 eigentlich tun sollte."
---

Am 30. November [schrieb](https://x.com/theo/status/2127339634900578580) Theo Browne: „I give up. You can call T3 Code a harness.“ Dieser eine Satz fasst zusammen, wie unübersichtlich das Vokabular rund um Coding-Agents geworden ist. Eine CLI-Laufzeit heißt Harness. Ein Paket aus Skills, Hooks und Prompt-Regeln heißt Harness. Eine Desktop-App, die Claude Code und Codex nebeneinander ausführt, heißt „Harness für deine Harnesses“, Orchestrator, Agent-Multiplexer, Control Surface, Workbench oder ADE (Agentic Development Environment).

![X-Beitrag von Theo Browne: "I give up. You can call T3 Code a harness."](/blog/assets/theo-harness-tweet.png)

Ein einziges Wort wird ständig überdehnt, weil ein modernes Coding-Agent-Setup in Wahrheit aus **vier verschiedenen Schichten** besteht – und diese Schichten in der Praxis regelmäßig ineinander übergreifen.

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## Die 4 Schichten im Überblick

| Schicht | Wofür sie zuständig ist | Beispiele |
| --- | --- | --- |
| **Schicht 1: Modell** | Gewichte, Reasoning, reine Token-Generierung | Claude, GPT, Gemini, Open-Weight-Modelle |
| **Schicht 2: Core Harness** | Der Agent-Loop: Tool-Ausführung, Dateibearbeitung, Shell-Befehle, Kontext-Komprimierung, Berechtigungsabfragen, Sitzungsverlauf | Vom Anbieter geliefert: Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build. Unabhängig: OpenCode, Pi, Hermes Agent |
| **Schicht 3: Sub-Harness (Workflow-Overlay)** | Alles, was auf einem Core Harness aufsetzt, ohne sein Binary zu ersetzen: Regeln, Skills, Hooks, Domänenkontext und Orchestrierungs-Workflows | `AGENTS.md`, `CLAUDE.md`, Skill-Pakete, Hooks, `superpowers`, `oh-my-claudecode`, `oh-my-opencode`, `gstack` |
| **Schicht 4: Äußere Arbeitsumgebung** | Mehrere Sitzungen, Konten, Diffs, Browser, gemeinsame MCP-Konnektoren oder mobile Geräte um die Schichten 1 bis 3 herum organisieren | PTY-Multiplexer (`tmux`, `cmux`), protokollgebundene Workbenches (`Yardlet`, `T3 Code`), Remote-/Team-Session-Bridges |

## Schicht 1 und Schicht 2: Modelle und Core Harnesses

Ein **Core Harness** ist die eigentliche Agent-Architektur: die Laufzeitumgebung, die aus einem Sprachmodell einen Coding-Agent macht, indem sie die Schleife ausführt, Tools aufruft, Kontext komprimiert, Berechtigungen durchsetzt und Sitzungen auf der Festplatte speichert.

Core Harnesses teilen sich bereits in zwei klare Muster:

- **Vom Anbieter gelieferte Harnesses**, bei denen ein Labor Modell und Laufzeit gemeinsam ausliefert (Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build). Prompt-Caching, Komprimierung und Änderungen beim Laden von Tools, die genau auf die eigenen Modelle zugeschnitten sind, erscheinen hier meist zuerst.
- **Unabhängige Harnesses**, die Modelle über APIs oder bestehende Logins ansprechen und den Harness-Loop von Grund auf selbst bauen (OpenCode, Pi, Hermes Agent). Entwickler greifen zu ihnen, wenn sie Modelle frei wechseln, den Loop-Code direkt lesen oder die Laufzeit anpassen wollen.

Beide gehören in Schicht 2, weil beide die Modellschleife besitzen.

Aktuelle Benchmarks machen außerdem deutlich, dass es keinen universell „besten“ Harness über alle Frontier-Modelle hinweg gibt. Im [MultiVerse-Benchmark](https://arxiv.org/abs/2611.37957) von Google DeepMind (12 Modelle über 35 simulierte Dienste und 809 Tools unter einer schlichten Basis-Schleife und vier Endnutzer-Harnesses: OpenCode, OpenClaw, OpenHands und Hermes) schnitt kein Harness durchgängig am besten ab. Im Schnitt lagen die Endnutzer-Harnesses fast gleichauf mit einer einfachen Modell-und-Tool-Schleife – obwohl sie bei einzelnen Modell-Szenario-Paaren deutliche Gewinne und bei anderen deutliche Verluste brachten. Starke Modelle hängen nicht an einem magischen Harness, und ein Harness, der einem Modell hilft, kann einem anderen schaden.

## Schicht 3: Der Sub-Harness (und warum hier vier sehr verschiedene Dinge vermischt werden)

Schicht 3 ist die vollste und schnelllebigste Schicht im gesamten Stack. Kaum jemand trainiert ein Modell in Schicht 1, und nur relativ wenige Teams pflegen eine CLI-Laufzeit in Schicht 2. Schicht 3 besteht dagegen meist aus schlichtem Markdown, Skripten und Hooks – jede Woche veröffentlichen Entwickler auf GitHub neue Skill-Pakete, Review-Schleifen und Multi-Agent-Setups und nennen sie „mein Harness“.

Wenn heute von „Harness Engineering“ die Rede ist, ist fast immer Schicht 3 gemeint. Doch wer Schicht 3 nach Dateityp sortiert, verdeckt das Wesentliche. Viel hilfreicher ist es, Schicht 3 danach zu gliedern, **welches Problem sie löst und wie lange sie hält**:

| Typ in Schicht 3 | Welches Problem er löst | Beispiele | Haltbarkeit |
| --- | --- | --- | --- |
| **1. Modell- oder CLI-Versions-Workarounds** | Flickt Eigenheiten, Bugs oder fehlende Funktionen einer bestimmten Modellgeneration oder CLI-Version | Hooks, die ein Modell am vorzeitigen Abbrechen hindern, Drittanbieter-Shims für Speicher oder Tool-Suche älterer CLIs, CLI-spezifische Prompt-Workarounds | **Am kürzesten.** Läuft oft beim nächsten Modell- oder CLI-Update ab und kann neueren Modellen aktiv schaden |
| **2. Gegensteuerung bei Standard-Stil und Geschmack** | Wirkt generischen LLM-Gewohnheiten entgegen, die auch bei klügeren Modellen bleiben | Schreibstil- und Anti-Klischee-Skills, UI-Designregeln, Code-Style- und Teststandards | **Lang.** Auch stärkere Modelle fallen auf einen Durchschnittsstil zurück; eigener Geschmack muss explizit bleiben |
| **3. Komplexe Workflows und Orchestrierung** | Zerlegt mehrstufige Arbeit in Spezifikationen, Pläne, Tests, unabhängige Reviews und Rollenübergaben | `superpowers`, `gstack`, `oh-my-claudecode`, `oh-my-opencode`, eigene Koordinator-Worker-Pipelines | **Mittel bis lang, wandelbare Form.** Generische Schleifen wandern nach Schicht 2 ab; teamspezifische Review-Gates bleiben |
| **4. Domänenkontext und harte Leitplanken** | Liefert lokale Fakten, Repo-Regeln und Sicherheitsgrenzen, die kein Modellgewicht je enthalten kann | Repo-`AGENTS.md`, Unternehmenskontext, Deploy-Checklisten, deterministische Hooks gegen destruktive Befehle | **Dauerhaft.** Kein künftiges Modell kennt ohne sie deine private Codebasis, Personen oder Deploy-Grenzen |

Ein großer Teil der Unruhe in Schicht 3 entsteht dadurch, dass alle vier Typen im selben Ordner landen. Schlichte Anweisungsdateien wandern recht problemlos zwischen Claude Code, Codex und OpenCode hin und her. Versionsspezifische Workarounds, Hook-Formate und Plugin-APIs hängen dagegen eng an einem bestimmten Core Harness und verrotten rasch, sobald sich Schicht 1 oder Schicht 2 weiterbewegt.

## Schicht 4: Die äußere Arbeitsumgebung

Sobald du mehrere Sitzungen über verschiedene Repositories oder Konten hinweg betreibst, brauchst du eine äußere Schicht, um sie zu ordnen. Schicht 4 selbst hat sich bereits in mindestens drei Formen aufgespalten:

- **PTY-Multiplexer** (`tmux`, Ghostty-Splits, agentenorientierte Terminals wie `cmux`). Jeder Harness läuft in einem Terminal-Pane, und das äußere Werkzeug beobachtet die Ausgabe oder OSC-Escape-Sequenzen auf Wartezustände. Du bekommst null Adapter-Verzögerung und die native TUI jeder CLI – zum Preis, dass du nur Terminaltext statt typisierter Ereignisse hast.
- **Protokollgebundene Workbenches** (Desktop-Apps, die über strukturierte CLI-Protokolle andocken). Statt ein PTY auszulesen, spricht die App das Maschinenprotokoll jedes Harness. Beim Bau von [Yardlet](https://github.com/zzunkie/yardlet) haben wir 10 eingebaute Harnesses über 6 Transportprotokolle angebunden: `codex app-server --stdio` (Codex), `stream-json` (Claude Code, Cursor Agent), ACP (OpenCode, Antigravity CLI, Kimi Code, Grok Build, Hermes Agent), MSP (Muse Code) und RPC (Pi). Strukturierte Ereignisse ermöglichen native Freigabekarten, Smartphone-Freigaben, kontoübergreifendes Quota-Routing und gemeinsame Panels – zum Preis, dass Adapter mit den Upstream-CLIs mitgepflegt werden müssen.
- **Session-Bridges und Remote-Oberflächen**, die laufende CLI-Sitzungen auf ein Smartphone, in den Browser oder in einen Team-Chat bringen, statt eine vollständige Desktop-IDE zu sein.

## Protokolle, die zwischen den Schichten entstehen

Dass sich diese Grenzen heute leichter benennen lassen, liegt auch daran, dass mehrere Bausteine aus einzelnen Harnesses herauswachsen und zu gemeinsamen Protokollen oder Konventionen zwischen den Schichten werden:

- **MCP (Model Context Protocol)** liegt quer über den Schichten 2, 3 und 4. Ähnlich wie LSP bei Editoren gehört es zu keinem einzelnen Harness mehr. Laufzeiten in Schicht 2 sprechen es nativ, Workflows in Schicht 3 rufen seine Tools auf, und Workspaces in Schicht 4 können gemeinsame MCP-Server an jede CLI anhängen.
- **ACP (Agent Client Protocol)** zielt auf die Grenze zwischen Schicht 2 und Schicht 4. Fünf der zehn Harnesses, die wir in Yardlet angebunden haben (OpenCode, Antigravity CLI, Kimi Code, Grok Build und Hermes Agent), sprechen bereits ACP, während andere noch eigene Transporte nutzen (`app-server`, `stream-json`, MSP, RPC). Mit reiferem ACP sinkt der Adapter-Aufwand, um in Schicht 4 mehrere Harnesses zu unterstützen.
- **`AGENTS.md` und `SKILL.md`** sind keine Drahtprotokolle, erfüllen aber innerhalb von Schicht 3 eine ähnliche Rolle: Repo-Anweisungen und wiederverwendbare Skills lassen sich zwischen CLIs mitnehmen, ohne für jede neu geschrieben zu werden.

Je mehr sich diese schichtübergreifenden Standards setzen, desto leichter lässt sich jede einzelne Schicht austauschen, ohne den Rest anzutasten.

## Warum die Schichten in der Praxis verschwimmen und sich stören

Auf dem Diagramm wirkt der Stack aufgeräumt, doch echte Werkzeuge überschreiten diese Grenzen ständig. Genau diese Überlappung hält das Vokabular unscharf.

**Schicht 2 und Schicht 3 ziehen ständig aneinander.** Muster, die als Plugins oder Prompt-Workarounds in Schicht 3 beginnen (Memory-Dateien, Skill-Laden, Subagent-Delegation, Tool-Suche, Lifecycle-Hooks), wandern regelmäßig als eingebaute CLI-Funktionen in Schicht 2. Gleichzeitig überschreiben schwere Plugins aus Schicht 3 mit Hooks und injizierten Anweisungen die Standardschleife von Schicht 2 – sodass ein kleines CLI-Update ein Setup in Schicht 3 über Nacht zerlegen kann.

**Werkzeuge in Schicht 4 greifen oft tief in Schicht 2 und Schicht 3 hinein.** Um Sitzungszustände zu verfolgen, Benachrichtigungen auszulösen oder eigene Vorstellungen in den Ablauf zu packen, schreiben viele äußere Arbeitsumgebungen Hooks in `~/.claude/settings.json`, legen globale Skill-Dateien im Konfigurationsordner eines Harness ab oder ändern gemeinsame MCP-Konfigurationsdateien. Sobald eine App aus Schicht 4 deine Dateien aus Schicht 2 und Schicht 3 verändert, verhält sie sich wie ein Sub-Harness, kollidiert mit deinen eigenen Regeln und hinterlässt Rückstände, wenn du ein anderes Werkzeug ausprobierst.

## Wofür Schicht 4 eigentlich da ist (und wie das Yardlet geprägt hat)

In meiner eigenen privaten wie geschäftlichen Arbeit tausche ich Schicht 2 und Schicht 3 ständig aus und experimentiere damit. Verschiedene Aufgaben verlangen verschiedene Modelle und Harnesses, alte Versions-Workarounds fliegen raus, und Repo-Regeln entwickeln sich jede Woche weiter.

Weil die Schichten 1, 2 und 3 ständig in Bewegung bleiben, sollte Schicht 4 meiner Meinung nach niemanden in eine schwere, stark meinungsgeprägte ADE einsperren. Die Arbeitsweisen oberhalb von Schicht 2 gehen ohnehin weit auseinander: Manche Entwickler sind in `tmux` rundum zufrieden, andere bevorzugen ein paar kleine Einzelwerkzeuge, und weil Coding-Agents persönliche Software günstig machen, bauen sich viele ihr eigenes äußeres Setup.

Worauf es in Schicht 4 wirklich ankommt, ist eine **leichte, unaufdringliche Schicht, die dich die Schichten 1, 2 und 3 frei wechseln lässt und dir im Alltag echten Komfort drumherum bietet**. Praktisch heißt das: flüchtige, prozessbezogene Konfiguration und MCP-Server beim Start übergeben (`--mcp-config`, Thread-`config`, ACP-`mcpServers`), niemals in `~/.claude` oder `~/.codex` schreiben und Komfortfunktionen (strukturierte Freigabekarten, Quota-Routing über mehrere Konten, gemeinsame Diff-/Browser-/Simulator-Panels, mobiler Fernzugriff) sauber außerhalb der eigenen Dateien jeder CLI halten. Wenn dir nächsten Monat ein Terminal-Multiplexer oder ein anderes Werkzeug besser passt, sollten beim Entfernen von Schicht 4 deine Laufzeiten aus Schicht 2 und deine Regeln aus Schicht 3 völlig unberührt bleiben.

Genau dieses Prinzip hat [Yardlet](https://github.com/zzunkie/yardlet) geprägt – die quelloffene Workbench in Swift und AppKit, die ich für meine eigene tägliche Arbeit unter macOS gebaut habe (MIT-lizenziert, Überblick auf [yardlet.app](https://yardlet.app)). Ich gehe nicht davon aus, dass eine einzige ADE für alle passt. Ich habe sie so gebaut, dass sie leicht bleibt und den Schichten 1, 2 und 3 aus dem Weg geht – damit jeder, der Komfort auf Protokollebene möchte, ohne Adapter für sechs CLI-Transporte selbst zu schreiben, sofort loslegen und genauso sauber jederzeit wieder gehen kann.
