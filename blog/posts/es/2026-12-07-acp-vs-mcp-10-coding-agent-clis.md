---
title: "ACP frente a MCP y protocolos nativos: cómo se comunican 10 CLI de agentes de programación con editores y apps de escritorio"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, protocolo CLI agente de programación, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, inyección MCP por sesión, Yardlet"
description: "La mayoría de las explicaciones se quedan en 'MCP es para herramientas, ACP es para editores'. Auditar 10 CLI de agentes de programación en producción muestra cuatro familias de protocolos, dónde divergen las implementaciones de ACP en inyección MCP y permisos, y cómo adjuntar herramientas sin editar la configuración del usuario."
---

La mayoría de las explicaciones que comparan **ACP (Agent Client Protocol)** y **MCP (Model Context Protocol)** se detienen en un esquema limpio: MCP conecta un agente con herramientas y datos, mientras que ACP conecta un editor de código o una app de escritorio con el propio agente.

Esa separación funciona sobre el papel. En cuanto integras diez CLI de agentes de programación dentro de una sola app nativa de escritorio sin modificar los archivos de configuración de cada una, la realidad de los protocolos resulta más irregular. Solo seis de las diez hablan ACP; las dos CLI más usadas (**Claude Code** y **Codex**) emplean sus propios protocolos JSON. Incluso entre las seis implementaciones de ACP, la inyección de MCP por sesión, la carga diferida de herramientas, los permisos y las actualizaciones de plan se comportan de formas tan distintas que rompen un cliente ingenuo.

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

## Por qué los protocolos estructurados sustituyeron al scraping de terminal

Los primeros espacios de trabajo multiagente lanzaban cada CLI dentro de un pseudoterminal (PTY) y analizaban la salida ANSI de pantalla. Envolver un PTY permite prototipar rápido, pero se rompe en cuanto la app anfitriona intenta renderizar vistas de diff nativas, tarjetas de aprobación estructuradas, uso de tokens por turno o el avance de una lista de tareas. Cada CLI rediseña con frecuencia su interfaz de terminal, y un flujo PTY no puede separar con limpieza argumentos de herramientas, opciones de permiso y texto del asistente.

Los protocolos estructurados sobre stdio resuelven ese contrato. La app anfitriona lanza el binario de la CLI que el usuario ya tiene instalado con un flag legible por máquina, intercambia tramas JSON por `stdin` y `stdout`, y reserva `stderr` para diagnósticos. El agente conserva su propio inicio de sesión, su bucle de modelo y su almacenamiento local de sesiones, mientras que el host recibe eventos tipados para fragmentos de texto, llamadas a herramientas, solicitudes de permiso y pasos del plan.

## Cómo se comunican en la práctica 10 CLI de agentes de programación con un host

