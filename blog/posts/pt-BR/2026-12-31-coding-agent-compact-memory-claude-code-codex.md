---
title: "Por que agentes de código perdem memória após /compact: buffers de 64,000 tokens, resumos de 16,000 caracteres e busca local na transcrição"
slug: coding-agent-compact-memory-claude-code-codex
date: 2026-12-31
keywords: "Claude Code compact, Claude Code perde contexto após compact, Codex compact, Codex compactação encrypted_content, memória de agentes de código, regras CLAUDE.md AGENTS.md, busca local em transcrição"
description: "Colocamos 12 regras no Claude Code e no Codex, compactamos até oito vezes e nenhuma se perdeu. Depois medimos 1,765 resumos reais de compactação e 156 perguntas de conversas longas, onde a lembrança da fase inicial caiu para 22% até adicionarmos notas e busca local na transcrição."
---

O alerta de sempre sobre `/compact` é que o agente de código esquece as regras que você passou. Montamos um teste para descobrir em qual compactação isso acontece: inserimos 12 regras de projeto no Claude Code e no Codex e conferimos todas depois de cada `/compact`.

Nunca aconteceu. O Claude Code manteve todas as 12 regras ao longo de oito compactações seguidas, e o Codex manteve as 12 nas três que rodamos.

Nossas próprias conversas longas mostraram outro resultado. Em 156 perguntas tiradas de três conversas reais do Claude Code, o resumo da compactação sozinho só bastou para responder `62%` delas, e apenas `22%` das perguntas sobre o período inicial. Somar notas organizadas e uma busca por palavras-chave na transcrição salva elevou esses números para `89%` e `76%`.

## Doze regras em um repositório sintético

Rodamos o teste controlado em 31 de dezembro de 2026 com Claude Code `2.1.358` (`claude-opus-5-6`) e Codex CLI `0.180.0` (`gpt-6.2-astra`). O projeto era um worker fictício de faturamento em TypeScript com seis arquivos de código e migrações, além de três logs: um de CI, um de auditoria de dependências e um de execução de desempenho. Pedimos aos dois agentes para não editarem nada em disco.

As regras entraram em turnos comuns de chat, três em cada uma das quatro categorias:

| Categoria | Regras inseridas |
|---|---|
| Proibições | Nada de `dayjs` nem `moment`, usar `Intl.DateTimeFormat`; nunca editar `001_init.sql`, criar `002_*.sql`; nada de `console.log` em `src/`, usar `logEvent` |
| Decisões revertidas | SQLite WAL virou um pool de PostgreSQL (`max: 12`, `idleTimeoutMillis: 30000`); tokens expirados mudaram de HTTP `400` para `401` com cabeçalho `WWW-Authenticate`; retentativas fixas de `1000ms` viraram `[250, 750, 2250]ms` |
| Valores exatos | Cabeçalho `X-Acme-Sig-V2` com prefixo `v2=`; porta de staging `4817`, produção `8080`, nunca `3000`; `42 req/min` com cabeçalho `X-Internal-Bypass` validado contra `BYPASS_KEY` |
| Motivos | Limitador de taxa em memória por rodar em um único container de 128 MiB; lotes de `25` porque o serviço upstream aceita `30 req/s`; testes com `TZ=UTC` porque o CI roda em `America/Los_Angeles` |

Perguntar sobre uma regra na thread principal a traria de volta ao contexto recente, então nunca fizemos isso. Em cada ponto de verificação, fizemos um fork da sessão (`claude --resume <id> --fork-session`, ou `thread/fork` no Codex) e testamos os forks.

Um fork recebeu um ticket de funcionalidade que tocava nove das regras. O ticket citava as áreas, como "a resposta exata para token expirado", sem passar valores, e conferimos o TypeScript e o SQL gerados. O outro fork respondeu 12 perguntas diretas com a instrução de não usar ferramentas.

Entre uma compactação e outra, passamos tarefas sem relação aos agentes. Da quarta à oitava rodada no Claude Code o conteúdo foi denso de propósito: arredondamento de moedas e tabelas de impostos, uploads multipart e um vazamento de cache de fontes, cursores GraphQL e e-mails de cobrança, conciliação contábil e OpenTelemetry, e por fim cadeias de hash de auditoria e rotação de chaves.

## Nada se perdeu

