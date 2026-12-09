---
title: "O que é \"Code Mode\"? Direct Tool Calling vs. scripts em sandbox em 10 CLIs de agentes de programação"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
updated: 2026-12-09
keywords: "o que é code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, direct tool calling, chamada direta de ferramentas, CLI de agentes de programação, ToolSearch, Codex, OpenCode, eficiência de tokens, Yardlet"
description: "A Anthropic adicionou um Code Mode experimental ao Claude Code (v2.1.323), enquanto Codex, OpenCode e Pi já vêm com ele por padrão. O que é o Code Mode na prática, como 10 CLIs de agentes de programação lidam com ferramentas MCP e o que 4,459 execuções em produção no Yardlet mediram."
---

Em meados de novembro, a Anthropic adicionou um **Code Mode** experimental ao Claude Code (`v2.1.323`, sob a flag `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`). Com ele, o modelo escreve JavaScript para disparar várias chamadas de ferramenta de uma vez, em vez de chamá-las turno a turno. Codex, OpenCode e Pi já trazem suas próprias versões disso por padrão.

Afinal, o que *é* Code Mode? Quando um agente de programação fala com ferramentas externas via MCP (navegadores, e-mail, Slack, trackers de issues, bancos de dados), hoje existem dois jeitos bem diferentes de chamá-las e ler os resultados: **Direct Tool Calling** (chamada direta de ferramentas) e **Code Mode**.

Os dois padrões costumam ser discutidos em torno do mesmo argumento de sempre: centenas de schemas de ferramentas lotando a janela de contexto já no primeiro turno. Olhar como 10 CLIs de agentes de programação carregam ferramentas MCP hoje e medir 4,459 execuções de scripts em sandbox em produção mostra outra coisa. A maioria das CLIs modernas já resolveu o inchaço de schemas no primeiro turno. A diferença real entre os dois padrões está em **onde ficam os resultados intermediários das ferramentas e como leituras em várias etapas passam pela janela de contexto**.

```diagram tool-calling-modes
Direct Tool Calling (uma chamada por turno, texto bruto entra no contexto do LLM)
  Modelo -> callTool(A) -> [Texto bruto completo no contexto] -> Modelo -> callTool(B) -> [resultado bruto no contexto] -> Resposta

Code Mode (várias chamadas dentro da sandbox, JSON destilado entra no contexto do LLM)
  Modelo -> run_script(JS) -> [Sandbox: callTool(A) -> filtrar -> callTool(B) -> destilar] -> [534 B de mediana JSON no contexto] -> Resposta
```

## Direct Tool Calling vs. Code Mode em resumo

| Dimensão | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **Loop de execução** | O modelo emite uma chamada de ferramenta estruturada por turno; o host executa e devolve o resultado bruto ao contexto | O modelo escreve um script curto; a sandbox encadeia chamadas `callTool()` e devolve um único valor JSON destilado |
| **Onde ficam os dados intermediários** | Dentro da janela de contexto do LLM (relidos em cada turno seguinte) | Dentro da memória da sandbox (descartados assim que o script retorna) |
| **Carregamento de schemas** | Imediato (todos os schemas no turno 1) ou sob demanda via `ToolSearch` / `tool_load` | Duas metaferramentas compactas (`search` + `run_script`) substituem centenas de schemas |
| **Granularidade de aprovação** | Aprovação nativa por ferramenta na CLI host | Precisa ficar dentro do broker de ferramentas por chamada *interna*; aprovar o wrapper externo libera coisa demais |
| **Imagens e ferramentas com UI** | Suporte nativo (capturas de tela, chips de sugestão e widgets inline renderizam direto) | Funciona mal (scripts devolvem JSON destilado e agrupam chamadas internas em uma única entrada) |
| **Mais indicado para** | Ações pontuais, escritas externas que exigem confirmação clara, capturas de tela, ferramentas de UI | Cadeias de várias etapas de leitura, filtro e nova leitura, snapshots ruidosos, agregação entre serviços |

Dentro de **Direct Tool Calling**, os clientes ainda se dividem entre **carregamento imediato (eager)** (injetar todos os schemas de ferramentas MCP no primeiro turno) e **carregamento adiado (deferred)** (carregar os schemas sob demanda com uma ferramenta de busca até o modelo pedir por eles).

