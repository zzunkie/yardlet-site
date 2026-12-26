---
title: "Qué consume tu límite en Claude Code: medición separada por tipo de token"
slug: claude-code-subscription-limit-tokens-measured
date: 2026-12-26
keywords: "límite de uso Claude Code, límite semanal Claude Code, lecturas de caché de prompt Claude Code, Opus 5.6 vs Sonnet 5.6 límite de suscripción, Claude Code utilization_precise, peso de tokens Claude Code"
description: "Aislamos la entrada nueva, las escrituras de caché de 1 hora, las lecturas de caché y los tokens de salida en Claude Opus 5.6 y Sonnet 5.6 con una resolución de medidor del 0.1%. Las lecturas de caché sí cuentan, las escrituras de caché de 1 hora consumen casi como las de 5 minutos y Sonnet consume ~0.65x a 0.74x por token frente a Opus."
---

Los consejos públicos sobre el límite semanal de Claude Code se contradicen entre sí. Unas publicaciones dicen que las lecturas de caché de prompt apenas cuentan para el tope de la suscripción. Otras dan por hecho que el límite sigue dólar por dólar las tarifas de lista de la API, o afirman que Opus agota la cuota semanal entre 2x y 11x más rápido que Sonnet.

Anthropic no publica los pesos de consumo de las suscripciones, y los registros de sesiones reales de programación mezclan todo y no permiten separarlos con claridad. El 26 de diciembre de 2026 ejecutamos cargas controladas en `claude 2.1.358` con `claude-opus-5-6` y `claude-sonnet-5-6`, en las que gastamos un solo tipo de token por bloque (entrada nueva, escrituras de caché de 1 hora, lecturas de caché y salida) y registramos el límite de siete días antes y después de cada prueba.

Las lecturas de caché sí cuentan para el límite semanal, con un descuento aproximado del 45% respecto al precio de lista de la API. Leer `140.8M` de tokens en caché con Opus 5.6 subió el medidor de siete días en `+0.5%`, y leer `176.5M` con Sonnet 5.6 lo subió en `+0.5%`. En Opus, eso equivale a cerca de `0.027x` por token frente a la entrada sin caché, menos que la proporción de lista `0.05x` de la API, pero suficiente para notarse en sesiones largas.

Las escrituras de caché de una hora consumieron cuota a un ritmo cercano al de la caché de 5 minutos. La entrada sin caché y la salida mantuvieron su proporción de lista 1:5 de la API (`~$3.0` por cada `0.1%` en Opus 5.6). Las escrituras de caché de una hora tienen un precio de lista `2.0x` en la API, pero solo consumieron entre `1.16x` y `1.29x` respecto a la entrada sin caché (`~$5.2` por cada `0.1%` en Opus), en línea con el multiplicador `1.25x` de la caché de 5 minutos.

Pasar de Opus 5.6 a Sonnet 5.6 redujo la cuota por token en torno a un `26%` a `35%`, aunque Sonnet 5.6 cuesta la mitad en las tarifas de lista de la API (`0.50x`). En los cuatro tipos de token, Sonnet 5.6 consumió entre `0.65x` y `0.74x` de cuota por token respecto a Opus 5.6. Por cada `1%` de cuota semanal, Opus 5.6 dio entre `1.3x` y `1.5x` más valor en dólares a precio de lista que Sonnet 5.6.

## Medición con una resolución del 0.1%

La pantalla `/usage` redondea el consumo del plan a porcentajes enteros, lo que oculta variaciones pequeñas. Al enviar la petición interna de control `get_usage` de Claude Code (la misma llamada local que hace `/usage`, sin consumir turnos de modelo), se obtiene `seven_day.utilization_precise` en pasos de `0.1%` junto con una marca de tiempo `as_of` del servidor que se actualiza cada 60 a 90 segundos.

Todas las pruebas se ejecutaron en una sola suscripción personal de Claude el 26 de diciembre de 2026 (solo ventana `seven_day`, `five_hour: null`, `Claude Code` al 100% en su desglose de uso, `claude 2.1.358`). Los precios de lista públicos de la API de Anthropic en esa fecha coincidieron con el `total_cost_usd` reportado por la CLI hasta el séptimo decimal:

| Modelo | Entrada nueva (`/1M`) | Escritura caché 5m (`/1M`) | Escritura caché 1h (`/1M`) | Lectura caché (`/1M`) | Salida (`/1M`) |
|---|---|---|---|---|---|
| `claude-opus-5-6` | `$4.00` | `$5.00` | `$8.00` | `$0.20` | `$20.00` |
| `claude-sonnet-5-6` | `$2.00` | `$2.50` | `$4.00` | `$0.10` | `$10.00` |