Al inspeccionar binarios instalados, código fuente y adaptadores en producción en 10 CLI de agentes de programación (a principios de diciembre de 2026, mientras desarrollábamos [Yardlet](https://github.com/zzunkie/yardlet)), aparecen cuatro familias de protocolos distintas en lugar de un único estándar universal:

| CLI (verificado dic. 2026) | Comando de lanzamiento | Protocolo de transporte | Ruta MCP por sesión (sin editar configuración) | Instrucciones de sistema por sesión | Evento de plan / lista de tareas |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | JSON-RPC propio (`app-server`) | `config` del hilo (`mcp_servers`) en `thread/start`, `resume`, `fork` | Campo de instrucciones del hilo | `tools.update_plan` (desactivado por defecto desde `0.152.0`) |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | NDJSON propio (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | Llamadas nativas a la herramienta `TaskCreate` |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `mcpServers` en `session/new` y `session/load` (`stdio`, `http`) | Ninguna sin escribir archivos | Notificación `plan` estándar de ACP |
| **Antigravity CLI** (`1.5.25`) | `agy acp` (desde `1.4.11+`) | ACP (JSON-RPC / stdio) | `mcpServers` en `session/new` y `session/load` | `systemPrompt.append` | Llamadas a la herramienta `update_steps` (no `plan` de ACP) |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | `mcpServers` efímero en `session/new` (`session/fork` los ignora) | Ninguna sin escribir archivos | Notificación `plan` estándar de ACP |
| **Grok Build** (`1.0.104`) | `grok agent stdio` (también `serve` / `headless` / `leader`) | ACP (JSON-RPC / stdio) | `mcpServers` en `session/new` y `session/load`; `--plugin-dir` por proceso | `_meta.rules` (ACP) / `--rules` | Notificación `plan` estándar de ACP |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `mcpServers` en `session/new`, `load` y `resume` (aislados por sesión) | Ninguna sin escribir archivos | Notificación `plan` estándar de ACP |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `mcpServers` en `session/new` y `session/load` | Ninguna sin escribir archivos | Notificación `plan` estándar de ACP |
| **Pi** (`1.6.1`) | `pi --mode rpc` | JSON-RPC propio (`--mode rpc`) | `pi -e <private.cjs>` que invoca `pi.registerMcpServer()` | `--append-system-prompt` | Eventos de extensión / herramientas |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json` (más el subcomando oculto `agent acp`) | NDJSON propio (`stream-json`) + subcomando ACP oculto | Ninguna en modo `--print` (`agent acp` acepta `mcpServers`) | Ninguna en modo `--print` | Eventos de flujo de herramientas |

De esa tabla llaman la atención dos hechos de inmediato. Primero, **JSON-RPC sobre stdio ganó la capa de transporte**, incluso allí donde los esquemas difieren. Segundo, **las instrucciones de sistema por sesión siguen siendo poco frecuentes**: solo cinco de las diez CLI permiten que un host pase instrucciones temporales para una sesión sin escribir archivos en el repositorio ni en el directorio personal del usuario.

## Dónde divergen en la práctica las implementaciones de ACP

ACP define un ciclo de vida principal muy limpio (`initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel` y `session/request_permission`) y exige servidores MCP sobre stdio en `mcpServers`. Al ejecutar seis CLI con ACP lado a lado aparecen cinco brechas concretas de las que la especificación por sí sola no advierte.

### 1. OpenCode limita los servidores MCP de ACP por carpeta, no por sesión

ACP pasa `mcpServers` dentro de `session/new`, lo que da a entender aislamiento por sesión. En OpenCode `2.4.1`, `sessions.ts` registra esos servidores con `mcp.add({ server, location: { directory: cwd }, config })` y guarda los overrides en un mapa por directorio indexado por el nombre del servidor (`overrides.set(name, config)`).

Si un host de escritorio mantiene un único proceso `opencode acp` compartido para dos tareas dentro del mismo repositorio, el `session/new` de la segunda tarea sobrescribe en silencio la configuración MCP `yardlet` y el token de la primera. Como OpenCode también comparte las listas de herramientas por directorio, cambiar el nombre del servidor en cada tarea sigue dejando visibles las herramientas entre sesiones hermanas. La única solución fiable del lado del host es lanzar un proceso `opencode acp` independiente por cada tarea concurrente en el mismo espacio de trabajo. También conviene vigilar los tipos de transporte: el servicio ACP de OpenCode acepta `stdio` y `http`, y rechaza la solicitud completa si incluye una entrada `sse`.

### 2. Antigravity ACP omite la carga diferida de MCP y aplica un presupuesto compartido de 20k tokens

Antigravity CLI (`1.5.17`) admite carga diferida de MCP (`call_mcp_tool`) para los servidores declarados en `~/.gemini/config/mcp_config.json`. Cuando un servidor llega mediante `session/new` de ACP, la carga diferida no se activa y todos los esquemas de herramientas se cargan de golpe en el primer turno.

Al mismo tiempo, la CLI aplica un `customization-token-budget` compartido (20,000 tokens por defecto) entre skills, workflows, subagentes y todos los servidores MCP combinados. Cuando el total de declaraciones supera ese presupuesto, su rutina de truncado descarta primero los elementos más grandes. Añadir unos cientos de bytes a las descripciones de herramientas hizo que nuestra superficie de 52 herramientas rebasara el margen restante y descartara en silencio las 12 herramientas más grandes (`create_task`, `spawn_task`, `run_agent`, `browser_snapshot` y otras ocho) sin ningún error visible para el usuario. Agrupar las herramientas principales en un gateway de 5 herramientas (alrededor de 1.2k tokens) eliminó ese corte sin tocar `~/.gemini/config/mcp_config.json`.

### 3. Kimi Code descarta `mcpServers` en `session/fork` y carga todos los esquemas de golpe

Kimi Code (`0.36.0`) implementa `mcpServers` en ACP de forma limpia como servidores efímeros por sesión que nunca se escriben en disco. Justo al lado hay dos trampas: `session/fork` ignora por completo `mcpServers` (por lo que las sesiones bifurcadas pierden las herramientas inyectadas por el host salvo que se vuelvan a adjuntar por otra vía), y la carga diferida de herramientas (`tool-select`) viene desactivada por defecto detrás de un flag experimental. Enviar de 50 a 60 herramientas MCP planas a Kimi añade entre 12k y 16k tokens en cada solicitud.

### 4. Los turnos en segundo plano y los permisos Bypass rompen el supuesto de un solo proceso ACP

En `agy acp`, `session/request_permission` solo se emite en streaming mientras hay una solicitud `session/prompt` activa, y los turnos autónomos disparados entre mensajes del usuario (como reactivaciones de tareas en segundo plano o respuestas de subagentes) no llegan por ACP en absoluto. Para mantener viva la línea temporal, nuestro adaptador sigue el almacenamiento local de conversaciones de Antigravity entre prompts. Del mismo modo, ejecutar una sesión con permisos Bypass mientras otra pide confirmación requiere carriles de procesos ACP separados (`agy acp` frente a `agy acp --dangerously-skip-permissions`), ya que la política de permisos queda definida al lanzar el proceso.

### 5. ACP todavía no tiene un campo para espacios de trabajo multirraíz

El trabajo habitual en monorrepositorios o entre varios repositorios suele adjuntar dos o tres carpetas a una misma tarea. Claude Code, Cursor CLI (`agent`) y el nivel superior de Grok Build admiten `--add-dir`, y Codex acepta varias raíces. En cambio, `session/new` de ACP sigue aceptando una sola ruta `cwd` sin un campo estándar para raíces adicionales, así que una tarea multirraíz sobre ACP debe recurrir a referencias explícitas de ruta o a instrucciones enviadas desde el host.

## Adjuntar herramientas MCP sin editar la configuración del usuario

Un atajo frecuente en los wrappers de escritorio consiste en escribir su propia entrada de servidor MCP en `~/.claude.json`, `~/.codex/config.toml` o `~/.cursor/mcp.json`. Ese enfoque falla enseguida: altera la CLI independiente del usuario fuera de la app, deja configuración obsoleta si la app se desinstala y comparte un único token estático entre todas las tareas.

Entre las diez CLI, cuatro patrones de inyección sin mutación funcionan de forma limpia por sesión.

### Claude Code (`--mcp-config <file>`)

Escribe la entrada del servidor stdio y el token de la tarea en un archivo JSON temporal accesible solo por el usuario (`0600`) en lugar de pasar JSON en bruto por la línea de comandos, lo que expondría el token en `ps`. Combínalo con `--settings` (`deniedMcpServers`) cuando un conector del host reemplaza un servidor MCP remoto duplicado únicamente para ese proceso.

### Codex (`config` por hilo)

Pasa `mcp_servers` dentro de `thread/start`, `thread/resume` y `thread/fork`, junto con `tool_timeout_sec` (el tiempo de espera por defecto de Codex resulta demasiado corto para acciones lentas de navegador o esperas entre tareas). Hay un matiz en Codex `0.174.0`: el campo `config` del hilo sobrescribe `~/.codex/config.toml`. Cuando volvimos a activar `tools.update_plan.enabled = true` (que Codex desactivó por defecto en `0.152.0`), tuvimos que leer primero `~/.codex/config.toml` para fijarlo solo cuando el usuario no haya escrito explícitamente `enabled = false`.

### ACP (`mcpServers` en `session/new` y `session/load`)

Pasa el descriptor stdio directamente en los parámetros JSON-RPC y mantén el token en variables de entorno del proceso sin escribir ningún archivo en disco.

### Pi (`pi -e <file.cjs>`)

El modo RPC de Pi no tiene parámetro `mcpServers`, así que el host genera una pequeña extensión temporal que llama a `pi.registerMcpServer(name, config)`. Conviene asegurarse de que el archivo termine en `.cjs` (CommonJS). Cuando probamos extensiones como módulos ES, el cargador `jiti` de Pi escribió copias transpiladas con el token de la tarea en la caché compartida `$TMPDIR/jiti`; CommonJS carga directamente sin dejar copias en caché.

Cursor CLI (`agent`, antes `cursor-agent`, `2026.11.22`) sigue siendo la excepción en modo `--print --output-format stream-json`: no ofrece ningún flag MCP por sesión y su ruta `--plugin-dir` queda bloqueada por un evaluador que deniega siempre en modo print. Admitir herramientas por sesión ahí exige cambiar a `agent acp` (omitido en la sección `Commands:` de `agent --help`, aunque `agent acp --help` confirma que inicia un servidor ACP), que aun así escribe archivos JSON con esquemas de herramientas bajo `~/.cursor/projects/`.

## Aprobaciones y planes: las dos capas que se filtran entre protocolos

Incluso cuando el transporte y la inyección MCP funcionan, dos funciones de experiencia de usuario dejan ver de inmediato las costuras entre protocolos.

### Aprobaciones

En Claude Code (`--permission-prompt-tool stdio`), la CLI emite solicitudes de control `can_use_tool` por `stream-json`. En Codex, `app-server` envía solicitudes de aprobación tipadas por JSON-RPC (`command`, `fileChange`, `mcpToolCall`). En ACP, el agente envía `session/request_permission` con identificadores de opción elegidos por cada proveedor. El problema surge al introducir una herramienta MCP wrapper (como un ejecutor de scripts de Code Mode o un gateway de llamada única): la CLI solo ve el nombre del wrapper externo, así que conceder un permiso de sesión sobre ese wrapper omite en silencio las aprobaciones de escritura en las llamadas internas. El host debe aprobar de forma automática el wrapper externo en el borde de la CLI y aplicar la aprobación por llamada interna dentro de su propio broker MCP.

### Listas de tareas y planes

Una app anfitriona que muestre un panel de lista de tareas en vivo tiene que traducir cuatro dialectos distintos: la notificación `plan` estándar de ACP (OpenCode, Kimi, Grok, Hermes, Kiro), las llamadas a `update_steps` de Antigravity, `tools.update_plan` de Codex (opcional desde `0.152.0`) y `TaskCreate` integrado en Claude Code. Como comprobamos tras lanzar nuestro panel de tareas, la fontanería del protocolo por sí sola no basta: a lo largo de 469 sesiones largas de Claude Code durante cinco días, `TaskCreate` se disparó **0 veces** mientras que `ToolSearch` se disparó **745 veces** porque 56 herramientas MCP planas del host desplazaron a las herramientas integradas de Claude Code dentro de la lista diferida. Reducir nuestra superficie MCP de entre 52 y 60 herramientas a 5 (`spawn_task`, `show_widget`, `search_yardlet_tools`, `call_yardlet_tool`, `run_yardlet_script`) devolvió el descubrimiento de herramientas integradas en Claude Code y liberó a la vez el presupuesto inmediato de tokens de Antigravity.

## Lista práctica si estás desarrollando un host o una CLI

Si estás desarrollando una **CLI de agente de programación**:
- Publica ACP sobre stdio (`<cli> acp`), admite `session/load` y `session/fork` con `mcpServers`, y aísla `mcpServers` por **ID de sesión**, no por directorio de trabajo.
- Aplica la misma carga diferida de MCP a los servidores recibidos en `session/new` de ACP que a los declarados en archivos de configuración.
- Admite un campo temporal de instrucciones de sistema por sesión y varias raíces de espacio de trabajo para que las apps anfitrionas nunca tengan que editar el `AGENTS.md` ni los archivos de configuración del usuario.

Si estás desarrollando un **plugin de editor o un host de escritorio**:
- Mantén un contrato interno reducido en tu app anfitriona (en [Yardlet](https://github.com/zzunkie/yardlet) documentamos el nuestro como [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)) para que la interfaz nunca quede acoplada a las peculiaridades de ACP, `stream-json` ni `app-server`.
- No escribas servidores MCP del host en configuraciones globales de la CLI cuando exista una ruta por sesión, y mantén bajo (de un solo dígito) el número de herramientas MCP inyectadas para no desplazar las herramientas integradas del agente ni disparar presupuestos ocultos de tokens en carga inmediata.
- Coloca las aprobaciones de escritura dentro de tu broker MCP siempre que un wrapper o gateway delegue varias acciones internas.
