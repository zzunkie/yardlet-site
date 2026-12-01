---
title: "Dar un servidor MCP a los agentes de programación sin escribir en su configuración"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet entrega su servidor MCP a Codex, Claude Code y agentes ACP sesión por sesión: un argumento de arranque en uno y un campo de petición en los demás. No escribe nada en su configuración."
---

Creo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana. Los agentes reciben algunas herramientas de Yardlet: un panel de navegador que pueden controlar mientras observo, una vista de mis otras tareas y los conectores en los que inicié sesión una vez. Todo eso llega a través de un pequeño servidor MCP incluido en el paquete de la app, `yardlet-mcp`.

La forma habitual de darle un servidor MCP a un agente es registrarlo en su configuración: `claude mcp add` en Claude Code o una entrada `mcp_servers` en `config.toml` para Codex. Yardlet no hace eso. Pasa el servidor a cada sesión al arrancarla, mediante lo que acepte ese agente para una sola sesión. Esta entrada explica por qué y qué acepta cada agente.

## Por qué no usar el archivo de configuración

Al principio consideré ideas que habrían hecho que Yardlet pesara más dentro del agente: un hook que gestionara aprobaciones, cifras de rendimiento enviadas en cada turno. Las descarté. Yardlet ejecuta la propia CLI de cada agente y lo que cambia para una sesión lo cambia solo en ese proceso, con un argumento o una variable de entorno. Quería que se cumplieran dos cosas:

- Lo que añade Yardlet puedes desactivarlo en sus ajustes, y los archivos propios del agente no cambian en ningún caso.
- Si cierras Yardlet o lo arrastras a la Papelera, los agentes, sus inicios de sesión y sus sesiones siguen exactamente igual que antes.

Un servidor en la configuración del agente rompería el segundo punto. Cada sesión, dentro o fuera de Yardlet, arrancaría el servidor. Con Yardlet cerrado, seguiría listando sus herramientas de navegador y respondiendo con error a cada llamada. Si eliminas la app, la entrada se queda apuntando a un comando que ya no existe.

## Qué acepta cada agente para una sola sesión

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

También funcionaría pasar un argumento JSON, pero entonces el token aparecería en la lista de procesos. Por eso el archivo vive en una carpeta que solo el usuario puede abrir, dentro del directorio temporal de esa ejecución de Yardlet. Se borra al cerrar Yardlet; si una ejecución se cierra de golpe lo deja, y la siguiente ejecución lo limpia. El argumento va al final, porque acepta varios valores, así que nada de lo que viene después se interpreta como uno de ellos. No paso `--strict-mcp-config`, que descartaría los servidores que registraste tú mismo. Se cargan junto al de Yardlet, con una excepción: cuando un conector de Yardlet está conectado a la misma dirección que uno de tus servidores de Claude, ese servidor se deshabilita para este proceso con `--settings`, para que al agente no se le ofrezca el mismo servicio dos veces. Eso también va como argumento de arranque.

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

Codex lo combina sobre la configuración del usuario. Lo comprobé con un servidor propio en el `config.toml` de un directorio personal temporal: `mcpServerStatus/list` mostró ambos conectados. El tiempo de espera está ahí porque una llamada del navegador puede esperar a que cargue una página más tiempo que el límite predeterminado de Codex.

**Los agentes ACP** (OpenCode, Kimi Code, Grok Build, Hermes) aceptan `mcpServers` en `session/new` y `session/load`. El protocolo hace obligatorios los servidores stdio para ellos. OpenCode, en un directorio personal temporal, arrancó el servidor desde ese campo y le pidió la lista de herramientas.

**Cursor Agent, Antigravity CLI, Pi y Muse Code** no tienen esa opción. Las interfaces mediante las que Yardlet los ejecuta no tienen un campo para los servidores MCP de una sesión; lo que cargan viene de su configuración. Sus tareas en Yardlet se ejecutan sin esas herramientas. Prefiero dejar esas tareas sin las herramientas antes que escribir en la configuración de los agentes.

## Antigravity lo cargó y guardó una nota

Antigravity casi funcionó. Su CLI carga `.agents/mcp_config.json` desde cualquier carpeta pasada con `--add-dir`, así que Yardlet podía pasar una carpeta propia y el servidor se cargaba. Luego miré qué guarda la CLI en disco. Registra la carpeta en el campo `workspace_uris` de la conversación y, cuando continúas esa conversación en una terminal, vuelve a traer la carpeta e intenta cargar el servidor otra vez. Una conversación continuada fuera de Yardlet seguía haciendo que la CLI intentara cargar el servidor de Yardlet. Lo revertí el mismo día, antes de que llegara a un lanzamiento.

Desde entonces, la pregunta que hago no es si el servidor carga, sino qué escribe el agente sobre él. En los tres casos anteriores, el servidor no aparece en ninguno de sus archivos. Sus transcripciones conservan las llamadas que el agente hizo a las herramientas, igual que cualquier otra llamada; una sesión retomada fuera de Yardlet simplemente deja de tener esas herramientas.

## Mantener el token ligado a su sesión

El servidor en sí hace poco. Pide a la app en ejecución la lista de herramientas de la tarea y reenvía cada llamada por un socket local; la app controla el navegador y los conectores. Cada sesión recibe un token aleatorio de 256 bits en el entorno del servidor. La app ejecuta una llamada solo cuando coinciden el token y el ID de la tarea y el proceso que se conectó corre bajo el agente que Yardlet ejecuta para esa tarea: el proceso de Claude Code de esa tarea, uno de los Codex App Server que inició Yardlet, o el propio Yardlet en el caso de un agente ACP. Otro proceso del mismo usuario podría leer el token del entorno, pero no llamar con él desde otro sitio. Las aprobaciones se quedan en el agente, en la tarjeta de permisos de Claude o en la política de aprobación de Codex; Yardlet no vuelve a preguntar.

## Qué queda cuando lo eliminas

Nada en la configuración de los agentes. Los archivos propios de Yardlet están listados en el README: `~/.yardlet` (tareas, borradores), `~/Library/Application Support/Yardlet` (perfiles del navegador), sus registros y cachés, y los elementos del Llavero llamados Yardlet para los conectores. Si activaste la opción para mantener las tareas en marcha con la tapa cerrada, desactívala antes de eliminar la app. macOS mantiene el elemento en segundo plano de la app incluso después de borrarla.
