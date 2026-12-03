---
title: "O que significa \"harness\"? As 4 camadas de uma stack de agentes de programação"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "coding agent harness, o que é um harness de IA, ambiente de desenvolvimento agêntico, ADE, multiplexador de agentes, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "As pessoas usam \"harness\", \"multiplexer\", \"orquestrador\" e \"ADE\" para partes diferentes do mesmo ambiente. Dividir a stack de agentes de programação em quatro camadas explica por que os nomes se atropelam, por que contornos da Camada 3 expiram e o que a Camada 4 realmente deveria fazer."
---

Em 30 de novembro, Theo Browne [publicou](https://x.com/theo/status/2127339634900578580): "I give up. You can call T3 Code a harness." Essa frase curta mostra o quanto o vocabulário em torno de agentes de programação ficou confuso. Um runtime de CLI é chamado de harness. Um conjunto de skills, hooks e regras de prompt é chamado de harness. Um app desktop que roda Claude Code e Codex lado a lado é chamado de "um harness para seus harnesses", orquestrador, multiplexador de agentes, painel de controle, workbench ou ADE (Agentic Development Environment).

![Post de Theo Browne no X: "I give up. You can call T3 Code a harness."](/blog/assets/theo-harness-tweet.png)

A mesma palavra continua sendo esticada porque um setup moderno de agentes de programação tem, na prática, **quatro camadas diferentes**, e no dia a dia elas vivem invadindo o espaço umas das outras.

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## As 4 camadas em resumo

| Camada | O que ela controla | Exemplos |
| --- | --- | --- |
| **Camada 1: modelo** | Pesos, raciocínio, geração bruta de tokens | Claude, GPT, Gemini, modelos de pesos abertos |
| **Camada 2: core harness** | O loop do agente: execução de ferramentas, edição de arquivos, comandos de shell, compactação de contexto, pedidos de permissão, histórico de sessões | Do próprio provedor: Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build. Independentes: OpenCode, Pi, Hermes Agent |
| **Camada 3: sub-harness (camada de fluxo de trabalho)** | Tudo o que vai por cima de um core harness sem trocar seu binário: regras, skills, hooks, contexto de domínio e fluxos de orquestração | `AGENTS.md`, `CLAUDE.md`, pacotes de skills, hooks, `superpowers`, `oh-my-claudecode`, `oh-my-opencode`, `gstack` |
| **Camada 4: workspace externo** | Organizar várias sessões, contas, diffs, navegadores, conectores MCP compartilhados ou dispositivos remotos ao redor das Camadas 1 a 3 | Multiplexadores PTY (`tmux`, `cmux`), workbenches via protocolo (`Yardlet`, `T3 Code`), pontes de sessão remotas ou de equipe |

## Camada 1 e Camada 2: modelos e core harnesses

Um **core harness** é o núcleo do agente: o runtime que transforma um modelo de linguagem em um agente de programação. Ele conduz o loop, chama ferramentas, compacta o contexto, aplica permissões e salva as sessões em disco.

Os core harnesses já se dividem em dois grupos bem claros:

- **Harnesses do próprio provedor**, em que o laboratório entrega o modelo e o runtime juntos (Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build). Ajustes de cache de prompt, compactação e carregamento de ferramentas afinados para os modelos daquele laboratório costumam chegar primeiro aqui.
- **Harnesses independentes**, que consomem modelos via API ou logins existentes e implementam o loop do zero (OpenCode, Pi, Hermes Agent). Quem escolhe esse caminho geralmente quer trocar de modelo com liberdade, ler o código do loop direto ou mexer no runtime.

Os dois tipos ficam na Camada 2 porque ambos controlam o loop do modelo.

Benchmarks recentes também deixam claro que não existe um único "melhor" harness para todos os modelos de ponta. No [benchmark MultiVerse](https://arxiv.org/abs/2611.37957) do Google DeepMind (12 modelos avaliados em 35 serviços simulados e 809 ferramentas sob um loop mínimo e quatro harnesses de usuário final: OpenCode, OpenClaw, OpenHands e Hermes), nenhum harness venceu de forma consistente. Na média, os harnesses de usuário final tiveram desempenho quase igual ao de um loop simples de modelo com ferramentas, com ganhos grandes em alguns pares de modelo e tarefa e perdas em outros. Modelos fortes não dependem de um harness mágico, e um harness que ajuda um modelo pode atrapalhar outro.

## Camada 3: o sub-harness (e por que quatro coisas bem diferentes se misturam aqui)

A Camada 3 é a mais agitada e a que muda mais rápido em toda a stack. Quase ninguém treina um modelo da Camada 1, e poucos times mantêm um runtime de CLI da Camada 2. Já a Camada 3 é feita quase toda de Markdown, scripts e hooks, então desenvolvedores publicam novos pacotes de skills, loops de revisão e setups multiagente no GitHub toda semana e chamam isso de "meu harness".

Quando alguém fala hoje em "engenharia de harness", quase sempre está falando da Camada 3. Só que organizar a Camada 3 por tipo de arquivo esconde o principal. Faz muito mais sentido separar pelo **problema que resolve e por quanto tempo dura**:

| Tipo na Camada 3 | Que problema resolve | Exemplos | Vida útil |
| --- | --- | --- | --- |
| **1. Contornos para versões de modelo ou CLI** | Corrige peculiaridades, bugs ou recursos ausentes de uma geração específica de modelo ou versão de CLI | Hooks que impedem um modelo de parar cedo demais, shims de memória ou busca de ferramentas para CLIs antigas, gambiarras de prompt específicas de uma CLI | **Mais curta.** Costuma expirar na próxima atualização do modelo ou da CLI e pode atrapalhar modelos mais novos |
| **2. Preferências de estilo e combate a vícios padrão** | Combate hábitos genéricos de LLMs que continuam aparecendo mesmo quando os modelos ficam mais capazes | Skills de tom de escrita e anti-clichê, regras de cuidado visual de UI, padrões de estilo de código e testes | **Longa.** Modelos mais inteligentes ainda puxam para um estilo mediano, então seu critério precisa continuar explícito |
| **3. Fluxos em várias etapas e orquestração** | Divide o trabalho em etapas com especificações, planos, testes, revisões independentes e passagens entre papéis | `superpowers`, `gstack`, `oh-my-claudecode`, `oh-my-opencode`, pipelines próprios de coordenador e executores | **Média a longa, mudando de forma.** Loops genéricos acabam absorvidos pela Camada 2; etapas de revisão específicas do time permanecem |
| **4. Contexto de domínio e barreiras rígidas** | Traz fatos locais, regras do repositório e limites de segurança que não vão estar nos pesos de nenhum modelo | `AGENTS.md` do repositório, contexto da empresa, checklists de deploy, hooks determinísticos bloqueando comandos destrutivos | **Permanente.** Nenhum modelo futuro conhece seu código privado, seu time ou seus limites de deploy sem isso |

Boa parte do retrabalho na Camada 3 vem de jogar esses quatro tipos na mesma pasta. Arquivos simples de instrução portam bem entre Claude Code, Codex e OpenCode. Já contornos presos a uma versão, formatos de hook e APIs de plugin ficam amarrados a um core harness e envelhecem rápido quando a Camada 1 ou a Camada 2 avança.

## Camada 4: o workspace externo

A partir do momento em que você roda várias sessões em repositórios ou contas diferentes, precisa de uma camada externa para organizá-las. A própria Camada 4 já se dividiu em pelo menos três formatos:

- **Multiplexadores PTY** (`tmux`, splits do Ghostty, terminais voltados para agentes como o `cmux`). Cada harness roda em um painel de terminal, e a ferramenta externa observa a saída ou sequências de escape OSC para detectar estados de espera. Não há atraso para criar adaptadores e você mantém a TUI nativa de cada CLI, mas fica preso a texto de terminal em vez de eventos tipados.
- **Workbenches via protocolo** (apps desktop que se conectam aos protocolos estruturados das CLIs). Em vez de ler a tela de um PTY, o app fala o protocolo estruturado de cada harness. Ao construir o [Yardlet](https://github.com/zzunkie/yardlet), conectamos 10 harnesses integrados sobre 6 transportes: `codex app-server --stdio` (Codex), `stream-json` (Claude Code, Cursor Agent), ACP (OpenCode, Antigravity CLI, Kimi Code, Grok Build, Hermes Agent), MSP (Muse Code) e RPC (Pi). Eventos estruturados habilitam cards nativos de aprovação, aprovações pelo celular, roteamento por cota entre várias contas e painéis compartilhados, ao custo de manter os adaptadores acompanhando a evolução das CLIs.
- **Pontes de sessão e superfícies remotas**, que expõem sessões de CLI em execução para o celular, navegador ou chat de equipe em vez de tentar virar uma IDE desktop completa.

## Protocolos crescendo entre as camadas

Essas fronteiras estão ficando mais fáceis de discutir porque várias peças saíram de harnesses isolados e viraram protocolos ou convenções compartilhadas entre camadas:

- **MCP (Model Context Protocol)** atravessa as Camadas 2, 3 e 4. Como o LSP fez para editores, deixou de pertencer a um único harness. Runtimes da Camada 2 o falam nativamente, fluxos da Camada 3 chamam suas ferramentas e workspaces da Camada 4 podem anexar servidores MCP compartilhados a qualquer CLI.
- **ACP (Agent Client Protocol)** atua na fronteira entre a Camada 2 e a Camada 4. Cinco dos dez harnesses que ligamos no Yardlet (OpenCode, Antigravity CLI, Kimi Code, Grok Build e Hermes Agent) já falam ACP, enquanto outros ainda usam transportes próprios (`app-server`, `stream-json`, MSP, RPC). À medida que o ACP amadurece, fica bem mais barato manter adaptadores para vários harnesses na Camada 4.
- **`AGENTS.md` e `SKILL.md`** não são protocolos de rede, mas fazem algo parecido dentro da Camada 3: deixam instruções de repositório e skills reutilizáveis circularem entre CLIs sem precisar reescrevê-las para cada uma.

Conforme esses padrões entre camadas se estabilizam, trocar qualquer camada sem mexer no resto fica muito mais simples.

## Por que as camadas se misturam e interferem na prática

Um diagrama limpo faz a stack parecer arrumada, mas ferramentas reais cruzam essas fronteiras o tempo todo. Essa sobreposição é o principal motivo de o vocabulário continuar confuso.

**A Camada 2 e a Camada 3 vivem puxando uma à outra.** Padrões que começam como plugins ou gambiarras de prompt na Camada 3 (arquivos de memória, carregamento de skills, delegação de subagentes, busca de ferramentas, hooks de ciclo de vida) são absorvidos com frequência pela Camada 2 como recursos nativos da CLI. Ao mesmo tempo, plugins pesados da Camada 3 usam hooks e instruções injetadas para sobrescrever o loop padrão da Camada 2. Bastam poucas mudanças na CLI para quebrar todo o setup da Camada 3 de um dia para o outro.

**Ferramentas da Camada 4 frequentemente invadem a Camada 2 e a Camada 3.** Para rastrear o estado das sessões, disparar notificações ou impor um fluxo de trabalho próprio, muitos workspaces externos gravam hooks em `~/.claude/settings.json`, colocam arquivos globais de skills na pasta de configuração de um harness ou editam arquivos compartilhados de configuração MCP. Assim que um app da Camada 4 altera seus arquivos das Camadas 2 e 3, ele passa a se comportar como um sub-harness, colide com regras que você já escreveu e deixa rastros se você resolver testar outra ferramenta.

## Para que a Camada 4 realmente serve (e como isso moldou o Yardlet)

No meu trabalho pessoal e na empresa, eu troco e testo a Camada 2 e a Camada 3 o tempo todo. Tarefas diferentes pedem modelos e harnesses diferentes, contornos de versões antigas são apagados e as regras de repositório mudam toda semana.

Como as Camadas 1, 2 e 3 não param de mudar, não acho que a Camada 4 deva tentar prender todo mundo em um único ADE pesado e cheio de regras próprias. Os fluxos acima da Camada 2 variam demais de pessoa para pessoa de qualquer jeito: alguns desenvolvedores vivem felizes no `tmux`, outros preferem algumas ferramentas pequenas e independentes e, agora que agentes de programação baratearam o software pessoal, muita gente vai montar o próprio ambiente sob medida.

Para mim, a Camada 4 precisa continuar sendo **leve e não intrusiva: deixar você trocar as Camadas 1, 2 e 3 à vontade e ainda facilitar o trabalho no dia a dia**. Na prática, isso significa passar configurações e servidores MCP temporários por processo (`--mcp-config`, `config` de thread, `mcpServers` do ACP) na inicialização, nunca gravar em `~/.claude` ou `~/.codex` e manter os recursos de conveniência (cards estruturados de aprovação, roteamento por cota entre contas, painéis compartilhados de diff, navegador e simulador, acesso remoto pelo celular) fora dos arquivos de cada CLI. Se no mês que vem um multiplexador de terminal ou outra ferramenta fizer mais sentido para você, remover a Camada 4 deve deixar seus runtimes da Camada 2 e suas regras da Camada 3 intactos.

Foi com essa ideia que construí o [Yardlet](https://github.com/zzunkie/yardlet), o workbench open source em Swift e AppKit que uso todo dia no macOS (licença MIT, visão geral em [yardlet.app](https://yardlet.app)). Não acho que um único ADE sirva para todo mundo. Fiz o app para ficar leve e sair do caminho das Camadas 1, 2 e 3, para que quem quiser conveniência em nível de protocolo sem escrever adaptadores para seis transportes de CLI do zero possa começar por ali e ir embora sem deixar rastro quando quiser.
