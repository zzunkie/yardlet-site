---
title: "Como entregar um servidor MCP para agentes de programação sem gravar nas configurações deles"
slug: mcp-server-without-settings
date: 2026-11-01
description: "O Yardlet passa seu servidor MCP para Codex, Claude Code e agentes ACP uma sessão por vez: por argumento de inicialização em um, por campo de requisição nos outros. Nada é gravado nas configurações deles."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que executa agentes de programação como Codex e Claude Code em uma única janela. Os agentes recebem algumas ferramentas por ele: um painel de navegador que podem controlar enquanto acompanho, acesso às minhas outras tarefas e os conectores nos quais fiz login uma única vez. Tudo isso vem de um pequeno servidor MCP embutido no pacote do app, o `yardlet-mcp`.

O jeito comum de dar um servidor MCP a um agente é registrá-lo nas configurações do agente: `claude mcp add` no Claude Code ou uma entrada `mcp_servers` no `config.toml` do Codex. O Yardlet não faz isso. Ele entrega o servidor a cada sessão no momento em que ela começa, usando o mecanismo que aquele agente aceita para uma única sessão. Este post explica o porquê e o que cada agente aceita.

## Por que não usar o arquivo de configuração

No começo, considerei recursos que fariam o Yardlet ter mais peso para o agente: um hook para tratar aprovações, números de desempenho enviados a cada turno. Descartei todos. O Yardlet executa a própria CLI de cada agente, e tudo o que ele altera para uma sessão fica restrito àquele processo, por argumento ou variável de ambiente. Eu queria garantir duas coisas:

- Tudo o que o Yardlet adiciona pode ser desligado nas configurações dele, sem mexer nos arquivos do agente em nenhum caso.
- Fechou o Yardlet ou jogou o app no Lixo? Os agentes, seus logins e suas sessões continuam exatamente como estavam.

Um servidor gravado nas configurações do agente quebraria o segundo ponto. Toda sessão, dentro do Yardlet ou fora dele, tentaria iniciar o servidor. Com o Yardlet fechado, ele continuaria listando suas ferramentas de navegador e respondendo cada chamada com erro. Se o app fosse removido, a entrada ficaria lá, apontando para um comando que nem existe mais.

## O que cada agente aceita por sessão

**Claude Code** aceita `--mcp-config <file>`. O Yardlet grava um arquivo por sessão, contendo o servidor e o token daquela sessão no ambiente:

```json claude-<session>.json
{
  "mcpServers": {
    "yardlet": {
      "type": "stdio",
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      }
    }
  }
}
```

Passar JSON direto como argumento também funcionaria, mas aí o token apareceria na lista de processos. Por isso o arquivo fica em uma pasta acessível apenas ao usuário, dentro do diretório temporário daquela execução do Yardlet. Ele é apagado quando o Yardlet fecha; se o app travar e deixar o arquivo para trás, a próxima execução o remove. O argumento vai por último porque aceita vários valores, evitando que algo depois dele seja interpretado como parte da lista. Não passo `--strict-mcp-config`, que descartaria os servidores registrados por você. Eles carregam lado a lado com o do Yardlet, com uma exceção: quando um conector do Yardlet está ligado ao mesmo endereço de um dos seus servidores no Claude, esse servidor é bloqueado naquele processo via `--settings`, para que o agente não receba o mesmo serviço duas vezes. Isso também vai como argumento de inicialização.

**Codex** roda como App Server, e `thread/start`, `thread/resume` e `thread/fork` aceitam um objeto `config` específico para aquela thread:

```json config in thread/start
{
  "mcp_servers": {
    "yardlet": {
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      },
      "tool_timeout_sec": 1800
    }
  }
}
```

O Codex faz merge desse objeto sobre a configuração do usuário. Testei com um servidor próprio no `config.toml` de um diretório pessoal temporário: `mcpServerStatus/list` mostrou os dois conectados. O timeout está ali porque uma chamada de navegador pode esperar uma página carregar por mais tempo do que o padrão do Codex.

**Agentes ACP** (OpenCode, Kimi Code, Grok Build, Hermes) aceitam `mcpServers` em `session/new` e `session/load`. O protocolo torna servidores stdio obrigatórios para eles. O OpenCode, em um diretório pessoal temporário, iniciou o servidor a partir desse campo e consultou a lista de ferramentas.

**Cursor Agent, Antigravity CLI, Pi e Muse Code** não têm essa opção. As interfaces pelas quais o Yardlet os executa não oferecem um campo para servidores MCP por sessão; o que eles carregam vem da própria configuração. Suas tarefas no Yardlet rodam sem essas ferramentas. Prefiro deixar essas tarefas sem as ferramentas do que gravar nas configurações dos agentes.

## O Antigravity carregou e anotou

O Antigravity quase funcionou. A CLI dele carrega `.agents/mcp_config.json` de qualquer pasta passada com `--add-dir`, então o Yardlet podia passar uma pasta própria e o servidor carregava. Depois fui olhar o que a CLI gravava em disco. Ela registra a pasta em `workspace_uris` da conversa e, quando você continua essa conversa no terminal, ela traz a pasta de volta e tenta carregar o servidor de novo. Uma conversa retomada fora do Yardlet fazia a CLI tentar iniciar o servidor do Yardlet. Reverti essa mudança no mesmo dia, antes de chegar a qualquer release.

Desde então, a pergunta que faço não é se o servidor carrega, mas o que o agente grava sobre ele. Nos três casos acima, o servidor não aparece em nenhum arquivo deles. Os transcritos guardam as chamadas que o agente fez às ferramentas, como guardam qualquer chamada de ferramenta; uma sessão retomada fora do Yardlet simplesmente deixa de ter aquelas ferramentas.

## Mantendo o token preso à própria sessão

O servidor em si faz pouca coisa. Ele pede ao app em execução a lista de ferramentas da tarefa e encaminha cada chamada por um socket local; quem controla o navegador e os conectores é o app. Cada sessão recebe um token aleatório de 256 bits no ambiente do servidor. O app só executa uma chamada quando o token e o ID da tarefa batem e o processo conectado está rodando sob o agente iniciado pelo Yardlet para aquela tarefa: o processo do Claude Code daquela tarefa, um dos Codex App Servers iniciados pelo Yardlet ou o próprio Yardlet no caso de um agente ACP. Outro processo do mesmo usuário até conseguiria ler o token do ambiente, mas não conseguiria usá-lo a partir de outro lugar. As aprovações continuam com o agente — o cartão de permissão do Claude ou a política de aprovação do Codex; o Yardlet não pergunta uma segunda vez.

## O que sobra quando você remove o app

Nada nas configurações dos agentes. Os arquivos do próprio Yardlet estão listados no README: `~/.yardlet` (tarefas, rascunhos), `~/Library/Application Support/Yardlet` (perfis do navegador), seus logs e caches e os itens do Keychain com nome Yardlet para os conectores. Se você ativou a opção de manter tarefas rodando com a tampa fechada, desative-a antes de apagar o app. O macOS mantém o item em segundo plano mesmo depois que o app é excluído.
