---
title: "¿Qué es \"Code Mode\"? Llamadas directas a herramientas frente a scripts en sandbox en 10 CLIs de agentes de programación"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
keywords: "qué es code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, llamadas directas a herramientas, direct tool calling, CLI de agentes de programación, ToolSearch, Codex, OpenCode, eficiencia de tokens, Yardlet"
description: "Anthropic añadió un Code Mode experimental a Claude Code (v2.1.323), mientras que Codex, OpenCode y Pi ya lo traen por defecto. Qué es realmente Code Mode, cómo gestionan las herramientas MCP 10 CLIs de agentes de programación y qué midieron 4,459 ejecuciones en producción en Yardlet."
---

A mediados de noviembre, Anthropic añadió un **Code Mode** experimental a Claude Code (`v2.1.323`, detrás de `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`), que permite al modelo escribir JavaScript para ejecutar varias llamadas a herramientas de una sola vez en lugar de invocarlas turno a turno. Codex, OpenCode y Pi ya incluyen sus propias versiones activadas por defecto.

Entonces, ¿qué *es* realmente Code Mode? Cuando un agente de programación habla con herramientas externas mediante MCP (navegadores, correo electrónico, Slack, gestores de incidencias, bases de datos), ahora existen dos formas fundamentalmente distintas de invocar esas herramientas y leer sus resultados: **Direct Tool Calling** (llamada directa a herramientas) y **Code Mode**.

Ambos patrones suelen debatirse en torno al mismo problema de portada: cientos de esquemas de herramientas saturando la ventana de contexto en el primer turno. Sin embargo, analizar cómo cargan hoy las herramientas MCP 10 CLIs de agentes de programación, y medir 4,459 ejecuciones de scripts en sandbox en producción, muestra otra realidad. La mayoría de los CLIs modernos ya han resuelto la sobrecarga de esquemas en el primer turno. La verdadera diferencia entre ambos patrones está en **dónde viven los resultados intermedios de las herramientas y cómo viajan por la ventana de contexto las lecturas de varios pasos**.

```diagram tool-calling-modes
Direct Tool Calling (una llamada por turno, el resultado en bruto entra en el contexto del LLM)
  Modelo -> callTool(A) -> [12 KB en bruto al contexto] -> Modelo -> callTool(B) -> [resultado en bruto al contexto] -> Respuesta

Code Mode (varias llamadas dentro del sandbox, un resultado destilado entra en el contexto del LLM)
  Modelo -> run_script(JS) -> [Sandbox: callTool(A) -> filtrar -> callTool(B) -> destilar] -> [650 B de JSON al contexto] -> Respuesta
```

## Direct Tool Calling frente a Code Mode de un vistazo

| Dimensión | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **Bucle de ejecución** | El modelo emite una llamada estructurada por turno; el host la ejecuta y devuelve el resultado en bruto al contexto | El modelo escribe un script breve; el sandbox encadena llamadas `callTool()` y devuelve un único valor JSON destilado |
| **Dónde viven los datos intermedios** | Dentro de la ventana de contexto del LLM (vuelven a leerse en cada turno siguiente) | Dentro de la memoria del sandbox (se descartan en cuanto el script termina) |
| **Carga de esquemas** | Inmediata (todos los esquemas en el turno 1) o diferida mediante `ToolSearch` / `tool_load` | Dos metaherramientas compactas (`search` + `run_script`) sustituyen a cientos de esquemas |
| **Granularidad de aprobación** | Aprobación nativa por herramienta en el CLI anfitrión | Debe residir dentro del broker de herramientas en cada llamada *interna*; aprobar el envoltorio externo es demasiado grueso |
| **Imágenes y herramientas con interfaz** | Soporte nativo (capturas de pantalla, chips de sugerencia y widgets integrados se renderizan directamente) | Mal encaje (los scripts devuelven JSON destilado y colapsan las llamadas internas en una sola entrada) |
| **Más adecuado para** | Acciones puntuales, escrituras externas que requieren confirmación clara, capturas de pantalla, herramientas de interfaz | Cadenas de varios pasos de lectura-filtrado-lectura, snapshots ruidosos, agregación entre servicios |

Dentro de **Direct Tool Calling**, los clientes se dividen a su vez en **carga inmediata (eager)** (inyectar todos los esquemas de herramientas MCP en el primer turno) y **carga diferida (deferred)** (mantener los esquemas detrás de una herramienta de búsqueda bajo demanda hasta que el modelo los pida).

## Cómo gestionan realmente las herramientas MCP 10 harnesses de agentes de programación

