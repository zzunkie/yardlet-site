---
title: "ACP vs. MCP vs. protocolos nativos: como 10 CLIs de agentes de programação conversam com editores e apps desktop"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, protocolo CLI agente de programação, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, injeção MCP por sessão, Yardlet"
description: "A maioria das explicações para em 'MCP é para ferramentas, ACP é para editores'. Auditar 10 CLIs de agentes de programação em produção mostra quatro famílias de protocolos, onde as implementações de ACP divergem em injeção de MCP e permissões, e como anexar ferramentas sem editar a configuração do usuário."
---

A maioria das explicações que comparam **ACP (Agent Client Protocol)** e **MCP (Model Context Protocol)** para em um diagrama limpo: o MCP conecta um agente a ferramentas e dados, enquanto o ACP conecta um editor de código ou app desktop ao próprio agente.

Essa separação funciona no papel. Assim que você conecta dez CLIs de agentes de programação dentro de um único app desktop nativo sem alterar os arquivos de configuração de cada CLI, a realidade dos protocolos fica bem mais bagunçada. Só seis das dez falam ACP, as duas CLIs mais usadas (**Claude Code** e **Codex**) usam seus próprios protocolos JSON, e mesmo entre as seis implementações de ACP, a injeção de MCP por sessão, o carregamento adiado de ferramentas, as permissões e as atualizações de plano se comportam de jeitos tão diferentes que quebram um cliente ingênuo.

```diagram protocol-layers
Desktop App / Editor (UI, approvals, session list, worktrees)
  |
  |-- Host-to-Agent Protocol (4 wire families in production)
  |     1. ACP (JSON-RPC/stdio): OpenCode, Antigravity, Kimi, Grok, Hermes, Kiro
  |     2. Codex App Server (JSON-RPC/stdio): codex app-server --stdio
  |     3. Stream-JSON NDJSON: Claude Code, Cursor Agent (--print)
  |     4. Pi RPC (JSON-RPC/stdio): pi --mode rpc
  |
  v
Coding Agent CLI (owns model loop, sign-in, local session store)
  |
  |-- Agent-to-Tool Protocol: MCP (stdio / HTTP / 2026-07-28 stateless)
  v
External & Local Tools (browsers, GitHub, Slack, Google Workspace, databases)
```

## Por que protocolos estruturados substituíram o scraping de terminal

Os primeiros workspaces multiagente iniciavam cada CLI dentro de um pseudoterminal (PTY) e faziam parsing da saída ANSI da tela. Envelopar um PTY é rápido para prototipar, mas quebra assim que o app host tenta renderizar visualizações de diff nativas, cartões estruturados de aprovação, consumo de tokens por turno ou o progresso de uma checklist. Toda CLI redesenha o layout de terminal com frequência, e um fluxo PTY não consegue separar de forma limpa argumentos de ferramentas, opções de permissão e texto do assistente.

Protocolos estruturados sobre stdio resolvem esse contrato. O app host inicia o binário da CLI instalado pelo usuário com uma flag legível por máquina, troca frames JSON por `stdin` e `stdout`, e deixa `stderr` para diagnósticos. O agente mantém seu próprio login, loop de modelo e armazenamento local de sessões, enquanto o host recebe eventos tipados para trechos de texto, chamadas de ferramentas, pedidos de permissão e etapas do plano.

## Como 10 CLIs de agentes de programação conversam na prática com um host

