---
title: "O que consome seu limite no Claude Code: medindo cada tipo de token separado"
slug: claude-code-subscription-limit-tokens-measured
date: 2026-12-26
keywords: "limite de uso Claude Code, limite semanal Claude Code, limite leitura de cache de prompt Claude Code, Opus 5.6 vs Sonnet 5.6 limite assinatura, Claude Code utilization_precise, peso de tokens Claude Code"
description: "Isolamos entrada nova, gravações de cache de 1 hora, leituras de cache e tokens de saída no Claude Opus 5.6 e no Sonnet 5.6 com resolução de 0.1% no medidor. Leituras de cache entram na conta, gravações de 1 hora consomem quase na taxa de 5 minutos e o Sonnet usa ~0.65x a 0.74x do Opus por token."
---

As dicas públicas sobre o limite semanal do Claude Code se contradizem. Alguns posts dizem que leituras do cache de prompt quase não entram na cota da assinatura. Outros partem do princípio de que o limite acompanha dólar por dólar a tabela da API, ou afirmam que o Opus esgota a cota semanal de 2x a 11x mais rápido que o Sonnet.

A Anthropic não publica os pesos usados no limite das assinaturas, e logs comuns de programação misturam tudo e não deixam separar cada fatia direito. Em 26 de dezembro de 2026, rodamos cargas controladas no `claude 2.1.358` com `claude-opus-5-6` e `claude-sonnet-5-6`. Cada bloco gastou um único tipo de token por vez (entrada nova, gravações de cache de 1 hora, leituras de cache e saída), com o limite de sete dias anotado antes e depois.

Leituras de cache entram sim no limite semanal, com cerca de 45% de desconto extra sobre o preço de lista da API. Ler `140.8M` de tokens em cache no Opus 5.6 fez o medidor de sete dias subir `+0.5%`, e ler `176.5M` no Sonnet 5.6 também subiu `+0.5%`. No Opus, isso dá cerca de `0.027x` da entrada sem cache por token, menos que a razão de `0.05x` da tabela da API, mas o bastante para aparecer em sessões longas.

Gravações de cache de uma hora consumiram cota perto da taxa de cache de 5 minutos. Entrada sem cache e saída acompanharam a proporção 1:5 da tabela da API (`~$3.0` por `0.1%` no Opus 5.6). Gravações de cache de uma hora têm preço de lista `2.0x` na API, mas consumiram só `1.16x` a `1.29x` da entrada sem cache (`~$5.2` por `0.1%` no Opus), bem perto do multiplicador `1.25x` do cache de 5 minutos.

Trocar o Opus 5.6 pelo Sonnet 5.6 cortou o consumo de cota por token em cerca de `26%` a `35%`, mesmo com o Sonnet 5.6 custando metade do preço de lista da API (`0.50x`). Nos quatro tipos de token, o Sonnet 5.6 consumiu cerca de `0.65x` a `0.74x` da cota por token do Opus 5.6. Por cada `1%` de cota semanal, o Opus 5.6 entregou cerca de `1.3x` a `1.5x` mais valor em dólares de tabela do que o Sonnet 5.6.

## Medindo com resolução de 0.1%

A tela `/usage` arredonda o uso do plano para porcentagens inteiras e esconde variações pequenas. Enviar a requisição interna de controle `get_usage` do Claude Code (a mesma chamada local que `/usage` faz, com zero turnos de modelo) devolve `seven_day.utilization_precise` em passos de `0.1%`, junto com um timestamp `as_of` do servidor atualizado a cada 60 a 90 segundos.

Todos os testes rodaram em uma única assinatura pessoal do Claude em 26 de dezembro de 2026 (só janela `seven_day`, `five_hour: null`, `Claude Code` em 100% do detalhamento de uso, `claude 2.1.358`). Os preços de lista publicados pela Anthropic nessa data bateram com o `total_cost_usd` reportado pela CLI até a sétima casa decimal:

| Modelo | Entrada nova (`/1M`) | Gravação cache 5m (`/1M`) | Gravação cache 1h (`/1M`) | Leitura cache (`/1M`) | Saída (`/1M`) |
|---|---|---|---|---|---|
| `claude-opus-5-6` | `$4.00` | `$5.00` | `$8.00` | `$0.20` | `$20.00` |
| `claude-sonnet-5-6` | `$2.00` | `$2.50` | `$4.00` | `$0.10` | `$10.00` |

Para isolar cada tipo de token, rodamos quatro cargas via `/opt/homebrew/bin/claude -p --output-format stream-json --strict-mcp-config --no-session-persistence` e esperamos uma leitura `as_of` nova antes e depois de cada bloco.

