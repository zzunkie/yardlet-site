---
title: "Coding-Agents einen MCP-Server geben, ohne in ihre Einstellungen zu schreiben"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet übergibt Codex, Claude Code und ACP-Agents seinen MCP-Server jeweils nur für eine Sitzung: als Startargument bei einem, als Request-Feld bei den anderen. In ihre Einstellungen wird nichts geschrieben."
---

Ich entwickle [Yardlet](https://github.com/zzunkie/yardlet), eine kostenlose, quelloffene Mac-App, die Coding-Agents wie Codex und Claude Code in einem Fenster ausführt. Die Agents bekommen darüber einige Werkzeuge: ein Browser-Panel, das sie steuern können, während ich zuschaue, Einblick in meine übrigen Aufgaben und die Konnektoren, bei denen ich mich einmal angemeldet habe. All das läuft über einen kleinen MCP-Server im App-Bundle: `yardlet-mcp`.

Üblicherweise gibt man einem Agent einen MCP-Server, indem man ihn in den Einstellungen des Agents einträgt: `claude mcp add` bei Claude Code, ein `mcp_servers`-Eintrag in `config.toml` bei Codex. Yardlet macht das nicht. Es übergibt den Server beim Start an jede einzelne Sitzung – über genau den Weg, den der jeweilige Agent pro Sitzung akzeptiert. In diesem Beitrag geht es um das Warum und darum, was welcher Agent unterstützt.

## Warum nicht die Einstellungsdatei

Am Anfang habe ich über Dinge nachgedacht, die Yardlet tiefer mit dem Agent verzahnt hätten: ein Hook für Freigaben, Performance-Zahlen bei jedem Zug. Ich habe sie verworfen. Yardlet startet die eigene CLI jedes Agents, und alles, was es für eine Sitzung anpasst, gilt nur für diesen einen Prozess – per Argument oder Umgebungsvariable. Zwei Dinge sollten immer gelten:

- Alles, was Yardlet hinzufügt, lässt sich in den Yardlet-Einstellungen abschalten, ohne dass sich die eigenen Dateien des Agents jemals ändern.
- Wenn du Yardlet beendest oder in den Papierkorb ziehst, sind die Agents, ihre Logins und ihre Sitzungen genau so wie vorher.

Ein Eintrag in den Einstellungen des Agents würde die zweite Regel brechen. Jede Sitzung – ob in Yardlet oder nicht – würde den Server starten. Bei geschlossenem Yardlet listete er trotzdem seine Browser-Tools auf und beantwortete jeden Aufruf mit einem Fehler. Nach dem Löschen der App bliebe der Eintrag zurück und zeigte auf einen Befehl, den es nicht mehr gibt.

## Was jeder Agent für eine einzelne Sitzung akzeptiert

**Claude Code** akzeptiert `--mcp-config <file>`. Yardlet schreibt pro Sitzung eine Datei mit dem Server und dem Sitzungs-Token in dessen Umgebung:

```json claude-<session>.json
{
  "mcpServers": {
    "yardlet": {
      "type": "stdio",
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      }
    }
  }
}
```

Ein JSON-Argument ginge zwar auch, dann stünde der Token aber in der Prozessliste. Stattdessen liegt die Datei in einem Ordner, den nur der aktuelle Benutzer öffnen kann, unterhalb des temporären Verzeichnisses dieses Yardlet-Laufs. Beim Beenden von Yardlet verschwindet sie; nach einem Absturz räumt sie der nächste Start weg. Das Argument steht ganz am Ende, weil es mehrere Werte entgegennimmt, damit nichts Dahinterliegendes als weiterer Wert interpretiert wird. Ich übergebe kein `--strict-mcp-config`, denn das würde deine selbst registrierten Server verwerfen. Sie laden neben dem von Yardlet – mit einer Ausnahme: Ist ein Yardlet-Konnektor unter derselben Adresse verbunden wie einer deiner Claude-Server, wird dieser Server für diesen Prozess über `--settings` gesperrt, damit dem Agent derselbe Dienst nicht doppelt angeboten wird. Auch das ist ein reines Startargument.

**Codex** läuft als App-Server, und `thread/start`, `thread/resume` sowie `thread/fork` nehmen ein `config`-Objekt für genau diesen Thread entgegen:

```json config in thread/start
{
  "mcp_servers": {
    "yardlet": {
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      },
      "tool_timeout_sec": 1800
    }
  }
}
```

Codex legt diese Konfiguration über die Benutzereinstellungen. Ich habe das mit einem eigenen Server in der `config.toml` eines temporären Home-Verzeichnisses getestet: `mcpServerStatus/list` zeigte beide als verbunden an. Das Timeout ist nötig, weil ein Browser-Aufruf auf das Laden einer Seite warten kann – länger als der Standardwert von Codex.

**ACP-Agents** (OpenCode, Kimi Code, Grok Build, Hermes) akzeptieren `mcpServers` in `session/new` und `session/load`. Laut Protokoll sind stdio-Server für sie verpflichtend. In einem temporären Home-Verzeichnis startete OpenCode den Server aus diesem Feld und fragte die Tool-Liste ab.

**Cursor Agent, Antigravity CLI, Pi und Muse Code** bieten keinen solchen Weg. Die Schnittstellen, über die Yardlet sie anspricht, kennen kein Feld für sitzungsbezogene MCP-Server; was sie laden, stammt aus ihrer Konfiguration. Ihre Aufgaben laufen in Yardlet daher ohne diese Tools. Mir ist lieber, dass diese Aufgaben ohne die Tools auskommen, als dass ich in die Einstellungen der Agents schreibe.

## Antigravity hat ihn geladen – und sich eine Notiz gemacht

Bei Antigravity hätte es fast funktioniert. Seine CLI lädt `.agents/mcp_config.json` aus jedem Ordner, der per `--add-dir` übergeben wird – Yardlet konnte also einen eigenen Ordner mitgeben, und der Server lud. Dann sah ich nach, was die CLI dabei abspeichert. Sie schreibt den Ordner in die `workspace_uris` der Unterhaltung, und wenn du diese Unterhaltung später im Terminal fortsetzt, holt sie den Ordner zurück und versucht erneut, den Server zu laden. Eine außerhalb von Yardlet fortgesetzte Sitzung ließ die CLI also weiter nach dem Yardlet-Server suchen. Ich habe das noch am selben Tag zurückgerollt, bevor es in ein Release gelangte.

Seitdem lautet meine Frage nicht mehr, ob der Server lädt, sondern was der Agent sich darüber merkt. Bei den drei genannten taucht der Server in keiner ihrer Dateien auf. Ihre Transkripte halten die Tool-Aufrufe des Agents fest, wie jeden anderen Tool-Aufruf auch; eine außerhalb von Yardlet fortgesetzte Sitzung hat die Tools dann schlicht nicht mehr.

## Den Token an seine Sitzung binden

Der Server selbst tut wenig. Er fragt bei der laufenden App die Tool-Liste der Aufgabe ab und leitet jeden Aufruf über einen lokalen Socket weiter; die App steuert den Browser und die Konnektoren. Jede Sitzung bekommt einen zufälligen 256-Bit-Token in der Umgebung des Servers. Die App führt einen Aufruf nur aus, wenn Token und Task-ID übereinstimmen und der verbundene Prozess unter dem Agent läuft, den Yardlet dafür gestartet hat: dem Claude-Code-Prozess dieser Aufgabe, einem der von Yardlet gestarteten Codex-App-Server oder Yardlet selbst bei einem ACP-Agent. Ein anderer Prozess desselben Benutzers könnte den Token aus der Umgebung auslesen, ihn aber nicht von anderswo aus verwenden. Freigaben bleiben beim Agent – Claudes Berechtigungskarte oder die Freigaberichtlinie von Codex; Yardlet fragt kein zweites Mal.

## Was beim Entfernen zurückbleibt

In den Einstellungen der Agents nichts. Die eigenen Daten von Yardlet stehen in der README: `~/.yardlet` (Aufgaben, Entwürfe), `~/Library/Application Support/Yardlet` (Browser-Profile), Logs und Caches sowie die Schlüsselbund-Einträge mit Namen Yardlet für die Konnektoren. Falls du die Option aktiviert hast, Aufgaben bei geschlossenem Display weiterlaufen zu lassen, schalte sie vor dem Löschen der App aus. macOS behält das Hintergrundobjekt sonst auch nach dem Entfernen der App.
