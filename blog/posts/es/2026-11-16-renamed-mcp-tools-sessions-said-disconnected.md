---
title: "Renombré mis herramientas MCP y 8 de 20 sesiones retomadas decidieron que el servidor estaba caído"
slug: renamed-mcp-tools-sessions-said-disconnected
date: 2026-11-16
description: "Después de fusionar las herramientas MCP por cuenta en herramientas únicas, 8 de 20 sesiones retomadas de Claude Code informaron de que el servidor estaba desconectado y dejaron de llamar a herramientas, aunque el servidor nunca se cayó."
---

A las 02:30 del 8 de noviembre instalé una nueva compilación de [Yardlet](https://github.com/zzunkie/yardlet) en mi Mac y reinicié la app. Yardlet es una app para Mac gratuita y de código abierto que creo para ejecutar agentes de programación como Claude Code y Codex en paralelo en una sola ventana. Tras el reinicio, mis sesiones de Claude Code se reanudaron.

A las 03:10 le escribí en coreano a mi sesión coordinadora (una sesión de agente que reparte trabajo a las demás sesiones): «Todas las sesiones dicen que se desconectaron. ¿Qué pasa?». A las 03:13 volví a escribir: «Es la primera vez que las sesiones dicen eso al reanudarse».

La coordinadora al principio dijo que era limpieza tras el reinicio y que se recuperaría solo. Luego volvió para decir que se equivocaba y frenó el lanzamiento de Yardlet 0.11.10 justo antes de publicarlo hasta entender la causa.

## Por qué cambiaron los nombres de las herramientas

Yardlet ejecuta su propio servidor MCP para los agentes que inicia, con conectores como Gmail, Google Calendar y Google Drive. Hasta el 8 de noviembre, cada cuenta de conector recibía su propia copia de cada herramienta, con la cuenta incluida en el nombre de la herramienta. Tengo 6 cuentas de Google conectadas. Tener 39 funciones repartidas en 6 cuentas daba 234 herramientas solo de Google, un 45% de las 517 herramientas en total.

Tener todas esas copias estorbaba cuando un agente buscaba herramientas. En una búsqueda de herramientas de Codex, 8 espacios volvían ocupados por copias por cuenta de la misma función, desplazando otras herramientas que el agente necesitaba.

El cambio consistió en exponer una sola herramienta por función, con un argumento obligatorio `account` en lugar de meter la cuenta en el nombre. Con ese cambio, las 517 herramientas pasaron a 322, y la lista de nombres de herramientas que Claude Code carga en cada sesión se acortó un 42%. El motivo principal era la precisión, no el coste, aunque las listas de permisos y las skills que nombraban las herramientas antiguas tuvieron que pasarse a los nombres nuevos. Cuando mi sesión coordinadora me explicó el cambio el 6 de noviembre, respondí: «Ah, entonces la forma nueva es mucho mejor».

## Lo que realmente vieron las 20 sesiones retomadas

Una vez frenado el lanzamiento de 0.11.10, una sesión investigadora aparte revisó las 20 sesiones retomadas. En todas ellas, las 322 herramientas estaban ahí y no había servidores MCP fallidos ni pendientes (`failedMcpServers` y `pendingMcpServers` estaban vacíos). Cada sesión que realmente llamó a una herramienta después del aviso tuvo éxito, y una sesión hizo 88 llamadas.

Las herramientas que habían desaparecido eran 195, y eran únicamente los antiguos nombres por cuenta que se habían fusionado. Multiplicar 39 funciones por 5 copias por cuenta eliminadas da 195, lo mismo que 517 menos 322.

El aviso de desconexión venía de cómo Claude Code describe las herramientas diferidas ausentes al reanudar. Cuando las herramientas diferidas de una sesión retomada ya no están en la lista de herramientas, Claude Code las describe como herramientas cuyo «MCP server disconnected», sea cual sea el estado real del servidor. Cuando hay más de 30, acorta la lista a `mcp__yardlet__* (195)`. Junto a «MCP server disconnected», esa línea se lee como si se hubiera caído el servidor entero.

De las 20 sesiones retomadas, 8 dijeron que estaban desconectadas y no intentaron ni una sola llamada. En su lugar, buscaron rodeos para sustituir herramientas que seguían funcionando.

Una sesión coordinadora tenía un despliegue aprobado para entregárselo a la sesión dueña de ese trabajo. Creyendo que las herramientas ya no estaban, ejecutó el despliegue ella misma. El resultado salió bien y solo cambió quién lo hizo. Mi sesión de promoción dijo que las herramientas del navegador habían desaparecido y pospuso una comprobación en Search Console hasta que otra sesión le escribió para decirle que las herramientas seguían funcionando.

## Un segundo problema en los registros de conversación

Al revisar las sesiones también apareció un segundo problema derivado del cambio de nombre. Claude Code guarda las definiciones de herramientas que cargó una sesión en el registro de conversación (`deferred_tools_record`) y las reutiliza al reanudar la sesión. Las sesiones que habían cargado una herramienta de Google antes de la actualización seguían teniendo la definición antigua sin el argumento `account`, así que su primera llamada fue rechazada. Eso ocurrió en 3 de 17 sesiones.

Yardlet no edita los registros de conversación propios de los agentes para corregir esto, porque esos registros pertenecen al agente. En su lugar, una llamada rechazada ahora indica los valores válidos de `account` en la respuesta de error, de modo que la siguiente llamada se recupera en un solo paso. Ese cambio entró en el [pull request #613](https://github.com/zzunkie/yardlet/pull/613), y Yardlet 0.11.10 salió al público esa misma tarde. Las notas de lanzamiento de 0.11.10 también avisan de que las tareas de Claude Code continuadas desde antes de la actualización pueden decir una vez que las herramientas de Yardlet se desconectaron.

Mirando atrás el registro de aquella noche, renombrar una herramienta cambió lo que el cliente le contaba al agente, no solo lo que el agente podía invocar. Esas 8 sesiones confiaron en la línea de estado en lugar de probar una llamada, mientras que en las llamadas rechazadas un mensaje de error que indica qué enviar a cambio permitió al agente recuperarse por sí solo.
