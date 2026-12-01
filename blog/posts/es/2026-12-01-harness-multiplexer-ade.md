---
title: "¿Qué significa \"harness\"? Las 4 capas de una pila de agentes de programación"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "coding agent harness, qué es un harness IA, entorno de desarrollo agéntico, ADE, multiplexor de agentes, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "Se usan \"harness\", \"multiplexor\", \"orquestador\" y \"ADE\" para distintas partes del mismo montaje. Dividir la pila de agentes de programación en cuatro capas explica por qué chocan los nombres, por qué caducan los apaños de la Capa 3 y qué debería hacer realmente la Capa 4."
---

El 30 de noviembre, Theo Browne [publicó](https://x.com/theo/status/2127339634900578580): «Me rindo. Pueden llamar harness a T3 Code». Esa sola frase resume lo enredado que se ha vuelto el vocabulario en torno a los agentes de programación. A un entorno de ejecución CLI se le llama harness. A un paquete de skills, hooks y reglas de prompt se le llama harness. A una app de escritorio que ejecuta Claude Code y Codex en paralelo se le llama «un harness para tus harnesses», orquestador, multiplexor de agentes, superficie de control, espacio de trabajo o ADE (Agentic Development Environment).

![Publicación de Theo Browne en X: "I give up. You can call T3 Code a harness."](/blog/assets/theo-harness-tweet.png)

Una misma palabra se estira una y otra vez porque en realidad hay **cuatro capas distintas** en una configuración moderna de agentes de programación y, en la práctica, esas capas suelen meterse unas dentro de otras.

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## Las 4 capas de un vistazo

| Capa | De qué se encarga | Ejemplos |
| --- | --- | --- |
| **Capa 1: Modelo** | Pesos, razonamiento, generación en bruto de tokens | Claude, GPT, Gemini, modelos de pesos abiertos |
| **Capa 2: Core Harness** | El bucle del agente: ejecución de herramientas, edición de archivos, comandos de shell, compactación de contexto, avisos de permisos, historial de sesiones | Del proveedor: Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build. Independientes: OpenCode, Pi, Hermes Agent |
| **Capa 3: Sub-Harness (capa de flujo de trabajo)** | Todo lo que se añade encima de un core harness sin sustituir su binario: reglas, skills, hooks, contexto de dominio y flujos de orquestación | `AGENTS.md`, `CLAUDE.md`, paquetes de skills, hooks, `superpowers`, `oh-my-claudecode`, `oh-my-opencode`, `gstack` |
| **Capa 4: Espacio de trabajo exterior** | Organizar múltiples sesiones, cuentas, diffs, navegadores, conectores MCP compartidos o dispositivos remotos alrededor de las Capas 1 a 3 | Multiplexores PTY (`tmux`, `cmux`), entornos conectados por protocolo (`Yardlet`, `T3 Code`), puentes de sesión remotos o de equipo |

## Capa 1 y Capa 2: modelos y core harnesses

Un **core harness** es la propia arquitectura del agente: el runtime que convierte un modelo de lenguaje en un agente de programación ejecutando el bucle, invocando herramientas, compactando el contexto, aplicando permisos y guardando las sesiones en disco.

Los core harnesses ya se dividen en dos patrones claros:

- **Harnesses del proveedor**, donde un laboratorio entrega el modelo y su runtime juntos (Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build). Las mejoras en caché de prompts, compactación y carga de herramientas ajustadas a los modelos de ese laboratorio suelen llegar aquí primero.
- **Harnesses independientes**, que consumen modelos mediante API o inicios de sesión existentes y construyen el bucle del harness desde cero (OpenCode, Pi, Hermes Agent). Los desarrolladores los eligen cuando quieren cambiar de modelo con libertad, leer directamente el código del bucle o personalizar el runtime.

Ambos tipos pertenecen a la Capa 2 porque ambos controlan el bucle del modelo.

Los benchmarks recientes también dejan claro que no existe un único «mejor» harness para todos los modelos de frontera. En el [benchmark MultiVerse](https://arxiv.org/abs/2611.37957) de Google DeepMind (12 modelos evaluados en 35 servicios simulados y 809 herramientas bajo un bucle básico y cuatro harnesses de usuario final: OpenCode, OpenClaw, OpenHands y Hermes), ningún harness fue sistemáticamente el mejor. En promedio, los harnesses de usuario final rindieron casi igual que un bucle sencillo de modelo y herramientas, aunque produjeron grandes mejoras en ciertas combinaciones de modelo y entorno y pérdidas en otras. Los modelos potentes no dependen de un harness mágico, y un harness que ayuda a un modelo puede perjudicar a otro.

## Capa 3: el sub-harness (y por qué se mezclan cuatro cosas muy distintas)

La Capa 3 es la capa más poblada y que más rápido cambia de toda la pila. Casi nadie entrena un modelo de Capa 1, y relativamente pocos equipos mantienen un runtime CLI de Capa 2. En cambio, la Capa 3 es en su mayor parte Markdown plano, scripts y hooks, así que cada semana los desarrolladores publican nuevos paquetes de skills, bucles de revisión y montajes multiagente en GitHub y los llaman «mi harness».

Cuando hoy se habla de «harness engineering», normalmente se habla de la Capa 3. Aun así, ordenar la Capa 3 por tipo de archivo oculta lo que importa de verdad. Resulta mucho más útil dividir la Capa 3 según **qué problema resuelve y cuánto dura**:

| Tipo de Capa 3 | Qué problema resuelve | Ejemplos | Vida útil |
| --- | --- | --- | --- |
| **1. Apaños para una versión del modelo o la CLI** | Parchea rarezas, fallos o funciones ausentes de una generación concreta del modelo o versión de la CLI | Hooks que impiden que un modelo se detenga antes de tiempo, shims de memoria o búsqueda de herramientas de terceros para CLI antiguas, rodeos de prompt específicos de una CLI | **La más corta.** Suele caducar en la siguiente actualización del modelo o de la CLI, y puede perjudicar a modelos más nuevos |
| **2. Corrección de sesgos por defecto y criterio propio** | Contrarresta hábitos genéricos de los LLM que persisten incluso cuando los modelos mejoran | Skills de estilo de redacción y anti-clichés, reglas de acabado visual de UI, convenciones de estilo de código y pruebas | **Larga.** Los modelos más capaces siguen tendiendo a un estilo promedio, así que tu criterio propio debe seguir explícito |
| **3. Flujos complejos y orquestación** | Divide el trabajo en varios pasos en especificaciones, planes, pruebas, revisiones independientes y relevos por rol | `superpowers`, `gstack`, `oh-my-claudecode`, `oh-my-opencode`, tuberías propias de coordinador y trabajadores | **Media a larga, cambiando de forma.** Los bucles genéricos acaban absorbiéndose en la Capa 2; las puertas de revisión propias de cada equipo se mantienen |
| **4. Contexto de dominio y barreras estrictas** | Aporta hechos locales, reglas del repositorio y límites de seguridad que los pesos de ningún modelo contendrán jamás | `AGENTS.md` del repo, contexto de empresa, listas de despliegue, hooks deterministas que bloquean comandos destructivos | **Permanente.** Ningún modelo futuro conocerá tu código privado, tu equipo ni tus límites de despliegue sin esto |

Buena parte del desgaste en la Capa 3 viene de meter los cuatro tipos en la misma carpeta. Los archivos de instrucciones sencillos se trasladan razonablemente bien entre Claude Code, Codex y OpenCode. Los apaños ligados a una versión, los formatos de hooks y las API de plugins quedan muy acoplados a un core harness concreto y se pudren rápido cuando avanzan la Capa 1 o la Capa 2.

## Capa 4: el espacio de trabajo exterior

En cuanto ejecutas varias sesiones entre repositorios o cuentas, acabas necesitando una capa exterior para organizarlas. La propia Capa 4 ya se ha bifurcado en al menos tres formas:

- **Multiplexores PTY** (`tmux`, divisiones de Ghostty, terminales pensadas para agentes como `cmux`). Cada harness corre en un panel de terminal y la herramienta exterior vigila la salida o secuencias de escape OSC para detectar estados de espera. Obtienes cero retraso de adaptadores y la TUI nativa de cada CLI, a cambio de disponer solo de texto de terminal en lugar de eventos tipados.
- **Entornos conectados por protocolo** (apps de escritorio que se conectan mediante los protocolos estructurados de las CLI). En lugar de raspar una PTY, la app habla el protocolo máquina de cada harness. Al construir [Yardlet](https://github.com/zzunkie/yardlet), conectamos 10 harnesses integrados sobre 6 transportes: `codex app-server --stdio` (Codex), `stream-json` (Claude Code, Cursor Agent), ACP (OpenCode, Antigravity CLI, Kimi Code, Grok Build, Hermes Agent), MSP (Muse Code) y RPC (Pi). Los eventos estructurados permiten tarjetas de aprobación nativas, aprobaciones desde el teléfono, enrutamiento por cuota entre varias cuentas y paneles compartidos, a cambio de mantener adaptadores a medida que evolucionan las CLI.
- **Puentes de sesión y superficies remotas**, que exponen sesiones CLI en marcha en un teléfono, un navegador o un chat de equipo en lugar de intentar ser un IDE de escritorio completo.

## Protocolos que crecen entre capas

Un motivo por el que estas fronteras resultan cada vez más claras es que varias piezas están saliendo de los harnesses individuales para convertirse en protocolos o convenciones compartidas entre capas:

- **MCP (Model Context Protocol)** cruza lateralmente las Capas 2, 3 y 4. Como LSP para los editores, ya no pertenece a ningún harness concreto. Los runtimes de Capa 2 lo hablan de forma nativa, los flujos de Capa 3 llaman a sus herramientas y los espacios de trabajo de Capa 4 pueden adjuntar servidores MCP compartidos a todas las CLI.
- **ACP (Agent Client Protocol)** apunta a la frontera entre la Capa 2 y la Capa 4. Cinco de los diez harnesses que conectamos en Yardlet (OpenCode, Antigravity CLI, Kimi Code, Grok Build y Hermes Agent) ya hablan ACP, mientras otros siguen usando transportes propios (`app-server`, `stream-json`, MSP, RPC). A medida que ACP madura, baja el coste de mantener adaptadores para múltiples harnesses en la Capa 4.
- **`AGENTS.md` y `SKILL.md`** no son protocolos de red, pero cumplen un papel similar dentro de la Capa 3 al permitir que las instrucciones del repositorio y las skills reutilizables pasen de una CLI a otra sin reescribirse para cada una.

Conforme se asientan estos estándares entre capas, cambiar una capa cualquiera sin sustituir el resto se vuelve mucho más sencillo.

## Por qué las capas se difuminan e interfieren en la práctica

Un diagrama limpio hace que la pila parezca ordenada, aunque las herramientas reales cruzan estas fronteras todo el tiempo. Ese solapamiento es la razón principal por la que el vocabulario sigue siendo confuso.

**La Capa 2 y la Capa 3 tiran constantemente una de la otra.** Patrones que nacen como plugins o rodeos de prompt en la Capa 3 (archivos de memoria, carga de skills, delegación a subagentes, búsqueda de herramientas, hooks de ciclo de vida) acaban absorbiéndose con regularidad en la Capa 2 como funciones nativas de la CLI. Al mismo tiempo, los plugins pesados de Capa 3 usan hooks e instrucciones inyectadas para anular el bucle predeterminado de la Capa 2, así que una actualización menor de la CLI puede romper un montaje de Capa 3 de un día para otro.

**Las herramientas de Capa 4 suelen bajar hacia la Capa 2 y la Capa 3.** Para seguir el estado de las sesiones, disparar notificaciones o empaquetar sus propias opiniones en el flujo de trabajo, muchos espacios de trabajo exteriores escriben hooks en `~/.claude/settings.json`, colocan archivos globales de skills en la carpeta de configuración de un harness o editan archivos compartidos de configuración MCP. En cuanto una app de Capa 4 modifica tus archivos de Capa 2 y Capa 3, empieza a comportarse como un sub-harness, choca con las reglas que ya escribiste y deja residuos si pruebas otra herramienta.

## Para qué sirve realmente la Capa 4 (y cómo dio forma a Yardlet)

En mi trabajo personal y en mi empresa cambio y experimento con la Capa 2 y la Capa 3 todo el tiempo. Distintas tareas piden distintos modelos y harnesses, los apaños de versiones antiguas se borran y las reglas de los repositorios evolucionan cada semana.

Como las Capas 1, 2 y 3 no dejan de moverse, no creo que la Capa 4 deba intentar encerrar a todo el mundo en un único ADE pesado y rígido. Los flujos de trabajo por encima de la Capa 2 divergen mucho de una persona a otra de todas formas: algunos desarrolladores viven felices en `tmux`, otros prefieren unas pocas herramientas pequeñas independientes y, ahora que los agentes de programación abaratan construir software personal, muchos se harán su propia capa exterior a medida.

Lo que importa de verdad en la Capa 4 es mantenerse como **una capa ligera y no intrusiva que te deje intercambiar las Capas 1, 2 y 3 con libertad, dándote a la vez comodidad real en el día a día alrededor de ellas**. En la práctica, eso significa pasar configuración efímera por proceso y servidores MCP (`--mcp-config`, `config` por hilo, `mcpServers` de ACP) al arrancar, no escribir nunca en `~/.claude` ni `~/.codex`, y mantener las mejoras de uso diario (tarjetas de aprobación estructuradas, enrutamiento de cuota entre cuentas, paneles compartidos de diff/navegador/simulador, acceso remoto desde el teléfono) limpiamente fuera de los archivos de cada CLI. Si el mes que viene te encaja mejor un multiplexor de terminal u otra herramienta, quitar la Capa 4 debería dejar tus runtimes de Capa 2 y tus reglas de Capa 3 intactos.

Ese principio exacto es el que dio forma a [Yardlet](https://github.com/zzunkie/yardlet), el entorno de código abierto en Swift y AppKit que construí para mi trabajo diario en macOS (licencia MIT, resumen en [yardlet.app](https://yardlet.app)). No asumo que un solo ADE sirva para todo el mundo. Lo construí para mantenerse ligero y fuera del camino de las Capas 1, 2 y 3, de modo que quien quiera comodidad a nivel de protocolo sin escribir desde cero adaptadores para seis transportes de CLI pueda empezar ahí y marcharse limpiamente en cualquier momento.
