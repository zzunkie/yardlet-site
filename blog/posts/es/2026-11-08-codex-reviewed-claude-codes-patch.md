---
title: "Codex revisó el parche de Claude Code tres veces: dos regresiones reales y una falsa alarma"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "Antes de enviar una corrección de cinco líneas a swift-winrt, hice que Codex revisara tres veces el parche que escribió Claude Code. Dos hallazgos fueron regresiones reales. El tercero fue erróneo, y perseguirlo costó dos cambios innecesarios."
---

Creo [Yardlet](https://github.com/zzunkie/yardlet), una app para Mac gratuita y de código abierto que ejecuta agentes de programación como Claude Code y Codex en una sola ventana. Mi método esa semana, con las palabras que usé entonces: «claude code escribe, codex revisa». Un segundo modelo detecta cosas que el primero pasa por alto.

El 31 de octubre estaba probando una versión de Yardlet para Windows construida con Swift y WinUI 3 sobre [swift-winrt](https://github.com/thebrowsercompany/swift-winrt), la proyección de Swift para WinRT.

## El fallo en `NavigationView.MenuItems`

En la app de WinUI 3, sobre Windows App SDK 1.7.250909003, `IVector<Object>.IndexOf` sobre `NavigationView.MenuItems` no encontraba un elemento añadido a través de la proyección. Ni siquiera encontraba el valor que `GetAt` acababa de devolver. `IndexOf` sobre una `UIElementCollection` sí encontraba su elemento.

La causa estaba en el código de soporte de swift-winrt. Pasar una clase en tiempo de ejecución proyectada allí donde una API de WinRT espera `Object` entregaba al receptor un wrapper implementado en Swift creado para esa conversión, no el objeto real. El wrapper responde a `QueryInterface` para `IUnknown` devolviéndose a sí mismo, así que cada conversión tenía su propia identidad COM, y el código nativo que compara objetos por identidad COM no los hacía coincidir.

La corrección que escribió Claude Code tenía cinco líneas: `AnyWrapper.toABI` pasa una `WinRTClass` como el puntero `IInspectable` que devuelve `_getABI()`. También escribió pruebas siguiendo el estilo del repositorio. Solo con las pruebas, fallaban 2 de 111; con la corrección, no fallaba ninguna.

## Por qué una segunda revisión

El parche iba dirigido al proyecto de otra persona. Mi nota a la sesión aquella tarde, traducida del coreano: «Es trabajo externo, así que revisémoslo bien una vez más antes de enviarlo».

El revisor fue Codex (GPT-6 Astra con esfuerzo de razonamiento extra-high), que no había escrito la corrección. Desde la tarea de Claude Code, la herramienta `run_agent` de Yardlet lo ejecutó como subagente y devolvió su respuesta a la misma conversación. Recibió el commit base, el diff, el borrador del texto del pull request y los dos resultados de pruebas, solo pruebas y pruebas con la corrección, pero no la conclusión del autor. Cada vez, Codex indicó que había leído el código fuente y que no había vuelto a ejecutar las pruebas de Windows por su cuenta.

## Ronda 1: `GetRuntimeClassName` en una subclase componible

La primera revisión volvió a las 14:05 UTC con un hallazgo bloqueante.

En una subclase en Swift de una clase componible sin interfaz de sobrescrituras, como `BaseNoOverrides` en el componente de pruebas, el objeto que pasa por la nueva ruta es un `WinRTClassWeakReference<BaseNoOverrides>`. El `GetRuntimeClassName` de la vtable compartida de `IInspectable` intenta convertirlo a `WinRTClass`, la conversión falla y el objeto informa `WinRTClassWeakReference<…>` en lugar de su nombre de clase WinRT. Antes del cambio, el wrapper antiguo contenía la subclase real e informaba el nombre correcto. El código que busca tipos o metadatos XAML por nombre de clase en tiempo de ejecución recibiría el equivocado.

Una prueba para ese caso falló en CI antes de la corrección y pasó después. El `GetRuntimeClassName` de la vtable ahora inspecciona a través de la referencia débil.

## Ronda 2: una violación de acceso en `Resolve`

La segunda revisión, a las 14:57 UTC, encontró otro problema bloqueante.

`Resolve`, en la referencia débil del código de soporte, pasaba el puntero devuelto por `toABI` al método estático `AnyWrapper.queryInterface`, que interpreta ese puntero como un wrapper de Swift. Tras el primer cambio, el puntero puede ser el objeto nativo de WinRT, que no tiene esa disposición en memoria.

Se reprodujo. Con los cambios de `toABI` y `GetRuntimeClassName`, pero sin este, el proceso de pruebas termina con `0xC0000005`, una violación de acceso, justo al empezar `testResolveProjectedClass`, sin resumen de pruebas. Ahora `Resolve` llama a `QueryInterface` a través de la vtable del puntero que devuelve `toABI`, y una nueva clase en tiempo de ejecución `ReferenceTarget` en el componente de pruebas cubre el caso.

## Ronda 3: una falsa alarma sobre `GetWeakReference`

La tercera revisión, a las 15:27 UTC, planteó una tercera objeción bloqueante: que `GetWeakReference` fallaría ahora porque desenvuelve el objeto mediante un `QueryInterface` hacia la interfaz propia de Swift, de modo que el resultado de «todas las pruebas pasan» no podía ser correcto para esa ruta.

El código y CI demostraron que la afirmación era errónea y se rechazó. Mientras se investigaba, habían entrado dos cambios que no hacían falta. Ambos se revirtieron.

## Cómo quedó

El pull request se publicó a las 17:33 UTC ese mismo día: [«Pass projected runtime classes as themselves where WinRT takes an Object»](https://github.com/thebrowsercompany/swift-winrt/pull/272). Las cinco líneas crecieron a 16 archivos, +179 −6, en su mayoría pruebas y bindings de pruebas regenerados. En un runner de Windows de GitHub Actions, la app de pruebas ejecuta 112 pruebas con 1 omitida y ningún fallo, en Swift 6.2 en modo debug y Swift 6.4.1 en release; `main` tiene 110.

El pull request también documenta un cambio de comportamiento. Para un objeto proyectado que no es una subclase de Swift, un parámetro `Object` recibe ahora el propio objeto WinRT, así que leerlo de vuelta devuelve una instancia de Swift distinta (`===` es falso) y `==` compara la identidad COM.

La copia propia del parche en Yardlet se sustituyó por la versión revisada. A 8 de noviembre, el pull request no tiene comentarios ni revisiones, y solo se ha ejecutado un análisis estático; los flujos de compilación y pruebas todavía no han corrido en el fork.

## Qué hago ahora

Pedir al agente que escribió un cambio que lo revise de nuevo tiende a confirmar sus propias suposiciones. El segundo agente partió del código y de los resultados, y encontró dos fallos reales, uno de ellos un cierre abrupto, que tanto la sesión autora como una batería de pruebas en verde habían pasado por alto.

Así que un agente revisor recibe el diff y los resultados de pruebas, no mi conclusión. Y un revisor puede equivocarse con la misma seguridad con la que acierta: todo hallazgo bloqueante se reproduce o se comprueba en CI antes de aceptarlo o rechazarlo. La falsa alarma de la tercera ronda aun así costó tiempo y dos cambios que hubo que deshacer.

## Cómo funciona

En Yardlet ambos agentes se ejecutan desde sus propias CLI con las sesiones que ya tienen iniciadas. Una tarea de Claude Code puede ejecutar a Codex como subagente con `run_agent` y leer su respuesta en la misma conversación, o las dos tareas pueden estar una junto a otra en vista dividida. En un repositorio Git, cada tarea puede empezar en su propio worktree. La configuración está en el [README](https://github.com/zzunkie/yardlet), o puedes instalarlo con `brew install --cask zzunkie/tap/yardlet`.
