---
title: "Google Workspace MCP al detalle: precios, OAuth en Personal Mode, Form Elicitation y las condiciones de IA de 2027"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, precios Google Workspace MCP, Google Workspace MCP Personal Mode, Google Workspace MCP OAuth, is_agentic, Workspace AI Tools Addendum 2027, MCP form elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "Análisis con fuentes primarias de los servidores GA de Google Workspace MCP: por qué 5,000 unidades diarias equivalen a 500 búsquedas en Gmail, cómo funcionan Scaled Tier y CASA, los límites de OAuth en Personal Mode, Form Elicitation sin estado y el AI Tools Addendum de febrero de 2027."
---

El 24 de noviembre de 2026, Google llevó a disponibilidad general (GA) nueve servidores oficiales de Google Workspace para Model Context Protocol (MCP) y la CLI de Workspace (`gwscli`). El anuncio destaca tres titulares llamativos: un nivel gratuito de 5,000 solicitudes diarias, una configuración de OAuth en Personal Mode en una sola página y una verificación de OAuth simplificada.

Al migrar un cliente local de agentes de escritorio y auditar cómo se conectan las aplicaciones multiusuario de agentes a Google Workspace, la documentación primaria (`workspace.google.com/terms/ai-tools/`, `developers.google.com/workspace/guides/quota-pricing`, `gmail/api/guides/quotas` y pruebas en vivo contra `/mcp/v1`) mostró seis restricciones de arquitectura fáciles de pasar por alto hasta estar a mitad de la implementación.

```diagram gws-mcp-tracks
Shared Public OAuth App:
  is_agentic Client -> Standard Tier (5,000 units/day = 500 Gmail searches globally) -> Scaled Tier (0 free MCP units, $5/1k searches on dev card + annual CASA)

Per-Account Personal Mode + Separate Human UI:
  Human UI (Standard ID, Calendar REST / IMAP) -> Per-account Personal Mode (is_agentic=true, 5,000 free units/user) -> Stateless /mcp/v1 + Form Elicitation ($0/yr, no CASA)
```

## Los nueve servidores GA de Workspace MCP y la compatibilidad con cuentas personales `@gmail.com`

Probamos todos los endpoints oficiales en GA directamente (`POST /mcp/v1`, `tools/list` y `/.well-known/oauth-protected-resource/mcp/v1`) el 28 de noviembre de 2026.

| Servicio | Endpoint oficial | Herramientas en `/mcp/v1` | Herramientas en `/mcp/v1self` | Cuenta personal `@gmail.com` |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | Compatible |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | Compatible |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | Compatible |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | Compatible |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | Compatible |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | Compatible |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | Solo lectura (4 herramientas de escritura requieren Workspace) |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | Compatible |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | No disponible | Perfil y contactos (`search_directory_people` requiere Workspace) |

Tres pequeños detalles ahorran horas de depuración:

- **El nombre de host de People rompe el patrón.** `peoplemcp.googleapis.com` devuelve 404; el host real es `people.googleapis.com/mcp/v1`.
- **Dos servicios siguen en Developer Preview.** Classroom (`classroommcp.googleapis.com`) y Universal Search (`workspacemcp.googleapis.com`) todavía requieren inscripción en la vista previa.
- **Las cuentas estándar `@gmail.com` funcionan en casi todo.** Ya no hace falta un dominio de pago de Google Workspace para usar Workspace MCP. Solo cinco herramientas exigen una cuenta de pago de Workspace: las cuatro herramientas de escritura de Chat (`send_message`, `mark_as_read`, `mark_as_unread`, `update_notification_settings`) y `search_directory_people`.

## Precios y cuotas: por qué "5,000 solicitudes/día" son 500 búsquedas en Gmail

Google divide el uso de Workspace MCP en dos niveles: **Standard Tier** (gratuito, sin necesidad de cuenta de facturación) y **Scaled Tier** (facturación por consumo a partir del 1 de abril de 2027).

El cupo anunciado en Standard Tier es de **5,000 unidades de facturación al día, por proyecto de Google Cloud y por producto**. Dos cláusulas de la documentación de cuotas cambian por completo las cuentas si varios usuarios comparten un mismo proyecto OAuth:

