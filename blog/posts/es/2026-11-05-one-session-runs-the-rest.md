---
title: "Hablo con una sola sesión y ella dirige al resto"
slug: one-session-runs-the-rest
date: 2026-11-05
description: "Andrej Karpathy escribió que ahora solo habla con Claude y que hizo tres cosas a mano. El propio desarrollo de Yardlet lleva semanas funcionando igual: una sesión continua con la que hablo, sesiones hijas que ella abre y unos pocos puntos donde sigo diciendo que sí. Casi nada de lo que todavía recae en mí consiste en aprobar; casi todo es leer."
---

Desarrollo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

La semana pasada Andrej Karpathy [montó HackerTube](https://karpathy.bearblog.dev/hacker-tube/) en una mañana y añadió una nota sobre cómo trabaja ahora: «Ya no hago nada que se parezca a la ingeniería tradicional (leer/escribir código, ejecutar comandos en una terminal, etc.), solo hablo con Claude y dejo que lo haga todo». El trabajo manual en ese proyecto fueron tres cosas: una clave de API en una pantalla de Google Cloud, un VPS y un dominio. Me sonó familiar: llevo unas semanas trabajando así en el propio Yardlet, así que le pedí a una sesión que comparara ambos enfoques y me dijera en qué se diferencian.

## Una sola sesión con la que hablo

Suelo tener unas diez tareas abiertas a la vez en Yardlet. Una de ellas es una sesión coordinadora para el proyecto Yardlet que lleva activa desde mediados de octubre. No le paso código. Le digo cosas como «la lista de correo debería abrirse plegada cuando hay varias cuentas» o «¿se está corrigiendo la aprobación de comandos largos en el teléfono?», y ella abre tareas hijas, cada una como una sesión independiente en su propio worktree, revisa lo que devuelven, fusiona sus pull requests en `main`, compila una versión firmada y la deja lista como actualización en mis Macs.

Dos cifras de mis propios registros muestran cuánto de lo que digo pasa por esa única sesión. Del 16 al 31 de octubre envié 128 mensajes desde el teléfono a tareas en el Mac. De esos, 45 (el 35%) fueron a la sesión coordinadora; la siguiente tarea con más actividad recibió 13. En esas dos semanas respondí cero solicitudes de aprobación y cero preguntas desde el teléfono.

Anoche fue una muestra bastante fiel de un día normal. Entre mi «Ya instalé la actualización» y «archiva las terminadas», la sesión coordinadora fusionó un lote de pull requests, compiló y preparó una versión firmada y mandó a nuevas tareas hijas dos fallos que habían detectado las anteriores. Lo que me tocó hacer ese día fue: pegar la clave SSH de este Mac en un PC con Windows, comprobar si realmente apareció una notificación en pantalla, aprobar un correo de prueba e instalar la compilación. La lista de Karpathy era una clave de API, un servidor y un dominio. Las dos listas se reducen a cosas que requieren mis manos o mis cuentas, hechas mientras el agente sigue trabajando.

## En qué se diferencia

**Una sesión que dura semanas.** HackerTube tardó unas dos horas. Mi sesión coordinadora lleva el proyecto desde mediados de octubre, y lo que le da continuidad es un archivo de traspaso junto al código, no la memoria de la sesión: una sección fechada por día con lo que se fusionó, qué compilación está preparada en qué Mac, qué espera a CI y qué depende de mí. Si hay un reinicio o una compactación, la sesión arranca desde ese archivo. Mantenerla viva tanto tiempo consiste sobre todo en mantener ese archivo al día.

**Los trabajadores son sesiones independientes.** Karpathy hizo que Claude repartiera instancias de Sonnet sobre los comentarios de Hacker News con la función Workflow de Claude Code, que ejecuta a sus trabajadores desde dentro de la sesión que los inició. Mis tareas hijas son sesiones completas con su propio worktree y su propio historial. Aparecen en la barra lateral junto a todo lo demás, y puedo abrir cualquiera y hablar directamente con ella sin pasar por la coordinadora. Eso facilita intervenir, pero también es de donde sale la lectura extra.

**Mantuve unos pocos puntos donde digo que sí.** Karpathy le dio a Claude la IP del servidor y le dejó desplegar, lo cual encaja en una web personal sin cuentas y sin riesgo de romperle nada a nadie. Yo dejo que la sesión coordinadora fusione y compile por su cuenta, pero un despliegue en producción, un lanzamiento público, cualquier cosa que vayan a ver otras personas y borrar datos siguen esperando un sí explícito mío, porque un error ahí afecta a quienes usan la app o trabajan conmigo. El 28 de octubre un agente preguntó si una frase debía ir en la web y en el README. Respondí con una reflexión de una línea que en realidad era una pregunta; lo interpretó como un sí, desplegó la web y fusionó el cambio en el README. Desde entonces un agente solo actúa ante un sí claro o una instrucción inequívoca.

## Hasta dónde llegar

Al leer su nota, la pregunta que me hice fue si soltar aún más las riendas. Así que pedí a una sesión que contara qué seguía recayendo en mí.

No eran aprobaciones. Llevaba dos semanas sin aprobar nada desde el teléfono y aquella mañana ninguna tarea esperaba un sí mío. Era lectura. Tenía once tareas sin leer en la barra lateral, y siete de ellas eran tareas hijas. Una tarea hija informa a la sesión que la inició antes de terminar, así que cuando yo abría una, su resultado ya le había llegado a la coordinadora y yo lo había visto en su informe. Estaba leyendo el mismo resultado dos veces.

La causa está en cómo Yardlet marca las tareas como leídas: una tarea solo se marca como leída cuando se abre en una ventana, no cuando otra sesión lee su resultado mediante una herramienta. Quitar esa marca cuando la coordinadora lee una hija arreglaría mi barra lateral, pero decidí no hacerlo. Cambiaría lo que ve cualquier usuario de Yardlet sin avisar, y quien lea los resultados de las hijas directamente se los perdería. Encaja con mi forma de trabajar, y puede que a otros no les guste, así que se queda fuera de la app.

Al final puse la solución en mi archivo de instrucciones: la sesión que inició una tarea hija la archiva en cuanto el trabajo se ha integrado y no queda nada pendiente de mí, e indica en su informe qué archivó. Siguen en el archivo por si quiero consultarlas, y las terminadas dejan de acumularse en mi lista de no leídas.

Con eso queda lo que describió Karpathy: una sesión con la que hablo, una lista corta de cosas que solo puedo hacer yo, hechas entre medias de su trabajo, y un sí mío allí donde un error afectaría a otras personas. Yardlet es la ventana donde conviven esas sesiones, y la coordinadora dirige a las demás con las mismas herramientas de tareas que tiene cualquier agente en Yardlet.
