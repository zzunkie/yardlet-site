---
title: "Memoria y CPU de ocho apps de agentes de programación en un mismo Mac"
slug: agent-apps-memory-cpu
date: 2026-11-11
kind: "Medición"
description: "El 9 y el 10 de noviembre medí Yardlet 0.11.10 y otras siete apps de agentes de programación en un mismo MacBook Pro: en reposo en el primer arranque, con diez tareas transmitiendo, con veinte pestañas de navegador y durante una hora. Aquí están los números, dónde sale peor parado Yardlet, qué deja fuera la tabla y los datos en bruto."
---

Creo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

La empecé porque las apps de agentes que usaba se comían mi Mac. Con unos pocos agentes activos a la vez, las apps de Electron consumían cada vez más memoria, así que escribí una nativa. Aquello era una impresión, no una medición. El 9 y el 10 de noviembre medí Yardlet frente a las apps que la gente usa de verdad para esto, en un mismo Mac y todas de la misma manera. Esta entrada es el registro de esos dos días. Todas estas apps publican versiones con frecuencia, así que léela como una fotografía fechada, no como una clasificación.

## Qué medí

Ocho apps, cada una en su último lanzamiento público del 9 de noviembre (en el caso de T3 Code, la última que no es nightly), cada descarga verificada con su SHA-256 publicado y la notarización de Apple: Yardlet 0.11.10, Herdr 0.1.14 (con su servidor herdr-core 0.1.19), Conductor 0.93.0, cmux 0.65.2, Superset 2.0.6, T3 Code 0.1.7, Paseo 0.15.3 y Orca 1.4.254. Yardlet 0.11.11 salió después de estas pruebas y no está en la tabla. Tampoco están las apps de Codex ni de Claude: ambas arrancan en una pantalla de inicio de sesión, y esta medición se hizo sin cuentas.

Todo se ejecutó en un mismo MacBook Pro (M1 Pro, 16 GB) con macOS 15.6.1, con Docker Desktop en ejecución como suele estar en ese Mac. Cada app arrancó en una carpeta personal nueva y vacía, sin ajustes guardados ni inicio de sesión. Los comandos `claude` y `codex` fueron sustitutos: pequeños scripts que responden como las CLI reales pero sin llamar a ningún modelo, de modo que nada salía de la máquina y cada app recibía el mismo tipo de salida en streaming al mismo ritmo, unos 30 fragmentos por segundo.

La memoria es la suma de `phys_footprint`, el valor que el Monitor de Actividad muestra como Memoria, para todos los procesos que macOS imputa a la app: sus propios procesos, renderizadores web, procesos auxiliares de GPU, los servicios del sistema de WebKit que usan sus vistas web y los shells y servidores que inicia. Herdr ejecuta sus agentes mediante un servidor separado, herdr-core, que macOS no imputa a la app, así que se lo sumé a Herdr. Las CLI sustitutas quedan fuera de todos los totales. La CPU es el promedio de la muestra, tomada una vez por segundo; un 100% equivale a un núcleo completo.

## En reposo, en el primer arranque

Cada app se abrió por primera vez, se dejó sin tocar durante 60 segundos y luego se muestreó durante 120 segundos. Tres ejecuciones en orden rotatorio; se muestra la ejecución mediana.

| App | Memoria | CPU | Primera pantalla |
|---|---:|---:|---|
| Yardlet 0.11.10 | 53 MiB | 0.5% | Pantalla de inicio |
| Herdr 0.1.14 | 77 MiB | 0.9% | Ventana principal, sin inicio de sesión |
| Conductor 0.93.0 | 153 MiB | 6.0% | Ventana vacía antes de registrarse |
| cmux 0.65.2 | 193 MiB | 28.9% | Vídeo de bienvenida |
| Superset 2.0.6 | 259 MiB | 0.2% | Inicio de sesión |
| T3 Code 0.1.7 | 532 MiB | 1.2% | Bienvenida inicial |
| Paseo 0.15.3 | 537 MiB | 6.1% | Configuración inicial |
| Orca 1.4.254 | 675 MiB | 17.2% | Bienvenida inicial |

Este es el coste de la primera pantalla de cada app, que es lo que ve un usuario nuevo, no el de una app con sesión iniciada y proyectos reales. Conductor y Superset piden una cuenta para seguir adelante. cmux reproduce un vídeo de bienvenida en el primer arranque; en un segundo arranque, sin él, cmux usó 168 MiB y un 2.9%.

## Bajo carga

Los escenarios con carga necesitan una vista de chat que acepte al agente sustituto sin cuenta, así que solo tres apps los ejecutaron: Yardlet, T3 Code y Paseo. Los clics y el teclado estuvieron automatizados, iguales para cada app y con el mismo tamaño de ventana. Una ejecución por escenario.

- **Diez tareas transmitiendo:** diez tareas, cada una arrancando con un historial largo, transmiten a la vez durante unos seis minutos y medio; cinco minutos muestreados.
- **Cambio entre tareas largas:** con ese historial, se abre la siguiente tarea cada 10 segundos y se desplaza arriba y abajo durante cinco minutos.
- **Veinte pestañas de navegador:** veinte páginas públicas reales (repositorios, pull requests e issues de GitHub; documentación de Apple, Python, MDN, React, Tailwind, Next.js, Kubernetes y TypeScript; dos artículos de Wikipedia, Stack Overflow, Hacker News, Reddit y las páginas de Vercel, Figma y MacBook Pro) en el navegador integrado de la app; un minuto para estabilizarse y luego dos minutos muestreados.
- **Sesión de una hora:** en ese estado, con las veinte pestañas todavía abiertas, tres tareas reciben un nuevo turno de streaming de dos minutos cada 5 minutos, el navegador pasa a la siguiente pestaña cada 30 segundos y, entretanto, se abre la siguiente tarea y se desplaza cada 10 segundos.

