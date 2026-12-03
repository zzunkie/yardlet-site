---
title: "Lo que cuesta mover una tarea de Claude Code a otra cuenta"
slug: moving-a-task-costs-its-cache
date: 2026-11-05
description: "Una tarea que cambia de cuenta deja atrás su caché de prompts, y la siguiente petición vuelve a escribir toda la conversación. Lo medí en 381,700 peticiones de mis propias transcripciones; ahora Yardlet solo mueve una tarea cuando no cuesta nada o cuando un límite ya la detuvo."
---

Desarrollo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

En la [entrada anterior](https://yardlet.app/blog/accounts-with-room-left.html) conté que Yardlet inicia cada tarea nueva en la cuenta con margen disponible. No expliqué qué significaba eso para una ejecución programada que continúa una tarea existente de Claude Code: si la cuenta de la tarea estaba casi agotada, con un 10% o menos disponible en alguna ventana, la ejecución movía primero la tarea a otra cuenta. La tarea conserva su conversación en ambos casos, porque las carpetas de cuenta de Yardlet comparten el historial de Claude Code. Había dado por hecho que moverla era gratis. No lo es, y quería saber cuánto costaba antes de mantener la regla.

## La caché se queda atrás

Claude Code envía sus peticiones con caché de prompts. En mis transcripciones, la conversación principal se guarda en caché con un tiempo de vida de una hora desde mediados de octubre, y los subagentes usan el de cinco minutos. La caché pertenece al espacio de trabajo que la escribió, así que una cuenta no puede leer lo que guardó en caché otra cuenta. Cuando una tarea cambia de cuenta, su primera petición en la nueva vuelve a escribir toda la conversación en la caché.

En Opus 5.5, la entrada cuesta $4 por millón de tokens, una escritura en caché de una hora cuesta el doble, y una lectura de caché cuesta una vigésima parte, $0.20. Escribir los mismos tokens cuesta unas cuarenta veces más que leerlos. Hay una parte que sobrevive al cambio: Claude Code marca el primer bloque de su prompt de sistema con alcance de caché global, y ese bloque sigue leyéndose desde la caché en la cuenta nueva. En los cambios que revisé eran entre 26,000 y 41,000 tokens; abajo tomo 30,000. Todo lo que viene después se vuelve a escribir.

Así que mover una tarea una vez cuesta aproximadamente `(context - 30,000) × $7.80 por millón de tokens`:

- 100,000 tokens de contexto: unos $0.55
- 300,000: unos $2.10
- 500,000: unos $3.70
- 900,000: unos $6.80

En las tareas que analicé, esa única petición cuesta lo mismo que unas treinta peticiones normales.

## Lo que mostraron 381,700 peticiones

Claude Code guarda cada conversación en formato JSONL en `~/.claude/projects`, y cada línea del asistente incluye `message.usage` con tokens de entrada, escrituras en caché por duración, lecturas de caché y salida. Desde principios de octubre, la mayoría de las líneas también llevan `cache_miss_reason`, el campo de la API que indica por qué una petición no leyó la caché. Cuando aparece `previous_message_not_found` antes de que pase una hora, lo cuento como un cambio de cuenta. Leí todos los archivos de conversación modificados desde el 1 de octubre: 3,472 archivos y 381,700 peticiones tras eliminar duplicados, sin lanzar ningún turno de modelo y sin tocar ningún inicio de sesión.

Para contar una pérdida de caché (solo en conversaciones principales) exigí cuatro condiciones: que la petición anterior tuviera al menos 30,000 tokens de contexto, que la nueva leyera menos de la mitad, que el modelo fuera el mismo y que el contexto no se hubiera reducido. Los tokens perdidos son el mínimo entre lo que escribió la petición nueva y lo que la anterior tenía en caché, y el coste adicional son esos tokens al precio de escritura menos el precio de lectura.

- Cambios entre cuentas: 44 en total, $164 en equivalente de API, el 0.4% de los $41,099 que suman esas cinco semanas.
- Cachés que simplemente caducaron porque la tarea estuvo inactiva más de una hora: $5,632, un 13.7%.
- Reiniciar la CLI en la misma cuenta conserva la caché. De 460 reinicios en menos de una hora desde la petición anterior, 374 leyeron la caché como si nada hubiera pasado; 18 fueron cambios de cuenta y 67 la perdieron porque habían cambiado el prompt de sistema, los mensajes o las herramientas.

El propio Yardlet solo había registrado seis cambios, los que hicieron sus ejecuciones programadas, y tres de ellos fueron en tareas que llevaban entre cinco y nueve horas inactivas, así que su caché ya había caducado antes del cambio. Los otros 41 los encontré en los diagnósticos. Uno de los registrados es justo el caso que me preocupaba: el 2 de noviembre a las 11:25 de la noche, una ejecución programada retomó una tarea 2.4 minutos después de su última petición, la movió, y la siguiente petición escribió 390,000 tokens, $3.02, 33 veces lo que cuesta una petición habitual de esa tarea.

De los 15 cambios que se hicieron tras topar con un límite, en 8 el límite se restablecía entre 15 y 50 minutos después. Esperar habría mantenido viva la caché. En los otros 7 faltaban varias horas o era un límite semanal. La cuenta nueva igualmente pagó la escritura, pero esperar en la antigua habría hecho que pasara la hora y caducara la caché, así que moverla no desperdició nada que la espera hubiera salvado.

La compactación automática de Claude Code se ejecutó 167 veces en esas semanas y redujo una mediana de 970,000 tokens de contexto a 90,000; la primera petición posterior escribe la caché desde cero en cualquier cuenta. Una tarea que acaba de compactarse podría moverse sin coste, aunque Yardlet todavía no lo aprovecha: la compactación ocurre dentro de un turno y un cambio nunca interrumpe un turno. Lo que no sirve de nada es esperar a que termine el turno: el tiempo de la caché cuenta desde la última petición, no desde el final del turno.

## Qué hace Yardlet ahora

Ajustes › Cuentas tiene un interruptor, «Mover tareas a una cuenta con margen», activado por defecto, y solo mueve una tarea de Claude Code cuando hacerlo no cuesta nada o la tarea no puede continuar donde está:

- Una tarea inactiva en una cuenta casi agotada se mueve una vez que su caché ha caducado, una hora después de su última petición, sin arrancar su CLI.
- Una tarea detenida por un límite se mueve y continúa en una cuenta con margen, salvo que el límite se restablezca en el día y antes de que caduque su caché. En ese caso, la tarea se queda y continúa al restablecerse. Si activé yo mismo su tarjeta, la tarea también se queda en su sitio.
- Una tarea cuya caché sigue viva se queda donde está hasta que un límite la detiene o pasa la hora. Una ejecución programada que continúa esa tarea la deja en su cuenta.

Un cambio nunca corta un turno a medias. Un segundo interruptor al lado, «Continuar automáticamente al alcanzar el límite de uso», también viene activado por defecto: una tarea de Claude Code detenida por un límite que se restablece en el día continúa sola al restablecerse, como hace la CLI en una terminal, en lugar de esperar a que yo active un interruptor en la tarjeta. Las dos opciones se complementan: una tarea cuyo límite se restablece después de que caduque su caché se mueve de inmediato a una cuenta con margen, y si se restablece antes, espera.

Esto ya está en `main` y saldrá en la próxima versión.

## Qué no puedo afirmar con estos datos

Los dólares son equivalentes de API. En una suscripción no se cobra por token, sino que cada cambio consume parte de una ventana de límite; según mi estimación aproximada, mover 500,000 tokens gasta menos de un uno por ciento de una ventana de cinco horas y mucho menos de una semanal.

Los 41 cambios no registrados se infirieron a partir de los diagnósticos, así que si el servidor descartó una caché antes de tiempo, aparecería igual. Y Yardlet no mueve tareas de Codex entre cuentas, así que no medí ninguna.

La regla está documentada en [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md) («Moving tasks to an account with room»).
