---
title: "Login de navegador para agentes IA sin exponer contraseñas: 2FA, passkeys y cookies"
slug: ai-agent-browser-login-vault-passkeys-cookie-isolation
date: 2026-12-18
keywords: "inicio de sesión navegador agente IA sin exponer contraseñas, Playwright MCP credenciales inicio de sesión, aislamiento cookies agente navegador, WebAuthn passkey agentes IA, agente navegador IA 2FA CAPTCHA, autenticador virtual CDP, cookie host-only Chromium"
description: "Cómo permitir que los agentes de programación inicien sesión en sitios web reales sin filtrar contraseñas, semillas TOTP ni claves privadas de passkeys al contexto del LLM: cómo cerrar 6 canales laterales, passkeys WebAuthn efímeras por CDP y trampas de cookies en Chromium."
---

La mayoría de las configuraciones que dan acceso a un navegador a Claude Code o Codex mediante Playwright MCP resuelven el inicio de sesión de una de dos formas: exportan un volcado de cookies en texto plano `auth.json` que se rompe al rotar tokens y queda sin cifrar en disco, o pasan credenciales por prompts y variables de entorno, donde permanecen para siempre en los registros de conversación del proveedor.

Ambos atajos fallan en cuanto los agentes tocan paneles de trabajo, entornos de staging e inicios de sesión con múltiples factores. Al desarrollar un host de Chromium integrado para agentes de programación ([Yardlet](https://github.com/zzunkie/yardlet)), nos topamos con tres problemas que aparecen en cualquier stack de agentes con navegador: bloquear fugas por canales laterales tras el autorrelleno, admitir passkeys sin tocar las claves de hardware y evitar que los inicios de sesión paralelos corrompan las cookies entre sesiones.

## Dónde trazar la frontera entre el agente y la persona

Muchos equipos dividen la automatización del navegador según lo que supuestamente los modelos no pueden hacer y dejan los CAPTCHA y las passkeys para la persona. Esa frontera envejece rápido. Los modelos de última generación ya leen muchos CAPTCHA de imagen y texto, y un agente puede firmar passkeys de software mediante Chrome DevTools Protocol (CDP). Trazar el límite según la custodia de secretos y el riesgo de bloqueo de cuentas resiste mucho mejor el paso del tiempo.

```diagram browser-auth-boundary
AI agent (Claude Code, Codex, etc.)
  |  Sees: accessibility snapshots (<redacted> secrets), URLs, email/SMS codes
  |  Asks for: host vault autofill or human handoff
  v
Host-side local vault (OS keychain, values never exposed to the LLM)
  |  Injects directly via isolated DOM / CDP without returning values or length:
  |    1. Site passwords (isolated JS world, native value setter)
  |    2. RFC 6238 TOTP codes (30s codes only, seed never exposed)
  |    3. Dedicated software passkeys (ephemeral CDP WebAuthn authenticator)
  v
Human handoff
  |  Stays person-only by policy:
  |    - Existing Touch ID / iCloud / phone hardware passkeys
  |    - Payment cards and saved addresses
  |    - Unsaved accounts, or pages where the agent already ran JS
  |    - CAPTCHAs and anti-bot checks (account-ban and ToS boundary)
```

Para acotar hasta dónde puede llegar una inyección de prompts, conviene dejar fuera de la bóveda del agente dos categorías completas.

La primera son las claves de API y los secretos de shell. Un formulario del navegador envía una contraseña una sola vez a un origen HTTPS con el dominio comprobado. En cambio, una clave de API entregada al shell de un agente de programación acaba impresa por cualquier `echo` o traza de depuración de `curl` y queda para siempre en las transcripciones sin editar del proveedor. Interceptar HTTPS mediante un proxy TLS local resuelve ese problema, a costa de dejar un certificado raíz de confianza instalado en la máquina del usuario.

La segunda es la sincronización completa de bóvedas de 1Password o Bitwarden. Darle a un bucle autónomo de programación acceso a todas las cuentas bancarias y secretos personales convierte una sola inyección de prompts en un incidente sobre todas las cuentas. Mantener una pequeña bóveda de delegación en el llavero del sistema operativo, con confirmación biométrica por elemento para cuentas sensibles, acota la exposición.

## Seis fugas por canales laterales después de que el host rellene una contraseña

Hacer que el host rellene una contraseña y devuelva una confirmación breve sin el valor ("Filled the login on github.com and submitted it. Values are not shown.") impide que el modelo vea el dato introducido, pero el secreto queda en el DOM. Cualquier página inyectada o llamada posterior a una herramienta puede volver a leerlo si no se cierran seis canales a la vez:

| Fuga por canal lateral | Cómo bloquearla |
|---|---|
| `eval` de JS que lee `.value` o llama a `fetch()` | Rechaza la ejecución de JS del agente en cualquier documento rellenado y en cualquier pestaña enlazada por `window.opener` hasta que haya una navegación del marco principal o una recarga. Si **el agente ya ejecutó JS en la página antes del rellenado**, pudo haber instalado un listener; en ese caso, rechaza el autorrelleno y exige confirmación humana. |
| Capturas de pantalla tras pulsar "mostrar contraseña" | Bloquea las capturas de pantalla en documentos rellenados durante el mismo ciclo de vida que la ejecución de JS. Retén también las capturas si se detecta en pantalla un código QR de configuración de doble factor para que la semilla TOTP nunca se filtre. |
| Instantáneas del árbol de accesibilidad | Blink sustituye los valores de campos de contraseña por puntos `•` de la misma longitud, lo que filtra la longitud exacta. Reemplaza los campos de contraseña y los nodos secretos rellenados (incluidos los campos OTP divididos en seis casillas) por `<redacted>` para ocultar tanto el valor como la longitud. |
| Registros de consola y salidas de texto de herramientas | Descarta los registros de consola de los documentos rellenados y pasa todas las salidas de texto de herramientas (URL, títulos, registros de red, diálogos, errores) por un único filtro central que enmascara cualquier valor rellenado en los últimos 30 minutos en texto plano, escapado en JSON, base64, hexadecimal y con codificación porcentual simple o doble. |
| Redirecciones de URL y envíos de formularios `GET` | Inspecciona el atributo `action` del formulario y el `formaction` de cada botón de envío antes de rellenar para comprobar HTTPS en el dominio del elemento, y nunca envíes de forma automática formularios de contraseña `GET` (incluidos los que omiten `method="post"`). En el hook de navegación del navegador (`OnBeforeBrowse`), bloquea cualquier navegación o redirección que lleve una contraseña rellenada en la URL antes de que salga ningún paquete. |
| Páginas de phishing que incrustan un iframe de inicio de sesión real | Cuando un campo vive dentro de un iframe, ignora las URL que aporte el modelo, lee `securityOrigin` desde `Page.getFrameTree` de CDP a lo largo de **toda la cadena de ancestros hasta el marco principal** y comprueba cada marco contra el dominio registrable del elemento (`eTLD+1`). |

Para el rellenado en sí, inyectar dentro de `Page.createIsolatedWorld` con el setter nativo `value` de HTML junto con los eventos `input` y `change` funciona de forma fiable en campos controlados por React sin recurrir a pulsaciones sintéticas (`Input.insertText`). Además, vincula el nodo del DOM a ese documento concreto para que una navegación a mitad del rellenado falle de forma limpia.

## Passkeys utilizables por agentes sin tocar las claves de hardware

Las passkeys parecen incompatibles con agentes desatendidos porque los autenticadores de plataforma (Touch ID, Windows Hello, claves sincronizadas de iCloud) exigen presencia humana. Devolver al usuario cada sitio con passkeys rompe la automatización; desactivar las passkeys debilita la seguridad de la cuenta.

Chrome DevTools Protocol ofrece **`WebAuthn.addVirtualAuthenticator`**, con el que un host puede gestionar passkeys de software dedicadas junto a las claves de hardware del usuario.

1. Separa las passkeys humanas de las passkeys del agente. Deja las claves existentes de Touch ID y del teléfono solo para inicios de sesión de la persona. En los sitios donde quieras acceso desatendido para el agente, registra una segunda passkey de software dedicada: adjunta brevemente un autenticador virtual de CDP vacío, pulsa el botón del sitio para añadir una passkey, captura la credencial creada mediante `WebAuthn.credentialAdded` y `getCredentials`, guarda la clave privada en local dentro del llavero del sistema operativo (`attestation: "none"`, flag de elegibilidad de copia de seguridad desactivado y sin sincronización) y desadjúntalo de inmediato. En la página de seguridad del sitio aparece como una passkey independiente que puedes revocar sin tocar tus claves de hardware.
2. Adjunta el autenticador de forma efímera para una sola aserción. Cuando un agente solicita iniciar sesión con passkey, el host verifica el RP ID frente al origen de la pestaña, adjunta un autenticador virtual interno `ctap2` temporal (con clave residente y verificación de usuario activadas) que contiene únicamente esa credencial, espera hasta 60 segundos un único evento `WebAuthn.credentialAsserted`, incrementa el contador de firmas y desmonta el autenticador al instante. Mientras está adjunto, un autenticador virtual oculta Touch ID y las passkeys del teléfono en esa pestaña, así que retirarlo de inmediato importa.
3. Mantén el acceso directo a CDP cerrado al agente. Mientras las herramientas del agente nunca expongan comandos CDP sin filtrar, el JavaScript de la página no puede invocar `WebAuthn.getCredentials` ni leer la clave privada. Los sitios corporativos que exigen atestación por hardware rechazan por diseño la atestación `"none"`, de modo que las cuentas de mayor sensibilidad siguen quedando en manos de la persona.

## Cómo gestionar sitios donde los campos de acceso están fuera del dominio o repartidos en pasos

La vinculación estricta por dominio y la comprobación del tipo de campo son necesarias contra la inyección de prompts, y los flujos de inicio de sesión reales en producción ponen a prueba sus casos límite de tres formas recurrentes.

### 1. Marcos de inicio de sesión entre dominios, OOPIF y límites de la Public Suffix List

**Apple** renderiza su formulario de acceso dentro de un iframe fuera de proceso (OOPIF) en `idmsa.apple.com`, incrustado en `account.apple.com` e `icloud.com`. Como un OOPIF se ejecuta en su propio proceso de renderizado de Chromium y en su propia sesión de DevTools, su `Page.getFrameTree` no incluye ningún marco padre. Una comprobación de ancestros con fallo cerrado lo trata como un marco huérfano y bloquea todos los inicios de sesión de Apple. Hay que seguir la sesión padre de DevTools que lo adjunta, buscar el ID de marco del OOPIF en el `Page.getFrameTree` del padre y recurrir a `DOM.getFrameOwner` junto con `DOM.getDocument` cuando Chromium omite la entrada `RemoteFrame`.

Los iframes incrustados entre dominios plantean una segunda cuestión de política. Los gestores de contraseñas para particulares coinciden solo con el origen del propio marco (Chrome, que depende de un clic humano) o preguntan al usuario (Bitwarden). Con agentes desatendidos, todos los orígenes desde el marco del campo hasta el marco principal superior deben pertenecer a los sitios permitidos explícitamente en el elemento para que una página de phishing no pueda envolver un iframe de acceso real. Cuando un servicio reparte dominios durante el inicio de sesión (`icloud.com` incrustando `apple.com`, o **AWS**, donde `ap-northeast-1.signin.aws` corresponde a `signin.aws` según la Public Suffix List mientras que `signin.aws.amazon.com` corresponde a `amazon.com`), listar ambos sitios de forma explícita en el elemento de la bóveda es más seguro que deducir equivalencias a partir de cadenas de redirección.

### 2. Inicios de sesión en varios pasos y formularios corporativos con varios secretos

Los flujos en dos pasos (Google, Microsoft, Apple) confunden a los selectores simples de formulario único con campos ocultos. El paso 1 suele mantener en el DOM un campo de contraseña oculto con `display: none` u `opacity: 0`, mientras que el paso 2 esconde el correo dentro de un campo `autocomplete="username"`. El autorrelleno debe saltarse los campos invisibles en el paso 1 y guardar en caché el nombre de usuario enviado por pestaña y dominio (durante unos 5 minutos) para que el paso 2 siga sabiendo qué cuenta rellenar o actualizar.

Los formularios corporativos añaden campos extra y varios secretos enmascarados. Los accesos a **AWS IAM** piden un Account ID o alias junto al usuario y la contraseña de IAM, así que dos cuentas con el mismo usuario `dev` chocan si no se guardan y comparan los campos adicionales no secretos (`id`, `name`, `label`) junto al inicio de sesión. Algunas aplicaciones empresariales también colocan dos campos enmascarados en una misma página (una contraseña de organización, un ID de usuario y después una contraseña personal). Tratar cualquier formulario con dos contraseñas como una pantalla de cambio de contraseña sobrescribe el secreto equivocado; distinguir los pares con `new-password` o con valores idénticos frente a dos campos de contraseña separados por un campo de texto resuelve ambos casos sin conflictos.

### 3. Campos de código de doble factor nombrados como teléfonos (`input__phone_verification_pin`)

Para impedir que una inyección de prompts vuelque contraseñas o códigos en campos de texto arbitrarios, nuestro detector de TOTP rechaza los campos de número de teléfono. Entonces la verificación en dos pasos de LinkedIn empezó a fallar siempre. Inspeccionar el DOM mostró el motivo:

```html
<input id="input__phone_verification_pin" name="pin" aria-label="Enter code" />
```

Como `phone` aparecía dentro del `id`, la regla de campo telefónico saltaba primero y rechazaba un código legítimo de autenticador. Tuvimos que reconocer `"verification pin"` de forma explícita como código de un solo uso y seguir bloqueando `"verify PIN"` (usado en formularios de confirmación al configurar un PIN). La extracción del nombre de usuario sufrió un ruido parecido en el DOM: sin excluir `type="search"`, campos OTP, entradas `tel-*` y campos de pago o dirección, una barra de búsqueda cerca de un formulario de acceso sobrescribía con facilidad el usuario guardado.

## Aislamiento de cookies entre sesiones paralelas de agentes

Cuando un agente inicia sesión, esa sesión vive en las cookies. Ejecutar varias tareas de agentes en paralelo plantea otra pregunta: cómo compartir o aislar esas cookies.

El primer enfoque que prueban la mayoría de los equipos consiste en dar a cada tarea su propio perfil de Chromium en disco y copiar los inicios de sesión humanos en todos los perfiles abiertos. En Chromium y CEF, ese diseño falla por dos lados.

### La tormenta de copias de cookies y las sesiones multicuenta que desaparecen

Cuando las tareas abiertas vigilan los cambios de cookies para detectar nuevos inicios de sesión, difundir cookies entre tareas dispara con facilidad un bucle de retroalimentación. Copiar las cookies de la tarea A en las tareas B a F cambia sus resúmenes de cookies; esas tareas confunden la copia con un nuevo inicio de sesión y la reenvían de vuelta a todas las demás.

Como actualizar un almacén de cookies borra las antiguas antes de insertar las nuevas, una lectura concurrente también puede pillar a otro perfil a mitad de escritura con cero cookies o solo una parte, y difundir ese conjunto truncado a todas partes. Servicios como Google guardan todas las cuentas con sesión iniciada de un navegador dentro de un mismo paquete compartido de cookies, así que una sola lectura vacía cierra sesión en todas las tareas abiertas a la vez. En una prueba multicuenta con 5 tareas, añadir una cuenta disparó **7 difusiones en lugar de 1**; los registros de producción capturaron **8+ copias en cascada entre 11 y 13 perfiles en un solo minuto**, con recuentos de cookies oscilando (`65`, `35`, `41`, `43`). Incluso tras frenar el bucle, copiar un almacén al que le faltaba una cuenta recién añadida borró esa cuenta en silencio de otros perfiles.

### La trampa de las cookies host-only en Chromium (`cef_cookie_t.domain`)

Incluso cuando una copia termina sin errores, el modelo de cookies de Chromium esconde una trampa sutil en su API:

- Chromium guarda el dominio de una cookie **host-only** sin punto inicial (`accounts.google.com`).
- `set_cookie` en CEF crea una cookie host-only únicamente cuando `cef_cookie_t.domain` está **vacío (`""`)**. Pasar `accounts.google.com` crea una **cookie de dominio** (`.accounts.google.com`) que también coincide con subdominios.

Una vez que una copia convierte una cookie host-only en una cookie de dominio, el servidor del sitio nunca puede sustituirla ni borrarla, porque siempre emite cabeceras `Set-Cookie` host-only. Cuando el sitio vuelve a fijar la cookie, el navegador envía **dos cookies con el mismo nombre** (primero la cookie de dominio obsoleta), lo que rompe Google OAuth y los flujos de cuenta con `/CookieMismatch`. En Porkbun, pulsar "Show Password Field" borra una cookie host-only `npw` y recarga la página; como la cookie de dominio copiada `.porkbun.com` sobrevivía al borrado, la página quedaba atascada en el inicio de sesión sin contraseña.

### Compartir por defecto y separar solo cuando hace falta

Eliminar la difusión de cookies resolvió ambos problemas.

```diagram lazy-profile-split
Default state (human browsing)
  Task A, Task B, Task C  --->  [Shared Default Profile]
  - Human signs in anywhere -> immediately present everywhere (0 copies)

Agent initiates its own sign-in in Task B
  (vault fill, typing into password/OTP, or running JS on a login page)
  |
  v
Lazy split (once per task)
  Task A, Task C  --->  [Shared Default Profile] (untouched)
  Task B          --->  [Task-B Disk Profile]
                        - Clones starting cookies with exact host-only shape (domain == "")
                        - Pre-deletes conflicting shapes via expired overwrite
                        - Skips partitioned CHIPS cookies instead of flattening them
                        - Reopens Task B's tabs in place once, then retries login
```

Todas las tareas nuevas comparten el perfil predeterminado del navegador. La navegación humana no implica copias de cookies, ni condiciones de carrera ni carpetas extra en disco. El aislamiento ocurre de forma diferida, en el instante exacto en que un agente está a punto de autenticarse por su cuenta: el host bifurca esa tarea a su propio perfil en disco, clona las cookies iniciales con la semántica exacta host-only (omite las cookies particionadas CHIPS en lugar de quitarles la partición), reabre las pestañas de esa tarea una sola vez en su sitio y deja que el agente inicie sesión sin afectar a ninguna otra tarea.

## Cuatro reglas prácticas

Si estás desarrollando autenticación en el navegador para agentes de programación, cuatro reglas cubren la mayoría de los casos difíciles:

1. Bloquea el documento completo tras un rellenado. Enmascarar solo la salida de las herramientas deja abiertas la ejecución de JS, las capturas de pantalla, los registros de consola, los nodos de accesibilidad (`<redacted>`) y las navegaciones por URL.
2. Comprueba toda la cadena de marcos ancestros desde DevTools, incluidos los iframes fuera de proceso (OOPIF), y falla cerrado cuando no se pueda resolver un padre.
3. Separa las passkeys del agente de las passkeys de hardware de la plataforma. Un `WebAuthn.addVirtualAuthenticator` efímero de CDP permite que los agentes desatendidos usen WebAuthn en sitios elegidos sin tocar las claves de Touch ID, de modo que cada una se pueda revocar por separado.
4. Evita difundir cookies entre perfiles activos. Comparte un perfil predeterminado para la navegación humana, sepáralo de forma diferida justo antes de que un agente inicie sesión y conserva la forma host-only (`domain == ""`) frente a la de dominio siempre que clones un almacén de cookies de Chromium.

El modelo de amenazas completo, las notas de implementación y las comprobaciones de QA sobre Chromium detrás de estos patrones están publicados en código abierto en [BROWSER_VAULT_DESIGN.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_VAULT_DESIGN.md) y [BROWSER_SESSION_ISOLATION.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_SESSION_ISOLATION.md).