| Escenario | Yardlet 0.11.10 | T3 Code 0.1.7 | Paseo 0.15.3 |
|---|---:|---:|---:|
| Diez tareas transmitiendo | 214 MiB · 45% | 867 MiB · 47% | 987 MiB · 67% |
| Cambio entre tareas largas | 275 MiB · 7% | 774 MiB · 8% | 845 MiB · 10% |
| Veinte pestañas de navegador | 2,474 MiB · 1.6% | sin navegador | 4,227 MiB · 90% |
| Una hora, memoria inicio → fin | 1,793 → 1,847 MiB | 798 → 908 MiB | 4,361 → 4,362 MiB |
| Una hora, CPU | 16% | 16% | 100% |

La memoria en las tres primeras filas es la mediana de la muestra. Las filas de una hora muestran la memoria del primer y del último minuto y la CPU media. Yardlet se ejecutó durante dos horas; se muestra su primera hora, y terminó la segunda en 1,904 MiB. Yardlet contó un proceso en los dos primeros escenarios y 27 en el del navegador; Paseo contó 56 allí.

T3 Code no tiene navegador integrado, así que su sesión de una hora no lleva pestañas, mientras que las de Yardlet y Paseo llevan veinte. Su menor memoria ahí no es una comparación en igualdad de condiciones con Yardlet; la comparación con navegador es Yardlet frente a Paseo. T3 Code también usó el sustituto de Claude Code, porque su ruta de Codex exige iniciar sesión en ChatGPT; Yardlet y Paseo usaron el de Codex.

## Dónde sale peor parado Yardlet

- En reposo, la pantalla de inicio de sesión de Superset usó menos CPU que Yardlet: 0.16% frente a 0.48%.
- Yardlet es la única de estas apps que arranca una CLI de agente al abrirse, un Codex app-server que lee la cuenta. Aquí era el sustituto y quedó fuera del total. El real añade su propia memoria.
- Veinte pestañas le costaron a Yardlet 2.5 GB, la mayor parte en los renderizadores web de su navegador. Es menos que los 4.2 GB de Paseo con las mismas páginas, pero es la cifra más alta de Yardlet en esta entrada. No ejecuté la sesión de una hora de Yardlet sin pestañas, así que la tabla no puede decirte cuánto consume en una hora si nunca abres el navegador.
- En la sesión de dos horas, el hilo principal de Yardlet estuvo ocupado un cuarto de segundo o más 264 veces, 122 de ellas en la primera hora. La mediana fue de 0.28 segundos y la más larga de 0.44 segundos. Yardlet registra estas pausas por sí mismo; las demás apps no, así que no pude compararlas.

## Lo que esto no te dice

Las CLI de los agentes eran sustitutos. No se midieron modelos reales, salidas reales de agentes ni apps con sesión iniciada, y una CLI real añade su propia memoria en todas las apps. Tampoco se midieron el tiempo de arranque ni cuán fluida se siente cada app.

Es un solo Mac. La máquina virtual de Docker Desktop ocupaba unos 4.8 GB en él, así que había poca memoria libre, sobre todo en los escenarios bajo carga, y la CPU puede marcar algo más que en un Mac más holgado. Cada escenario bajo carga se ejecutó una sola vez.

Herdr, cmux y Orca solo se midieron en reposo esta vez. Muestran los agentes en una terminal, lo cual sería una comparativa distinta a la de una vista de chat, y me quedé sin tiempo para hacerla. Conductor y Superset exigen una cuenta antes de mostrar nada más.

## Comprobarlo tú mismo

Todo lo que respalda las tablas está junto a esta entrada:

- [runs.csv](/blog/assets/agent-apps-memory-cpu/runs.csv): cada ejecución, con la memoria mediana y máxima, la CPU media y del percentil 95, el número de procesos y la carga media. Incluye los segundos arranques, Yardlet medido de nuevo junto a Herdr más tarde esa noche, y dos ejecuciones que excluí. Esas dos se detuvieron en un diálogo de macOS «No se encontró el llavero» que aparece con una carpeta personal vacía y que un usuario con llavero de inicio de sesión nunca ve, así que volví a medir esas apps.
- [fake-codex.py](/blog/assets/agent-apps-memory-cpu/fake-codex.py) y [fake-claude.py](/blog/assets/agent-apps-memory-cpu/fake-claude.py): los sustitutos tal como los usé. Partieron de los que están en [scripts/perf-bench](https://github.com/zzunkie/yardlet/tree/main/scripts/perf-bench) del repositorio de Yardlet, con unas pocas respuestas adicionales que piden las apps.
- [sample-group.swift](/blog/assets/agent-apps-memory-cpu/sample-group.swift): el muestreador. Una vez por segundo lee `phys_footprint` y el tiempo de CPU con `proc_pid_rusage` para todos los procesos bajo el paquete de la app o imputados a ella por macOS.
- [La tabla como una sola imagen](/blog/assets/agent-apps-memory-cpu/table.png).

Para repetir las pruebas en reposo en tu propio Mac, descarga cada versión y comprueba su SHA-256 y notarización, arráncala con `HOME` y `CFFIXED_USER_HOME` apuntando a una carpeta vacía y con los sustitutos primero en `PATH`, cancela el diálogo del llavero si aparece, espera 60 segundos y ejecuta el muestreador durante 120.

Si vuelvo a medir esto, será una entrada nueva con su fecha en lugar de editar esta.