Para aislar cada categoría de tokens, ejecutamos cuatro cargas mediante `/opt/homebrew/bin/claude -p --output-format stream-json --strict-mcp-config --no-session-persistence` y esperamos una lectura `as_of` actualizada antes y después de cada bloque.

Para la entrada nueva (`in`), activamos `DISABLE_PROMPT_CACHING=1` para que `cache_creation_input_tokens` y `cache_read_input_tokens` permanecieran en `0`, y enviamos prompts sintéticos únicos de 565K tokens (`12` turnos en Opus, `24` turnos en Sonnet) que solo pedían `"OK"` (4 tokens de salida).

Para las escrituras de caché de una hora (`cc_1h`), dejamos activa la caché por defecto (las suscripciones de Claude Code aplican caché efímera de 1 hora de forma automática) y enviamos prompts únicos en sesiones nuevas con dos tamaños (`160K`, por debajo de 200K, y `554K`, por encima), de modo que el `99.8%+` del coste de lista recayó en `ephemeral_1h_input_tokens`.

Para las lecturas de caché (`cr`), abrimos una sesión persistente con `stream-json`, cargamos una vez un corpus de `687K` tokens para calentar la caché, esperamos una lectura base `as_of` posterior para excluir la escritura y enviamos `200` (Opus) o `250` (Sonnet) turnos consecutivos con `"Ping N: reply with only OK"`, de manera que el `99.7%` del coste tras el calentamiento provino de `cache_read_input_tokens`.

Para la salida (`out`), lanzamos `14` sesiones nuevas en paralelo que generaron `~50K` tokens de salida por turno (`1` turno por worker en Opus = `705K` de salida; `2` turnos por worker en Sonnet = `1.39M` de salida). Así el `85%` al `88%` del coste de lista quedó en `output_tokens`, y descontamos la escritura fija de caché de `17K` del prompt de sistema en cada turno.

Un control en reposo de 54 minutos sin ninguna petición se mantuvo plano (`10.1% -> 10.1%`, `+0.0%`). Como `seven_day.utilization_precise` avanza en pasos de `0.1%`, cada delta tiene un margen de redondeo de `+-0.05%` (cerca de `+-10%` en una prueba de `+0.5%` y `+-5%` en pruebas de `+0.9%` a `+1.2%`). También revisamos los archivos JSONL locales en `~/.claude/projects` para cada ventana y así registrar cualquier gasto simultáneo en segundo plano de la misma cuenta. El nivel del plan, la región, la carga en horas punta o futuros cambios en los servidores de Anthropic pueden modificar tanto los dólares absolutos por cada `1%` como los pesos relativos.

## Resultados de las 10 pruebas

| Prueba | Modelo | Tipo de token | Tokens principales | Coste de lista | Segundo plano en la cuenta | Delta `7d precise` | `$` de lista por `0.1%` | Cuota por `1M` tokens |
|---|---|---|---|---|---|---|---|---|
| 1 | Opus 5.6 | Entrada nueva (`565K x 12`) | `6.786M` | `$27.15` | `$0.25` | `12.9 -> 13.8` (`+0.9%`) | `$3.02` | `0.1326%` |
| 2 | Opus 5.6 | Escritura caché 1h (`554K x 6`) | `3.321M` | `$26.59` | `$0.00` | `7.3 -> 7.8` (`+0.5%`) | `$5.32` | `0.1505%` |
| 3 | Opus 5.6 | Escritura caché 1h (`160K x 20`) | `3.206M` | `$25.70` | `$0.80` | `10.9 -> 11.4` (`+0.5%`) | `$5.14` | `0.1560%` |
| 4 | Opus 5.6 | Lectura caché (`700K x 200`) | `140.820M` | `$28.26` | `$0.73` | `7.9 -> 8.4` (`+0.5%`) | `$5.65` | `0.0036%` |
| 5 | Opus 5.6 | Salida (`50K x 14`) | `0.705M` | `$16.09` (`$14.11` salida) | `$2.98` | `11.4 -> 11.9` (`+0.5%`) | `~$3.3` (salida neta) | `~0.61%` |
| 6 | Sonnet 5.6 | Entrada nueva (`565K x 24`) | `13.581M` | `$27.17` | `$0.64` | `13.8 -> 15.0` (`+1.2%`) | `$2.26` | `0.0884%` |
| 7 | Sonnet 5.6 | Escritura caché 1h (`554K x 12`) | `6.649M` | `$26.61` | `$1.55` | `8.5 -> 9.3` (`+0.8%`) | `$3.33` | `0.1203%` |
| 8 | Sonnet 5.6 | Escritura caché 1h (`160K x 40`) | `6.426M` | `$25.75` | `$0.79` | `10.2 -> 10.9` (`+0.7%`) | `$3.68` | `0.1089%` |
| 9 | Sonnet 5.6 | Lectura caché (`706K x 250`) | `176.509M` | `$17.71` | `$3.37` | `15.8 -> 16.3` (`+0.5%`) | `~$4.1` (lectura neta) | `~0.0024%` |
| 10 | Sonnet 5.6 | Salida (`50K x 28`) | `1.387M` | `$15.89` (`$13.87` salida) | `$6.09` | `15.0 -> 15.7` (`+0.7%`) | `~$2.6` (salida neta) | `~0.39%` |

