---
title: "Memoria y CPU de ocho apps de agentes de programación en un mismo Mac"
slug: agent-apps-memory-cpu
date: 2026-11-11
kind: "Medición"
description: "El 9 y el 10 de noviembre medí Yardlet 0.11.10 y otras siete apps de agentes de programación en un mismo MacBook Pro: en reposo en el primer arranque, con diez tareas en streaming, con veinte pestañas de navegador y durante una hora. Incluye los resultados, dónde sale peor parado Yardlet, qué deja fuera la tabla y los datos en bruto."
---

Desarrollo [Yardlet](https://github.com/zzunkie/yardlet), una app gratuita y de código abierto para Mac que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

La empecé porque las apps de agentes que usaba se comían los recursos del Mac. Con unos pocos agentes activos a la vez, las apps de Electron consumían cada vez más memoria, así que programé una nativa. Pero eso era solo una impresión, no una medición. El 9 y el 10 de noviembre medí Yardlet frente a las apps que de verdad se usan para esto, en el mismo Mac y en igualdad de condiciones. Aquí recojo los resultados de esos dos días. Como todas estas apps sacan versiones nuevas con frecuencia, conviene leerlo como una foto fija con fecha y no como un ranking.

## Qué medí

Ocho apps, cada una en su última versión pública del 9 de noviembre (en el caso de T3 Code, la última que no es nightly), con cada descarga verificada mediante su SHA-256 oficial y la notarización de Apple: Yardlet 0.11.10, Herdr 0.1.14 (con su servidor herdr-core 0.1.19), Conductor 0.93.0, cmux 0.65.2, Superset 2.0.6, T3 Code 0.1.7, Paseo 0.15.3 y Orca 1.4.254. Yardlet 0.11.11 salió después de estas pruebas y no está en la tabla. Tampoco entran las apps de Codex ni de Claude: ambas arrancan en una pantalla de inicio de sesión, y esta medición se hizo sin cuentas.

Todo se ejecutó en un mismo MacBook Pro (M1 Pro, 16 GB) con macOS 15.6.1 y Docker Desktop abierto, tal como suele estar en ese equipo. Cada app arrancó en una carpeta de usuario nueva y vacía, sin configuración previa ni sesión iniciada. Para `claude` y `codex` usé scripts sustitutos que responden como las CLI reales sin llamar a ningún modelo. Así nada salía de la máquina y cada app recibía el mismo tipo de salida en streaming al mismo ritmo, unos 30 fragmentos por segundo.

La memoria es la suma de `phys_footprint`, el valor que el Monitor de Actividad muestra como Memoria, para todos los procesos que macOS atribuye a la app: sus propios procesos, renderizadores web, procesos auxiliares de GPU, los servicios del sistema de WebKit que usan sus vistas web y los shells y servidores que inicia. Herdr ejecuta sus agentes mediante un servidor aparte, herdr-core, que macOS no atribuye a la app, así que se lo sumé a Herdr. Las CLI sustitutas quedan fuera de todos los totales. La CPU es el promedio de la muestra, tomada una vez por segundo; un 100% equivale a un núcleo completo.

## En reposo, en el primer arranque

Abrí cada app por primera vez, la dejé sin tocar durante 60 segundos y luego tomé muestras durante 120 segundos. Hice tres ejecuciones en orden rotatorio y la tabla muestra la mediana.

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

Estas cifras reflejan el coste de la primera pantalla que ve un usuario nuevo, no el de una app con sesión iniciada y proyectos reales. Conductor y Superset piden una cuenta para avanzar. cmux reproduce un vídeo de bienvenida en el primer arranque; en el segundo, ya sin el vídeo, bajó a 168 MiB y un 2.9%.

## Bajo carga

Los escenarios bajo carga necesitan una vista de chat que acepte el agente sustituto sin cuenta, así que solo pasaron por ellos tres apps: Yardlet, T3 Code y Paseo. Automaticé los clics y la entrada de teclado por igual en las tres, con el mismo tamaño de ventana y una ejecución por escenario.

- **Diez tareas en streaming:** diez tareas, cada una con un historial largo de partida, reciben salida en streaming a la vez durante unos seis minutos y medio (con cinco minutos de muestreo).
- **Cambio entre tareas largas:** con ese mismo historial, se abre la siguiente tarea cada 10 segundos y se hace scroll arriba y abajo durante cinco minutos.
- **Veinte pestañas de navegador:** veinte páginas públicas reales (repositorios, pull requests e issues de GitHub; documentación de Apple, Python, MDN, React, Tailwind, Next.js, Kubernetes y TypeScript; dos artículos de Wikipedia, Stack Overflow, Hacker News, Reddit y las páginas de Vercel, Figma y MacBook Pro) en el navegador integrado de la app; un minuto de estabilización y dos minutos de muestreo.
- **Sesión de una hora:** en ese estado, con las veinte pestañas todavía abiertas, tres tareas reciben un nuevo turno de streaming de dos minutos cada 5 minutos, el navegador pasa a la siguiente pestaña cada 30 segundos y, entre medias, se abre la siguiente tarea y se hace scroll cada 10 segundos.

| Escenario | Yardlet 0.11.10 | T3 Code 0.1.7 | Paseo 0.15.3 |
|---|---:|---:|---:|
| Diez tareas en streaming | 214 MiB · 45% | 867 MiB · 47% | 987 MiB · 67% |
| Cambio entre tareas largas | 275 MiB · 7% | 774 MiB · 8% | 845 MiB · 10% |
| Veinte pestañas de navegador | 2,474 MiB · 1.6% | sin navegador | 4,227 MiB · 90% |
| Una hora, memoria inicio → fin | 1,793 → 1,847 MiB | 798 → 908 MiB | 4,361 → 4,362 MiB |
| Una hora, CPU | 16% | 16% | 100% |

La memoria en las tres primeras filas es la mediana de la muestra. Las filas de una hora muestran la memoria del primer y del último minuto y la CPU media. En el caso de Yardlet la prueba duró dos horas: la tabla recoge la primera, y la segunda terminó en 1,904 MiB. Yardlet mantuvo un solo proceso en los dos primeros escenarios y 27 en el del navegador, frente a los 56 de Paseo.

T3 Code no tiene navegador integrado, así que su sesión de una hora no lleva pestañas, mientras que las de Yardlet y Paseo llevan veinte. Por eso su menor consumo de memoria no es comparable directamente con el de Yardlet; con navegador, la comparación justa es Yardlet frente a Paseo. T3 Code también usó el sustituto de Claude Code, porque su integración con Codex exige iniciar sesión en ChatGPT; Yardlet y Paseo usaron el de Codex.

## Dónde sale peor parado Yardlet

- En reposo, la pantalla de inicio de sesión de Superset usó menos CPU que Yardlet: 0.16% frente a 0.48%.
- Yardlet es la única de estas apps que arranca una CLI de agente al abrirse: un Codex app-server que lee la cuenta. Aquí se usó el sustituto y quedó fuera del total, pero el proceso real suma su propia memoria.
- Veinte pestañas le costaron a Yardlet 2.5 GB, la mayor parte en los renderizadores web de su navegador. Es menos que los 4.2 GB de Paseo con las mismas páginas, pero es la cifra más alta de Yardlet en esta entrada. No ejecuté la sesión de una hora de Yardlet sin pestañas, así que la tabla no refleja cuánto consume en una hora si no abres el navegador.
- En la sesión de dos horas, el hilo principal de Yardlet estuvo ocupado un cuarto de segundo o más 264 veces, 122 de ellas en la primera hora. La mediana fue de 0.28 segundos y la más larga de 0.44 segundos. Yardlet registra estas pausas de serie; las demás apps no, así que no pude compararlas.

## Qué deja fuera esta medición

Las CLI de los agentes eran sustitutos. No medí modelos reales, salidas reales de agentes ni apps con sesión iniciada, y una CLI real suma su propia memoria en todas las apps. Tampoco medí el tiempo de arranque ni la fluidez real al usar cada app.

Todo se probó en un solo Mac. La máquina virtual de Docker Desktop ocupaba unos 4.8 GB, así que quedaba poca memoria libre, sobre todo bajo carga, y la CPU puede marcar algo más que en un equipo más holgado. Además, cada escenario bajo carga se ejecutó una sola vez.

A Herdr, cmux y Orca solo las medí en reposo. Ejecutan los agentes en una terminal, lo que exige una comparativa distinta a la de una vista de chat, y no tuve tiempo de montarla. Conductor y Superset exigen una cuenta antes de dejar pasar de la primera pantalla.

## Para comprobarlo por tu cuenta

Todos los archivos de los que salen estas tablas acompañan a esta entrada:

- [runs.csv](/blog/assets/agent-apps-memory-cpu/runs.csv): cada ejecución, con la memoria mediana y máxima, la CPU media y del percentil 95, el número de procesos y la carga media. Incluye los segundos arranques, Yardlet medido de nuevo junto a Herdr más tarde esa noche, y dos ejecuciones que excluí. Esas dos se detuvieron en un cuadro de diálogo de macOS («No se encontró el llavero») que solo aparece con una carpeta de usuario vacía y que un usuario con llavero de inicio de sesión nunca ve, así que repetí esas mediciones.
- [fake-codex.py](/blog/assets/agent-apps-memory-cpu/fake-codex.py) y [fake-claude.py](/blog/assets/agent-apps-memory-cpu/fake-claude.py): los sustitutos tal como los usé. Partieron de los que están en [scripts/perf-bench](https://github.com/zzunkie/yardlet/tree/main/scripts/perf-bench) del repositorio de Yardlet, con unas pocas respuestas adicionales que piden las apps.
- [sample-group.swift](/blog/assets/agent-apps-memory-cpu/sample-group.swift): el muestreador. Una vez por segundo lee `phys_footprint` y el tiempo de CPU con `proc_pid_rusage` para todos los procesos dentro del paquete de la app o que macOS le atribuye.
- [La tabla como una sola imagen](/blog/assets/agent-apps-memory-cpu/table.png).

Para repetir las pruebas en reposo en tu Mac, descarga cada versión, comprueba su SHA-256 y su notarización, arráncala con `HOME` y `CFFIXED_USER_HOME` apuntando a una carpeta vacía y con los sustitutos al principio de `PATH`, cierra el aviso del llavero si sale, espera 60 segundos y ejecuta el muestreador durante 120.

Si vuelvo a repetir estas mediciones, publicaré una entrada nueva con su fecha en lugar de editar esta.