Para entrada nova (`in`), definimos `DISABLE_PROMPT_CACHING=1` para manter `cache_creation_input_tokens` e `cache_read_input_tokens` em `0`, e enviamos prompts sintéticos únicos de 565K tokens (`12` turnos no Opus, `24` turnos no Sonnet) pedindo apenas `"OK"` (4 tokens de saída).

Para gravações de cache de uma hora (`cc_1h`), mantivemos o cache padrão ativado (assinaturas do Claude Code aplicam cache efêmero de 1 hora automaticamente) e enviamos prompts únicos em sessões novas em dois tamanhos (`160K`, abaixo de 200K, e `554K`, acima). Assim, `99.8%+` do custo de tabela foi para `ephemeral_1h_input_tokens`.

Para leituras de cache (`cr`), abrimos uma sessão persistente em `stream-json`, aquecemos um corpus de `687K` tokens uma vez, esperamos uma nova linha de base `as_of` depois do aquecimento para excluir a gravação e enviamos `200` (Opus) ou `250` (Sonnet) turnos seguidos de `"Ping N: reply with only OK"`. Com isso, `99.7%` do custo após o aquecimento veio de `cache_read_input_tokens`.

Para saída (`out`), rodamos `14` sessões novas em paralelo que geraram `~50K` tokens de saída por turno (`1` turno por worker no Opus = `705K` de saída; `2` turnos por worker no Sonnet = `1.39M` de saída). Isso manteve `85%` a `88%` do custo de tabela em `output_tokens`, e descontamos a gravação fixa de cache de `17K` do prompt de sistema por turno.

Um controle ocioso de 54 minutos com zero requisições ficou estável (`10.1% -> 10.1%`, `+0.0%`). Como `seven_day.utilization_precise` avança de `0.1%` em `0.1%`, cada delta tem margem de arredondamento de `+-0.05%` (cerca de `+-10%` em uma rodada de `+0.5%` e `+-5%` entre `+0.9%` e `+1.2%`). Também auditamos os arquivos JSONL locais em `~/.claude/projects` em cada janela para registrar qualquer gasto simultâneo em segundo plano na mesma conta. Planos diferentes, regiões, horários de pico ou futuras mudanças nos servidores da Anthropic podem alterar tanto os dólares absolutos por `1%` quanto os pesos relativos.

## Resultados das 10 rodadas

| Rodada | Modelo | Tipo de token | Tokens principais | Custo de tabela | Segundo plano na conta | Delta `7d precise` | `$` tabela por `0.1%` | Cota por `1M` tokens |
|---|---|---|---|---|---|---|---|---|
| 1 | Opus 5.6 | Entrada nova (`565K x 12`) | `6.786M` | `$27.15` | `$0.25` | `12.9 -> 13.8` (`+0.9%`) | `$3.02` | `0.1326%` |
| 2 | Opus 5.6 | Gravação cache 1h (`554K x 6`) | `3.321M` | `$26.59` | `$0.00` | `7.3 -> 7.8` (`+0.5%`) | `$5.32` | `0.1505%` |
| 3 | Opus 5.6 | Gravação cache 1h (`160K x 20`) | `3.206M` | `$25.70` | `$0.80` | `10.9 -> 11.4` (`+0.5%`) | `$5.14` | `0.1560%` |
| 4 | Opus 5.6 | Leitura cache (`700K x 200`) | `140.820M` | `$28.26` | `$0.73` | `7.9 -> 8.4` (`+0.5%`) | `$5.65` | `0.0036%` |
| 5 | Opus 5.6 | Saída (`50K x 14`) | `0.705M` | `$16.09` (`$14.11` saída) | `$2.98` | `11.4 -> 11.9` (`+0.5%`) | `~$3.3` (saída líq.) | `~0.61%` |
| 6 | Sonnet 5.6 | Entrada nova (`565K x 24`) | `13.581M` | `$27.17` | `$0.64` | `13.8 -> 15.0` (`+1.2%`) | `$2.26` | `0.0884%` |
| 7 | Sonnet 5.6 | Gravação cache 1h (`554K x 12`) | `6.649M` | `$26.61` | `$1.55` | `8.5 -> 9.3` (`+0.8%`) | `$3.33` | `0.1203%` |
| 8 | Sonnet 5.6 | Gravação cache 1h (`160K x 40`) | `6.426M` | `$25.75` | `$0.79` | `10.2 -> 10.9` (`+0.7%`) | `$3.68` | `0.1089%` |
| 9 | Sonnet 5.6 | Leitura cache (`706K x 250`) | `176.509M` | `$17.71` | `$3.37` | `15.8 -> 16.3` (`+0.5%`) | `~$4.1` (leitura líq.) | `~0.0024%` |
| 10 | Sonnet 5.6 | Saída (`50K x 28`) | `1.387M` | `$15.89` (`$13.87` saída) | `$6.09` | `15.0 -> 15.7` (`+0.7%`) | `~$2.6` (saída líq.) | `~0.39%` |

