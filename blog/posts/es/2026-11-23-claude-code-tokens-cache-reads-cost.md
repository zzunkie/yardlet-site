---
title: "El 98% de nuestros tokens de Claude Code fueron lecturas de caché, pero solo el 52% del coste"
slug: claude-code-tokens-cache-reads-cost
date: 2026-11-23
description: "En 8 días de transcripciones de Claude Code en mi Mac, las lecturas de caché representaron el 98% de los tokens, pero solo el 52% del coste equivalente de API; las escrituras de caché y la salida concentraron el 35% y el 13%."
---

El 3 de noviembre a las 18:39 (hora de Corea), escribí en coreano a mi sesión coordinadora (el agente que reparte trabajo al resto): «Parece que a la gente le gusta monitorizar cosas como el uso de tokens. ¿Lo ponemos en la pantalla de inicio o en algún sitio donde encaje?». A las 18:49 añadí: «Busquemos qué le gusta a la gente y comparémoslo».

[Yardlet](https://github.com/zzunkie/yardlet) es una app gratuita y de código abierto para Mac que desarrollo para ejecutar agentes de programación como Claude Code y Codex en paralelo en una sola ventana. Una sesión revisó las páginas de uso de las apps propias de los agentes y las herramientas de la comunidad que cubren ese mismo hueco. Las páginas de los agentes priorizan el límite del plan (porcentaje usado en las ventanas de 5 horas y semanal) y la hora de reinicio. En cambio, dejan fuera qué tarea o proyecto consumió esos tokens, cuándo se agotará el límite al ritmo actual y el coste equivalente de API, justo lo que cubren las herramientas de la comunidad.

La investigación devolvió cuatro decisiones abiertas: añadir una franja de uso en la pantalla de Inicio, mostrar ahí también el coste equivalente de API, activar el conteo por defecto y conservar los recuentos durante un año. Se las dejé a la coordinadora, que eligió la opción recomendada en cada una.

## Lo que mostraron 8 días de transcripciones

Antes de implementar nada, la sesión analizó en modo solo lectura 8 días de transcripciones de Claude Code en mi Mac, del 27 de octubre al 3 de noviembre.

En esos 8 días, el 98% de los tokens de Claude Code fueron lecturas de caché, pero solo representaron el 52% del coste equivalente de API. Las escrituras de caché fueron el 2% de los tokens y el 35% del coste; la salida, el 0.2% de los tokens y el 13% del coste; y la entrada nueva (sin caché) quedó por debajo del 0.01% en ambos casos. El 17 de noviembre, una sesión volvió a medir esos mismos 8 días con la función ya publicada y obtuvo proporciones idénticas. En las dos semanas siguientes, del 4 al 16 de noviembre, el mismo cálculo dejó las lecturas de caché en el 98% de los tokens y el 49% del coste, mientras que las escrituras de caché se llevaron el 35% y la salida el 16%.

| Tipo | Porcentaje de tokens | Porcentaje del coste equivalente de API |
| --- | --- | --- |
| Lecturas de caché | 98% | 52% |
| Escrituras de caché | 2% | 35% |
| Salida | 0.2% | 13% |
| Entrada nueva | menos de 0.01% | menos de 0.01% |

Claude Opus 5.5 concentró el 99.6% de esos tokens. En la página pública de precios de Anthropic (con las tarifas registradas en Yardlet el 3 de noviembre), los precios por millón de tokens son $4 por entrada, $5 por una escritura de caché de 5 minutos o $8 por una escritura de caché de 1 hora, $0.20 por lectura de caché y $20 por salida. Así que una lectura de caché cuesta 1/20 de la entrada nueva, una escritura cuesta entre 25 y 40 veces más que una lectura y la salida cuesta 100 veces más.

Esas cifras en dólares son equivalentes de API. Con una suscripción no se paga por token, sino contra los límites del plan, y por eso la app las etiqueta como «equivalente de API». En la franja de Inicio y en la página de uso trazamos las barras según el coste equivalente de API en lugar de los tokens, y en el desglose por tipo mostramos dos barras, una de tokens encima de otra de coste, para ver ambas perspectivas a la vez.

## Dónde falló el conteo

Claude Code escribe una línea de transcripción por cada bloque de contenido de una respuesta, y todas incluyen los datos de uso mientras el conteo de salida va creciendo hasta el total final. Por eso contamos cada respuesta (`message.id`) una sola vez, quedándonos con el mayor valor de salida.

Una conversación bifurcada copia respuestas anteriores en un archivo nuevo. Nuestra primera idea fue detectar las copias por la fecha de creación del archivo, pero no funcionó. Entre los archivos de los últimos 3 días, 94 de 222 tenían una primera respuesta más antigua que la fecha de creación del archivo por motivos como la reorganización de carpetas de cuentas. En su lugar, guardamos los IDs de respuesta de los últimos 14 días en un pequeño archivo SQLite; si un ID ya apareció antes, solo sumamos la salida pendiente de contar. El mismo ID se repitió en dos archivos 152 veces de unos 79,000.

Codex escribe totales acumulados, así que cada recuento es la diferencia respecto al anterior, y el archivo de un subagente de Codex reproduce primero el historial de su padre, que omitimos.

## Leer los límites del plan

Nunca estimamos los límites del plan a partir de los tokens locales: solo mostramos los valores que devuelve el propio proveedor. El tiempo estimado de «se agota en» se calcula con dos lecturas del proveedor sobre la misma ventana, separadas al menos 15 minutos dentro de la última hora. Consultar los límites cada 5 minutos mientras Inicio estaba abierto arrancaba las CLI de tres cuentas 36 veces por hora, así que espaciamos la consulta a cada 15 minutos.

El conteo salió activado por defecto en Yardlet 0.11.9, y desactivarlo borra la carpeta de recuentos (`~/.yardlet/usage/`).