Antes de decidir si un servidor MCP o un espacio de trabajo debería añadir Code Mode, conviene ver qué hacen ya los propios CLIs. Al inspeccionar código fuente, binarios instalados y documentación de 10 harnesses de agentes de programación (a finales de noviembre de 2026), resulta que **8 de los 10 ya evitan por defecto la carga inmediata de esquemas MCP**, divididos en tres grupos:

| Harness | Modo MCP por defecto | Qué más soporta | Detalle clave / limitación |
| --- | --- | --- | --- |
| **Codex** | **Code Mode nativo** + diferido (`tool_search`) | Llamadas MCP directas dentro de su propio runtime `exec` | Ya encadena llamadas a herramientas de forma nativa; añadir un envoltorio externo de Code Mode anida uno dentro de otro |
| **OpenCode** (2.4.1) | **Code Mode nativo** (`execute` + catálogo de ~2k tokens) | Exposición directa mediante `codemode: false` por servidor en la configuración de usuario | Recurre a un `search(...)` global cuando el catálogo se desborda; `codemode: false` no puede pasarse a través de ACP |
| **Pi** (1.6.1) | **Code Mode nativo** (`searchTools()`) | Modo `deferred` (`tool_search`) y modo directo mediante configuración o extensión | Por defecto solo añade una línea por servidor MCP al prompt del sistema |
| **Claude Code** | **Directo diferido** (`ToolSearch`) | Code Mode local experimental (`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, `v2.1.323+`, solo terminal interactivo); `anthropic/alwaysLoad: true`; servidores externos de MCP Code Mode | Code Mode local desactivado por defecto; en sesiones estándar o de SDK, solo las herramientas con `alwaysLoad` cargan esquemas completos en el primer turno |
| **Grok Build** (1.0.92) | **Directo diferido** (`search_tool` / `use_tool`) | Siempre activo en modo local; inyecta el resumen `instructions` del servidor | Búsqueda BM25 de los 5 mejores esquemas; sin marca de metadatos `alwaysLoad` |
| **Hermes** (0.21.2) | **Directo diferido** (`tool_search: auto`) | Puede desactivarse en `config.yaml` (vuelve a carga inmediata) | El índice diferido se limita al menor valor entre 4,000 tokens o el 5% del contexto |
| **Kiro CLI** (3.6.1, V3) | **Directo diferido** (`tool_load` / `tool_call`) | Fijar herramientas concretas mediante `toolSearch.neverDefer` en la configuración de usuario | Carga los esquemas MCP bajo demanda por defecto; no lee `alwaysLoad` en `_meta` |
| **Cursor Agent** | **Directo diferido** (`get_mcp_tools` / `call_mcp_tool`) | MCP por archivo de configuración (`mcp.json`) y `session/new` por ACP | Escribe archivos JSON de esquemas de herramientas en la carpeta MCP del proyecto |
| **Antigravity CLI** (1.5.17) | **Diferido para archivos de configuración; inmediato para `session/new` por ACP** | Carga diferida `call_mcp_tool` + `antigravity/alwaysLoad` en servidores de `mcp_config.json` | Los servidores ACP se fuerzan a carga inmediata y comparten un presupuesto `customization-token-budget` de 20,000 tokens con skills y subagentes; al desbordarse, descarta en silencio primero los elementos *más grandes* |
| **Kimi Code** (0.36.0) | **Directo inmediato** | `tool-select` experimental opcional (`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`) | Envía todos los esquemas MCP en cada turno salvo que se activen la bandera experimental y la capacidad del proveedor |

Ese detalle de Antigravity sobre ACP es fácil pasarlo por alto hasta que rompe una sesión real. Como su presupuesto compartido de 20,000 tokens cubre a la vez skills, workflows, subagentes y servidores MCP, y su rutina de truncado elimina primero los elementos más grandes, añadir unos pocos cientos de bytes a las descripciones de parámetros superó en una ocasión el presupuesto restante y descartó en silencio nuestras 12 herramientas más grandes (`create_task`, `create_scheduled_task`, `spawn_task`, `run_agent`, `browser_snapshot`, `list_tasks` y seis más) sin mostrar ningún error.

## El MCP Code Mode de Yardlet y lo que mostraron 9 días de mediciones

En [Yardlet](https://github.com/zzunkie/yardlet) (una app nativa para Mac, gratuita y de código abierto, que ejecuta estos CLIs lado a lado), un espacio de trabajo puede conectar servicios MCP locales y remotos junto con las herramientas propias de navegador, sesiones y programación de tareas de Yardlet. Como el Code Mode experimental de Anthropic está limitado a sesiones de terminal interactivo y no funciona en `stream-json` ni en sesiones envueltas por apps de escritorio, y harnesses como Antigravity CLI o Kimi Code carecen por completo de un Code Mode nativo, implementamos Code Mode en la capa del servidor MCP (`CodeModeToolCatalog.swift` y `CodeModeRunner.swift`):

- **`search_yardlet_tools`:** devuelve JSON estructurado (`{count, groups, tools}`), incluyendo el `inputSchema` completo siempre que coincidan 10 herramientas o menos, y resúmenes compactos de una línea en caso contrario.
- **`run_yardlet_script`:** ejecuta JavaScript escrito por el modelo dentro de un sandbox aislado de `JavaScriptCore` en macOS con un puente síncrono `callTool(name, args)`, sin APIs de sistema de archivos ni de red, un límite de 20 llamadas y un tiempo de espera por defecto de 30 segundos (60s como máximo).

Cuando Code Mode está activo, las herramientas de conectores se sustituyen en `tools/list` por esas dos metaherramientas, mientras que las herramientas principales de Yardlet siguen apareciendo directamente (y `callTool()` puede invocar tanto herramientas principales como de conectores).

### Tokens del primer turno: un `tools/list` un 90% más pequeño, casi 0% de ahorro inicial

Con 9 servicios conectados (Gmail, Calendar, Drive/Docs/Sheets/Slides, Mail, Slack, Linear, Notion, GitHub y Stripe) que sumaban 280 herramientas de conectores más 58 herramientas principales, activar Code Mode redujo `tools/list` de **644.3 KB** (~160k a 184k tokens) a **65.3 KB**, una caída del **89.9%**.

Sin embargo, al medir sesiones emparejadas antes y después de activar Code Mode (deduplicando rutas de transcripción con enlaces simbólicos mediante `realpath`), los tokens reales de entrada del primer turno apenas se movieron:

| Harness | Tamaño de `tools/list` (9 servicios) | Mediana de tokens de entrada en turno 1 (OFF -> ON) | Por qué |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%, creación de caché 34,825 -> 32,579) | `ToolSearch` nativo ya ocultaba 336 de 338 esquemas; Code Mode solo recortó líneas de nombres diferidos |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220 (0% de ahorro) | Ya ejecuta su propio code mode nativo y difiere esquemas MCP |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | Sin reducción de esquemas | Allí los conectores ya estaban agrupados detrás de una pasarela de 2 herramientas |

Esto coincide directamente con la auditoría de los 10 CLIs: si tu CLI anfitrión ya difiere esquemas, Code Mode no te dará un gran ahorro de tokens en el primer turno.

### Resultados a mitad de conversación: 4,459 ejecuciones y cargas útiles 5.3x más pequeñas

La verdadera ganancia apareció *durante* las conversaciones, no en el primer turno. A lo largo de 9 días de transcripciones de producción en mi Mac Studio (del 24 de noviembre a las 19:35 KST al 3 de diciembre, deduplicadas por `realpath` y `tool_use.id`), Code Mode registró **4,459 ejecuciones de scripts en sandbox**:

| Harness (24 nov a 3 dic) | Llamadas a `run_yardlet_script` | Llamadas a `search_yardlet_tools` | Sesiones que usaron Code Mode |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

Si examinamos de cerca las **3,548 ejecuciones de Claude Code**:

- **El 60.0% (2,130 de 3,548)** encadenó dos o más invocaciones de `callTool()` o ejecutó un bucle en un solo turno (`6,577` llamadas internas estáticas en total).
- **La tasa de error fue del 2.4%** (84 de 3,547 resultados de herramientas).
- **El tamaño medio del resultado cayó un 81.1% (5.3x más pequeño):** `run_yardlet_script` devolvió una media de **2,278 bytes** (mediana **651 B**, p90 **6,462 B**), frente a una media de **12,028 bytes** (mediana **178 B**, p90 **13,328 B**) en **79,307** llamadas directas `mcp__yardlet__*` en el mismo periodo.

Una matización honesta sobre esa comparación: las llamadas directas tienen una mediana diminuta (178 B) porque acciones simples como clics o esperas cortas devuelven confirmaciones mínimas. La saturación del contexto procede de la cola pesada de snapshots del navegador, hilos de correo e historiales de Slack que empuja la media directa a 12 KB y el p90 a 13.3 KB. Code Mode reduce esa cola a la mitad mientras condensa cadenas de varios pasos de lectura-filtrado-lectura en un solo turno.

Aún más revelador fue *qué* herramientas eligió Claude Code invocar dentro de `run_yardlet_script`:

| Prefijo de herramienta interna dentro de `run_yardlet_script` | Recuento estático de `callTool()` (Claude Code, 9 días) |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*` (tareas, proyectos, programaciones) | **662** |
| `send_*` (mensajes entre tareas) | **466** |
| `read_*` (tareas, terminal) | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | **280** en conjunto |

En un principio añadimos Code Mode para ocultar esquemas de conectores. Sin embargo, **casi la mitad de todas las llamadas internas desde scripts correspondieron a herramientas `browser_*`**, a pesar de que todas las herramientas de navegador seguían expuestas directamente en `tools/list`. Al disponer de ambas opciones, el modelo dirigió espontáneamente la inspección de snapshots ruidosos y las lecturas de varias pestañas a través de JavaScript, y dejó las acciones puntuales simples en llamadas directas.

Codex invocó `run_yardlet_script` **0 veces** durante esos mismos 9 días, confirmando que anidar un envoltorio MCP Code Mode dentro de un harness con su propio code mode nativo no aporta nada.

## Tres límites estructurales de Code Mode

Llevar Code Mode a producción también dejó al descubierto tres restricciones que Direct Tool Calling no tiene:

1. **La autorización debe trasladarse al interior del broker en cada llamada interna.** Con Direct Tool Calling, el CLI anfitrión distingue `gmail_read_thread` de `gmail_send_message` y pregunta en consecuencia. Con Code Mode, el anfitrión solo ve `run_yardlet_script`. Si un usuario concede permiso de sesión a un script de solo lectura, el CLI externo ya no puede separar lecturas posteriores de escrituras externas. En Yardlet, cada `callTool()` interno pasa por la propia autorización del broker: los servicios de solo lectura preguntan una vez por tarea, cada escritura externa, cambio de programación o rellenado de credenciales pregunta en cada llamada (sin permiso global de sesión), y las tareas `Plan` / `:read-only` rechazan de forma estricta las llamadas internas que modifican estado, incluso dentro de un script.
2. **El doble diferimiento quema turnos adicionales.** Al principio, `search_yardlet_tools` y `run_yardlet_script` no estaban marcadas con `alwaysLoad: true` y las búsquedas por categoría devolvían texto plano. Claude Code gastaba un turno extra de `ToolSearch` solo para encontrar la herramienta de búsqueda, y los scripts que esperaban JSON recibían `{text: "..."}`. Marcar ambas metaherramientas con `alwaysLoad: true` y devolver JSON estructurado (con `inputSchema` incluido cuando coinciden 10 herramientas o menos) eliminó el salto adicional.
3. **Las imágenes y las herramientas con interfaz deben seguir siendo directas.** Un puente de scripts que destila la salida a JSON descarta imágenes binarias (capturas de pantalla) y oculta las llamadas individuales detrás de una sola fila de `run_script`. Las herramientas cuya llamada directa dibuja elementos de interfaz en la transcripción, como chips de sugerencia de tareas (`spawn_task`) y widgets HTML integrados (`show_widget`), no se renderizan desde dentro de un script. Yardlet las excluye de `search_yardlet_tools` y las rechaza dentro de `callTool()` para que el modelo las invoque directamente.

## Elegir entre ambos enfoques

Ninguno de los dos modos sustituye al otro:

| Situación | Mejor opción |
| --- | --- |
| Acción puntual, escritura externa que requiere confirmación clara, captura de pantalla o herramienta con interfaz | **Direct Tool Calling** |
| Cadena de varios pasos de lectura-filtrado-lectura sobre snapshots ruidosos, registros, correo o hilos de Slack | **Code Mode** |
| El CLI anfitrión ya tiene code mode nativo (Codex, OpenCode, Pi) | **Directo / nativo** (no anidar envoltorios) |
| El CLI anfitrión carga esquemas MCP de forma inmediata (Antigravity ACP, Kimi Code) o conecta 30+ herramientas de conectores en un CLI diferido | **Code Mode** (con aprobaciones del broker por cada llamada interna) |

Por eso el ajuste de Yardlet `Settings > General > Tasks > MCP Code Mode` (`CodeModePreference`) viene configurado por defecto en **`Auto`** en lugar de un interruptor global: **Off** para Codex y Pi, **On** a partir de 30+ herramientas de conectores para Claude Code, y **On** desde el primer conector para Antigravity y los demás harnesses. La implementación es de código abierto en [Yardlet](https://github.com/zzunkie/yardlet) ([yardlet.app](https://yardlet.app)).