*(Nas rodadas 5, 9 e 10, a coluna líquida desconta a gravação fixa de cache do prompt de sistema e o gasto em segundo plano da conta na taxa medida de cache do Opus. As cinco rodadas curtas principais 1, 2, 3, 6 e 8 tiveram de `$0.00` a `$0.80` de gasto em segundo plano, abaixo de `0.02%` da cota. Os números brutos apontam na mesma direção em todos os tipos de token.)*

```diagram claude-limit-weights
Opus 5.6 (cota por 1M tokens, normalizada para entrada nova = 1.00x)
  Entrada nova  $4.00/M  -> 0.133% / 1M  (1.00x medido | 1.00x tabela API)
  Saída        $20.00/M  -> ~0.61% / 1M  (~4.6x medido | 5.00x tabela API)
  Gravação 1h   $8.00/M  -> 0.153% / 1M  (1.16x medido | 2.00x tabela API -> ~taxa 5m)
  Leitura cache $0.20/M  -> 0.0036%/ 1M  (0.027x medido| 0.05x tabela API -> ~45% desc. extra)

Sonnet 5.6 vs Opus 5.6 (mesmo valor de tabela API = ~$26)
  Entrada nova  $27.15 Opus -> +0.9%  |  $27.17 Sonnet -> +1.2%  (Sonnet = 0.67x/tok)
  Gravação 1h   $25.70 Opus -> +0.5%  |  $25.75 Sonnet -> +0.7%  (Sonnet = 0.70-0.74x/tok)
  Leitura cache $28.26 Opus -> +0.5%  |  $17.71 Sonnet -> +0.5%  (Sonnet = ~0.68x/tok)
```

## Leituras de cache contam, com cerca de 45% de desconto extra

Na API, leituras de cache no Opus 5.6 custam 95% menos que entrada sem cache (`$0.20/M` contra `$4.00/M`, razão de `0.05x`). Como os limites de tokens de entrada por minuto da API também excluem tokens em cache em vários modelos, muitos artigos levaram essa regra para as assinaturas do Claude e afirmaram que leituras de cache quase não contam.

Elas contam. Enviar 200 pings curtos de `"OK"` contra um contexto aquecido de `700K` tokens gerou `140.82M` de tokens de leitura de cache (`$28.26` de tabela) e moveu `seven_day.utilization_precise` de `7.9%` para `8.4%` (`+0.5%`). Repetir o teste no Sonnet 5.6 com 250 pings (`176.51M` de tokens de leitura de cache, `$17.71` de tabela) moveu o medidor de `15.8%` para `16.3%` (`+0.5%`).

Comparar `0.0036% / 1M` com `0.1326% / 1M` da entrada nova coloca as leituras de cache em cerca de `0.027x` da entrada sem cache nos dois modelos. Por dólar de preço de lista, isso pesa cerca de 45% menos que entrada nova ou saída, o que explica por que sessões com cache quente rendem muito mais do que prompts frios. Ainda assim, `0.0036%` por milhão de tokens se acumula em loops de agentes: 200 turnos de chamadas de ferramenta com contexto de `500K` tokens consomem `100M` de leituras de cache (`~0.36%` no Opus) só no reenvio do contexto, antes de contar novas gravações ou código gerado.

## Gravações de cache de uma hora se comportam como gravações de 5 minutos

As assinaturas do Claude Code aplicam cache efêmero de prompt de 1 hora (`ephemeral_1h_input_tokens`) por padrão, que sai por `2.0x` da entrada base na API (`$8/M` no Opus 5.6, `$4/M` no Sonnet 5.6). Se as assinaturas cobrassem `2.0x` dentro do medidor semanal, `3.32M` de tokens de gravação de cache de 1 hora no Opus (`$26.59`) consumiriam `~0.88%`, empatando com `6.79M` de tokens de entrada nova (`$27.15 -> +0.9%`).

Em vez disso, as duas rodadas de gravação de cache de 1 hora no Opus consumiram `+0.5%`:

