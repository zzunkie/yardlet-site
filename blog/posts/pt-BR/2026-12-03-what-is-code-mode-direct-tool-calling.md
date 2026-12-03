---
title: "O que é \"Code Mode\"? Direct Tool Calling vs. scripts em sandbox em 10 CLIs de agentes de programação"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
keywords: "o que é code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, direct tool calling, chamada direta de ferramentas, CLI de agentes de programação, ToolSearch, Codex, OpenCode, eficiência de tokens, Yardlet"
description: "A Anthropic adicionou um Code Mode experimental ao Claude Code (v2.1.323), enquanto Codex, OpenCode e Pi já vêm com ele por padrão. O que é o Code Mode na prática, como 10 CLIs de agentes de programação lidam com ferramentas MCP e o que 4,459 execuções em produção no Yardlet mediram."
---

Em meados de novembro, a Anthropic adicionou um **Code Mode** experimental ao Claude Code (`v2.1.323`, atrás de `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`), permitindo que o modelo escreva JavaScript para executar várias chamadas de ferramentas de uma só vez em vez de chamá-las turno a turno. Codex, OpenCode e Pi já trazem suas próprias versões disso por padrão.

Afinal, o que *é* Code Mode? Quando um agente de programação conversa com ferramentas externas via MCP (navegadores, e-mail, Slack, rastreadores de issues, bancos de dados), existem agora duas formas fundamentalmente diferentes de chamar essas ferramentas e ler os resultados: **Direct Tool Calling** (chamada direta de ferramentas) e **Code Mode**.

Os dois padrões costumam ser discutidos em torno do mesmo problema de manchete: centenas de esquemas de ferramentas lotando a janela de contexto já no primeiro turno. Observar como 10 CLIs de agentes de programação carregam ferramentas MCP hoje e medir 4,459 execuções de scripts em sandbox em produção mostra outra coisa. A maioria das CLIs modernas já resolveu o inchaço de esquemas no primeiro turno. A divisão real entre os dois padrões está em **onde vivem os resultados intermediários das ferramentas e como leituras em várias etapas trafegam pela janela de contexto**.

```diagram tool-calling-modes
Direct Tool Calling (uma chamada por turno, resultado bruto entra no contexto do LLM)
  Modelo -> callTool(A) -> [12 KB brutos no contexto] -> Modelo -> callTool(B) -> [resultado bruto no contexto] -> Resposta

Code Mode (várias chamadas dentro da sandbox, resultado destilado entra no contexto do LLM)
  Modelo -> run_script(JS) -> [Sandbox: callTool(A) -> filtrar -> callTool(B) -> destilar] -> [650 B de JSON no contexto] -> Resposta
```

## Direct Tool Calling vs. Code Mode em resumo

| Dimensão | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **Loop de execução** | O modelo emite uma chamada de ferramenta estruturada por turno; o host executa e devolve o resultado bruto ao contexto | O modelo escreve um script curto; a sandbox encadeia chamadas `callTool()` e devolve um único valor JSON destilado |
| **Onde vivem os dados intermediários** | Dentro da janela de contexto do LLM (relidos em cada turno seguinte) | Dentro da memória da sandbox (descartados assim que o script retorna) |
| **Carregamento de esquemas** | Imediato (todos os esquemas no turno 1) ou sob demanda via `ToolSearch` / `tool_load` | Duas metaferramentas compactas (`search` + `run_script`) substituem centenas de esquemas |
| **Granularidade de aprovação** | Aprovação nativa por ferramenta na CLI host | Precisa ficar dentro do broker de ferramentas por chamada *interna*; aprovar o invólucro externo é amplo demais |
| **Imagens e ferramentas com UI** | Suporte nativo (capturas de tela, chips de sugestão e widgets inline renderizam diretamente) | Mau encaixe (scripts devolvem JSON destilado e agrupam chamadas internas em uma única entrada) |
| **Mais indicado para** | Ações pontuais, escritas externas que exigem confirmação clara, capturas de tela, ferramentas de UI | Cadeias de várias etapas de leitura-filtro-leitura, snapshots ruidosos, agregação entre serviços |

Dentro de **Direct Tool Calling**, os clientes ainda se dividem entre **carregamento imediato (eager)** (injetar todos os esquemas de ferramentas MCP no primeiro turno) e **carregamento adiado (deferred)** (manter os esquemas atrás de uma ferramenta de busca sob demanda até que o modelo peça por eles).

## Como 10 harnesses de agentes de programação lidam de fato com ferramentas MCP

