---
title: "Lo que cuesta mover una tarea de Claude Code a otra cuenta"
slug: moving-a-task-costs-its-cache
date: 2026-11-05
description: "Una tarea que se mueve a otra cuenta deja atrás su caché de prompts, y la siguiente petición vuelve a escribir toda la conversación. Lo medí en 381,700 peticiones de mis propias transcripciones, y ahora Yardlet solo mueve una tarea cuando no cuesta nada o cuando un límite ya la detuvo."
---

Creo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

En la [entrada anterior](https://yardlet.app/blog/accounts-with-room-left.html) conté que Yardlet inicia cada tarea nueva en la cuenta con margen disponible. No expliqué qué significaba eso para una ejecución programada que continúa una tarea existente de Claude Code: si la cuenta de la tarea estaba casi agotada, con un 10% o menos restante en alguna ventana, la ejecución movía primero la tarea a otra cuenta. La tarea conserva su conversación en ambos casos, porque las carpetas de cuenta de Yardlet comparten el historial de Claude Code. Había asumido que moverla era gratis. No lo es, y quería saber cuánto costaba antes de mantener la regla.

## La caché se queda atrás

Claude Code envía sus peticiones con caché de prompts. En mis transcripciones, la conversación principal se ha almacenado en caché con un tiempo de vida de una hora desde mediados de octubre, y los subagentes usan el de cinco minutos. La caché pertenece al espacio de trabajo que la escribió, así que una cuenta no puede leer lo que almacenó en caché otra cuenta. Cuando una tarea se mueve, su primera petición en la cuenta nueva vuelve a escribir toda la conversación en la caché.

En Opus 5.5, la entrada cuesta $4 por millón de tokens, una escritura en caché de una hora cuesta el doble y una lectura de caché una vigésima parte, $0.20. Escribir los mismos tokens cuesta unas cuarenta veces más que leerlos. Hay una parte que sobrevive al cambio: Claude Code marca el primer bloque de su prompt de sistema con alcance de caché global, y ese bloque sigue leyéndose desde la caché en la cuenta nueva. En los cambios que revisé eran entre 26,000 y 41,000 tokens; abajo uso 30,000. Todo lo que viene después se vuelve a escribir.

Así que mover una tarea una vez cuesta aproximadamente `(context - 30,000) × $7.80 por millón de tokens`:

- 100,000 tokens de contexto: alrededor de $0.55
- 300,000: alrededor de $2.10
- 500,000: alrededor de $3.70
- 900,000: alrededor de $6.80

En las tareas que analicé, esa sola petición cuesta lo mismo que unas treinta peticiones normales de la tarea.

## Lo que dijeron 381,700 peticiones

Claude Code guarda cada conversación en formato JSONL bajo `~/.claude/projects`, y cada línea del asistente incluye `message.usage` con tokens de entrada, escrituras en caché por duración, lecturas de caché y salida. Desde principios de octubre, la mayoría de las líneas también llevan `cache_miss_reason`, el término de la API para explicar por qué una petición no leyó la caché. `previous_message_not_found` dentro de la hora es el que interpreto como cambio de cuenta. Leí todos los archivos de conversación modificados desde el 1 de octubre: 3,472 archivos y 381,700 peticiones tras eliminar duplicados. Sin ningún turno de modelo y sin tocar ningún inicio de sesión.

Una pérdida de caché, tal como la conté, solo en conversaciones principales: la petición anterior tenía al menos 30,000 tokens de contexto, esta leyó menos de la mitad, el modelo era el mismo y el contexto no se redujo. Los tokens perdidos son el menor valor entre lo que escribió esta petición y lo que la anterior tenía en caché, y el coste adicional son esos tokens al precio de escritura menos el precio de lectura.

- Cambios entre cuentas: 44 en total, $164 en equivalente de API, el 0.4% de los $41,099 que suman esas cinco semanas.
- Cachés que simplemente caducaron porque la tarea estuvo inactiva más de una hora: $5,632, un 13.7%.
- Reiniciar la CLI en la misma cuenta conserva la caché. De 460 reinicios ocurridos en menos de una hora tras la petición anterior, 374 leyeron la caché como si nada hubiera pasado; 18 fueron cambios de cuenta y 67 la perdieron porque habían cambiado el prompt de sistema, los mensajes o las herramientas.

El propio Yardlet solo había registrado seis cambios, los que hicieron sus ejecuciones programadas, y tres de ellos fueron en tareas que llevaban entre cinco y nueve horas inactivas, así que su caché ya había caducado antes del cambio. Los otros 41 los encontré en los diagnósticos. Uno de los registrados es justo el caso que me preocupaba: el 2 de noviembre a las 11:25 de la noche, una ejecución programada retomó una tarea 2.4 minutos después de su última petición, la movió, y la siguiente petición escribió 390,000 tokens, $3.02, 33 veces una petición habitual de esa tarea.

De los 15 cambios que ocurrieron tras alcanzar un límite, 8 tenían un restablecimiento en los siguientes 15 a 50 minutos. Esperar habría mantenido viva la caché. Los otros 7 tenían un restablecimiento a varias horas vista o un límite semanal. La cuenta nueva igualmente pagó la escritura, pero esperar en la antigua habría dejado pasar la hora y caducar la caché, así que el cambio no perdió nada que esperar hubiera conservado.

La compactación automática de Claude Code se ejecutó 167 veces en esas semanas, reduciendo una mediana de 970,000 tokens de contexto a 90,000, y la primera petición posterior escribe la caché desde cero en cualquier cuenta. Una tarea que acaba de compactarse podría moverse sin coste, aunque Yardlet todavía no aprovecha eso: la compactación ocurre dentro de un turno y un cambio nunca interrumpe un turno. Lo que no sirve de nada es esperar a que termine el turno: el tiempo de la caché cuenta desde la última petición, no desde el final del turno.

## Qué hace Yardlet ahora

Ajustes › Cuentas tiene un interruptor, «Mover tareas a una cuenta con margen», activado por defecto, y solo mueve una tarea de Claude Code cuando hacerlo no cuesta nada o la tarea no puede continuar donde está:

- Una tarea inactiva en una cuenta casi agotada se mueve una vez que su caché ha caducado, una hora después de su última petición, sin arrancar su CLI.
- Una tarea detenida por un límite se mueve y continúa en una cuenta con margen, salvo que el límite se restablezca dentro del día y antes de que caduque su caché. En ese caso, la tarea se queda y continúa al restablecerse. Una tarjeta que yo mismo activé también mantiene la tarea en su sitio.
- Una tarea cuya caché sigue viva se queda donde está hasta que un límite la detiene o pasa la hora. Una ejecución programada que continúa esa tarea la deja en su cuenta.

Un cambio nunca corta un turno a medias. Un segundo interruptor al lado, «Continuar automáticamente al alcanzar el límite de uso», también viene activado por defecto: una tarea de Claude Code detenida por un límite que se restablece dentro del día continúa sola al restablecerse, como hace la CLI en una terminal, en lugar de esperar a que yo active un interruptor en la tarjeta. Ambos trabajan juntos: una tarea cuyo límite se restablece después de que caduque su caché se mueve de inmediato a una cuenta con margen, y una cuyo límite se restablece antes espera.

Esto está en `main` y saldrá en el próximo lanzamiento.

## Lo que no puedo afirmar a partir de esto

Los dólares son equivalentes de API. En una suscripción no se cobra por token; en su lugar, un cambio consume parte de una ventana de límite y, según mi estimación aproximada, mover 500,000 tokens supone menos de un uno por ciento de una ventana de cinco horas y mucho menos de una semanal.

Los 41 cambios no registrados se infirieron a partir de los diagnósticos, así que una caché que el servidor hubiera descartado antes de tiempo se vería igual. Y Yardlet no mueve tareas de Codex entre cuentas, así que no medí ninguna.

La regla está documentada en [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md) («Moving tasks to an account with room»).
