---
title: "Dar mi correo a agentes de programación y quedarme con el botón de Enviar"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8 añade un buzón para cuentas de Gmail, Outlook e IMAP. Los agentes leen un hilo y redactan la respuesta como borrador a través del conector de la cuenta; cada envío pasa por la aprobación del agente."
---

Desarrollo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Codex y Claude Code en una sola ventana.

Antes gestionaba mi correo en Apple Mail. Cuando esta semana me cambié a un Mac nuevo, mis cuentas no se migraron y, mientras volvía a configurarlas, me di cuenta de que llevaba tiempo sin leer el correo ni escribir respuestas allí. Los agentes en Yardlet estaban leyendo los hilos mediante sus conectores de Gmail y Outlook y escribiendo las respuestas como borradores. Ya no trabajaba con el correo desde la app de correo; su sitio estaba en el espacio de trabajo, junto a los agentes.

Yardlet 0.11.8 añade un buzón de correo. Viene desactivado por defecto: se activa en Ajustes › General › Buzón, y entonces aparece Correo en la barra lateral junto a Tareas y Agentes personales. Aquí explico qué guarda, cómo llega un hilo a un agente, quién pulsa Enviar y por qué Naver Mail necesitó IMAP.

## Lee el servicio y casi no guarda nada

El buzón usa la sesión que el conector ya tiene iniciada. Gmail se lee a través de la Gmail API con el permiso `gmail.modify` que pidió el conector, y Outlook a través de Microsoft Graph con `Mail.ReadWrite` y `Mail.Send`. No se pide nada más, y el conector y el buzón comparten el mismo token.

El correo se queda en el servicio. El buzón lee una lista al abrirse y la mantiene en memoria: la primera página de cada bandeja de entrada, las carpetas abiertas en una ventana y los últimos 30 hilos. En disco escribe una sola cosa por cuenta: hasta dónde ha leído el historial de la bandeja (un history ID de Gmail, un delta link de Graph o el siguiente UID de una bandeja IMAP), para notificar también el correo que llegó mientras Yardlet estaba cerrado. No se guarda ningún asunto, dirección ni línea de mensaje en disco ni en los registros.

Cada minuto comprueba si hay correo nuevo: `users.history.list` para Gmail, que cuesta 2 unidades de cuota, la consulta delta de la bandeja para Outlook y `STATUS` para IMAP. No interviene ningún modelo. El correo que llega a la pestaña Principal de Gmail o a Prioritarios de Outlook genera una notificación.

El correo en HTML se renderiza con scripts desactivados, sin cookies ni almacenamiento, y con una regla de contenido que bloquea toda carga `http` y `https` hasta que elijo **Mostrar imágenes** para ese mensaje, de modo que un píxel de seguimiento no llega a avisar de nada. Si la regla no se puede compilar, el mensaje se muestra como texto.

## Pasar un hilo a un agente

**Pedir a un agente** en un hilo abre un chat nuevo con el hilo indicado en el editor:

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

Después escribo lo que quiero que haga. El mensaje en sí no se pega ahí. El agente lo lee con la herramienta del conector que aparece en esa línea, así que ve el hilo tal como está ahora en la cuenta y las palabras de un desconocido no se mezclan en el mismo sitio que mis instrucciones.

A partir de ahí, el agente trabaja con las herramientas del conector como siempre. Puede buscar en la cuenta, leer otros hilos para tener contexto y redactar una respuesta con `create_draft`. El borrador se guarda en la carpeta Borradores de la propia cuenta, así que aparece en el hilo dentro del buzón, bajo una etiqueta naranja **Borrador**, y en cualquier otra app que lea la cuenta.

## Quién pulsa Enviar

En un borrador dentro del buzón tengo **Enviar**, **Editar** y **Descartar**. Enviar manda el borrador tal como se guardó, así que una respuesta en HTML escrita por el agente sale intacta. Editar lo abre en texto plano con sus destinatarios, copias ocultas y archivos. Cuando envío yo, el mensaje espera cinco segundos antes de salir; mientras tanto, **Deshacer** lo recupera.

