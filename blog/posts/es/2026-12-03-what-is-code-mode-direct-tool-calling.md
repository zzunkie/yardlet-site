---
title: "¿Qué es \"Code Mode\"? Llamadas directas a herramientas frente a scripts en sandbox en 10 CLI de agentes de programación"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
updated: 2026-12-09
keywords: "qué es code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, llamadas directas a herramientas, direct tool calling, CLI de agentes de programación, ToolSearch, Codex, OpenCode, eficiencia de tokens, Yardlet"
description: "Anthropic añadió un Code Mode experimental a Claude Code (v2.1.323), mientras que Codex, OpenCode y Pi ya lo traen por defecto. Qué es en realidad Code Mode, cómo gestionan las herramientas MCP 10 CLI de agentes de programación y qué mostraron 4,459 ejecuciones en producción en Yardlet."
---

A mediados de noviembre, Anthropic añadió un **Code Mode** experimental a Claude Code (`v2.1.323`, activado con `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`), que permite al modelo escribir JavaScript para ejecutar varias llamadas a herramientas de una sola vez en lugar de invocarlas turno a turno. Codex, OpenCode y Pi ya incluyen sus propias versiones activadas por defecto.

Pero ¿qué *es* realmente Code Mode? Cuando un agente de programación habla con herramientas externas mediante MCP (navegadores, correo electrónico, Slack, gestores de incidencias, bases de datos), hay dos formas muy distintas de invocar esas herramientas y leer sus resultados: **Direct Tool Calling** (llamada directa a herramientas) y **Code Mode**.

Ambos patrones suelen debatirse en torno al mismo argumento principal: cientos de esquemas de herramientas saturando la ventana de contexto en el primer turno. Sin embargo, analizar cómo cargan hoy las herramientas MCP 10 CLI de agentes de programación, y medir 4,459 ejecuciones de scripts en sandbox en producción, muestra otra realidad. La mayoría de las CLI modernas ya han resuelto la sobrecarga de esquemas en el primer turno. La verdadera diferencia entre ambos patrones está en **dónde quedan los resultados intermedios de las herramientas y cómo atraviesan la ventana de contexto las lecturas en varios pasos**.

```diagram tool-calling-modes
Direct Tool Calling (una llamada por turno, el texto en bruto entra en el contexto del LLM)
  Modelo -> callTool(A) -> [Texto completo en bruto al contexto] -> Modelo -> callTool(B) -> [resultado en bruto al contexto] -> Respuesta

Code Mode (varias llamadas dentro del sandbox, JSON destilado entra en el contexto del LLM)
  Modelo -> run_script(JS) -> [Sandbox: callTool(A) -> filtrar -> callTool(B) -> destilar] -> [534 B de mediana JSON al contexto] -> Respuesta
```

## Direct Tool Calling frente a Code Mode de un vistazo

| Dimensión | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **Bucle de ejecución** | El modelo emite una llamada estructurada por turno; el host la ejecuta y devuelve el resultado en bruto al contexto | El modelo escribe un script breve; el sandbox encadena llamadas `callTool()` y devuelve un único valor JSON destilado |
| **Dónde quedan los datos intermedios** | Dentro de la ventana de contexto del LLM (vuelven a leerse en cada turno siguiente) | Dentro de la memoria del sandbox (se descartan en cuanto el script termina) |
| **Carga de esquemas** | Inmediata (todos los esquemas en el turno 1) o diferida mediante `ToolSearch` / `tool_load` | Dos metaherramientas compactas (`search` + `run_script`) sustituyen a cientos de esquemas |
| **Granularidad de aprobación** | Aprobación nativa por herramienta en la CLI anfitriona | Debe aplicarse dentro del broker en cada llamada *interna*; aprobar el wrapper externo resulta demasiado poco granular |
| **Imágenes y herramientas con interfaz** | Nativo (capturas de pantalla, chips de sugerencia y widgets integrados se muestran directamente) | Encajan mal (los scripts devuelven JSON resumido y agrupan las llamadas internas en una sola entrada) |
| **Más adecuado para** | Acciones puntuales, escrituras externas que requieren confirmación clara, capturas de pantalla, herramientas de interfaz | Cadenas de lectura, filtrado y nueva lectura en varios pasos, snapshots con ruido, agregación entre servicios |

