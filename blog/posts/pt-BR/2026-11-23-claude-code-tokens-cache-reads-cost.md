---
title: "98% dos nossos tokens no Claude Code eram leituras de cache, mas só 52% do custo"
slug: claude-code-tokens-cache-reads-cost
date: 2026-11-23
description: "Em 8 dias de transcrições do Claude Code no meu Mac, leituras de cache foram 98% dos tokens, mas só 52% do custo equivalente de API, enquanto gravações de cache e saída ficaram com 35% e 13%."
---

Em 3 de novembro às 18:39 (horário da Coreia), escrevi em coreano para a minha sessão coordenadora (uma sessão de agente que distribui trabalho para as outras): "Parece que o pessoal gosta de acompanhar coisas como uso de tokens. Será que colocamos na tela inicial ou em algum lugar que faça sentido?" Às 18:49 escrevi de novo: "Vamos ver o que as pessoas gostam e comparar."

O [Yardlet](https://github.com/zzunkie/yardlet) é um app gratuito e de código aberto para Mac que eu desenvolvo para rodar agentes de programação como Claude Code e Codex lado a lado em uma única janela. Uma sessão olhou as telas de uso dos apps oficiais dos agentes e das ferramentas da comunidade que cobrem o que falta ali. As telas dos próprios agentes dão destaque ao limite do plano (percentual usado nas janelas de 5 horas e semanal) e ao horário de reset. Elas deixam de fora qual tarefa ou projeto gastou os tokens, quando o limite acaba nesse ritmo e o custo equivalente de API, justamente o que as ferramentas da comunidade mostram.

Quatro decisões voltaram para mim: colocar uma faixa de uso na tela inicial, mostrar o custo equivalente de API ali também, ativar a contagem por padrão e manter o histórico por um ano. Deixei por conta da coordenadora, que seguiu a opção recomendada para cada uma.

## O que 8 dias de transcrições mostraram

Antes de implementar qualquer coisa, a sessão leu 8 dias de transcrições do Claude Code no meu Mac, de 27 de outubro a 3 de novembro, em modo somente leitura.

Nesses 8 dias, 98% dos tokens do Claude Code foram leituras de cache, mas essas leituras responderam por só 52% do custo equivalente de API. Gravações de cache foram 2% dos tokens e 35% do custo, saída foi 0.2% dos tokens e 13% do custo, e entrada nova (sem cache) ficou abaixo de 0.01% nos dois casos. Em 17 de novembro, uma sessão recontou os mesmos 8 dias usando os dados do recurso já publicado e chegou às mesmas proporções. Nas duas semanas seguintes, de 4 a 16 de novembro, a mesma contagem colocou leituras de cache em 98% dos tokens e 49% do custo. Gravações de cache ficaram com 35% do custo, e saída com 16%.

| Tipo | Fatia de tokens | Fatia do custo equivalente de API |
| --- | --- | --- |
| Leituras de cache | 98% | 52% |
| Gravações de cache | 2% | 35% |
| Saída | 0.2% | 13% |
| Entrada nova | abaixo de 0.01% | abaixo de 0.01% |

O Claude Opus 5.5 respondeu por 99.6% desses tokens. Na página pública de preços da Anthropic (copiada para o Yardlet em 3 de novembro), os valores por milhão de tokens são $4 para entrada, $5 para gravação de cache de 5 minutos ou $8 para gravação de 1 hora, $0.20 para leitura de cache e $20 para saída. Ou seja, uma leitura de cache custa 1/20 da entrada nova, uma gravação de cache custa de 25 a 40 vezes uma leitura, e a saída custa 100 vezes uma leitura.

Esses valores em dólar são equivalentes de API. Uma assinatura não paga por eles; paga em limites do plano, e o app rotula o número como "Equivalente de API". Na faixa da tela inicial e na página de uso, desenhamos as barras pelo custo equivalente de API em vez de tokens e colocamos duas barras para a divisão por tipo (uma de tokens acima de uma de custo) para mostrar os dois lados juntos.

## Onde a contagem deu errado

O Claude Code grava uma linha na transcrição para cada bloco de conteúdo de uma resposta, e todas essas linhas repetem o uso acumulado enquanto a saída cresce até o total final. Por isso cada resposta (`message.id`) entra na conta uma única vez, pegando a maior saída.

Quando uma conversa vira um fork, ela copia respostas anteriores para um arquivo novo. Nossa primeira ideia foi detectar cópias pela data de criação do arquivo, mas não deu certo. Entre os arquivos dos últimos 3 dias, 94 de 222 tinham a primeira resposta mais antiga do que a data de criação do arquivo, por motivos como reorganização das pastas de conta. Em vez disso, guardamos os últimos 14 dias de IDs de resposta em um banco SQLite pequeno, e quando um ID aparece de novo só somamos a saída ainda não contada. O mesmo ID apareceu em dois arquivos 152 vezes em cerca de 79,000 respostas.

O Codex grava totais acumulados, então cada medição é a diferença para a anterior. Como o arquivo de um subagente do Codex repete no início o histórico do pai, ignoramos essa parte.

## Lendo os limites do plano

Nunca estimamos limites de plano a partir de tokens locais; mostramos só as leituras devolvidas pelo próprio provedor. A estimativa de "acaba em" usa duas leituras do provedor na mesma janela, separadas por pelo menos 15 minutos na última hora. Checar os limites a cada 5 minutos com a tela inicial aberta iniciava as CLIs de três contas 36 vezes por hora, então passamos o intervalo para 15 minutos.

A contagem saiu ativada por padrão no Yardlet 0.11.9, e desligar o recurso apaga a pasta de contagens (`~/.yardlet/usage/`).