Antes de decidir se um servidor MCP ou workspace deve adicionar Code Mode, vale olhar o que as próprias CLIs já fazem. Inspecionando código-fonte, binários instalados e documentação de 10 harnesses de agentes de programação (no fim de novembro de 2026), vê-se que **8 dos 10 já evitam o carregamento imediato de esquemas MCP por padrão**, divididos em três grupos:

| Harness | Modo MCP padrão | O que mais suporta | Detalhe-chave / restrição |
| --- | --- | --- | --- |
| **Codex** | **Code Mode nativo** + adiado (`tool_search`) | Chamadas MCP diretas dentro de seu próprio runtime `exec` | Já encadeia chamadas de ferramentas nativamente; adicionar um invólucro externo de Code Mode aninha um dentro do outro |
| **OpenCode** (2.4.1) | **Code Mode nativo** (`execute` + catálogo de ~2k tokens) | Exposição direta via `codemode: false` por servidor na configuração do usuário | Recorre ao `search(...)` global quando o catálogo estoura; `codemode: false` não pode ser passado via ACP |
| **Pi** (1.6.1) | **Code Mode nativo** (`searchTools()`) | Modos `deferred` (`tool_search`) e direto via configuração ou extensão | Por padrão, adiciona apenas uma linha por servidor MCP ao prompt de sistema |
| **Claude Code** | **Direto adiado** (`ToolSearch`) | Code Mode local experimental (`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, `v2.1.323+`, apenas terminal interativo); `anthropic/alwaysLoad: true`; servidores externos de MCP Code Mode | Code Mode local desligado por padrão; em sessões padrão ou de SDK, apenas ferramentas com `alwaysLoad` carregam esquemas completos no turno 1 |
| **Grok Build** (1.0.92) | **Direto adiado** (`search_tool` / `use_tool`) | Sempre ativado no modo local; injeta o resumo de `instructions` do servidor | Busca BM25 pelos 5 melhores esquemas; sem flag de metadados `alwaysLoad` |
| **Hermes** (0.21.2) | **Direto adiado** (`tool_search: auto`) | Pode ser desativado em `config.yaml` (volta para carregamento imediato) | O índice adiado é limitado ao menor valor entre 4,000 tokens ou 5% do contexto |
| **Kiro CLI** (3.6.1, V3) | **Direto adiado** (`tool_load` / `tool_call`) | Fixação de ferramentas específicas via `toolSearch.neverDefer` na configuração do usuário | Carrega esquemas de ferramentas MCP sob demanda por padrão; não lê `alwaysLoad` em `_meta` |
| **Cursor Agent** | **Direto adiado** (`get_mcp_tools` / `call_mcp_tool`) | MCP por arquivo de configuração (`mcp.json`) e `session/new` via ACP | Grava arquivos JSON de esquemas de ferramentas na pasta MCP do projeto |
| **Antigravity CLI** (1.5.17) | **Lazy para arquivos de configuração; Eager para `session/new` via ACP** | Carregamento sob demanda `call_mcp_tool` + `antigravity/alwaysLoad` em servidores de `mcp_config.json` | Servidores ACP são forçados ao modo eager e dividem um `customization-token-budget` de 20,000 tokens com skills e subagentes; no estouro, ele descarta silenciosamente os itens *maiores* primeiro |
| **Kimi Code** (0.36.0) | **Direto imediato (Eager)** | `tool-select` experimental opcional (`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`) | Envia todos os esquemas de ferramentas MCP em todos os turnos, salvo se a flag experimental e a capacidade do provedor estiverem ativadas |

Esse detalhe do Antigravity via ACP é fácil de deixar passar até quebrar uma sessão em produção. Como seu orçamento compartilhado de 20,000 tokens cobre skills, workflows, subagentes e servidores MCP juntos, e sua rotina de truncamento remove os maiores itens primeiro, adicionar algumas centenas de bytes às descrições de parâmetros certa vez empurrou nossas ferramentas principais além do orçamento restante e descartou silenciosamente nossas 12 maiores ferramentas (`create_task`, `create_scheduled_task`, `spawn_task`, `run_agent`, `browser_snapshot`, `list_tasks` e mais seis) sem nenhum erro.

## O MCP Code Mode do Yardlet e o que 9 dias de medições mostraram

No [Yardlet](https://github.com/zzunkie/yardlet) (um app nativo gratuito e de código aberto para Mac que roda essas CLIs lado a lado), um workspace pode se conectar a serviços MCP locais e remotos junto das próprias ferramentas de navegador, sessão e agendamento do Yardlet. Como o Code Mode experimental da Anthropic se limita a sessões interativas de terminal e não roda em `stream-json` nem em sessões integradas a apps desktop, e harnesses como Antigravity CLI e Kimi Code não têm nenhum Code Mode nativo, implementamos o Code Mode na camada do servidor MCP (`CodeModeToolCatalog.swift` e `CodeModeRunner.swift`):

- **`search_yardlet_tools`:** retorna JSON estruturado (`{count, groups, tools}`), incluindo o `inputSchema` completo sempre que 10 ou menos ferramentas correspondem, e resumos compactos de uma linha nos demais casos.
- **`run_yardlet_script`:** executa JavaScript escrito pelo modelo dentro de uma sandbox isolada `JavaScriptCore` do macOS com uma ponte síncrona `callTool(name, args)`, sem APIs de sistema de arquivos ou rede, limite de 20 chamadas e timeout padrão de 30 segundos (máximo de 60s).

Quando o Code Mode está ativo, as ferramentas de conectores são substituídas em `tools/list` por essas duas metaferramentas, enquanto as ferramentas principais do Yardlet permanecem listadas diretamente (e `callTool()` continua alcançando tanto ferramentas principais quanto de conectores).

### Tokens de prompt no primeiro turno: `tools/list` 90% menor, quase 0% de economia no turno 1

Com 9 serviços conectados (Gmail, Calendar, Drive/Docs/Sheets/Slides, Mail, Slack, Linear, Notion, GitHub e Stripe) totalizando 280 ferramentas de conectores mais 58 ferramentas principais, ligar o Code Mode reduziu `tools/list` de **644.3 KB** (~160k a 184k tokens) para **65.3 KB**, uma queda de **89.9%**.

Ainda assim, quando medimos sessões pareadas antes e depois de ativar o Code Mode (deduplicando caminhos de transcrição com links simbólicos via `realpath`), os tokens reais de entrada no primeiro turno quase não mudaram:

| Harness | Tamanho de `tools/list` (9 serviços) | Mediana de tokens de entrada no turno 1 (OFF -> ON) | Motivo |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%, criação de cache 34,825 -> 32,579) | O `ToolSearch` nativo já segurava 336 de 338 esquemas; o Code Mode só cortou linhas de nomes adiados |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220 (0% de economia) | Já roda seu próprio code mode nativo e adia esquemas MCP |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | Sem redução de esquemas | Os conectores lá já estavam agrupados atrás de um gateway de 2 ferramentas |

Isso bate diretamente com a auditoria das 10 CLIs acima: se a sua CLI host já adia esquemas, o Code Mode não vai entregar uma economia drástica de tokens no primeiro turno.

### Resultados no meio da conversa: 4,459 execuções e payloads 5.3x menores

O ganho real apareceu *durante* as conversas, não no primeiro turno. Ao longo de 9 dias de transcrições de produção no meu Mac Studio (de 24 de novembro às 19:35 KST até 3 de dezembro, deduplicadas por `realpath` e `tool_use.id`), o Code Mode registrou **4,459 execuções de scripts em sandbox**:

| Harness (24 nov a 3 dez) | Chamadas `run_yardlet_script` | Chamadas `search_yardlet_tools` | Sessões usando Code Mode |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

Olhando de perto as **3,548 execuções no Claude Code**:

- **60.0% (2,130 de 3,548)** encadearam duas ou mais invocações de `callTool()` ou executaram um loop em um único turno (`6,577` chamadas internas estáticas no total).
- **A taxa de erro foi de 2.4%** (84 de 3,547 resultados de ferramentas).
- **O payload médio de resultado caiu 81.1% (5.3x menor):** `run_yardlet_script` devolveu média de **2,278 bytes** (mediana **651 B**, p90 **6,462 B**), contra média de **12,028 bytes** (mediana **178 B**, p90 **13,328 B**) em **79,307** chamadas diretas `mcp__yardlet__*` na mesma janela.

Uma ressalva honesta sobre essa comparação: chamadas diretas têm uma mediana minúscula (178 B) porque ações simples como cliques ou esperas curtas devolvem confirmações mínimas. O inchaço de contexto vem da cauda pesada de snapshots do navegador, threads de e-mail e históricos do Slack que empurra a média direta para 12 KB e o p90 para 13.3 KB. O Code Mode corta essa cauda pela metade enquanto colapsa cadeias de várias etapas de leitura-filtro-leitura em um único turno.

Ainda mais revelador foi *quais* ferramentas o Claude Code escolheu chamar dentro de `run_yardlet_script`:

| Prefixo de ferramenta interna dentro de `run_yardlet_script` | Contagem estática de `callTool()` (Claude Code, 9 dias) |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*` (tarefas, projetos, agendamentos) | **662** |
| `send_*` (mensagens entre tarefas) | **466** |
| `read_*` (tarefas, terminal) | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | **280** combinadas |

Originalmente adicionamos o Code Mode para esconder esquemas de conectores. Mesmo assim, **quase metade de todas as chamadas internas de scripts foram ferramentas `browser_*`**, embora todas as ferramentas do navegador continuassem expostas diretamente em `tools/list`. Com as duas opções disponíveis, o modelo direcionou espontaneamente a inspeção de snapshots ruidosos e leituras em múltiplas abas para JavaScript, e manteve ações simples pontuais em chamadas diretas.

O Codex chamou `run_yardlet_script` **0** vezes ao longo dos mesmos 9 dias, confirmando que aninhar um invólucro MCP Code Mode dentro de um harness com seu próprio code mode nativo não agrega nada.

## Três limites estruturais do Code Mode

Colocar o Code Mode em produção também expôs três restrições que o Direct Tool Calling não enfrenta:

1. **A autorização precisa ir para dentro do broker por chamada interna.** No Direct Tool Calling, a CLI host diferencia `gmail_read_thread` de `gmail_send_message` e pede confirmação de acordo. No Code Mode, o host vê apenas `run_yardlet_script`. Se o usuário concede aprovação de sessão para um script somente leitura, a CLI externa não consegue mais separar leituras futuras de escritas externas. No Yardlet, cada `callTool()` interno passa pela autorização própria do broker: serviços somente leitura perguntam uma vez por tarefa, toda escrita externa, mudança de agendamento ou preenchimento de credenciais pergunta a cada chamada (sem liberação ampla de sessão), e tarefas `Plan` / `:read-only` recusam estritamente chamadas internas que alteram estado, mesmo dentro de um script.
2. **O adiamento duplo desperdiça turnos extras.** No início, `search_yardlet_tools` e `run_yardlet_script` não tinham `alwaysLoad: true` e buscas por categoria retornavam texto simples. O Claude Code gastava um turno extra de `ToolSearch` só para encontrar a ferramenta de busca, e scripts que esperavam JSON recebiam `{text: "..."}`. Marcar as duas metaferramentas com `alwaysLoad: true` e retornar JSON estruturado (com `inputSchema` embutido quando 10 ou menos ferramentas correspondem) eliminou o salto extra.
3. **Imagens e ferramentas com UI precisam permanecer diretas.** Uma ponte de script que destila a saída para JSON remove imagens binárias (capturas de tela) e esconde chamadas individuais atrás de uma única linha `run_script`. Ferramentas cuja chamada direta desenha elementos de interface na transcrição, como chips de sugestão de tarefas (`spawn_task`) e widgets HTML inline (`show_widget`), não renderizam de dentro de um script. O Yardlet as exclui de `search_yardlet_tools` e as recusa dentro de `callTool()` para que o modelo as chame diretamente.

## Escolhendo entre os dois

Nenhum modo substitui o outro:

| Situação | Melhor opção |
| --- | --- |
| Ação pontual, escrita externa que exige confirmação clara, captura de tela ou ferramenta com UI | **Direct Tool Calling** |
| Cadeia de várias etapas de leitura-filtro-leitura sobre snapshots ruidosos, logs, e-mails ou threads do Slack | **Code Mode** |
| A CLI host já possui code mode nativo (Codex, OpenCode, Pi) | **Direto / nativo** (não aninhar invólucros) |
| A CLI host carrega esquemas MCP imediatamente (Antigravity ACP, Kimi Code) ou conecta 30+ ferramentas de conectores em uma CLI com carregamento adiado | **Code Mode** (com aprovações do broker por chamada interna) |

É por isso que `Settings > General > Tasks > MCP Code Mode` (`CodeModePreference`) no Yardlet vem definido como **`Auto`** por padrão em vez de uma chave global: **Off** para Codex e Pi, **On** a partir de 30+ ferramentas de conectores para Claude Code, e **On** desde o primeiro conector para Antigravity e os demais harnesses. A implementação é código aberto no [Yardlet](https://github.com/zzunkie/yardlet) ([yardlet.app](https://yardlet.app)).