1. **Cada búsqueda en Gmail cuesta 10 unidades.** Según [Gmail API and MCP server quotas](https://developers.google.com/workspace/gmail/api/guides/quotas), `search_threads` y `list_drafts` consumen 10 unidades de facturación por llamada. En un proyecto compartido en Standard Tier, todos los usuarios en conjunto disponen de **500 búsquedas en Gmail al día** antes de que toda la aplicación reciba `429 RESOURCE_EXHAUSTED`.
2. **Scaled Tier reduce a cero el cupo gratuito de MCP.** Las API REST directas conservan cupos diarios gratuitos altos en Scaled Tier (por ejemplo, de 1 millón a 70 millones de unidades diarias para Gmail REST y 1 millón para Calendar REST). En cambio, en cuanto un proyecto pasa a Scaled Tier, **los servidores MCP de Gmail, Calendar y Drive pasan a tener 0 unidades diarias gratuitas**: la facturación por consumo empieza en la primera llamada `2xx` (`$0.10` a `$0.50` por cada 1,000 unidades de facturación, lo que sitúa `search_threads` en `$5.00` por cada 1,000 llamadas).

En un SaaS de pago en la nube puedes aplicar límites por cliente e incluir Scaled Tier en la suscripción. En una aplicación de escritorio local gratuita o de código abierto, incluir un único proyecto OAuth compartido es un callejón sin salida: Standard Tier se queda en 500 búsquedas globales de Gmail al día, y Scaled Tier carga los bucles de agentes de terceros directamente a la tarjeta del mantenedor.

## OAuth, `is_agentic`, CASA y los límites de Personal Mode

### Sin Dynamic Client Registration (RFC 7591 / CIMD)

El servidor de autorización de Google (`accounts.google.com/.well-known/oauth-authorization-server`) no expone ni `registration_endpoint` ni CIMD. Todo cliente MCP debe usar un cliente OAuth registrado previamente en Google Cloud.

### Los ID de cliente Agentic y Standard deben ir separados

Google Cloud Console incluye ahora una casilla en los clientes OAuth: **Use this client for an AI-powered agent** (`is_agentic`). Tanto los clientes `Desktop app` (loopback `127.0.0.1` + PKCE, con tokens de actualización offline por defecto) como los `Web application` la admiten.

- Si llamas a `/mcp/v1` con un cliente OAuth estándar (`is_agentic = false`), el intercambio de token funciona (`200 OK`), pero las llamadas MCP fallan con un error de autenticación (`invalid token`).
- Si tu producto combina interfaz humana (por ejemplo, una bandeja de entrada tradicional o una pestaña de calendario que llama a las API REST) y flujos con agentes de IA, la política de clientes OAuth de Google exige **dos ID de cliente separados**: un cliente Standard para la interfaz humana y un cliente Agentic dedicado en exclusiva a agentes y llamadas MCP.

### El MCP oficial no exime de CASA a las aplicaciones External públicas

El blog de lanzamiento en GA señala que los servidores MCP oficiales "ayudan a agilizar la verificación de OAuth, las evaluaciones Cloud Application Security Assessments y las revisiones de seguridad empresariales". Agilizar no significa eximir.

Según la [Google Workspace User Data and Developer Policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy) (que cita explícitamente los **MCP** junto con las API), cualquier aplicación External pública que pida permisos restringidos (`gmail.modify`, `drive.readonly`) sigue necesitando la verificación completa de OAuth y una evaluación anual de seguridad **CASA** (desde unos $500 a $675+ al año en AL1, y más si Google sube la aplicación a AL2). Las aplicaciones MCP públicas también deben filtrar prompts y respuestas frente a inyección de prompts, ya sea con Google Cloud Model Armor o con una defensa propia documentada y aceptación explícita del riesgo por parte del usuario.

Un detalle operativo de las preguntas frecuentes de OAuth suele sorprender a los equipos: si una aplicación en proceso de verificación es **rechazada** (por ejemplo, por incumplir un plazo de CASA), Google no se limita a devolverla al tope de 100 usuarios sin verificar. El acceso OAuth a los permisos sensibles o restringidos no aprobados deja de funcionar por completo.

### Personal Mode: alta rápida, una restricción estricta

Para usuarios individuales, Google ofrece un enlace directo de Personal Mode de una sola página que crea o selecciona un proyecto, habilita las API de Workspace y los servicios MCP, marca `is_agentic` y emite un cliente OAuth Desktop sin verificación de la app, sin CASA, sin pantalla de aviso de "app no verificada" y sin la caducidad de 7 días de los tokens de actualización:

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Personal Mode entrega a cada usuario su propia cuota gratuita de Standard Tier de 5,000 unidades diarias por producto. La restricción es estricta: **un cliente de Personal Mode solo acepta el inicio de sesión de la cuenta exacta de Google que lo creó.** Intentar autorizar una segunda cuenta `@gmail.com` o una cuenta de trabajo contra el mismo cliente falla al instante con `error=client_user_mismatch`. La elección también es irreversible (un proyecto Personal no puede pasar después a External ni a Internal), y los administradores de Workspace corporativo que bloquean la creación de proyectos de GCP (`resourcemanager.projects.create`) siguen necesitando una aplicación Internal de la organización o aprobación del administrador.

Por tanto, cualquier herramienta de escritorio que admita varias cuentas de Google tiene que guardar credenciales de cliente OAuth **por cuenta de Google**, no como un único ID de cliente global.

## Calendario del Workspace AI Tools Addendum de 2027

El [Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/) (actualizado el 24 de noviembre de 2026) fija tres fechas clave:

| Fecha | Hito | Efecto práctico |
| --- | --- | --- |
| **2026-11-24** | Lanzamiento GA | 9 servidores MCP y `gwscli` en GA; activo el Standard Tier de 5,000 unidades/día. |
| **2027-02-01** | Entrada en vigor y cumplimiento del Addendum | Los agentes de IA y los AI harnesses deben acceder a los servicios de Workspace mediante Google MCP o `gwscli` (se prohíben las llamadas REST directas y la ofuscación). Las llamadas REST directas de agentes se degradan a las cuotas de Standard Tier incluso en proyectos Scaled. |
| **2027-04-01** | Cuotas completas y facturación Scaled | Los proyectos no migrados vuelven a los límites de Standard (`403`/`429`). Empieza la facturación por consumo de Scaled Tier, con 0 unidades diarias gratuitas de MCP en Gmail, Calendar y Drive. |

Dos secciones del Addendum condicionan la arquitectura más allá del transporte:

- **Ámbito de "GWS Service" y "AI Harness".** La Sección 1 abarca cualquier agente de IA o capa de orquestación ("AI Harness") que toque servicios de Workspace (Gmail, Drive, Docs, Sheets, Slides, Calendar, Chat, Tasks, Meet, Keep, Forms). Google Analytics y Google Ads no son servicios de Workspace y quedan fuera. Las pestañas de interfaz humana sin modelo en el bucle pueden seguir usando las API REST directas mediante un ID de cliente Standard separado.
- **Límite de 30 días para datos técnicos derivados y borrado inmediato al desconectar.** La Sección 2 prohíbe conservar datos de usuario de Workspace fuera de tareas activas autorizadas por el usuario, limita la información técnica derivada (como embeddings, índices de memoria y grafos organizativos) a **30 días**, prohíbe el entrenamiento o la destilación de modelos y exige eliminar los datos de usuario y la información técnica derivada en cuanto el usuario se desconecta o revoca el acceso.

Esa redacción de la Sección 2 deja una zona gris real para quienes desarrollan estos productos. La mayoría de los usuarios da por hecho que los correos y archivos de Gmail y Drive les pertenecen a ellos o a su empresa, y quiere que un agente los recuerde o los indexe a lo largo de semanas de trabajo. El Addendum, sin embargo, corta de raíz cualquier herramienta de IA de terceros que replique datos de Workspace en una memoria persistente o en un índice RAG de larga duración, y el texto no detalla exenciones explícitas para la memoria interna de una organización ni para los archivos locales de transcripción de agentes de programación en el Mac del usuario. Hasta que Google aclare esos casos límite, la arquitectura más segura consiste en aplicar el TTL de 30 días y el borrado inmediato al desconectar sobre cada caché, índice y token que controle tu aplicación, y priorizar lecturas sin estado bajo demanda a través de `/mcp/v1` frente a la sincronización continua en segundo plano.

## Cuatro trampas de protocolo que encontramos en `/mcp/v1`

Incluso tras resolver OAuth y facturación, llamar a los endpoints `/mcp/v1` de Google sacó a la luz cuatro particularidades de protocolo que conviene prever desde el principio.

1. **Protocolo sin estado solo `POST` y declaración obligatoria de elicitation en `_meta`.** `/mcp/v1` rechaza `GET` (`405`), no usa `Mcp-Session-Id`, espera `MCP-Protocol-Version: 2026-07-28` y exige `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }` en cada `tools/call`. Sin esa declaración, cualquier operación sensible (como enviar un correo externo, actualizar un evento compartido o enviar un archivo a la papelera) falla de inmediato con el error JSON-RPC `-32021` (`MissingRequiredClientCapability`). Recurrir a `/mcp/v1self` evita la elicitation, pero el `/mcp/v1self` de Gmail elimina cinco herramientas, incluidas `send_message`, `reply` y `forward`. Las plataformas multiusuario que rechazan deliberadamente solicitudes `input_required` iniciadas por el servidor chocan de frente con este compromiso.
2. **Doble tarjeta de aprobación y forma poco evidente del payload de `DENY_ONCE`.** Cuando `/mcp/v1` devuelve `resultType: "input_required"`, envía un texto en Markdown, un token `requestState` y opciones (`ALLOW_ONCE`, `DENY_ONCE`, `ALLOW_TOOL_ALWAYS`, `ALLOW_AUDIENCE_ALWAYS`, `ALLOW_RESOURCE_ALWAYS` hasta por 90 días). Si tu cliente muestra su propia tarjeta de confirmación de escritura antes de llamar a `/mcp/v1`, el usuario ve dos tarjetas por cada correo y los diálogos locales bloquean las opciones de permiso de 90 días de Google. Presta atención también al payload de reintento: elegir `DENY_ONCE` sigue enviando `"action": "accept"` con `"content": { "approval_choice": "DENY_ONCE" }`, mientras que cerrar la tarjeta envía `"action": "cancel"`, y la segunda solicitud debe reenviar exactamente el mismo `name` y los mismos `arguments` antes de que caduque `requestState`.
3. **Doble activación de API y volcado de esquema de 50 KB en errores `403`.** Un proyecto de Google Cloud debe tener habilitados **ambos**: la API REST del producto (`gmail.googleapis.com`) y el servicio MCP correspondiente (`gmailmcp.googleapis.com`). Si falta alguno, `/mcp/v1` puede devolver HTTP `403` con un volcado completo de `{"result":{"tools":[...]}}` dentro del cuerpo del error. Trunca esa respuesta antes de registrarla en los logs o devolvérsela al modelo.
4. **Sin borrado permanente y conjuntos reducidos en Docs y Slides.** Google bloquea el borrado permanente para agentes de terceros en el servidor (enviar a la papelera siempre pide confirmación una vez). Comprueba también la paridad de herramientas antes de migrar integraciones REST existentes: `docsmcp` expone solo 2 herramientas y `slidesmcp` expone 4, mucho menos que las API REST completas de Docs y Slides.

## Elegir la arquitectura adecuada según el tipo de aplicación

| Tipo de aplicación | Configuración recomendada de OAuth y transporte | Compromiso principal |
| --- | --- | --- |
| **Aplicación de escritorio gratuita / de código abierto** | Retira los permisos restringidos de cualquier app OAuth integrada (conserva solo permisos gratuitos sin CASA para interfaz humana, como Calendar REST si hace falta). Enruta todas las herramientas de Workspace para agentes a `/mcp/v1` con enlaces de **Personal Mode por cuenta** (`clientType=desktop&isAgent=true`) y admite contraseñas de aplicación IMAP para una pestaña humana de correo. | Los usuarios completan una vez una configuración de Google Cloud de una página por cuenta, a cambio de coste $0, sin CASA, sin pantalla de aviso y 5,000 unidades diarias gratuitas por cuenta. |
| **Agente interno para una sola empresa** | Crea un único cliente OAuth **Internal** de Google Workspace (`is_agentic = true`) dentro de la organización GCP de la empresa. | Exento de verificación OAuth y de CASA, pero requiere facturación Scaled Tier si el tráfico de toda la organización supera 5,000 unidades/día/producto, además de controles de retención de 30 días y borrado al desconectar de la Sección 2. |
| **SaaS en la nube multiusuario de pago** | App External pública con clientes Standard (interfaz) y Agentic (MCP) separados, CASA anual AL1/AL2, filtrado contra inyección de prompts e interfaz de Form Elicitation para `/mcp/v1`. | Inicio de sesión en un clic para los clientes, pero asumes el coste anual de CASA y pagas las tarifas por llamada de MCP en Scaled Tier a partir del 1 de abril de 2027. |

Adoptamos la primera arquitectura en [Yardlet](https://yardlet.app/es/), una app nativa para Mac gratuita y con licencia MIT para ejecutar Claude Code, Codex, Antigravity, OpenCode y otras CLI de agentes de programación en paralelo: la interfaz integrada de Calendar se queda en un cliente REST Standard gratuito, mientras que los seis servicios de Workspace para agentes se conectan directamente a los servidores `/mcp/v1` de Google mediante OAuth en Personal Mode por cuenta y tarjetas nativas de aprobación por Form Elicitation.
