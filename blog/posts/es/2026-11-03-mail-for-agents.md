---
title: "Entregar mi correo a agentes de programación y quedarme el botón de Enviar para mí"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8 añade un buzón para cuentas de Gmail, Outlook e IMAP. Los agentes leen un hilo y redactan la respuesta como borrador a través del conector de la cuenta; cada envío pasa por la aprobación del agente."
---

Creo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

Antes gestionaba mi correo en Apple Mail. Cuando esta semana me cambié a un Mac nuevo, mis cuentas no se migraron con él y, mientras volvía a configurarlas, me di cuenta de que llevaba tiempo sin leer el correo ni escribir respuestas allí. Los agentes en Yardlet estaban leyendo los hilos mediante sus conectores de Gmail y Outlook y escribiendo las respuestas como borradores. La app de correo ya no era donde trabajaba con el correo, así que el correo pertenecía al espacio de trabajo, junto a los agentes.

Yardlet 0.11.8 añade un buzón de correo. Viene desactivado por defecto. Ajustes › General › Buzón lo activa, y en la barra lateral aparece Correo junto a Tareas y Agentes personales. Esta entrada cubre qué guarda, cómo llega un hilo a un agente, quién pulsa Enviar y por qué Naver Mail necesitó IMAP.

## Lee el servicio y casi no guarda nada

El buzón usa el inicio de sesión que el conector ya tiene. Gmail se lee a través de la Gmail API con el alcance `gmail.modify` que pidió el conector, y Outlook a través de Microsoft Graph con `Mail.ReadWrite` y `Mail.Send`. No se pide nada más, y el conector y el buzón comparten el mismo token.

El correo permanece en el servicio. El buzón lee una lista cuando se muestra y la mantiene en memoria: la primera página de cada bandeja de entrada, las carpetas que abrió una ventana y los últimos 30 hilos. En disco escribe una sola cosa por cuenta: hasta dónde ha leído el historial de la bandeja (un history ID de Gmail, un delta link de Graph o el siguiente UID de una bandeja IMAP), para que el correo que llegó mientras Yardlet estaba cerrado también se notifique. Ningún asunto, dirección ni línea de un mensaje va al disco ni al registro.

El correo nuevo se comprueba una vez por minuto: `users.history.list` para Gmail, que cuesta 2 unidades de cuota, la consulta delta de la bandeja para Outlook y `STATUS` para IMAP. No interviene ningún modelo. El correo que llega a la pestaña Principal de Gmail o a Prioritarios de Outlook genera una notificación.

El correo en HTML se dibuja con scripts desactivados, sin cookies ni almacenamiento, y con una regla de contenido que bloquea toda carga `http` y `https` hasta que elijo **Mostrar imágenes** para ese mensaje, de modo que un píxel de seguimiento no tiene nada que informar. Si la regla no se puede compilar, el mensaje se muestra como texto.

## Entregar un hilo a un agente

**Pedir a un agente** en un hilo abre un chat nuevo con el hilo indicado en el editor:

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

Después escribo lo que quiero que haga. El mensaje en sí no se pega ahí. El agente lo lee con la herramienta del conector que aparece en esa línea, así que ve el hilo tal como está ahora en la cuenta y las palabras de un desconocido no aterrizan en el mismo sitio que mis instrucciones.

A partir de ahí, el agente trabaja con las herramientas del conector como siempre. Puede buscar en la cuenta, leer otros hilos para obtener contexto y redactar una respuesta con `create_draft`. El borrador se guarda en la carpeta Borradores de la propia cuenta, así que aparece en el hilo dentro del buzón, bajo una etiqueta naranja **Borrador**, y en cualquier otra app que lea la cuenta.

## Quién pulsa Enviar

En un borrador dentro del buzón tengo **Enviar**, **Editar** y **Descartar**. Enviar manda el borrador tal como se guardó, así que una respuesta en HTML escrita por el agente sale intacta. Editar lo continúa en texto plano con sus destinatarios, copias ocultas y archivos. Mi propio envío espera cinco segundos, durante los cuales **Deshacer** recupera el mensaje.

