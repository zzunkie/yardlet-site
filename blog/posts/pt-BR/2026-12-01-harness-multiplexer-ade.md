---
title: "O que significa \"Harness\"? As 4 camadas de uma pilha de agentes de programação"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "coding agent harness, o que é um harness de IA, ambiente de desenvolvimento agêntico, ADE, multiplexador de agentes, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "As pessoas usam \"harness\", \"multiplexer\", \"orquestrador\" e \"ADE\" para partes diferentes do mesmo ambiente. Dividir a pilha de agentes de programação em quatro camadas explica por que os nomes se atropelam, por que soluções paliativas da Camada 3 expiram e o que a Camada 4 realmente deveria fazer."
---

Em 30 de novembro, Theo Browne [publicou](https://x.com/theo/status/2127339634900578580): "I give up. You can call T3 Code a harness." Essa frase curta resume bem o quanto o vocabulário em torno de agentes de programação ficou confuso. Um runtime de CLI é chamado de harness. Um conjunto de skills, hooks e regras de prompt é chamado de harness. Um app desktop que executa Claude Code e Codex lado a lado é chamado de "um harness para seus harnesses", orquestrador, multiplexador de agentes, superfície de controle, workbench ou ADE (Agentic Development Environment).

![Post de Theo Browne no X: "I give up. You can call T3 Code a harness."](/blog/assets/theo-harness-tweet.png)

Uma mesma palavra continua sendo esticada porque existem, na prática, **quatro camadas diferentes** em uma configuração moderna de agentes de programação — e, no dia a dia, essas camadas invadem umas às outras com frequência.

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
| **Camada 1: Modelo** | Pesos, raciocínio, geração bruta de tokens | Claude, GPT, Gemini, modelos de pesos abertos |
| **Camada 2: Core Harness** | O loop do agente: execução de ferramentas, edição de arquivos, comandos de shell, compactação de contexto, pedidos de permissão, histórico de sessões | Do próprio provedor: Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build. Independentes: OpenCode, Pi, Hermes Agent |
| **Camada 3: Sub-Harness (Camada de fluxo de trabalho)** | Tudo o que se empilha sobre um core harness sem substituir seu binário: regras, skills, hooks, contexto de domínio e fluxos de orquestração | `AGENTS.md`, `CLAUDE.md`, pacotes de skills, hooks, `superpowers`, `oh-my-claudecode`, `oh-my-opencode`, `gstack` |
| **Camada 4: Workspace externo** | Organizar várias sessões, contas, diffs, navegadores, conectores MCP compartilhados ou dispositivos remotos ao redor das Camadas 1 a 3 | Multiplexadores PTY (`tmux`, `cmux`), workbenches via protocolo (`Yardlet`, `T3 Code`), pontes de sessão remotas ou de equipe |

## Camada 1 e Camada 2: Modelos e core harnesses

Um **core harness** é a própria arquitetura do agente: o runtime que transforma um modelo de linguagem em um agente de programação ao conduzir o loop, chamar ferramentas, compactar o contexto, aplicar permissões e persistir sessões em disco.

Os core harnesses já se dividem em dois padrões bem distintos:

- **Harnesses fornecidos pelo provedor**, nos quais um laboratório entrega o modelo e o runtime juntos (Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build). Ajustes de cache de prompt, compactação e carregamento de ferramentas afinados para os modelos daquele laboratório costumam chegar primeiro aqui.
- **Harnesses independentes**, que consomem modelos via APIs ou logins existentes e constroem o loop do harness do zero (OpenCode, Pi, Hermes Agent). Desenvolvedores optam por eles quando querem trocar de modelo livremente, ler o código do loop diretamente ou personalizar o runtime.

Os dois tipos ficam na Camada 2 porque ambos controlam o loop do modelo.

Benchmarks recentes também deixam claro que não existe um único "melhor" harness para todos os modelos de fronteira. No [benchmark MultiVerse](https://arxiv.org/abs/2611.37957) do Google DeepMind (12 modelos avaliados em 35 serviços simulados e 809 ferramentas sob um loop mínimo e quatro harnesses de usuário final: OpenCode, OpenClaw, OpenHands e Hermes), nenhum harness venceu de forma consistente. Na média, os harnesses de usuário final tiveram desempenho quase idêntico a um loop simples de modelo com ferramentas, mesmo produzindo ganhos grandes em alguns pares de modelo e cenário e perdas em outros. Modelos fortes não dependem de um harness mágico, e um harness que ajuda um modelo pode atrapalhar outro.

## Camada 3: O sub-harness (e por que quatro coisas bem diferentes se misturam aqui)

A Camada 3 é a mais movimentada e a que muda mais rápido em toda a pilha. Quase ninguém treina um modelo da Camada 1, e relativamente poucas equipes mantêm um runtime de CLI da Camada 2. Já a Camada 3 é feita majoritariamente de Markdown, scripts e hooks, então desenvolvedores publicam novos pacotes de skills, loops de revisão e configurações multiagente no GitHub toda semana e chamam isso de "meu harness".

Quando as pessoas falam hoje em "engenharia de harness", geralmente estão falando da Camada 3. Ainda assim, classificar a Camada 3 por tipo de arquivo esconde o que realmente importa. É muito mais útil dividi-la por **qual problema resolve e quanto tempo dura**:

| Tipo na Camada 3 | Que problema resolve | Exemplos | Vida útil |
| --- | --- | --- | --- |
| **1. Contornos para versões de modelo ou CLI** | Corrige peculiaridades, bugs ou recursos ausentes de uma geração específica de modelo ou versão de CLI | Hooks que impedem um modelo de parar cedo demais, shims de memória ou busca de ferramentas para CLIs antigas, gambiarras de prompt específicas de uma CLI | **Mais curta.** Costuma expirar na próxima atualização do modelo ou da CLI e pode prejudicar ativamente modelos mais novos |
| **2. Direcionamento de estilo e contra vieses padrão** | Combate hábitos genéricos de LLMs que continuam aparecendo mesmo quando os modelos ficam mais capazes | Skills de tom de escrita e anti-clichê, regras de cuidado visual de UI, padrões de estilo de código e testes | **Longa.** Modelos mais inteligentes ainda tendem a um estilo mediano, então o seu critério precisa continuar explícito |
| **3. Fluxos complexos e orquestração** | Divide trabalho em várias etapas com especificações, planos, testes, revisões independentes e passagens entre papéis | `superpowers`, `gstack`, `oh-my-claudecode`, `oh-my-opencode`, pipelines próprios de coordenador e executores | **Média a longa, mudando de forma.** Loops genéricos acabam absorvidos pela Camada 2; portões de revisão específicos da equipe permanecem |
| **4. Contexto de domínio e barreiras rígidas** | Fornece fatos locais, regras do repositório e limites de segurança que os pesos de nenhum modelo jamais conterão | `AGENTS.md` do repositório, contexto da empresa, checklists de deploy, hooks determinísticos bloqueando comandos destrutivos | **Permanente.** Nenhum modelo futuro conhece seu código privado, sua equipe ou seus limites de deploy sem isso |

Boa parte do retrabalho na Camada 3 vem de jogar esses quatro tipos na mesma pasta. Arquivos simples de instrução viajam razoavelmente bem entre Claude Code, Codex e OpenCode. Contornos presos a uma versão, formatos de hook e APIs de plugin ficam fortemente acoplados a um core harness e apodrecem rápido quando a Camada 1 ou a Camada 2 avança.

## Camada 4: O workspace externo

A partir do momento em que você roda várias sessões entre repositórios ou contas diferentes, precisa de uma camada externa para organizá-las. A própria Camada 4 já se dividiu em pelo menos três formatos:

- **Multiplexadores PTY** (`tmux`, divisões do Ghostty, terminais voltados para agentes como o `cmux`). Cada harness roda em um painel de terminal, e a ferramenta externa observa a saída ou sequências de escape OSC para detectar estados de espera. Você ganha atraso zero de adaptador e a TUI nativa de cada CLI, ao custo de ter apenas texto de terminal em vez de eventos tipados.
- **Workbenches ligados por protocolo** (apps desktop que se conectam aos protocolos estruturados das CLIs). Em vez de ler a tela de um PTY, o app fala o protocolo de máquina de cada harness. Ao construir o [Yardlet](https://github.com/zzunkie/yardlet), conectamos 10 harnesses integrados sobre 6 transportes: `codex app-server --stdio` (Codex), `stream-json` (Claude Code, Cursor Agent), ACP (OpenCode, Antigravity CLI, Kimi Code, Grok Build, Hermes Agent), MSP (Muse Code) e RPC (Pi). Eventos estruturados habilitam cartões nativos de aprovação, aprovações pelo celular, roteamento por cota entre várias contas e painéis compartilhados, ao custo de manter os adaptadores acompanhando a evolução das CLIs.
- **Pontes de sessão e superfícies remotas**, que expõem sessões de CLI em execução para o celular, navegador ou chat de equipe em vez de tentar virar uma IDE desktop completa.

## Protocolos crescendo entre as camadas

Um motivo pelo qual essas fronteiras estão ficando mais fáceis de discutir é que várias peças estão amadurecendo fora de harnesses individuais e virando protocolos ou convenções compartilhadas entre camadas:

- **MCP (Model Context Protocol)** cruza lateralmente as Camadas 2, 3 e 4. Como o LSP para editores, deixou de pertencer a um único harness. Runtimes da Camada 2 o falam nativamente, fluxos da Camada 3 chamam suas ferramentas e workspaces da Camada 4 podem anexar servidores MCP compartilhados a qualquer CLI.
- **ACP (Agent Client Protocol)** mira a fronteira entre a Camada 2 e a Camada 4. Cinco dos dez harnesses que ligamos no Yardlet (OpenCode, Antigravity CLI, Kimi Code, Grok Build e Hermes Agent) já falam ACP, enquanto outros ainda usam transportes próprios (`app-server`, `stream-json`, MSP, RPC). À medida que o ACP amadurece, cai o custo de manter adaptadores para múltiplos harnesses na Camada 4.
- **`AGENTS.md` e `SKILL.md`** não são protocolos de rede, mas cumprem um papel parecido dentro da Camada 3 ao permitir que instruções de repositório e skills reutilizáveis circulem entre CLIs sem precisar reescrevê-las para cada uma.

Conforme esses padrões entre camadas se estabilizam, trocar qualquer camada sem substituir o resto fica muito mais simples.

## Por que as camadas se misturam e interferem na prática

Um diagrama limpo faz a pilha parecer arrumada, mas ferramentas reais cruzam essas fronteiras o tempo todo. Essa sobreposição é o principal motivo de o vocabulário continuar nebuloso.

**A Camada 2 e a Camada 3 vivem puxando uma à outra.** Padrões que começam como plugins ou gambiarras de prompt na Camada 3 (arquivos de memória, carregamento de skills, delegação de subagentes, busca de ferramentas, hooks de ciclo de vida) são absorvidos regularmente pela Camada 2 como recursos nativos da CLI. Ao mesmo tempo, plugins pesados da Camada 3 usam hooks e instruções injetadas para sobrescrever o loop padrão da Camada 2, fazendo uma pequena atualização da CLI quebrar toda uma configuração da Camada 3 da noite para o dia.

**Ferramentas da Camada 4 frequentemente invadem a Camada 2 e a Camada 3.** Para rastrear o estado das sessões, disparar notificações ou embutir opiniões no fluxo de trabalho, muitos workspaces externos gravam hooks em `~/.claude/settings.json`, colocam arquivos globais de skills na pasta de configuração de um harness ou editam arquivos compartilhados de configuração MCP. Assim que um app da Camada 4 altera seus arquivos das Camadas 2 e 3, ele passa a se comportar como um sub-harness, colide com regras que você já escreveu e deixa resíduos caso você resolva testar outra ferramenta.

## Para que a Camada 4 realmente serve (e como isso moldou o Yardlet)

No meu trabalho pessoal e na empresa, eu troco e experimento a Camada 2 e a Camada 3 o tempo todo. Tarefas diferentes pedem modelos e harnesses diferentes, contornos de versões antigas são apagados e as regras de repositório evoluem toda semana.

Como as Camadas 1, 2 e 3 não param de mudar, não acho que a Camada 4 deva tentar prender todo mundo em um único ADE pesado e opinativo. Os fluxos acima da Camada 2 divergem muito de pessoa para pessoa de qualquer jeito: alguns desenvolvedores vivem felizes no `tmux`, outros preferem algumas ferramentas pequenas e independentes e, com agentes de programação tornando software pessoal barato de construir, muita gente vai montar seu próprio ambiente externo sob medida.

O que realmente importa na Camada 4 é continuar sendo uma **camada leve e não intrusiva que deixa você trocar as Camadas 1, 2 e 3 livremente, oferecendo conveniência real no dia a dia ao redor delas**. Na prática, isso significa passar configurações e servidores MCP efêmeros por processo (`--mcp-config`, `config` de thread, `mcpServers` do ACP) na inicialização, nunca gravar em `~/.claude` ou `~/.codex` e manter os recursos de conveniência (cartões estruturados de aprovação, roteamento por cota entre contas, painéis compartilhados de diff, navegador e simulador, acesso remoto pelo celular) limpos e fora dos arquivos de cada CLI. Se no mês que vem um multiplexador de terminal ou outra ferramenta fizer mais sentido para você, remover a Camada 4 deve deixar seus runtimes da Camada 2 e suas regras da Camada 3 intactos.

Esse princípio exato moldou o [Yardlet](https://github.com/zzunkie/yardlet), o workbench open source em Swift e AppKit que construí para o meu uso diário no macOS (licença MIT, visão geral em [yardlet.app](https://yardlet.app)). Não parto do pressuposto de que um único ADE serve para todo mundo. Eu o construí para ficar leve e fora do caminho das Camadas 1, 2 e 3, de modo que quem quiser conveniência em nível de protocolo sem escrever adaptadores para seis transportes de CLI do zero possa começar por ali e ainda ir embora sem deixar rastro quando quiser.
