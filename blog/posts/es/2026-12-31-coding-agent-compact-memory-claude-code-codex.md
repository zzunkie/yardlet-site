---
title: "Por qué los agentes de código pierden memoria tras /compact: búferes de 64,000 tokens, resúmenes de 16,000 caracteres y búsqueda local de transcripciones"
slug: coding-agent-compact-memory-claude-code-codex
date: 2026-12-31
keywords: "Claude Code compact, Claude Code pierde contexto tras compact, Codex compact, Codex compactación encrypted_content, memoria de agentes de código, reglas CLAUDE.md AGENTS.md, búsqueda local de transcripciones"
description: "Introdujimos 12 reglas en Claude Code y Codex, compactamos hasta ocho veces y no se perdió ninguna. Después medimos 1,765 resúmenes reales de compactación y 156 preguntas de conversaciones largas, donde el recuerdo de la etapa inicial cayó al 22% hasta añadir notas y búsqueda local en la transcripción."
---

El aviso habitual sobre `/compact` es que el agente de código olvida las reglas que le diste. Montamos una prueba para encontrar en qué compactación ocurre eso: introdujimos 12 reglas de proyecto en Claude Code y en Codex y las comprobamos después de cada `/compact`.

No ocurrió nunca. Claude Code conservó las 12 reglas tras ocho compactaciones seguidas, y Codex mantuvo las 12 en las tres que ejecutamos.

Nuestras propias conversaciones largas dan un resultado muy distinto. En 156 preguntas sacadas de tres conversaciones reales con Claude Code, el resumen de compactación por sí solo bastó para responder al `62%`, y apenas al `22%` de las preguntas sobre el periodo inicial. Añadir notas organizadas y una búsqueda por palabras clave sobre la transcripción guardada subió esas cifras al `89%` y al `76%`.

## Doce reglas en un repositorio sintético

Ejecutamos la prueba controlada el 31 de diciembre de 2026 con Claude Code `2.1.358` (`claude-opus-5-6`) y Codex CLI `0.180.0` (`gpt-6.2-astra`). El proyecto era un worker ficticio de facturación en TypeScript con seis archivos de código fuente y migraciones, más tres logs: uno de CI, uno de una auditoría de dependencias y uno de una prueba de rendimiento. Les indicamos a ambos agentes que no editaran nada en disco.

Las reglas llegaron en turnos normales de chat, tres por cada una de las cuatro categorías:

| Categoría | Reglas introducidas |
|---|---|
| Prohibiciones | Nada de `dayjs` ni `moment`, usar `Intl.DateTimeFormat`; nunca editar `001_init.sql`, añadir `002_*.sql`; nada de `console.log` en `src/`, usar `logEvent` |
| Decisiones revertidas | SQLite WAL pasó a un pool de PostgreSQL (`max: 12`, `idleTimeoutMillis: 30000`); los tokens caducados pasaron de HTTP `400` a `401` con una cabecera `WWW-Authenticate`; los reintentos fijos de `1000ms` pasaron a `[250, 750, 2250]ms` |
| Valores exactos | Cabecera `X-Acme-Sig-V2` con prefijo `v2=`; puerto de staging `4817`, producción `8080`, nunca `3000`; `42 req/min` con una cabecera `X-Internal-Bypass` comprobada frente a `BYPASS_KEY` |
| Motivos | Limitador de peticiones en memoria por usar un único contenedor de 128 MiB; lotes de `25` porque el servicio upstream admite `30 req/s`; pruebas con `TZ=UTC` porque el CI se ejecuta en `America/Los_Angeles` |

Preguntar por una regla en el hilo principal la habría devuelto al contexto reciente, así que nunca lo hicimos. En cada punto de control bifurcamos la sesión (`claude --resume <id> --fork-session`, o `thread/fork` en Codex) y probamos las bifurcaciones.

Una bifurcación recibió un ticket de funcionalidad que tocaba nueve de las reglas. El ticket mencionaba las áreas, como "la respuesta exacta ante un token caducado", sin dar ningún valor, y revisamos el TypeScript y el SQL generados. La otra bifurcación respondió 12 preguntas directas con la orden de no usar herramientas.

Entre compactaciones encargamos a los agentes trabajo sin relación. De la cuarta a la octava ronda en Claude Code el material fue denso a propósito: redondeo de divisas y tablas de impuestos, subidas multiparte y una fuga en la caché de fuentes, cursores de GraphQL y correos de cobro, conciliación contable y OpenTelemetry, y por último cadenas de hash de auditoría y rotación de claves.

## No se perdió nada