*(En las pruebas 5, 9 y 10, los valores netos restan la escritura fija de caché del prompt de sistema y el gasto en segundo plano de la cuenta al ritmo medido de caché de Opus. Las cinco pruebas cortas principales 1, 2, 3, 6 y 8 tuvieron entre `$0.00` y `$0.80` de gasto en segundo plano, por debajo del `0.02%` de la cuota. Las cifras brutas apuntan en la misma dirección en todos los tipos de token.)*

```diagram claude-limit-weights
Opus 5.6 (cuota por 1M tokens, normalizada a entrada nueva = 1.00x)
  Entrada nueva  $4.00/M  -> 0.133% / 1M  (1.00x medido | 1.00x lista API)
  Salida        $20.00/M  -> ~0.61% / 1M  (~4.6x medido | 5.00x lista API)
  Escritura 1h   $8.00/M  -> 0.153% / 1M  (1.16x medido | 2.00x lista API -> ~tarifa 5m)
  Lectura caché  $0.20/M  -> 0.0036%/ 1M  (0.027x medido| 0.05x lista API -> ~45% dto. extra)

Sonnet 5.6 vs Opus 5.6 (mismo coste de lista API = ~$26)
  Entrada nueva $27.15 Opus -> +0.9%  |  $27.17 Sonnet -> +1.2%  (Sonnet = 0.67x/tok)
  Escritura 1h  $25.70 Opus -> +0.5%  |  $25.75 Sonnet -> +0.7%  (Sonnet = 0.70-0.74x/tok)
  Lectura caché $28.26 Opus -> +0.5%  |  $17.71 Sonnet -> +0.5%  (Sonnet = ~0.68x/tok)
```

## Las lecturas de caché cuentan, con un descuento extra cercano al 45%

En la API, las lecturas de caché en Opus 5.6 cuestan un 95% menos que la entrada sin caché (`$0.20/M` frente a `$4.00/M`, una relación de `0.05x`). Como los límites por minuto de tokens de entrada en la API también excluyen los tokens en caché en varios modelos, muchos artículos trasladaron esa regla a las suscripciones de Claude y afirmaron que las lecturas de caché apenas cuentan.

Sí cuentan. Enviar 200 pings mínimos con `"OK"` sobre un contexto ya en caché de `700K` tokens generó `140.82M` de tokens de lectura de caché (`$28.26` a precio de lista) y movió `seven_day.utilization_precise` de `7.9%` a `8.4%` (`+0.5%`). Al repetir la prueba en Sonnet 5.6 con 250 pings (`176.51M` de tokens de lectura de caché, `$17.71` a precio de lista), el medidor pasó de `15.8%` a `16.3%` (`+0.5%`).

Al comparar `0.0036% / 1M` con el `0.1326% / 1M` de la entrada nueva, las lecturas de caché quedan alrededor de `0.027x` respecto a la entrada sin caché en ambos modelos. Por cada dólar a precio de lista, pesan cerca de un 45% menos que la entrada nueva o la salida, lo que explica por qué las sesiones con caché caliente rinden mucho más que los prompts en frío. Aun así, `0.0036%` por millón de tokens se acumula en bucles de agentes: 200 turnos de llamadas a herramientas con un contexto de `500K` tokens consumen `100M` de lecturas de caché (`~0.36%` en Opus) solo por reenviar el contexto, antes de contar nuevas escrituras o código generado.

## Las escrituras de caché de una hora se comportan como las de 5 minutos

Las suscripciones de Claude Code aplican por defecto caché efímera de prompt de 1 hora (`ephemeral_1h_input_tokens`), que figura a `2.0x` de la entrada base en la API (`$8/M` en Opus 5.6, `$4/M` en Sonnet 5.6). Si las suscripciones aplicaran `2.0x` en el medidor semanal, `3.32M` de tokens de escritura de caché de 1 hora en Opus (`$26.59`) consumirían `~0.88%`, igual que `6.79M` de tokens de entrada nueva (`$27.15 -> +0.9%`).

En lugar de eso, las dos pruebas de escritura de caché de 1 hora en Opus consumieron `+0.5%`:

