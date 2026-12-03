---
title: "Iniciar cada tarea de agente en la cuenta con margen disponible"
slug: accounts-with-room-left
date: 2026-11-04
description: "Tengo cuentas de trabajo y personales para Claude Code y Codex. Yardlet lee los límites de cada cuenta desde la propia CLI e inicia cada tarea en la que tiene margen disponible, en lugar de preguntarme cada vez."
---

Desarrollo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

Tengo más de una cuenta para cada agente, de trabajo y personales, y suelo llevar unas diez sesiones abiertas a la vez. El 1 de noviembre mis sesiones llegaron al límite tres veces: un límite de cinco horas a las 5:21 de la mañana, «You've hit your weekly limit · resets 3am» a las 9:27 de la noche y otro límite de cinco horas a las 10:57. Todas las veces la pregunta era la misma: ¿a qué cuenta le queda margen?

## Los límites de cada cuenta, leídos desde la CLI

En Ajustes › Cuentas aparece cada cuenta iniciada con sus ventanas de cinco horas y semanal, y la hora a la que se restablece cada una. Yardlet no llama a los proveedores con un token propio. Pregunta a cada CLI con la sesión que esa CLI ya tiene iniciada: a Claude Code mediante su petición de control `get_usage`, que no ejecuta ningún turno de modelo; a Codex mediante la lectura de límites de su App Server; y a Antigravity CLI mediante `agy --print /usage`. Si una CLI no informa de un límite, se muestra como no disponible, nunca como cero.

## La tarea elige la cuenta

El selector de cuenta de una tarea nueva viene en Automático salvo que elija otra. Una tarea iniciada por un agente (una tarea hija o un subagente), una sugerencia que acepto o una tarea nueva que empiezo en Automático va a la cuenta con más margen disponible, y las tareas que se inician a la vez se reparten entre las cuentas. La tarjeta de la tarea indica cuál se eligió y por qué:

```text Task card
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

La cuenta se guarda con la tarea cuando empieza, así que si la retomas más tarde, sigue usando la misma.

Las ejecuciones programadas lo comprueban antes de arrancar. Si a la cuenta que iba a usar una ejecución le queda un 10% o menos en alguna ventana, la ejecución arranca en la cuenta con más margen; y si todas están casi agotadas, en la que se libere antes. La línea de esa ejecución en el historial del calendario indica qué cuenta usó y a cuál sustituyó.

Otros dos detalles menores salieron de toparme yo mismo con estos límites. Desde 0.11.7, una tarjeta de límite de Claude ofrece Reanudar en cuanto se restablece el límite, para que no tenga que escribir «continue» cuando vuelvo. Desde 0.11.8, elegir otra cuenta en una tarea que está trabajando se aplica al terminar el turno, y lo que envíe mientras tanto va a la cuenta nueva. Antes, si había un turno en curso, ese cambio se ignoraba sin avisar.

## Qué agentes admiten más de una cuenta

- **Claude Code:** sí, una carpeta `CLAUDE_CONFIG_DIR` por cuenta. Las carpetas que crea Yardlet comparten el historial de conversaciones de la carpeta predeterminada, así que una tarea puede moverse a otra cuenta y conservar su conversación.
- **Codex:** sí, un `CODEX_HOME` por cuenta. Cada carpeta guarda su propio historial, así que una cuenta adicional solo entra en la asignación automática si la incluyo.
- **Kimi Code y Grok Build:** sí, con `KIMI_CODE_HOME` y `GROK_HOME`, igual que Codex.
- **Cursor Agent y Antigravity CLI:** no. Cada uno guarda su inicio de sesión en un único elemento fijo del Llavero.

## Lo que no hace

En todas las cuentas he iniciado sesión yo mismo desde la propia CLI de cada agente. Yardlet no crea cuentas, no copia inicios de sesión de una carpeta a otra ni mueve un turno en curso; solo decide dónde empieza la siguiente tarea.

Las reglas están en [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md) («Automatic account assignment») y [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md).