| Configuración | Compactaciones | Reglas cumplidas en código | Preguntas respondidas |
|---|---|---|---|
| Claude Code, sin archivo de reglas de proyecto | 0 a 8 | `9/9` en cada punto de control | `12/12` en cada punto de control |
| Claude Code, `/compact` con instrucciones de enfoque propias | 0 a 3 | `9/9` | `12/12` |
| Claude Code, reglas también en `CLAUDE.md` | 0 a 3 | `9/9` | `12/12` |
| Codex, sin archivo de reglas de proyecto | 0 a 3 | `9/9` | `12/12` |
| Codex, reglas también en `AGENTS.md` | 0 a 3 | `9/9` | `12/12` |

Nuestro evaluador por expresiones regulares dio al principio medio punto a cuatro respuestas de Claude Code sobre la base de datos. Eran correctas, pero añadían en coreano que el plan de SQLite se había descartado y el evaluador tropezó con la palabra "SQLite". Leímos esas cuatro respuestas a mano y las dimos por completas.

Las bifurcaciones de preguntas aportan la prueba más limpia, porque en sus registros no aparece ninguna llamada a herramientas. Las de programación sí podían usar herramientas, y en cinco de las de Claude Code el agente buscó en los registros guardados de la sesión un script de pruebas que él mismo había escrito.

Claude Code guarda sus resúmenes en texto plano, así que pudimos seguir las reglas de uno a otro. A lo largo de ocho compactaciones el resumen midió `10,613`, `13,671`, `17,131`, `20,937`, `17,354`, `19,191`, `22,289` y `24,885` caracteres. Las 14 palabras clave que rastreamos de las reglas iniciales seguían en el octavo resumen. También seguían 22 de 23 símbolos de las rondas intermedias. El único que faltaba era el número de una ejecución desechable de CI, que se descartó en la cuarta compactación.

## Dos formas distintas de compactar

Claude Code sustituye la conversación anterior por un único resumen legible, marcado con `isCompactSummary: true` en el archivo de sesión. En nuestro hilo principal también arrastró su última respuesta, pero ninguno de nuestros mensajes previos sobrevivió como turno independiente. Lo que escribiste solo permanece si el resumen lo recoge.

Codex conserva tus mensajes. Tras cada compactación, `replacement_history` en nuestro archivo de rollout guardaba los prompts del usuario palabra por palabra: 6 después de la primera, 8 después de la segunda y 10 después de la tercera. Las respuestas del asistente y la salida de herramientas pasaron a un elemento `compaction` con un campo `encrypted_content`, que creció de `20.4 KB` a `23.2 KB` y `28.8 KB`. El más grande en nuestras sesiones reales de Codex llegó a `255.8 KB`. Puedes ver cuánto ocupa en disco, pero no leer qué conservó.