- Tamaño de prompt de `554K` (`3.321M` tokens, `$26.59`, `$0.00` en segundo plano): `7.3% -> 7.8%` (`+0.5%`, `0.1505% / 1M`)
- Tamaño de prompt de `160K` (`3.206M` tokens, `$25.70`, `$0.80` en segundo plano): `10.9% -> 11.4%` (`+0.5%`, `0.1560% / 1M`)

Dividir `0.153% / 1M` entre el `0.1326% / 1M` de la entrada nueva da `1.16x`. En Sonnet 5.6 (`0.114% / 1M` frente a `0.0884% / 1M`), la relación es de `1.29x`. Ambas quedan cerca de `1.25x`, el multiplicador de la API para escrituras de caché de 5 minutos (`$5/M` en Opus, `$2.50/M` en Sonnet).

Al comparar los pares de `160K` y `554K`, no apareció ningún recargo adicional por encima de `200K` tokens de entrada ni en Opus 5.6 (`$5.14` frente a `$5.32` por cada `0.1%`) ni en Sonnet 5.6 (`$3.68` frente a `$3.33` por cada `0.1%`).

## Sonnet 5.6 recorta la cuota un ~30% por token pese a costar la mitad en la API

En la tabla de precios de la API de Anthropic, Sonnet 5.6 cuesta la mitad que Opus 5.6 en todas las columnas (`$2/$4/$0.10/$10` frente a `$4/$8/$0.20/$20`). Esperábamos que el mismo importe en dólares de API (`~$26`) en ambos modelos produjera el mismo descenso porcentual.

En pruebas emparejadas consecutivas con un minuto de diferencia, idéntico tamaño de prompt de `160K` y gasto de lista casi igual (`$25.75` frente a `$25.70`, segundo plano `$0.79` frente a `$0.80`), Sonnet 5.6 movió el medidor `+0.7%` mientras que Opus 5.6 lo movió `+0.5%`. Esa brecha se mantuvo en los cuatro tipos de token:

| Tipo de token | Opus 5.6 (`$ lista / 1%`) | Sonnet 5.6 (`$ lista / 1%`) | Valor en dólares Opus / Sonnet por `1%` | Cuota Sonnet / Opus por token |
|---|---|---|---|---|
| Entrada nueva | `$30.2` | `$22.6` | `1.34x` | `0.67x` |
| Escritura caché 1h | `$52.3` | `$35.0` | `1.49x` | `0.74x` |
| Lectura caché | `$56.5` | `~$41` | `~1.38x` | `~0.68x` |
| Salida | `~$33` | `~$26` | `~1.27x` | `~0.65x` |

Anthropic no explica por qué Sonnet 5.6 tiene un peso de cuota más alto por dólar de API que Opus 5.6 (ya sea porque los pesos de suscripción todavía reflejan una referencia anterior de `$3/$15` para Sonnet o por costes internos de inferencia). Sea cual sea la fórmula interna, cambiar de Opus 5.6 a Sonnet 5.6 redujo el consumo de cuota por token entre un `26%` y un `35%`, lejos del `50%` que sugiere la tarifa de precios.

## Cómo ahorrar cuota semanal

Reinicia o compacta las sesiones largas cuando cambies de tarea. Mantener viva una transcripción de `500K` tokens durante cientos de llamadas a herramientas consume cuota semanal real solo por reenviar el contexto (`~0.36%` cada 200 turnos en Opus), así que arrastrar los registros de depuración de ayer sale más caro que empezar limpio.

Cuida los prefijos de la caché de prompt y mantén concisa la salida generada. La entrada sin caché y la salida queman cuota entre `1.6x` y `1.8x` más rápido por dólar de lista de API que el tráfico en caché (`~$3.0` por cada `0.1%` frente a `~$5.2` a `$5.6` por cada `0.1%`). Modificar el inicio del prompt provoca fallos de caché, y pedir explicaciones extensas o volcados completos de archivos golpea la parte más cara del medidor (`~0.61%` por cada `1M` de tokens de salida en Opus 5.6).

Baja a Sonnet solo cuando termine en un número parecido de turnos. Como Sonnet 5.6 ahorra un `~30%` por token en vez de un `50%`, cualquier tarea en la que Sonnet necesite dos turnos extra de reintento para resolver lo que Opus 5.6 arregla a la primera acabará gastando más cuota semanal.

No estimes la cuota restante de suscripción a partir de dólares equivalentes de API. En esta sola cuenta, un `1%` de cuota semanal osciló entre `$22.6` (entrada nueva en Sonnet) y `$56.5` (lecturas de caché en Opus), una diferencia de `2.5x` que depende únicamente del modelo y la proporción de caché. Por eso en la vista de uso de [Yardlet](https://github.com/zzunkie/yardlet) mostramos por separado los costes locales equivalentes de API y los límites en vivo de `get_usage` del servidor, sin convertir uno en otro.