- Prompt de `554K` (`3.321M` tokens, `$26.59`, `$0.00` em segundo plano): `7.3% -> 7.8%` (`+0.5%`, `0.1505% / 1M`)
- Prompt de `160K` (`3.206M` tokens, `$25.70`, `$0.80` em segundo plano): `10.9% -> 11.4%` (`+0.5%`, `0.1560% / 1M`)

Dividir `0.153% / 1M` pelos `0.1326% / 1M` da entrada nova resulta em `1.16x`. No Sonnet 5.6 (`0.114% / 1M` contra `0.0884% / 1M`), a razão é `1.29x`. Os dois valores ficam perto de `1.25x`, o multiplicador da API para gravações de cache de 5 minutos (`$5/M` no Opus, `$2.50/M` no Sonnet).

Comparando os pares de `160K` e `554K`, não apareceu cobrança extra acima de `200K` tokens de entrada nem no Opus 5.6 (`$5.14` contra `$5.32` por `0.1%`) nem no Sonnet 5.6 (`$3.68` contra `$3.33` por `0.1%`).

## O Sonnet 5.6 corta a cota em ~30% por token apesar de custar metade na API

Na tabela de preços da API da Anthropic, o Sonnet 5.6 custa metade do Opus 5.6 em todas as colunas (`$2/$4/$0.10/$10` contra `$4/$8/$0.20/$20`). Esperávamos que o mesmo valor em dólares de API (`~$26`) nos dois modelos produzisse a mesma queda percentual.

Em rodadas pareadas consecutivas com um minuto de intervalo, prompts idênticos de `160K` e gasto de tabela quase igual (`$25.75` contra `$25.70`, segundo plano `$0.79` contra `$0.80`), o Sonnet 5.6 moveu o medidor `+0.7%` enquanto o Opus 5.6 moveu `+0.5%`. Essa diferença se manteve nos quatro tipos de token:

| Tipo de token | Opus 5.6 (`$ tabela / 1%`) | Sonnet 5.6 (`$ tabela / 1%`) | Valor em dólares Opus / Sonnet por `1%` | Cota Sonnet / Opus por token |
|---|---|---|---|---|
| Entrada nova | `$30.2` | `$22.6` | `1.34x` | `0.67x` |
| Gravação cache 1h | `$52.3` | `$35.0` | `1.49x` | `0.74x` |
| Leitura cache | `$56.5` | `~$41` | `~1.38x` | `~0.68x` |
| Saída | `~$33` | `~$26` | `~1.27x` | `~0.65x` |

A Anthropic não publica por que o Sonnet 5.6 tem um peso de cota maior por dólar de API do que o Opus 5.6 (se os pesos de assinatura ainda refletem uma base anterior de `$3/$15` do Sonnet ou custos internos de inferência). Seja qual for a fórmula interna, trocar do Opus 5.6 para o Sonnet 5.6 reduziu o gasto de cota por token em cerca de `26%` a `35%`, abaixo dos `50%` sugeridos pela tabela de preços.

## Como economizar cota semanal

Reinicie ou compacte sessões longas quando mudar de tarefa. Manter viva uma transcrição de `500K` tokens ao longo de centenas de chamadas de ferramenta consome cota semanal real só no reenvio de contexto (`~0.36%` a cada 200 turnos no Opus). Carregar logs de depuração de ontem custa mais caro do que começar limpo.

Proteja os prefixos do cache de prompt e mantenha a saída gerada concisa. Entrada sem cache e saída consomem cota cerca de `1.6x` a `1.8x` mais rápido por dólar de tabela da API do que tráfego em cache (`~$3.0` por `0.1%` contra `~$5.2` a `$5.6` por `0.1%`). Alterar o início do prompt força falhas de cache, e pedir explicações longas ou arquivos inteiros despejados na resposta atinge a parte mais cara do medidor (`~0.61%` por `1M` de tokens de saída no Opus 5.6).

Desça para o Sonnet só quando ele terminar em um número parecido de turnos. Como o Sonnet 5.6 economiza `~30%` por token em vez de `50%`, qualquer tarefa em que o Sonnet precise de dois turnos extras de tentativa para resolver o que o Opus 5.6 corrige de primeira acaba gastando mais cota semanal.

Não projete a cota restante da assinatura a partir de dólares equivalentes de API. Nesta única conta, `1%` de cota semanal variou de `$22.6` (entrada nova no Sonnet) a `$56.5` (leituras de cache no Opus), uma abertura de `2.5x` que depende apenas do modelo e da fatia em cache. É por isso que na tela de uso do [Yardlet](https://github.com/zzunkie/yardlet) mostramos separados os custos locais equivalentes de API e os limites ao vivo do servidor via `get_usage`, sem converter um no outro.