## Como 10 harnesses de agentes de programação lidam de fato com ferramentas MCP

Antes de decidir se um servidor MCP ou workspace deve adicionar Code Mode, vale olhar o que as próprias CLIs já fazem. Olhando o código-fonte, os binários instalados e a documentação de 10 harnesses de agentes de programação (no fim de novembro de 2026), **8 dos 10 já evitam carregar todos os schemas MCP de cara por padrão**. Eles se dividem em três grupos:

| Harness | Modo MCP padrão | O que mais suporta | Detalhe-chave / restrição |
| --- | --- | --- | --- |
| **Codex** | **Code Mode nativo** + adiado (`tool_search`) | Chamadas MCP diretas dentro de seu próprio runtime `exec` | Já encadeia chamadas de ferramentas nativamente; colocar um wrapper externo de Code Mode acaba aninhando um dentro do outro |
| **OpenCode** (2.4.1) | **Code Mode nativo** (`execute` + catálogo de ~2k tokens) | Exposição direta via `codemode: false` por servidor na configuração do usuário | Recorre ao `search(...)` global quando o catálogo estoura; `codemode: false` não pode ser passado via ACP |
| **Pi** (1.6.1) | **Code Mode nativo** (`searchTools()`) | Modos `deferred` (`tool_search`) e direto via configuração ou extensão | Por padrão, adiciona só uma linha por servidor MCP ao system prompt |
| **Claude Code** | **Direto adiado** (`ToolSearch`) | Code Mode local experimental (`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, `v2.1.323+`, apenas terminal interativo); `anthropic/alwaysLoad: true`; servidores externos de MCP Code Mode | Code Mode local desligado por padrão; em sessões padrão ou de SDK, só ferramentas com `alwaysLoad` carregam schemas completos no turno 1 |
| **Grok Build** (1.0.92) | **Direto adiado** (`search_tool` / `use_tool`) | Sempre ativado no modo local; injeta o resumo de `instructions` do servidor | Busca BM25 pelos 5 melhores schemas; sem flag de metadados `alwaysLoad` |
| **Hermes** (0.21.2) | **Direto adiado** (`tool_search: auto`) | Pode ser desativado em `config.yaml` (volta para carregamento imediato) | O índice adiado é limitado ao menor valor entre 4,000 tokens ou 5% do contexto |
| **Kiro CLI** (3.6.1, V3) | **Direto adiado** (`tool_load` / `tool_call`) | Fixação de ferramentas específicas via `toolSearch.neverDefer` na configuração do usuário | Carrega schemas de ferramentas MCP sob demanda por padrão; não lê `alwaysLoad` em `_meta` |
| **Cursor Agent** | **Direto adiado** (`get_mcp_tools` / `call_mcp_tool`) | MCP por arquivo de configuração (`mcp.json`) e `session/new` via ACP | Grava arquivos JSON de schemas de ferramentas na pasta MCP do projeto |
| **Antigravity CLI** (1.5.17) | **Lazy para arquivos de configuração; Eager para `session/new` via ACP** | Carregamento sob demanda `call_mcp_tool` + `antigravity/alwaysLoad` em servidores de `mcp_config.json` | Servidores ACP entram no modo eager e dividem um `customization-token-budget` de 20,000 tokens com skills e subagentes; quando estoura, ele descarta em silêncio os itens *maiores* primeiro |
| **Kimi Code** (0.36.0) | **Direto imediato (Eager)** | `tool-select` experimental opcional (`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`) | Envia todos os schemas de ferramentas MCP em todos os turnos, salvo se a flag experimental e a capacidade do provedor estiverem ativadas |

Esse detalhe do Antigravity via ACP passa fácil despercebido até quebrar uma sessão em produção. Como o limite compartilhado de 20,000 tokens cobre skills, workflows, subagentes e servidores MCP juntos, e o corte remove os maiores itens primeiro, bastou adicionar algumas centenas de bytes às descrições de parâmetros para nossas ferramentas principais estourarem o espaço restante. Ele descartou em silêncio nossas 12 maiores ferramentas (`create_task`, `create_scheduled_task`, `spawn_task`, `run_agent`, `browser_snapshot`, `list_tasks` e mais seis), sem nenhum erro.

> **Atualização, 9 de dezembro:** As duas exceções da tabela acima passaram a usar carregamento sob demanda por padrão. No **Antigravity CLI 1.5.26**, os servidores MCP passados via ACP `session/new` agora carregam sob demanda por `call_mcp_tool` por padrão, com `_meta.antigravity.eagerMcpServers` disponível para clientes que precisem manter um servidor específico em carregamento imediato. No **Kimi Code CLI 2.9.0** (lançado em 3 de dezembro), as ferramentas MCP também passaram a carregar sob demanda por padrão ([changelog do Kimi Code CLI](https://www.kimi.com/code/docs/en/kimi-code-cli/changelog)). Com isso, todas as 10 CLIs da tabela agora usam carregamento diferido ou Code Mode nativo por padrão.

## O MCP Code Mode do Yardlet e o que 9 dias de medições mostraram

No [Yardlet](https://github.com/zzunkie/yardlet), um app nativo gratuito e de código aberto para Mac que roda essas CLIs lado a lado, cada workspace pode conectar serviços MCP locais e remotos junto das ferramentas de navegador, sessão e agendamento do próprio Yardlet. O Code Mode experimental da Anthropic só funciona em sessões interativas de terminal (não roda em `stream-json` nem em sessões integradas a apps desktop), e harnesses como Antigravity CLI e Kimi Code não têm Code Mode nativo. Por isso implementamos o recurso na camada do servidor MCP (`CodeModeToolCatalog.swift` e `CodeModeRunner.swift`):

- **`search_yardlet_tools`:** retorna JSON estruturado (`{count, groups, tools}`), com o `inputSchema` completo sempre que 10 ou menos ferramentas correspondem e resumos compactos de uma linha nos demais casos.
- **`run_yardlet_script`:** roda JavaScript escrito pelo modelo dentro de uma sandbox isolada `JavaScriptCore` do macOS com uma ponte síncrona `callTool(name, args)`, sem APIs de sistema de arquivos ou rede, limite de 20 chamadas e timeout padrão de 30 segundos (máximo de 60s).

Com o Code Mode ligado, essas duas metaferramentas substituem as ferramentas de conectores em `tools/list`. As ferramentas principais do Yardlet continuam listadas diretamente, e `callTool()` alcança tanto ferramentas principais quanto de conectores.

### Tokens de prompt no primeiro turno: `tools/list` 90% menor, quase 0% de economia no turno 1

Com 9 serviços conectados (Gmail, Calendar, Drive/Docs/Sheets/Slides, Mail, Slack, Linear, Notion, GitHub e Stripe), totalizando 280 ferramentas de conectores mais 58 ferramentas principais, ligar o Code Mode reduziu `tools/list` de **644.3 KB** (~160k a 184k tokens) para **65.3 KB**, uma queda de **89.9%**.

Mesmo assim, quando medimos sessões pareadas antes e depois de ativar o Code Mode (deduplicando caminhos de transcrição com links simbólicos via `realpath`), os tokens reais de entrada no primeiro turno quase não mudaram:

| Harness | Tamanho de `tools/list` (9 serviços) | Mediana de tokens de entrada no turno 1 (OFF -> ON) | Motivo |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%, criação de cache 34,825 -> 32,579) | O `ToolSearch` nativo já segurava 336 de 338 schemas; o Code Mode só cortou linhas de nomes adiados |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220 (0% de economia) | Já roda seu próprio code mode nativo e adia schemas MCP |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | Sem redução de schemas | Os conectores lá já estavam agrupados atrás de um gateway de 2 ferramentas |

Isso bate direto com o levantamento das 10 CLIs acima: se a CLI host já adia o carregamento de schemas, o Code Mode não vai trazer uma grande economia de tokens no primeiro turno.

### Resultados no meio da conversa: 4,459 execuções e payloads de texto 2.6x a 3.9x menores

O ganho real apareceu *durante* as conversas, não no primeiro turno. Ao longo de 9 dias de transcrições de produção no meu Mac Studio (de 24 de novembro às 19:35 KST até 3 de dezembro, deduplicadas por `realpath` e `tool_use.id`), o Code Mode registrou **4,459 execuções de scripts em sandbox**:

| Harness (24 nov a 3 dez) | Chamadas `run_yardlet_script` | Chamadas `search_yardlet_tools` | Sessões usando Code Mode |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

Olhando de perto as execuções do Claude Code (3,555 execuções em sessão principal até o fim do dia 3 de dezembro):

- **60.0% (2,130 de 3,548)** encadearam duas ou mais invocações de `callTool()` ou rodaram um loop em um único turno (`6,577` chamadas internas estáticas; lendo a contagem `toolCalls` em tempo de execução nas respostas dos scripts, foram **9,756 chamadas internas reais**, média de **2.74 por script**, com 27.8% contendo loops).
- **A taxa de erro foi de 2.4%** (86 de 3,555 resultados de ferramentas).
- **Os payloads de texto encolheram de 61.7% a 74.4% (2.6x a 3.9x menores) na comparação ferramenta por ferramenta:** `run_yardlet_script` devolveu **6.56 MB** no total (média de **1,844 B**, mediana de **534 B**). Trocar cada uma das 9,756 chamadas internas em tempo de execução pelo tamanho empírico da resposta somente em texto daquela mesma ferramenta (excluindo capturas de tela em base64, que o Code Mode não consegue retornar) teria injetado de **17.1 MB** (medianas por ferramenta) a **25.6 MB** (médias por ferramenta).

Tirar as capturas de tela faz diferença aqui. Em 58,774 chamadas diretas `mcp__yardlet__*` na mesma janela, 95.2% dos bytes brutos de resposta vieram de imagens de captura de tela em base64 (`browser_screenshot`, `browser_batch`, `simulator_screenshot`). Nas chamadas diretas somente em texto, a mediana é de 145 B e a média é de 690 B (4.8x), porque cliques e esperas curtas devolvem confirmações mínimas, enquanto ferramentas de leitura pesada como `list_tasks` (12.8 KB de média), `read_task` (9.7 KB), `wait_tasks` (6.3 KB) e `browser_snapshot` (1.3 a 5.3 KB) puxam o crescimento do contexto.

**O que isso representou no custo de tokens da sessão inteira:** Reconstruindo os turnos economizados (3,602 a 6,214 turnos a menos) e as releituras de contexto evitadas até a compactação, descontando os 443 turnos isolados de busca com `search_yardlet_tools` (que consomem de 10% a 15% da economia bruta), o efeito na sessão completa varia bastante conforme o perfil da carga de trabalho:

- Em todas as **137 sessões do Claude Code** que chamaram `run_yardlet_script` (`126,424` turnos no total, dos quais 97.2% são programação e coordenação comuns), a economia líquida de custo na sessão inteira foi de **2.1% a 3.8%** (`2.6% a 4.5%` na precificação padrão de leitura de cache de 0.1x).
- Nas **sessões intensivas em MCP e navegador** (18 sessões em que `run_yardlet_script` representou ao menos 15% dos turnos), a economia líquida na sessão inteira subiu para **26.6% a 33.1%** (mediana por sessão de **14.7% a 24.2%**).
- Isso bate com nossa comparação antes e depois mais limpa em uma tarefa agendada recorrente (mesmo prompt e mesmo modelo, `n=10` antes vs. `n=34` depois de 24 de novembro): os turnos por execução caíram **20.0% a 24.3%** (mediana de 5 para 4), o crescimento do contexto por execução caiu **26.8% a 33.2%** e o custo em sessão aquecida normalizado para o mesmo contexto inicial caiu **21.1% a 23.3%**.

Uma ressalva: essas estimativas de sessão inteira vêm da reconstrução de logs de produção e de uma comparação natural de uma tarefa recorrente no Mac Studio de um desenvolvedor, não de um benchmark A/B controlado.

Mais revelador ainda foi ver *quais* ferramentas o Claude Code escolheu chamar dentro de `run_yardlet_script`:

| Prefixo de ferramenta interna dentro de `run_yardlet_script` | Contagem estática de `callTool()` (Claude Code, 9 dias) |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*` (tarefas, projetos, agendamentos) | **662** |
| `send_*` (mensagens entre tarefas) | **466** |
| `read_*` (tarefas, terminal) | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | **280** combinadas |

Originalmente adicionamos o Code Mode para esconder schemas de conectores. Mesmo assim, **quase metade de todas as chamadas internas de scripts foram ferramentas `browser_*`**, mesmo com todas as ferramentas do navegador expostas diretamente em `tools/list`. Com as duas opções disponíveis, o modelo jogou sozinho a inspeção de snapshots ruidosos e leituras em várias abas para o JavaScript, e manteve ações simples pontuais em chamadas diretas.

Nos mesmos 9 dias, o Codex chamou `run_yardlet_script` **0** vezes. Isso mostra na prática que empilhar um wrapper MCP de Code Mode em cima de um harness com code mode nativo não serve para nada.

## Três limites estruturais do Code Mode

Colocar o Code Mode em produção também expôs três restrições que o Direct Tool Calling não tem:

1. **A autorização precisa ir para dentro do broker por chamada interna.** No Direct Tool Calling, a CLI host diferencia `gmail_read_thread` de `gmail_send_message` e pede confirmação caso a caso. No Code Mode, o host vê só `run_yardlet_script`. Se o usuário aprova a sessão inteira para um script somente leitura, a CLI externa não consegue mais separar leituras futuras de escritas externas. No Yardlet, cada `callTool()` interno passa pela autorização própria do broker: serviços somente leitura perguntam uma vez por tarefa, toda escrita externa, mudança de agendamento ou preenchimento de credenciais pergunta a cada chamada (sem aprovação geral para a sessão), e tarefas `Plan` / `:read-only` bloqueiam chamadas internas que alteram estado, mesmo dentro de um script.
2. **O adiamento duplo desperdiça turnos extras.** No início, `search_yardlet_tools` e `run_yardlet_script` não tinham `alwaysLoad: true` e buscas por categoria retornavam texto simples. O Claude Code gastava um turno extra de `ToolSearch` só para achar a ferramenta de busca, e scripts que esperavam JSON recebiam `{text: "..."}`. Marcar as duas metaferramentas com `alwaysLoad: true` e devolver JSON estruturado (com `inputSchema` embutido quando 10 ou menos ferramentas correspondem) eliminou o salto extra.
3. **Imagens e ferramentas com UI precisam continuar diretas.** Uma ponte de script que destila a saída para JSON remove imagens binárias (capturas de tela) e esconde chamadas individuais atrás de uma única linha `run_script`. Ferramentas cuja chamada direta desenha elementos de interface na transcrição, como chips de sugestão de tarefas (`spawn_task`) e widgets HTML inline (`show_widget`), não renderizam de dentro de um script. O Yardlet as exclui de `search_yardlet_tools` e as recusa dentro de `callTool()` para que o modelo as chame diretamente.

## Escolhendo entre os dois

Nenhum modo substitui o outro:

| Situação | Melhor opção |
| --- | --- |
| Ação pontual, escrita externa que exige confirmação clara, captura de tela ou ferramenta com UI | **Direct Tool Calling** |
| Cadeia de várias etapas de leitura, filtro e nova leitura sobre snapshots ruidosos, logs, e-mails ou threads do Slack | **Code Mode** |
| A CLI host já tem code mode nativo (Codex, OpenCode, Pi) | **Direto / nativo** (sem empilhar wrappers) |
| A CLI host carrega schemas MCP imediatamente (Antigravity ACP, Kimi Code) ou conecta 30+ ferramentas de conectores em uma CLI com carregamento adiado | **Code Mode** (com aprovações do broker por chamada interna) |

Por isso, `Settings > General > Tasks > MCP Code Mode` (`CodeModePreference`) no Yardlet vem em **`Auto`** por padrão, em vez de uma chave global: **Off** para Codex e Pi, **On** a partir de 30+ ferramentas de conectores no Claude Code, e **On** desde o primeiro conector no Antigravity e nos outros harnesses. O código está aberto no [Yardlet](https://github.com/zzunkie/yardlet) ([yardlet.app](https://yardlet.app)).