Inspecionar binários instalados, código-fonte e adaptadores em produção em 10 CLIs de agentes de programação (no início de dezembro de 2026, ao desenvolver o [Yardlet](https://github.com/zzunkie/yardlet)) mostra quatro famílias de protocolos distintas em vez de um único padrão universal:

| CLI (verificado em dez. 2026) | Comando de inicialização | Protocolo de transporte | Rota MCP por sessão (sem editar configuração) | Instruções de sistema por sessão | Evento de plano / checklist |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | JSON-RPC próprio (`app-server`) | `config` da thread (`mcp_servers`) em `thread/start`, `resume`, `fork` | Campo de instruções da thread | `tools.update_plan` (desligado por padrão desde `0.152.0`) |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | NDJSON próprio (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | Chamadas nativas à ferramenta `TaskCreate` |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `mcpServers` em `session/new` e `session/load` (`stdio`, `http`) | Nenhuma sem arquivos | Atualização `plan` padrão do ACP |
| **Antigravity CLI** (`1.5.25`) | `agy acp` (a partir da `1.4.11+`) | ACP (JSON-RPC / stdio) | `mcpServers` em `session/new` e `session/load` | `systemPrompt.append` | Chamadas à ferramenta `update_steps` (não `plan` do ACP) |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | `mcpServers` efêmero em `session/new` (`session/fork` ignora) | Nenhuma sem arquivos | Atualização `plan` padrão do ACP |
| **Grok Build** (`1.0.104`) | `grok agent stdio` (também `serve` / `headless` / `leader`) | ACP (JSON-RPC / stdio) | `mcpServers` em `session/new` e `session/load`; `--plugin-dir` por processo | `_meta.rules` (ACP) / `--rules` | Atualização `plan` padrão do ACP |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `mcpServers` em `session/new`, `load` e `resume` (escopo por sessão) | Nenhuma sem arquivos | Atualização `plan` padrão do ACP |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `mcpServers` em `session/new` e `session/load` | Nenhuma sem arquivos | Atualização `plan` padrão do ACP |
| **Pi** (`1.6.1`) | `pi --mode rpc` | JSON-RPC próprio (`--mode rpc`) | `pi -e <private.cjs>` chamando `pi.registerMcpServer()` | `--append-system-prompt` | Eventos de extensão / ferramentas |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json` (mais o subcomando oculto `agent acp`) | NDJSON próprio (`stream-json`) + subcomando ACP oculto | Nenhuma no modo `--print` (`agent acp` aceita `mcpServers`) | Nenhuma no modo `--print` | Eventos de fluxo de ferramentas |

Duas coisas saltam aos olhos nessa tabela. Primeiro, **JSON-RPC sobre stdio venceu na camada de transporte**, mesmo quando os schemas mudam. Segundo, **instruções de sistema por sessão continuam raras**: apenas cinco das dez CLIs deixam o host passar instruções temporárias de sessão sem gravar arquivos no repositório ou na pasta pessoal do usuário.

## Onde as implementações de ACP divergem na prática

O ACP especifica um ciclo de vida central limpo (`initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel` e `session/request_permission`) e exige servidores MCP via stdio em `mcpServers`. Rodar seis CLIs com ACP lado a lado expõe cinco lacunas concretas que a especificação sozinha não avisa.

### 1. O OpenCode delimita servidores MCP do ACP por pasta, não por sessão

O ACP envia `mcpServers` dentro de `session/new`, o que sugere isolamento por sessão. No OpenCode `2.4.1`, `sessions.ts` registra esses servidores via `mcp.add({ server, location: { directory: cwd }, config })` e armazena os overrides em um mapa por diretório indexado pelo nome do servidor (`overrides.set(name, config)`).

Se um host desktop roda um único processo `opencode acp` compartilhado para duas tarefas dentro do mesmo repositório, o `session/new` da segunda tarefa sobrescreve em silêncio a configuração MCP `yardlet` e o token da primeira. Como o OpenCode também compartilha listas de ferramentas por diretório, renomear o servidor por tarefa ainda deixa sessões irmãs enxergarem as ferramentas umas das outras. A única correção confiável no lado do host é iniciar um processo `opencode acp` separado para cada tarefa simultânea no mesmo workspace. Fique atento também aos tipos de transporte: o serviço ACP do OpenCode aceita `stdio` e `http`, e rejeita a requisição inteira se houver uma entrada `sse`.

### 2. O Antigravity ACP ignora o carregamento adiado de MCP e impõe um orçamento compartilhado de 20k tokens

O Antigravity CLI (`1.5.17`) suporta carregamento adiado de MCP (`call_mcp_tool`) para servidores declarados em `~/.gemini/config/mcp_config.json`. Quando um servidor chega por `session/new` do ACP, o carregamento adiado não entra em ação: todos os schemas de ferramentas carregam de imediato logo no primeiro turno.

Ao mesmo tempo, a CLI aplica um `customization-token-budget` compartilhado (20,000 tokens por padrão) entre skills, workflows, subagentes e todos os servidores MCP somados. Quando o total de declarações passa desse orçamento, a rotina de truncamento descarta primeiro os maiores itens. Adicionar algumas centenas de bytes às descrições de ferramentas uma vez empurrou nossa superfície de 52 ferramentas acima da folga restante e descartou em silêncio as 12 maiores (`create_task`, `spawn_task`, `run_agent`, `browser_snapshot` e outras oito), sem nenhum erro visível para o usuário. Reduzir as ferramentas principais a um gateway de 5 ferramentas (cerca de 1.2k tokens) eliminou esse corte sem mexer em `~/.gemini/config/mcp_config.json`.

### 3. O Kimi Code descarta `mcpServers` em `session/fork` e carrega todos os schemas de imediato

O Kimi Code (`0.36.0`) implementa `mcpServers` do ACP de forma limpa como servidores efêmeros por sessão que nunca vão para o disco. Duas armadilhas ficam logo ao lado: `session/fork` ignora `mcpServers` por completo (então sessões ramificadas perdem as ferramentas injetadas pelo host, a menos que sejam reconectadas por outro caminho), e o carregamento adiado de ferramentas (`tool-select`) continua desligado por padrão atrás de uma flag experimental. Enviar de 50 a 60 ferramentas MCP planas para o Kimi soma cerca de 12k a 16k tokens em toda requisição.

### 4. Turnos em segundo plano e permissões Bypass quebram premissas de processo ACP único

No `agy acp`, `session/request_permission` só chega em streaming enquanto uma requisição `session/prompt` está ativa, e turnos autônomos disparados entre prompts do usuário (como retomadas de tarefas em segundo plano ou retornos de subagentes) não passam pelo ACP de jeito nenhum. Para manter a linha do tempo viva, nosso adaptador acompanha o armazenamento local de conversas do Antigravity entre prompts. Do mesmo modo, rodar uma sessão com permissões Bypass enquanto outra pede aprovação exige filas de processos ACP separadas (`agy acp` vs. `agy acp --dangerously-skip-permissions`), porque a postura de permissão fica definida na inicialização do processo.

### 5. O ACP ainda não tem campo para workspace com múltiplas raízes

O trabalho em monorepos e projetos com vários repositórios costuma anexar duas ou três pastas a uma mesma tarefa. Claude Code, Cursor CLI (`agent`) e o nível principal do Grok Build aceitam `--add-dir`, e o Codex aceita múltiplas raízes. O `session/new` do ACP ainda recebe um único caminho `cwd`, sem um campo padrão para raízes adicionais de workspace, então uma tarefa com várias raízes no ACP precisa recorrer a referências explícitas de caminho ou instruções enviadas pelo host.

## Anexar ferramentas MCP sem editar a configuração do usuário

Um atalho comum em wrappers desktop é gravar sua própria entrada de servidor MCP em `~/.claude.json`, `~/.codex/config.toml` ou `~/.cursor/mcp.json`. Isso quebra rápido: altera a CLI standalone do usuário fora do app, deixa configuração antiga para trás se o app for desinstalado e compartilha um único token estático entre todas as tarefas.

Entre as dez CLIs, quatro padrões de injeção sem mutação funcionam de forma limpa por sessão.

### Claude Code (`--mcp-config <file>`)

Grave a entrada do servidor stdio e o token da tarefa em um arquivo JSON temporário legível apenas pelo usuário (`0600`), em vez de passar JSON puro na linha de comando, o que exporia o token no `ps`. Combine com `--settings` (`deniedMcpServers`) quando um conector do host assume o lugar de um servidor MCP remoto duplicado só naquele processo.

### Codex (`config` por thread)

Passe `mcp_servers` dentro de `thread/start`, `thread/resume` e `thread/fork`, junto com `tool_timeout_sec` (o timeout padrão do Codex é curto demais para ações lentas de navegador ou esperas entre tarefas). Há um detalhe no Codex `0.174.0`: o `config` da thread sobrescreve `~/.codex/config.toml`. Quando reativamos `tools.update_plan.enabled = true` (que o Codex desligou por padrão na `0.152.0`), precisamos ler `~/.codex/config.toml` primeiro para definir o valor só quando o usuário não tiver escrito explicitamente `enabled = false`.

### ACP (`mcpServers` em `session/new` e `session/load`)

Passe o descritor stdio direto nos parâmetros JSON-RPC e mantenha o token em variáveis de ambiente do processo, sem gravar arquivo em disco.

### Pi (`pi -e <file.cjs>`)

O modo RPC do Pi não tem parâmetro `mcpServers`, então o host gera uma pequena extensão temporária que chama `pi.registerMcpServer(name, config)`. Garanta que o arquivo termine em `.cjs` (CommonJS). Quando testamos extensões em módulo ES, o carregador `jiti` do Pi gravou cópias transpiladas com o token da tarefa no cache compartilhado `$TMPDIR/jiti`; em CommonJS o carregamento acontece direto, sem deixar cópias em cache.

O Cursor CLI (`agent`, antes `cursor-agent`, `2026.11.22`) segue como o ponto fora da curva no modo `--print --output-format stream-json`: não expõe nenhuma flag MCP por sessão, e o caminho `--plugin-dir` esbarra em uma regra que nega tudo no modo print. Suportar ferramentas por sessão ali exige trocar para `agent acp` (omitido na seção `Commands:` de `agent --help`, embora `agent acp --help` confirme que inicia um servidor ACP), que ainda grava arquivos JSON com schemas de ferramentas em `~/.cursor/projects/`.

## Aprovações e planos: as duas camadas que vazam entre protocolos

Mesmo quando o transporte e a injeção de MCP funcionam, dois recursos de interface expõem as costuras dos protocolos na hora.

### Aprovações

No Claude Code (`--permission-prompt-tool stdio`), a CLI envia requisições de controle `can_use_tool` por `stream-json`. No Codex, o `app-server` envia pedidos tipados de aprovação por JSON-RPC (`command`, `fileChange`, `mcpToolCall`). No ACP, o agente envia `session/request_permission` com IDs de opção definidos pelo provedor. A armadilha aparece quando você cria uma ferramenta MCP wrapper (como um executor de scripts de Code Mode ou um gateway de chamada única): a CLI só enxerga o nome do wrapper externo, então liberar o wrapper para a sessão inteira pula em silêncio as aprovações de escrita nas chamadas internas. O host precisa aprovar automaticamente o wrapper externo na fronteira da CLI e aplicar a aprovação por chamada interna dentro do próprio broker MCP.

### Checklists e planos

Um app host que exibe uma barra de checklist em tempo real precisa traduzir quatro dialetos diferentes: a notificação `plan` padrão do ACP (OpenCode, Kimi, Grok, Hermes, Kiro), as chamadas de ferramenta `update_steps` do Antigravity, o `tools.update_plan` do Codex (opcional desde `0.152.0`) e o `TaskCreate` nativo do Claude Code. Como descobrimos depois de lançar nossa barra de checklist, o encanamento do protocolo sozinho não basta: em 469 sessões longas do Claude Code ao longo de cinco dias, `TaskCreate` disparou **0 vezes**, enquanto `ToolSearch` disparou **745 vezes**, porque 56 ferramentas MCP planas do host deslocaram as ferramentas nativas do Claude Code na lista adiada. Reduzir nossa superfície MCP da faixa de 52 a 60 ferramentas para 5 (`spawn_task`, `show_widget`, `search_yardlet_tools`, `call_yardlet_tool`, `run_yardlet_script`) restaurou a descoberta das ferramentas nativas no Claude Code e liberou o orçamento imediato de tokens do Antigravity ao mesmo tempo.

## Checklist prática para quem está desenvolvendo um host ou uma CLI

Se você está desenvolvendo uma **CLI de agente de programação**:
- Entregue ACP sobre stdio (`<cli> acp`), suporte `session/load` e `session/fork` com `mcpServers`, e delimite `mcpServers` por **ID da sessão**, não pelo diretório de trabalho.
- Aplique o mesmo carregamento adiado de MCP aos servidores de `session/new` do ACP que você já aplica aos servidores vindos de arquivos de configuração.
- Suporte um campo transitório de instruções de sistema por sessão e múltiplas raízes de workspace, para que apps host nunca precisem editar o `AGENTS.md` nem os arquivos de configuração do usuário.

Se você está desenvolvendo um **plugin de editor ou host desktop**:
- Mantenha um contrato interno enxuto no seu app host (no [Yardlet](https://github.com/zzunkie/yardlet), documentamos o nosso como [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)) para que a interface nunca fique acoplada às peculiaridades de ACP, `stream-json` ou `app-server`.
- Nunca grave servidores MCP do host em configurações globais da CLI quando houver uma rota por sessão, e mantenha baixo (um único dígito) o número de ferramentas MCP injetadas para não deslocar as ferramentas nativas do agente nem estourar orçamentos ocultos de tokens em carregamento imediato.
- Coloque as aprovações de escrita dentro do seu broker MCP sempre que um wrapper ou gateway intermediar várias ações internas.
