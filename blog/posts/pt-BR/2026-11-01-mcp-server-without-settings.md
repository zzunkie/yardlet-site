---
title: "Como entregar um servidor MCP a agentes de programação sem gravar nas configurações deles"
slug: mcp-server-without-settings
date: 2026-11-01
description: "O Yardlet passa seu servidor MCP para Codex, Claude Code e agentes ACP uma sessão por vez: por argumento de inicialização em um, por campo de requisição nos outros. Nada é gravado nas configurações deles."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que roda agentes de programação como Codex e Claude Code em uma única janela. Os agentes recebem algumas ferramentas por meio dele: um painel de navegador que podem controlar enquanto acompanho, acesso às minhas outras tarefas e os conectores em que fiz login uma única vez. Tudo isso vem de um pequeno servidor MCP embutido no pacote do app, o `yardlet-mcp`.

O jeito comum de dar um servidor MCP a um agente é registrá-lo na configuração dele: `claude mcp add` no Claude Code ou uma entrada `mcp_servers` no `config.toml` do Codex. O Yardlet não faz isso. Ele passa o servidor a cada sessão quando ela começa, usando o mecanismo que aquele agente aceita por sessão. Abaixo explico o motivo e o que cada agente suporta.

## Por que não usar o arquivo de configuração

No começo, cheguei a considerar recursos que deixariam o Yardlet mais invasivo para o agente: um hook para lidar com aprovações, métricas de desempenho enviadas a cada turno. Descartei tudo. O Yardlet roda a CLI original de cada agente, e qualquer ajuste de sessão fica restrito àquele processo, por argumento ou variável de ambiente. Eu queria manter duas garantias:

- Tudo o que o Yardlet adiciona pode ser desligado nas próprias configurações dele, sem encostar nos arquivos do agente.
- Se você fechar o Yardlet ou jogar o app no Lixo, seus agentes, logins e sessões continuam exatamente como estavam.

Um servidor gravado nas configurações do agente quebraria o segundo ponto. Toda sessão, dentro do Yardlet ou fora dele, tentaria iniciar o servidor. Com o Yardlet fechado, o agente continuaria listando as ferramentas de navegador e devolvendo erro em toda chamada. Se o app fosse desinstalado, a entrada ficaria sobrando lá, apontando para um comando que nem existe mais.

## O que cada agente aceita por sessão

**Claude Code** aceita `--mcp-config <file>`. O Yardlet grava um arquivo por sessão com o servidor e o token daquela sessão nas variáveis de ambiente:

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

Passar JSON direto como argumento também funcionaria, mas o token ficaria exposto na lista de processos. Por isso o arquivo vai para uma pasta legível só pelo usuário, dentro do diretório temporário daquela execução do Yardlet. Ele é apagado ao fechar o app; se o Yardlet travar e deixar o arquivo para trás, a próxima abertura faz a limpeza. O argumento vai por último porque aceita vários valores, assim nada depois dele acaba lido como parte da lista. Também não passo `--strict-mcp-config`, porque isso descartaria os servidores que você registrou. Eles carregam junto com o do Yardlet, com uma exceção: quando um conector do Yardlet aponta para o mesmo endereço de um dos seus servidores no Claude, esse servidor é bloqueado naquele processo via `--settings`, para o agente não ver o mesmo serviço duas vezes. Isso também entra como argumento de inicialização.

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

O Codex faz merge desse objeto sobre a configuração do usuário. Testei com um servidor próprio no `config.toml` de um diretório home temporário: `mcpServerStatus/list` mostrou os dois conectados. O timeout está ali porque uma chamada de navegador pode esperar uma página carregar por mais tempo do que o padrão do Codex.

**Agentes ACP** (OpenCode, Kimi Code, Grok Build, Hermes) aceitam `mcpServers` em `session/new` e `session/load`. O protocolo exige suporte a servidores stdio. O OpenCode, em um diretório home temporário, iniciou o servidor a partir desse campo e consultou a lista de ferramentas.

**Cursor Agent, Antigravity CLI, Pi e Muse Code** não têm essa opção. As interfaces que o Yardlet usa para rodar esses agentes não têm um campo para servidores MCP por sessão; o que eles carregam vem da configuração própria. No Yardlet, as tarefas deles rodam sem essas ferramentas. Prefiro deixá-las assim a gravar nas configurações dos agentes.

## O Antigravity carregou e anotou

O Antigravity quase funcionou. A CLI dele carrega `.agents/mcp_config.json` de qualquer pasta passada com `--add-dir`, então o Yardlet podia passar uma pasta própria e o servidor carregava. Depois fui olhar o que a CLI gravava em disco. Ela registra a pasta em `workspace_uris` da conversa e, quando você continua essa conversa no terminal, traz a pasta de volta e tenta carregar o servidor de novo. Uma conversa retomada fora do Yardlet fazia a CLI tentar iniciar o servidor do Yardlet. Reverti essa mudança no mesmo dia, antes de chegar a qualquer release.

Desde então, conferir se o servidor carrega não basta; eu olho o que o agente grava em disco sobre ele. Nos três casos acima, o servidor não aparece em nenhum arquivo deles. As transcrições guardam as chamadas que o agente fez às ferramentas, como guardam qualquer chamada de ferramenta; uma sessão retomada fora do Yardlet simplesmente deixa de ter aquelas ferramentas.

## Mantendo o token preso à própria sessão

O servidor em si faz pouca coisa. Ele pede ao app em execução a lista de ferramentas da tarefa e encaminha cada chamada por um socket local; quem controla o navegador e os conectores é o app. Cada sessão recebe um token aleatório de 256 bits no ambiente do servidor. O app só executa uma chamada quando o token e o ID da tarefa batem e o processo conectado está rodando sob o agente iniciado pelo Yardlet para aquela tarefa: o processo do Claude Code daquela tarefa, um dos Codex App Servers iniciados pelo Yardlet ou o próprio Yardlet no caso de um agente ACP. Outro processo do mesmo usuário até conseguiria ler o token do ambiente, mas não conseguiria usá-lo a partir de outro lugar. As aprovações continuam por conta do agente (o cartão de permissão do Claude ou a política de aprovação do Codex); o Yardlet não pergunta uma segunda vez.

## O que sobra quando você remove o app

Nada nas configurações dos agentes. Os arquivos do próprio Yardlet estão listados no README: `~/.yardlet` (tarefas, rascunhos), `~/Library/Application Support/Yardlet` (perfis do navegador), os logs e caches dele e os itens do Keychain com nome Yardlet para os conectores. Se você ativou a opção de manter tarefas rodando com a tampa fechada, desative antes de apagar o app. O macOS mantém o item em segundo plano mesmo depois que o app é excluído.
