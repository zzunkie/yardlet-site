---
title: "El 98% de nuestros tokens de Claude Code fueron lecturas de caché, pero solo el 52% del coste"
slug: claude-code-tokens-cache-reads-cost
date: 2026-11-23
description: "A lo largo de 8 días de transcripciones de Claude Code en mi Mac, las lecturas de caché supusieron el 98% de los tokens pero el 52% del coste equivalente de API, mientras que las escrituras de caché y la salida supusieron el 35% y el 13%."
---

El 3 de noviembre a las 18:39 (hora de Corea), escribí en coreano a mi sesión coordinadora (una sesión de agente que reparte trabajo a las demás sesiones): «Parece que a la gente le gusta monitorizar cosas como el uso de tokens. ¿Lo ponemos en la pantalla de inicio o en algún sitio donde encaje?». A las 18:49 volví a escribir: «Busquemos qué le gusta a la gente y comparémoslo».

[Yardlet](https://github.com/zzunkie/yardlet) es una app para Mac gratuita y de código abierto que creo para ejecutar agentes de programación como Claude Code y Codex en paralelo en una sola ventana. Una sesión revisó las páginas de uso de las apps propias de los agentes y las herramientas de la comunidad que cubren ese mismo hueco. Las páginas de los agentes ponen primero el límite del plan (porcentaje usado en las ventanas de 5 horas y semanal) y la hora de restablecimiento. Dejan fuera qué tarea o proyecto consumió los tokens, cuándo se agotará un límite al ritmo actual y el coste equivalente de API, que es lo que cubren las herramientas de la comunidad.

Volvieron cuatro decisiones: poner una banda de uso en la pantalla de Inicio, mostrar el coste equivalente de API también en Inicio, activar el conteo por defecto y conservar los recuentos durante un año. Se las dejé a la coordinadora, que eligió la opción recomendada en cada una.

## Lo que mostraron 8 días de transcripciones

Antes de construir nada, la sesión leyó en modo solo lectura 8 días de transcripciones de Claude Code en mi Mac, del 27 de octubre al 3 de noviembre.

En esos 8 días, el 98% de los tokens de Claude Code fueron lecturas de caché, pero las lecturas de caché representaron solo el 52% del coste equivalente de API. Las escrituras de caché supusieron el 2% de los tokens y el 35% del coste, la salida fue el 0.2% de los tokens y el 13% del coste, y la entrada nueva (sin caché) estuvo por debajo del 0.01% en ambos casos. El 17 de noviembre, una sesión volvió a contar esos mismos 8 días con los recuentos de la función ya publicada y obtuvo las mismas proporciones. En las dos semanas siguientes, del 4 al 16 de noviembre, contar de la misma forma situó las lecturas de caché en el 98% de los tokens y el 49% del coste. Las escrituras de caché fueron el 35% del coste y la salida el 16% del coste.

| Tipo | Porcentaje de tokens | Porcentaje del coste equivalente de API |
| --- | --- | --- |
| Lecturas de caché | 98% | 52% |
| Escrituras de caché | 2% | 35% |
| Salida | 0.2% | 13% |
| Entrada nueva | menos de 0.01% | menos de 0.01% |

Claude Opus 5.5 concentró el 99.6% de esos tokens. En la página pública de precios de Anthropic (tal como se copió en Yardlet el 3 de noviembre), sus precios por millón de tokens son $4 por entrada, $5 por una escritura de caché de 5 minutos o $8 por una escritura de caché de 1 hora, $0.20 por lectura de caché y $20 por salida. Así que una lectura de caché cuesta 1/20 de la entrada nueva, una escritura de caché cuesta entre 25 y 40 veces más que una lectura de caché, y la salida cuesta 100 veces más que una lectura de caché.

Estos dólares son equivalentes de API. Una suscripción no los paga así; paga en límites del plan, y la app etiqueta la cifra como «equivalente de API». En la banda de Inicio y en la página de uso dibujamos las barras en coste equivalente de API en lugar de tokens, y mostramos dos barras para el desglose por tipo, una de tokens encima de una de coste, para poder ver las dos imágenes a la vez.

## Dónde falló el conteo

Claude Code escribe una línea de transcripción por cada bloque de contenido de una respuesta, y todas esas líneas llevan el uso de la respuesta mientras la salida crece hasta su recuento final. Por eso cada respuesta (`message.id`) se cuenta una sola vez, tomando su salida más grande.

Una conversación bifurcada copia respuestas anteriores en un archivo nuevo. Nuestra primera idea fue detectar las copias por la fecha de creación del archivo, lo que no funcionó. Entre los archivos de los últimos 3 días, 94 de 222 tenían una primera respuesta más antigua que la fecha de creación del archivo por motivos como la reorganización de carpetas de cuentas. En su lugar, guardamos los últimos 14 días de IDs de respuesta en un pequeño archivo SQLite, y un ID ya visto solo suma la salida aún no contada. El mismo ID apareció en dos archivos 152 veces de unos 79,000.

Codex escribe totales acumulados, así que cada recuento es la diferencia respecto al anterior, y el archivo de un subagente de Codex reproduce primero el historial de su padre, que omitimos.

## Leer los límites del plan

Nunca estimamos los límites del plan a partir de los tokens locales y solo mostramos las lecturas de límite que devuelve el propio proveedor. Nuestro tiempo de «se agota en» sale de dos lecturas propias del proveedor sobre la misma ventana separadas al menos 15 minutos dentro de la última hora. Leer los límites cada 5 minutos mientras Inicio estaba abierto arrancaba las CLI de tres cuentas 36 veces por hora, así que lo cambiamos a cada 15 minutos.

El conteo salió activado por defecto en Yardlet 0.11.9, y desactivarlo borra la carpeta de recuentos (`~/.yardlet/usage/`).