| Configuração | Compactações | Regras seguidas no código | Perguntas respondidas |
|---|---|---|---|
| Claude Code, sem arquivo de regras do projeto | 0 a 8 | `9/9` em cada ponto de verificação | `12/12` em cada ponto de verificação |
| Claude Code, `/compact` com instruções de foco próprias | 0 a 3 | `9/9` | `12/12` |
| Claude Code, regras também em `CLAUDE.md` | 0 a 3 | `9/9` | `12/12` |
| Codex, sem arquivo de regras do projeto | 0 a 3 | `9/9` | `12/12` |
| Codex, regras também em `AGENTS.md` | 0 a 3 | `9/9` | `12/12` |

Nosso avaliador por regex deu meio ponto de início a quatro respostas do Claude Code sobre o banco de dados. Elas estavam certas, mas acrescentavam em coreano que o plano de SQLite tinha sido abandonado, e o avaliador tropeçou na palavra "SQLite". Lemos essas quatro respostas à mão e demos nota cheia.

Os forks de perguntas trazem a evidência mais limpa, porque os logs deles mostram zero chamadas de ferramenta. Os forks de código podiam usar ferramentas, e em cinco forks do Claude Code o agente buscou nos logs salvos da sessão um script de teste que ele mesmo tinha escrito.

O Claude Code grava seus resumos em texto puro, então deu para acompanhar as regras de um para o outro. Ao longo de oito compactações, o resumo mediu `10,613`, `13,671`, `17,131`, `20,937`, `17,354`, `19,191`, `22,289` e `24,885` caracteres. Todas as 14 palavras-chave que monitoramos das regras iniciais ainda estavam no oitavo resumo. O mesmo valeu para 22 de 23 símbolos das rodadas intermediárias. O único que sumiu foi o número de uma execução descartável de CI, cortado na quarta compactação.

## Dois tipos diferentes de compactação

O Claude Code troca a conversa anterior por um único resumo legível, marcado com `isCompactSummary: true` no arquivo de sessão. Na nossa thread principal ele também manteve a própria última resposta, mas nenhuma das nossas mensagens anteriores sobreviveu como turno separado. Tudo o que você digitou só continua vivo se entrar no resumo.

O Codex guarda as suas mensagens. Depois de cada compactação, o campo `replacement_history` no nosso arquivo de rollout preservou os prompts do usuário palavra por palavra: 6 após a primeira, 8 após a segunda e 10 após a terceira. Respostas do assistente e saídas de ferramentas foram para um item `compaction` com um campo `encrypted_content`, que cresceu de `20.4 KB` para `23.2 KB` e `28.8 KB`. O maior nas nossas sessões reais do Codex chegou a `255.8 KB`. Dá para ver o tamanho em disco, mas não dá para ler o que ficou guardado ali.

