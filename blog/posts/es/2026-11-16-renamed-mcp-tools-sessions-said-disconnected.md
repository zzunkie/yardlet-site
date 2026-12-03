---
title: "Renombré las herramientas MCP y 8 de 20 sesiones retomadas dieron el servidor por caído"
slug: renamed-mcp-tools-sessions-said-disconnected
date: 2026-11-16
description: "Tras unificar las herramientas MCP por cuenta en herramientas únicas, 8 de 20 sesiones retomadas de Claude Code informaron de que el servidor estaba desconectado y dejaron de invocar herramientas, aunque nunca se cayó."
---

A las 02:30 del 8 de noviembre instalé una nueva compilación de [Yardlet](https://github.com/zzunkie/yardlet) en mi Mac y reinicié la app. Yardlet es una app gratuita y de código abierto para Mac que desarrollo para ejecutar agentes de programación como Claude Code y Codex en paralelo en una sola ventana. Tras el reinicio, las sesiones de Claude Code se reanudaron.

A las 03:10 le escribí en coreano a mi sesión coordinadora (el agente que reparte trabajo al resto): «Todas las sesiones dicen que se desconectaron. ¿Qué pasa?». A las 03:13 volví a escribirle: «Es la primera vez que dicen eso al reanudarse».

Al principio la coordinadora dijo que se trataba de limpieza tras el reinicio y que se recuperaría solo. Poco después rectificó y frenó el lanzamiento de Yardlet 0.11.10 justo antes de publicarlo hasta aclarar la causa.

## Por qué cambiaron los nombres de las herramientas

Yardlet levanta su propio servidor MCP para los agentes que inicia, con conectores como Gmail, Google Calendar y Google Drive. Hasta el 8 de noviembre, cada cuenta recibía su propia copia de cada herramienta, con el nombre de la cuenta incrustado en el identificador. Como tengo 6 cuentas de Google conectadas, 39 funciones repartidas entre 6 cuentas sumaban 234 herramientas solo de Google, un 45% de las 517 en total.

Tantas copias estorbaban cuando un agente buscaba herramientas: en una búsqueda de Codex, 8 huecos quedaban ocupados por copias de la misma función para distintas cuentas, desplazando otras herramientas que el agente necesitaba.

El cambio consistió en exponer una sola herramienta por función, con un argumento obligatorio `account` en lugar de meter la cuenta en el nombre. Con ese cambio, las 517 herramientas pasaron a 322, y la lista de nombres de herramientas que Claude Code carga en cada sesión se acortó un 42%. El motivo principal era la precisión, no el coste, aunque las listas de permisos y las skills que nombraban las herramientas antiguas tuvieron que actualizarse a los nombres nuevos. Cuando la sesión coordinadora me explicó el cambio el 6 de noviembre, respondí: «Ah, entonces la forma nueva es mucho mejor».

## Qué vieron de verdad las 20 sesiones retomadas

Una vez frenado el lanzamiento de 0.11.10, una sesión investigadora aparte revisó las 20 sesiones retomadas. En todas ellas, las 322 herramientas estaban disponibles y no había servidores MCP fallidos ni pendientes (`failedMcpServers` y `pendingMcpServers` estaban vacíos). Todas las sesiones que probaron a invocar una herramienta tras el aviso funcionaron sin problemas; una de ellas llegó a hacer 88 llamadas.

Las herramientas que faltaban eran 195: exactamente los antiguos nombres por cuenta que acabábamos de fusionar. Multiplicar 39 funciones por 5 copias eliminadas da 195, igual que 517 menos 322.

El aviso de desconexión venía de cómo Claude Code describe las herramientas diferidas ausentes al reanudar. Cuando las herramientas diferidas de una sesión retomada ya no aparecen en la lista, Claude Code las marca con el texto «MCP server disconnected», al margen del estado real del servidor. Cuando faltan más de 30, abrevia la lista a `mcp__yardlet__* (195)`. Junto a «MCP server disconnected», esa línea da a entender que se ha caído el servidor entero.

De las 20 sesiones retomadas, 8 dijeron que estaban desconectadas y no intentaron ni una sola llamada. En su lugar, buscaron rodeos para sustituir herramientas que seguían funcionando.

Una sesión coordinadora tenía un despliegue aprobado para pasárselo a la sesión responsable de ese trabajo. Al creer que las herramientas habían desaparecido, ejecutó el despliegue ella misma. Todo salió bien y solo cambió quién lo hizo. La sesión de promoción dijo que las herramientas del navegador habían desaparecido y pospuso una comprobación en Search Console hasta que otra sesión le escribió para decirle que seguían funcionando.

## Un segundo problema en los registros de conversación

Al revisar las sesiones también apareció un segundo problema derivado del cambio de nombre. Claude Code guarda las definiciones de herramientas que cargó una sesión en el registro de conversación (`deferred_tools_record`) y las reutiliza al reanudarla. Las sesiones que habían cargado una herramienta de Google antes de la actualización seguían teniendo la definición antigua sin el argumento `account`, así que se rechazó su primera llamada. Eso ocurrió en 3 de 17 sesiones.

Yardlet no edita los registros de conversación propios de los agentes para corregir esto, porque esos registros pertenecen al agente. En su lugar, una llamada rechazada ahora indica los valores válidos de `account` en la respuesta de error, de modo que la siguiente llamada se recupera en un solo paso. Ese cambio entró en el [pull request #613](https://github.com/zzunkie/yardlet/pull/613), y Yardlet 0.11.10 se publicó esa misma tarde. Las notas de lanzamiento de 0.11.10 también avisan de que las tareas de Claude Code reanudadas desde antes de la actualización pueden avisar una vez de que las herramientas de Yardlet se desconectaron.

Al repasar el registro de aquella noche, queda claro que renombrar una herramienta cambió lo que el cliente le contaba al agente, y no solo lo que este podía invocar. Esas 8 sesiones se fiaron de la línea de estado sin probar una llamada, mientras que en las llamadas rechazadas bastó un mensaje de error indicando qué argumento enviar para que el agente se recuperara solo.