El agente también puede enviar, pero no por su cuenta. Las herramientas de envío (`send_draft` y `send_message`) figuran en la lista de herramientas que piden aprobación en cada llamada. En Claude Code la tarjeta de permisos no ofrece «Permitir siempre». En Gmail y Outlook muestra los destinatarios, el asunto y los primeros 1,200 caracteres del cuerpo, y cuando el agente envía un borrador de Gmail por su ID, Yardlet lee primero el borrador desde Gmail y lo muestra en lugar del ID. Codex decide según los ajustes de aprobación de la tarea y las anotaciones de las herramientas, y los agentes ACP usan su propia aprobación MCP. Yardlet no mantiene reglas de aprobación propias. Si una tarea se ejecuta sin comprobación de permisos, no pide confirmación ni para estas herramientas ni para ninguna otra.

## Naver Mail no tiene API

Gmail y Outlook tienen API. Gran parte del correo en Corea está en Naver, Daum o Kakao, y ninguno tiene una API con la que Yardlet pueda leer mensajes. Lo que todos ofrecen es IMAP y SMTP con una contraseña de aplicación, como hacen Apple Mail y Thunderbird. Así que ese es el tercer tipo de cuenta: Ajustes › Conectores › Añadir conector › **Mail (IMAP)**.

Al escribir la dirección, Yardlet detecta el servicio: sus servidores IMAP y SMTP, el nombre de usuario (para iCloud, la parte antes de `@`) y lo que el servicio pide hacer primero en su web, cada paso con su enlace. Normalmente consiste en activar la verificación en dos pasos, crear una contraseña de aplicación y, en Naver, Daum, Kakao y Zoho, activar IMAP. NAVER WORKS, iCloud, Yahoo, AOL, Fastmail y Proton Mail Bridge también están en la lista, y **Otro servidor IMAP** permite introducir los servidores a mano.

**Conectar** inicia sesión una vez en el servidor IMAP y otra en el servidor SMTP y desconecta al instante, sin leer ni enviar nada. Solo cuando ambos aceptan la contraseña se añade la cuenta. La contraseña de aplicación va al Llavero y a ningún otro sitio: ni a un archivo, ni a los logs ni a una línea de comandos. Los servidores y la dirección no son secretos, así que se guardan en los datos del conector. Todas las conexiones usan TLS desde el primer byte o se actualizan con STARTTLS antes de iniciar sesión, y comprueban el certificado contra el nombre del servidor; si un servidor no ofrece ninguno de los dos, no se usa.

IMAP deja más trabajo al cliente que las API. No tiene hilos, así que cada mensaje es una línea independiente. Las carpetas se identifican por sus indicadores de uso especial o por los nombres que les dan los servicios en inglés y en coreano (보낸편지함, 임시보관함, 스팸편지함, 휴지통), y sus nombres llegan en el UTF-7 modificado de IMAP. Los mensajes se leen con `BODY.PEEK`, así que abrir uno no lo marca como leído salvo que yo lo abra en el buzón. Un borrador es un mensaje añadido a Borradores con su propio `From`, `Date` y `Message-ID`. El envío sale por SMTP a todos los destinatarios sin la línea Bcc, y se guarda una copia en Enviados salvo que el servidor ya haya dejado una ahí, algo que se comprueba por su `Message-ID`.

Los agentes reciben cinco herramientas para una cuenta así, con nombres como los de Outlook: `search_messages`, `get_message`, `list_folders`, `create_draft` y `send_draft`. No hay opción de borrado, y `send_draft` pide permiso antes de cada llamada.

## Desactivarlo

Desactivar el buzón detiene la comprobación periódica, cierra lo que esté abierto, descarta las listas, los hilos y los mensajes en redacción, y borra los marcadores de historial en disco. Los conectores y sus elementos del Llavero se quedan, porque dependen de Ajustes › Conectores, donde eliminar una cuenta IMAP borra también su contraseña. La contraseña de aplicación en sí sigue siendo válida en el servicio hasta que la elimines allí.

El buzón está documentado en [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md), y la parte de conectores en [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md).