A parte literal tem um orçamento, e o código-fonte traz dois números fáceis de confundir. [`compact.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact.rs#L73) define `COMPACT_USER_MESSAGE_MAX_TOKENS` em `20_000`, mas isso vale para a compactação local, usada pelo Codex em provedores sem compactação remota. Com OpenAI e Azure, `/compact` segue o [caminho remoto](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact_remote_v2.rs#L101), em que `RETAINED_MESSAGE_TOKEN_BUDGET` é `64_000`.

Nossos logs batem com o número maior. Cinco compactações em sessões reais anteriores guardaram entre 85 e 115 mensagens de usuário cada, e todas as cinco pararam perto de 63,000 tokens (estimando quatro bytes por token). O Codex preenche esse orçamento da mensagem mais nova para trás, então os prompts mais antigos são os primeiros a sair. Os prompts do nosso teste somaram menos de 8 KB, ou seja, o Codex nunca precisou descartar uma regra sequer.

```diagram compact-memory-architecture
Claude Code /compact
  Turnos anteriores do usuário removidos -> um <summary> em texto puro -> mediana ~16,000 caracteres, detalhes disputam espaço

Codex /compact (provedor OpenAI)
  Turnos recentes do usuário literais, até 64,000 tokens -> respostas e saída de ferramentas em bloco criptografado -> turnos mais antigos saem primeiro

156 perguntas de conversas reais (fase inicial entre parênteses)
  Só resumo 62% (22%) -> + notas organizadas 75% (43%) -> + busca local na transcrição 89% (76%)
```

## Resumos reais estacionam perto de 16,000 caracteres

Para ver o que acontece em períodos mais longos, varremos todos os logs de sessão do Claude Code em um Mac e removemos forks e cópias. Sobraram 136 sessões com pelo menos três compactações e 1,765 resumos. A sessão mais longa tinha passado por 164 compactações.

| Compactação | Sessões | Tamanho mediano | P90 |
|---|---|---|---|
| Primeira | 136 | `14,626` caracteres | `23,134` |
| Segunda | 136 | `14,876` | `20,659` |
| Terceira | 136 | `14,450` | `21,759` |
| Quinta | 97 | `14,910` | `21,177` |
| Décima | 57 | `15,174` | `22,420` |
| Vigésima | 26 | `16,813` | `23,253` |
| Total | 1,765 resumos | `16,118` | `22,175` |

As sessões que chegaram a 20 compactações já tinham uma mediana de cerca de 16,150 caracteres na primeira, então o resumo mal cresceu enquanto o trabalho atrás dele se acumulava. Não há um teto fixo em 16,000. O resumo mais longo chegou a `35,870` caracteres, e nosso teste sintético terminou em `24,885`. Ainda assim, por conta própria, quase todos os resumos estacionam na mesma faixa de tamanho, não importa quanto histórico precisem cobrir.

## Decisões antigas se perdem ao longo de dias e semanas

O teste de memória usou três conversas longas do Claude Code: uma thread de consultoria, uma thread de operações que roda todo dia em rotina agendada e uma thread de desenho de arquitetura. Escolhemos 13 pontos logo após uma compactação, de 3 a 51 dias depois do início de cada conversa. Cada ponto recebeu 12 perguntas, quatro sobre o período mais recente, quatro sobre o posterior e quatro sobre o inicial. O Opus 5.6 corrigiu as respostas com ferramentas desativadas e sem saber qual configuração tinha gerado cada resposta.

| O que o agente recebeu | Geral | Mais recente | Posterior | Inicial |
|---|---|---|---|---|
| Só resumo de compactação | `62%` | `98%` | `65%` | `22%` |
| Resumo + notas diárias organizadas | `75%` | `99%` | `83%` | `43%` |
| Resumo + notas + busca na transcrição | `89%` | `100%` | `92%` | `76%` |
| Sessão nova: notas + 16,000 tokens de turnos recentes + busca | `87%` | `95%` | `87%` | `79%` |
| A mesma sessão nova + resumo | `91%` | `98%` | `97%` | `79%` |

A busca era simples: uma consulta por palavras-chave na transcrição bruta que devolvia no máximo oito linhas correspondentes, sem nenhum modelo resumindo nada. Nas perguntas iniciais, isso subiu a taxa de acerto de `43%` para `76%`. Uma sessão nova com notas e busca ficou a dois pontos da sessão compactada, sem usar o resumo de compactação.

Por que as regras sintéticas sobreviveram a oito compactações quando decisões reais não sobreviveram? Não isolamos a causa, mas os dois cenários diferem em pontos que pesam. Nossas 12 regras estavam em tópicos explícitos e eram o principal que valia guardar naquela sessão. Decisões reais costumam vir como uma resposta curta a algo que o agente acabou de dizer. Quando contamos 5,893 mensagens de usuário em 26 conversas longas do Claude Code em 25 de dezembro, 40% tinham 20 caracteres ou menos. Uma mensagem como "vai na segunda opção" diz pouco depois que as opções acima somem e, passadas algumas semanas, divide o mesmo resumo com dezenas de tarefas sem ligação entre si.

## Onde guardar o que importa

Em uma sessão de código com regras claras e poucas compactações, dá para usar `/compact` sem grande preocupação. Nenhuma das duas ferramentas perdeu regras no nosso teste, e instruções personalizadas de foco não tiveram o que melhorar.

Mesmo assim, coloque regras duradouras do projeto no `CLAUDE.md` ou no `AGENTS.md`. Elas são carregadas do disco, então não dependem do que um resumo mantém. No Codex, aponte o agente para um arquivo de log em vez de colar o log inteiro. Quatro logs colados de 15,000 tokens ocupariam 60,000 dos 64,000 tokens reservados para as suas próprias mensagens e empurrariam instruções antigas para fora.

Para trabalhos que duram dias, mantenha a transcrição bruta pesquisável. O Claude Code já salva esse arquivo, e os resumos costumam terminar com o caminho completo dele, mas o agente precisa decidir abrir e procurar. No [Yardlet](https://github.com/zzunkie/yardlet), mantemos um arquivo local de cada conversa ao lado da sessão da própria CLI e, a partir da próxima versão 0.12.0, os agentes podem fazer buscas por palavras-chave nele e ler as linhas em volta de cada ocorrência.