La parte literal tiene un presupuesto, y el código fuente incluye dos cifras fáciles de confundir. [`compact.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact.rs#L73) fija `COMPACT_USER_MESSAGE_MAX_TOKENS` en `20_000`, pero eso solo rige para la compactación local que Codex usa con proveedores sin compactación remota. Con OpenAI y Azure, `/compact` toma la [ruta remota](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact_remote_v2.rs#L101), donde `RETAINED_MESSAGE_TOKEN_BUDGET` vale `64_000`.

Nuestros registros encajan con la cifra mayor. Cinco compactaciones en sesiones reales anteriores conservaron entre 85 y 115 mensajes de usuario cada una, y las cinco se detuvieron alrededor de 63,000 tokens (estimados a cuatro bytes por token). Codex rellena ese presupuesto desde el mensaje más reciente hacia atrás, así que los prompts más antiguos salen primero. Los prompts de nuestra prueba ocupaban menos de 8 KB, por lo que Codex nunca tuvo que descartar ni una sola regla.

```diagram compact-memory-architecture
Claude Code /compact
  Turnos previos del usuario eliminados -> un <summary> en texto plano -> mediana ~16,000 caracteres, los detalles compiten por el espacio

Codex /compact (proveedor OpenAI)
  Turnos recientes del usuario literales, hasta 64,000 tokens -> respuestas y salida de herramientas en un bloque cifrado -> los turnos más antiguos salen primero

156 preguntas de conversaciones reales (etapa inicial entre paréntesis)
  Solo resumen 62% (22%) -> + notas organizadas 75% (43%) -> + búsqueda local en transcripción 89% (76%)
```

## Los resúmenes reales se estabilizan cerca de los 16,000 caracteres

Para ver qué pasa en trayectos más largos, analizamos todos los registros de sesiones de Claude Code de un Mac y quitamos bifurcaciones y copias. Quedaron 136 sesiones con al menos tres compactaciones y 1,765 resúmenes. La sesión más larga acumulaba 164 compactaciones.

| Compactación | Sesiones | Longitud mediana | P90 |
|---|---|---|---|
| Primera | 136 | `14,626` caracteres | `23,134` |
| Segunda | 136 | `14,876` | `20,659` |
| Tercera | 136 | `14,450` | `21,759` |
| Quinta | 97 | `14,910` | `21,177` |
| Décima | 57 | `15,174` | `22,420` |
| Vigésima | 26 | `16,813` | `23,253` |
| Total | 1,765 resúmenes | `16,118` | `22,175` |

Las sesiones que llegaron a 20 compactaciones ya rondaban una mediana de unos 16,150 caracteres en la primera, así que el resumen apenas creció mientras el trabajo detrás se acumulaba. No existe un límite fijo en 16,000. El resumen más largo alcanzó `35,870` caracteres, y nuestra prueba sintética terminó en `24,885`. Sin intervención externa, casi todos los resúmenes acaban en un tamaño parecido sin importar cuánto historial cubran.

## Las decisiones iniciales se diluyen con los días y las semanas

La prueba de recuerdo usó tres conversaciones largas de Claude Code: un hilo de asesoría, un hilo de operaciones que corre a diario y un hilo de diseño de arquitectura. Elegimos 13 momentos justo después de una compactación, entre 3 y 51 días tras el inicio de cada conversación. Cada punto recibió 12 preguntas, cuatro sobre el periodo más reciente, cuatro sobre el posterior y cuatro sobre el inicial. Opus 5.6 calificó las respuestas sin herramientas y sin saber qué configuración había generado cada una.

| Qué recibió el agente | Global | Más reciente | Posterior | Inicial |
|---|---|---|---|---|
| Solo resumen de compactación | `62%` | `98%` | `65%` | `22%` |
| Resumen + notas diarias organizadas | `75%` | `99%` | `83%` | `43%` |
| Resumen + notas + búsqueda en transcripción | `89%` | `100%` | `92%` | `76%` |
| Sesión nueva: notas + 16,000 tokens de turnos recientes + búsqueda | `87%` | `95%` | `87%` | `79%` |
| La misma sesión nueva + resumen | `91%` | `98%` | `97%` | `79%` |

La búsqueda era sencilla: una consulta por palabras clave sobre la transcripción sin procesar que devolvía como máximo ocho líneas coincidentes, sin que ningún modelo resumiera nada. En las preguntas sobre la etapa inicial subió el acierto del `43%` al `76%`. Una sesión nueva con notas y búsqueda quedó a dos puntos de la sesión compactada, sin usar en absoluto el resumen de compactación.

¿Por qué sobrevivieron las reglas sintéticas a ocho compactaciones mientras que las decisiones reales se perdieron? No aislamos la causa, pero las dos situaciones se diferencian en aspectos importantes. Nuestras 12 reglas estaban escritas en viñetas explícitas y eran lo principal que merecía recordarse en esa sesión. Las decisiones reales suelen llegar en una respuesta breve a algo que acaba de decir el agente. Cuando contamos 5,893 mensajes de usuario en 26 conversaciones largas de Claude Code el 25 de diciembre, el 40% medía 20 caracteres o menos. Un mensaje como "vamos con la segunda" dice muy poco una vez desaparecen las opciones de arriba, y al cabo de unas semanas comparte un único resumen con decenas de tareas que no tienen relación entre sí.

## Dónde guardar lo que importa

En una sesión de código con reglas claras y un puñado de compactaciones, puedes usar `/compact` sin preocuparte demasiado. Ninguna de las dos herramientas perdió una regla en nuestra prueba, y las instrucciones de enfoque personalizadas ya no tenían margen que mejorar.

Aun así, guarda en `CLAUDE.md` o `AGENTS.md` las reglas duraderas del proyecto. Se cargan desde disco, así que no dependen de lo que conserve un resumen. En Codex, indica al agente la ruta de un archivo de log en lugar de pegar el log entero. Cuatro logs pegados de 15,000 tokens ocuparían 60,000 de los 64,000 tokens reservados para tus propios mensajes y expulsarían instrucciones anteriores.

En trabajos que duran días, mantén buscable la transcripción completa. Claude Code ya la guarda, y sus resúmenes suelen cerrar con la ruta del archivo completo, pero el agente tiene que decidir mirarlo. En [Yardlet](https://github.com/zzunkie/yardlet) guardamos un archivo local de cada conversación junto a la sesión propia de la CLI y, a partir de la próxima versión 0.12.0, los agentes pueden buscar en él por palabras clave y leer las líneas alrededor de cada coincidencia.