Dentro de **Direct Tool Calling**, los clientes se dividen en **carga inmediata** (*eager*), que inyecta todos los esquemas de herramientas MCP en el primer turno, y **carga diferida** (*deferred*), que los mantiene tras una herramienta de búsqueda bajo demanda hasta que el modelo los pide.

## Cómo gestionan las herramientas MCP 10 harnesses de agentes de programación

Antes de decidir si un servidor MCP o un espacio de trabajo debería añadir Code Mode, conviene ver qué hacen ya las propias CLI. Al inspeccionar código fuente, binarios instalados y documentación de 10 harnesses de agentes de programación (a finales de noviembre de 2026), resulta que **8 de los 10 ya evitan por defecto la carga inmediata de esquemas MCP**, divididos en tres grupos:

| Harness | Modo MCP por defecto | Qué más admite | Detalle clave / limitación |
| --- | --- | --- | --- |
| **Codex** | **Code Mode nativo** + diferido (`tool_search`) | Llamadas MCP directas dentro de su propio runtime `exec` | Ya encadena llamadas a herramientas de forma nativa; añadir un wrapper externo de Code Mode anida uno dentro de otro |
| **OpenCode** (2.4.1) | **Code Mode nativo** (`execute` + catálogo de ~2k tokens) | Exposición directa mediante `codemode: false` por servidor en la configuración de usuario | Recurre a un `search(...)` global cuando el catálogo se desborda; `codemode: false` no se puede pasar por ACP |
| **Pi** (1.6.1) | **Code Mode nativo** (`searchTools()`) | Modo `deferred` (`tool_search`) y modo directo mediante configuración o extensión | Por defecto solo añade una línea por servidor MCP al prompt del sistema |
| **Claude Code** | **Directo diferido** (`ToolSearch`) | Code Mode local experimental (`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, `v2.1.323+`, solo terminal interactivo); `anthropic/alwaysLoad: true`; servidores externos de MCP Code Mode | Code Mode local desactivado por defecto; en sesiones estándar o de SDK, solo las herramientas con `alwaysLoad` cargan esquemas completos en el primer turno |
| **Grok Build** (1.0.92) | **Directo diferido** (`search_tool` / `use_tool`) | Siempre activo en modo local; inyecta el resumen `instructions` del servidor | Búsqueda BM25 de los 5 mejores esquemas; sin marca de metadatos `alwaysLoad` |
| **Hermes** (0.21.2) | **Directo diferido** (`tool_search: auto`) | Se puede desactivar en `config.yaml` (vuelve a carga inmediata) | El índice diferido se limita al menor valor entre 4,000 tokens o el 5% del contexto |
| **Kiro CLI** (3.6.1, V3) | **Directo diferido** (`tool_load` / `tool_call`) | Fijar herramientas concretas mediante `toolSearch.neverDefer` en la configuración de usuario | Carga los esquemas MCP bajo demanda por defecto; no lee `alwaysLoad` en `_meta` |
| **Cursor Agent** | **Directo diferido** (`get_mcp_tools` / `call_mcp_tool`) | MCP por archivo de configuración (`mcp.json`) y `session/new` por ACP | Escribe archivos JSON de esquemas de herramientas en la carpeta MCP del proyecto |
| **Antigravity CLI** (1.5.17) | **Diferido para archivos de configuración; inmediato para `session/new` por ACP** | Carga diferida `call_mcp_tool` + `antigravity/alwaysLoad` en servidores de `mcp_config.json` | En ACP los servidores siempre usan carga inmediata y comparten un presupuesto `customization-token-budget` de 20,000 tokens con skills y subagentes; al desbordarse, descarta en silencio primero los elementos *más grandes* |
| **Kimi Code** (0.36.0) | **Directo inmediato** | `tool-select` experimental opcional (`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`) | Envía todos los esquemas MCP en cada turno salvo que se activen el flag experimental y la capacidad del proveedor |

Ese detalle de Antigravity sobre ACP es fácil de pasar por alto hasta que rompe una sesión real. Como su presupuesto compartido de 20,000 tokens cubre a la vez skills, workflows, subagentes y servidores MCP, y su rutina de truncado elimina primero los elementos más grandes, añadir unos pocos cientos de bytes a las descripciones de parámetros superó en una ocasión el presupuesto restante y descartó en silencio nuestras 12 herramientas más grandes (`create_task`, `create_scheduled_task`, `spawn_task`, `run_agent`, `browser_snapshot`, `list_tasks` y seis más) sin mostrar ningún error.

> **Actualización, 9 de diciembre:** Las dos excepciones de la tabla ya pasaron a carga diferida por defecto. En **Antigravity CLI 1.5.26**, los servidores MCP enviados mediante `session/new` por ACP ahora se cargan bajo demanda a través de `call_mcp_tool` por defecto, y los clientes pueden marcar servidores concretos como inmediatos con `_meta.antigravity.eagerMcpServers`. En **Kimi Code CLI 2.9.0** (publicado el 3 de diciembre), las herramientas MCP también pasaron a cargarse bajo demanda por defecto ([historial de cambios de Kimi Code CLI](https://www.kimi.com/code/docs/en/kimi-code-cli/changelog)). Con esto, las 10 CLI de la tabla usan por defecto carga diferida o Code Mode nativo.

## El MCP Code Mode de Yardlet y lo que mostraron 9 días de mediciones

En [Yardlet](https://github.com/zzunkie/yardlet) (una app nativa para Mac, gratuita y de código abierto, que ejecuta estas CLI en paralelo), un espacio de trabajo puede conectar servicios MCP locales y remotos junto con las herramientas propias de navegador, sesiones y programación de tareas de Yardlet. El Code Mode experimental de Anthropic solo funciona en terminal interactivo (no en `stream-json` ni en sesiones controladas por apps de escritorio), y harnesses como Antigravity CLI o Kimi Code carecen de Code Mode nativo. Por eso lo implementamos en la capa del servidor MCP (`CodeModeToolCatalog.swift` y `CodeModeRunner.swift`):

- **`search_yardlet_tools`:** devuelve JSON estructurado (`{count, groups, tools}`), con el `inputSchema` completo cuando coinciden 10 herramientas o menos, y resúmenes compactos de una línea si hay más.
- **`run_yardlet_script`:** ejecuta JavaScript escrito por el modelo dentro de un sandbox aislado de `JavaScriptCore` en macOS con un puente síncrono `callTool(name, args)`, sin API de sistema de archivos ni de red, un límite de 20 llamadas y un tiempo de espera por defecto de 30 segundos (60s como máximo).

Cuando Code Mode está activo, las herramientas de conectores se sustituyen en `tools/list` por esas dos metaherramientas, mientras que las herramientas principales de Yardlet siguen apareciendo directamente (y `callTool()` puede invocar tanto herramientas principales como de conectores).

### Tokens del primer turno: un `tools/list` un 90% más pequeño, casi 0% de ahorro inicial

Con 9 servicios conectados (Gmail, Calendar, Drive/Docs/Sheets/Slides, Mail, Slack, Linear, Notion, GitHub y Stripe) que sumaban 280 herramientas de conectores más 58 herramientas principales, activar Code Mode redujo `tools/list` de **644.3 KB** (~160k a 184k tokens) a **65.3 KB**, una caída del **89.9%**.

Sin embargo, al medir sesiones emparejadas antes y después de activar Code Mode (deduplicando rutas de transcripción con enlaces simbólicos mediante `realpath`), los tokens reales de entrada del primer turno apenas cambiaron:

| Harness | Tamaño de `tools/list` (9 servicios) | Mediana de tokens de entrada en turno 1 (OFF -> ON) | Por qué |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%, creación de caché 34,825 -> 32,579) | `ToolSearch` nativo ya ocultaba 336 de 338 esquemas; Code Mode solo recortó líneas de nombres diferidos |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220 (0% de ahorro) | Ya ejecuta su propio code mode nativo y difiere esquemas MCP |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | Sin reducción de esquemas | Allí los conectores ya estaban agrupados detrás de una pasarela de 2 herramientas |

Esto encaja con lo que vimos en las 10 CLI: si tu CLI ya carga los esquemas de forma diferida, Code Mode apenas te ahorrará tokens en el primer turno.

### Resultados a mitad de conversación: 4,459 ejecuciones y respuestas de texto 2.6x a 3.9x más pequeñas

La ganancia real apareció *durante* las conversaciones, no en el primer turno. A lo largo de 9 días de transcripciones de producción en mi Mac Studio (del 24 de noviembre a las 19:35 KST al 3 de diciembre, deduplicadas por `realpath` y `tool_use.id`), Code Mode registró **4,459 ejecuciones de scripts en sandbox**:

| Harness (24 nov a 3 dic) | Llamadas a `run_yardlet_script` | Llamadas a `search_yardlet_tools` | Sesiones que usaron Code Mode |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

Al analizar las ejecuciones de Claude Code (3,555 ejecuciones en sesión principal hasta el final del 3 de diciembre):

- **El 60.0% (2,130 de 3,548)** encadenó dos o más invocaciones de `callTool()` o ejecutó un bucle en un solo turno (`6,577` llamadas internas estáticas; al leer el contador `toolCalls` en tiempo de ejecución de las respuestas de los scripts se registran **9,756 llamadas internas reales**, con una media de **2.74 por script**, y un 27.8% incluía bucles).
- **La tasa de error fue del 2.4%** (86 de 3,555 resultados de herramientas).
- **Las cargas útiles de texto se redujeron entre un 61.7% y un 74.4% (2.6x a 3.9x más pequeñas) al emparejar herramienta por herramienta:** `run_yardlet_script` devolvió **6.56 MB** en total (media de **1,844 B**, mediana de **534 B**). Sustituir cada una de las 9,756 llamadas internas en tiempo de ejecución por el tamaño empírico de respuesta de solo texto de esa misma herramienta (excluyendo capturas de pantalla en base64, que Code Mode no puede devolver) habría inyectado entre **17.1 MB** (medianas por herramienta) y **25.6 MB** (medias por herramienta).

Excluir las capturas de pantalla importa en esta medición. En 58,774 llamadas directas `mcp__yardlet__*` dentro de la misma ventana, el 95.2% de los bytes en bruto provino de imágenes de captura en base64 (`browser_screenshot`, `browser_batch`, `simulator_screenshot`). En llamadas directas de solo texto, la mediana es de 145 B y la media de 690 B (4.8x), porque los clics y las esperas cortas devuelven confirmaciones mínimas, mientras que las lecturas pesadas como `list_tasks` (12.8 KB de media), `read_task` (9.7 KB), `wait_tasks` (6.3 KB) y `browser_snapshot` (1.3 a 5.3 KB) impulsan el crecimiento del contexto.

**Qué supuso esto para el coste de tokens de la sesión completa:** Al reconstruir los turnos ahorrados (entre 3,602 y 6,214 turnos menos) y las relecturas de contexto evitadas hasta la compactación, restando los 443 turnos independientes de consulta a `search_yardlet_tools` (que compensan entre el 10% y el 15% del ahorro bruto), el impacto en la sesión completa depende mucho del tipo de carga de trabajo:

- En las **137 sesiones de Claude Code** que llamaron a `run_yardlet_script` (`126,424` turnos en total, donde la programación y coordinación habituales representan el 97.2% de los turnos), el ahorro neto de coste en la sesión completa fue del **2.1% al 3.8%** (`2.6% a 4.5%` con la tarifa estándar de lectura en caché de 0.1x).
- En las **sesiones intensivas en MCP y navegador** (18 sesiones en las que `run_yardlet_script` representó al menos el 15% de los turnos), el ahorro neto en la sesión completa subió al **26.6% a 33.1%** (mediana por sesión del **14.7% al 24.2%**).
- Esto coincide con nuestra comparación antes y después más limpia en una tarea programada recurrente (mismo prompt y mismo modelo, `n=10` antes frente a `n=34` después del 24 de noviembre): los turnos por ejecución bajaron un **20.0% a 24.3%** (mediana de 5 a 4), el crecimiento del contexto por ejecución bajó un **26.8% a 33.2%** y el coste en sesión templada normalizado al mismo contexto inicial cayó un **21.1% a 23.3%**.

Un matiz: estas estimaciones de sesión completa proceden de la reconstrucción de registros de producción y de una comparación natural de una tarea recurrente en el Mac Studio de un desarrollador, no de un benchmark A/B controlado.

Todavía más revelador fue *qué* herramientas decidió invocar Claude Code dentro de `run_yardlet_script`:

| Prefijo de herramienta interna dentro de `run_yardlet_script` | Recuento estático de `callTool()` (Claude Code, 9 días) |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*` (tareas, proyectos, programaciones) | **662** |
| `send_*` (mensajes entre tareas) | **466** |
| `read_*` (tareas, terminal) | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | **280** en conjunto |

En un principio añadimos Code Mode para ocultar esquemas de conectores. Sin embargo, **casi la mitad de todas las llamadas internas desde scripts correspondieron a herramientas `browser_*`**, a pesar de que todas las herramientas de navegador seguían expuestas directamente en `tools/list`. Al tener ambas opciones, el modelo llevó por sí solo la inspección de snapshots con mucho ruido y las lecturas de varias pestañas a JavaScript, y dejó las acciones puntuales en llamadas directas.

Codex invocó `run_yardlet_script` **0 veces** en esos mismos 9 días, lo que confirma que anidar un wrapper de MCP Code Mode dentro de un harness que ya tiene code mode nativo no aporta nada.

## Tres límites estructurales de Code Mode

Llevar Code Mode a producción también dejó al descubierto tres restricciones que Direct Tool Calling no tiene:

1. **La autorización tiene que pasar al broker en cada llamada interna.** Con Direct Tool Calling, la CLI anfitriona distingue `gmail_read_thread` de `gmail_send_message` y pide permiso según el caso. Con Code Mode, solo ve `run_yardlet_script`. Si el usuario concede permiso para toda la sesión a un script de solo lectura, la CLI externa ya no puede distinguir lecturas posteriores de escrituras externas. En Yardlet, cada `callTool()` interno pasa por la autorización del broker: los servicios de solo lectura preguntan una vez por tarea; cada escritura externa, cambio de programación o rellenado de credenciales pregunta en cada llamada (sin permiso global de sesión); y las tareas `Plan` / `:read-only` bloquean de forma estricta cualquier llamada interna que modifique estado, incluso dentro de un script.
2. **El doble diferimiento desperdicia turnos extra.** Al principio, `search_yardlet_tools` y `run_yardlet_script` no estaban marcadas con `alwaysLoad: true` y las búsquedas por categoría devolvían texto plano. Claude Code gastaba un turno extra de `ToolSearch` solo para encontrar la herramienta de búsqueda, y los scripts que esperaban JSON recibían `{text: "..."}`. Marcar ambas metaherramientas con `alwaysLoad: true` y devolver JSON estructurado (con `inputSchema` incluido cuando coinciden 10 herramientas o menos) eliminó el salto adicional.
3. **Las imágenes y las herramientas con interfaz deben seguir siendo directas.** Un puente de scripts que reduce la salida a JSON descarta imágenes binarias (capturas de pantalla) y esconde las llamadas individuales tras una sola fila de `run_script`. Las herramientas que dibujan elementos de interfaz en la conversación, como los chips de sugerencia de tareas (`spawn_task`) y los widgets HTML integrados (`show_widget`), no se renderizan desde un script. Yardlet las excluye de `search_yardlet_tools` y las rechaza dentro de `callTool()` para que el modelo las invoque directamente.

## Elegir entre ambos enfoques

Ninguno de los dos modos sustituye al otro:

| Situación | Mejor opción |
| --- | --- |
| Acción puntual, escritura externa que requiere confirmación clara, captura de pantalla o herramienta con interfaz | **Direct Tool Calling** |
| Cadena de lectura, filtrado y nueva lectura en varios pasos sobre snapshots con ruido, registros, correo o hilos de Slack | **Code Mode** |
| La CLI anfitriona ya tiene code mode nativo (Codex, OpenCode, Pi) | **Directo / nativo** (sin anidar wrappers) |
| La CLI anfitriona carga esquemas MCP de forma inmediata (Antigravity ACP, Kimi Code) o conecta 30+ herramientas de conectores en una CLI diferida | **Code Mode** (con aprobaciones del broker por cada llamada interna) |

Por eso el ajuste de Yardlet `Settings > General > Tasks > MCP Code Mode` (`CodeModePreference`) viene por defecto en **`Auto`** en lugar de ser un interruptor global: **Off** para Codex y Pi, **On** a partir de 30+ herramientas de conectores para Claude Code, y **On** desde el primer conector para Antigravity y los demás harnesses. La implementación es de código abierto en [Yardlet](https://github.com/zzunkie/yardlet) ([yardlet.app](https://yardlet.app)).