El agente también puede enviar, pero no por su cuenta. Las herramientas de envío (`send_draft` y `send_message`) están en la lista de herramientas que pasan por la aprobación del agente cada vez. En Claude Code la tarjeta de solicitud no tiene «Permitir siempre». En Gmail y Outlook muestra los destinatarios, el asunto y los primeros 1,200 caracteres del cuerpo, y cuando el agente envía un borrador de Gmail por su ID, Yardlet lee primero el borrador desde Gmail y lo muestra en lugar del ID. Codex decide según los ajustes de aprobación de la tarea y las anotaciones de las herramientas, y los agentes ACP usan su propia aprobación MCP. Yardlet no mantiene reglas de aprobación propias. A una tarea que se ejecuta con permisos omitidos no se le pregunta, ni para estas herramientas ni para ninguna otra.

## Naver Mail no tiene API

Gmail y Outlook tienen API. Gran parte del correo en Corea vive en Naver, Daum o Kakao, y ninguno de ellos tiene una API mediante la que Yardlet pueda leer el correo. Lo que todos tienen es IMAP y SMTP con una contraseña de aplicación, igual que los añaden Apple Mail y Thunderbird. Así que ese es el tercer tipo de cuenta: Ajustes › Conectores › Añadir conector › **Mail (IMAP)**.

Escribo la dirección y esta selecciona el servicio: sus servidores IMAP y SMTP, el nombre de usuario (para iCloud, la parte antes de `@`) y lo que el servicio pide hacer primero en su web, cada paso con su enlace. Normalmente consiste en activar la verificación en dos pasos, crear una contraseña de aplicación y, en Naver, Daum, Kakao y Zoho, activar IMAP. NAVER WORKS, iCloud, Yahoo, AOL, Fastmail y Proton Mail Bridge también están en la lista, y **Otro servidor IMAP** permite introducir los servidores a mano.

**Conectar** inicia sesión una vez en el servidor IMAP y otra en el servidor SMTP y vuelve a cerrar sesión, sin leer ni enviar nada. Solo cuando ambos aceptan la contraseña se añade la cuenta. La contraseña de aplicación va al Llavero y a ningún otro sitio: ni a un archivo, ni al registro ni a una línea de comandos. Los servidores y la dirección no son secretos, así que quedan en el registro del conector. Todas las conexiones usan TLS desde el primer byte o se actualizan con STARTTLS antes de iniciar sesión, comprobando el certificado frente al nombre del servidor; si un servidor no ofrece ninguno de los dos, no se usa.

IMAP deja más trabajo al cliente que las API. No tiene hilos, así que cada mensaje es una línea independiente. Las carpetas se identifican por sus indicadores de uso especial o por los nombres que les dan los servicios en inglés y en coreano (보낸편지함, 임시보관함, 스팸편지함, 휴지통), y sus nombres llegan en el UTF-7 modificado de IMAP. Los mensajes se leen con `BODY.PEEK`, así que abrir uno no lo marca como leído salvo que yo lo abra en el buzón. Un borrador es un mensaje añadido a Borradores con su propio `From`, `Date` y `Message-ID`. El envío sale por SMTP a todos los destinatarios eliminando la línea Bcc, y se guarda una copia en Enviados salvo que el servidor ya haya puesto una allí, lo que se comprueba por su `Message-ID`.

Los agentes reciben cinco herramientas para una cuenta así, con nombres como los de Outlook: `search_messages`, `get_message`, `list_folders`, `create_draft` y `send_draft`. No hay borrado, y `send_draft` pide permiso antes de cada llamada.

## Desactivarlo

Desactivar el buzón detiene la comprobación periódica, cierra lo que esté abierto, olvida todas las listas, hilos y mensajes en redacción, y borra los marcadores de historial en disco. Los conectores y sus elementos del Llavero permanecen, porque pertenecen a Ajustes › Conectores, donde eliminar una cuenta IMAP borra también su contraseña. La contraseña de aplicación en sí sigue siendo válida en el servicio hasta que la elimines allí.

El buzón está documentado en [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md), y la parte de conectores en [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md).
