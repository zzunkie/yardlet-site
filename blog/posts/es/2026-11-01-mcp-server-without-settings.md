---
title: "Dar un servidor MCP a los agentes de programación sin tocar su configuración"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet pasa su servidor MCP a Codex, Claude Code y agentes ACP sesión por sesión: con un argumento de arranque en uno y un campo de petición en los demás, sin tocar su configuración."
---

Desarrollo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana. Los agentes reciben algunas herramientas de Yardlet: un panel de navegador que pueden controlar mientras miro, una vista de mis otras tareas y los conectores en los que inicié sesión una vez. Todo eso llega a través de un pequeño servidor MCP incluido en el paquete de la app, `yardlet-mcp`.

La forma habitual de darle un servidor MCP a un agente es registrarlo en su configuración: `claude mcp add` en Claude Code o una entrada `mcp_servers` en `config.toml` para Codex. Yardlet no hace eso. Pasa el servidor a cada sesión al arrancarla, usando el mecanismo que ofrezca ese agente para una sola sesión. Aquí explico por qué y qué admite cada uno.

## Por qué no usar el archivo de configuración

Al principio barajé ideas que habrían hecho que Yardlet interviniera más dentro del agente: un hook para gestionar aprobaciones o cifras de rendimiento enviadas en cada turno. Las descarté. Yardlet ejecuta la propia CLI de cada agente y cualquier ajuste de una sesión afecta solo a ese proceso, mediante un argumento o una variable de entorno. Quería que se cumplieran dos cosas:

- Todo lo que añade Yardlet se puede desactivar en sus ajustes, sin que los archivos propios del agente cambien en ningún caso.
- Si cierras Yardlet o lo tiras a la Papelera, los agentes, sus inicios de sesión y sus sesiones siguen exactamente igual que antes.

Registrar un servidor en la configuración del agente rompería el segundo punto. Todas las sesiones, dentro o fuera de Yardlet, arrancarían ese servidor. Con Yardlet cerrado, seguiría ofreciendo sus herramientas de navegador y devolviendo un error en cada llamada. Y si borras la app, la entrada se queda apuntando a un comando que ya no existe.

## Qué admite cada agente para una sola sesión

**Claude Code** acepta `--mcp-config <file>`. Yardlet escribe un archivo por sesión, con el servidor y el token de la sesión en su entorno:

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

También funcionaría pasar un argumento JSON, pero entonces el token aparecería en la lista de procesos. Por eso el archivo se guarda en una carpeta que solo el usuario puede abrir, dentro del directorio temporal de esa ejecución de Yardlet. Se borra al cerrar Yardlet; si la app se cierra de golpe, el archivo queda ahí y la siguiente ejecución lo limpia. El argumento va al final porque admite varios valores; así nada de lo que venga después se interpreta como uno de ellos. No paso `--strict-mcp-config`, que descartaría los servidores que hayas registrado por tu cuenta. Se cargan junto al de Yardlet, con una excepción: cuando un conector de Yardlet apunta a la misma dirección que uno de los servidores de Claude, ese servidor se desactiva para ese proceso con `--settings`, para no ofrecerle el mismo servicio dos veces al agente. Eso también va como argumento de arranque.

**Codex** funciona como un App Server, y `thread/start`, `thread/resume` y `thread/fork` aceptan un objeto `config` para ese hilo:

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

Codex lo superpone a la configuración del usuario. Lo comprobé con un servidor propio en el `config.toml` de un directorio personal temporal: `mcpServerStatus/list` mostró ambos conectados. El tiempo de espera está ahí porque una llamada del navegador puede tardar en cargar una página más que el límite predeterminado de Codex.

**Los agentes ACP** (OpenCode, Kimi Code, Grok Build, Hermes) aceptan `mcpServers` en `session/new` y `session/load`. El protocolo obliga a que admitan servidores stdio. OpenCode, en un directorio personal temporal, arrancó el servidor desde ese campo y le pidió la lista de herramientas.

**Cursor Agent, Antigravity CLI, Pi y Muse Code** no ofrecen esa opción. Las interfaces con las que Yardlet los ejecuta no incluyen ningún campo para pasar servidores MCP por sesión; todo lo que cargan sale de su configuración. Sus tareas en Yardlet funcionan sin esas herramientas, y prefiero dejarlas así antes que tocar la configuración de los agentes.

## Antigravity lo cargó y se lo apuntó

Antigravity casi funcionó. Su CLI carga `.agents/mcp_config.json` desde cualquier carpeta pasada con `--add-dir`, así que Yardlet podía pasar una carpeta propia y el servidor se cargaba. Luego miré qué guarda la CLI en disco: registra la carpeta en el campo `workspace_uris` de la conversación y, si luego la retomas en una terminal, vuelve a incluir la carpeta e intenta arrancar otra vez el servidor de Yardlet. Lo revertí ese mismo día, antes de que saliera en ninguna versión.

Desde entonces, la pregunta que me hago no es si el servidor carga, sino qué deja escrito el agente sobre él. En los tres casos anteriores, el servidor no aparece en ninguno de sus archivos. Sus transcripciones conservan las llamadas que el agente hizo a las herramientas, igual que cualquier otra llamada; una sesión retomada fuera de Yardlet simplemente deja de tener esas herramientas.

## Mantener el token ligado a su sesión

El servidor en sí hace poco. Pide a la app en ejecución la lista de herramientas de la tarea y reenvía cada llamada por un socket local; la app controla el navegador y los conectores. Cada sesión recibe un token aleatorio de 256 bits en el entorno del servidor. La app ejecuta una llamada solo si coinciden el token, el ID de la tarea y el origen de la conexión: el proceso conectado debe ejecutarse bajo el agente que Yardlet lanzó para esa tarea (el proceso de Claude Code de esa tarea, uno de los Codex App Server que inició Yardlet, o el propio Yardlet en el caso de un agente ACP). Otro proceso del mismo usuario podría leer el token de las variables de entorno, pero no podría usarlo desde fuera. Las aprobaciones se quedan en el agente, en la tarjeta de permisos de Claude o en la política de aprobación de Codex; Yardlet no vuelve a preguntar.

## Qué queda cuando borras la app

Nada en la configuración de los agentes. Los archivos propios de Yardlet figuran en el README: `~/.yardlet` (tareas, borradores), `~/Library/Application Support/Yardlet` (perfiles del navegador), sus registros y cachés, y los elementos del Llavero llamados Yardlet para los conectores. Si activaste la opción para mantener las tareas en marcha con la tapa cerrada, desactívala antes de borrar la app, porque macOS conserva el elemento en segundo plano aunque la elimines.
