---
title: "Renomeei minhas ferramentas MCP e 8 de 20 sessões retomadas concluíram que o servidor tinha caído"
slug: renamed-mcp-tools-sessions-said-disconnected
date: 2026-11-16
description: "Depois que unifiquei ferramentas MCP por conta em ferramentas únicas, 8 de 20 sessões retomadas do Claude Code relataram que o servidor estava desconectado e pararam de chamar ferramentas, mesmo com o servidor funcionando o tempo todo."
---

Às 02:30 de 8 de novembro, instalei um build novo do [Yardlet](https://github.com/zzunkie/yardlet) no meu Mac e reiniciei o app. O Yardlet é um app gratuito e de código aberto para Mac que eu desenvolvo para rodar agentes de programação como Claude Code e Codex lado a lado em uma única janela. Quando o app voltou, minhas sessões do Claude Code retomaram.

Às 03:10, escrevi em coreano para a minha sessão coordenadora (uma sessão de agente que distribui trabalho para as outras): "As sessões estão todas dizendo que desconectaram. O que está acontecendo?" Às 03:13 escrevi de novo: "É a primeira vez que as sessões dizem isso ao retomar."

Primeiro, a coordenadora achou que era só uma limpeza pós-reinício que se resolveria sozinha. Depois voltou atrás, admitiu o erro e segurou o lançamento do Yardlet 0.11.10 instantes antes da publicação até entendermos o que tinha acontecido.

## Por que os nomes das ferramentas mudaram

O Yardlet roda seu próprio servidor MCP para os agentes que inicia, com conectores como Gmail, Google Calendar e Google Drive. Até 8 de novembro, cada conta conectada ganhava sua própria cópia de cada ferramenta, com o nome da conta embutido. Eu tenho 6 contas Google ligadas ali. Multiplicar 39 funções por 6 contas gerava 234 ferramentas só para o Google, ou 45% das 517 ferramentas no total.

Esse excesso de cópias atrapalhava quando um agente buscava ferramentas. No Codex, uma busca chegava a preencher 8 posições com cópias da mesma função para contas diferentes, jogando para fora outras ferramentas de que o agente precisava.

Passamos a expor uma única ferramenta por função, com um argumento obrigatório `account` em vez de embutir a conta no nome. Com isso, 517 ferramentas viraram 322, e a lista de nomes que o Claude Code carrega em toda sessão encolheu 42%. O motivo principal foi precisão, não custo, embora listas de permissão e skills com os nomes antigos precisassem migrar. Quando a sessão coordenadora me explicou a mudança em 6 de novembro, respondi: "Ah, então o jeito novo é bem melhor."

## O que as 20 sessões retomadas realmente viram

Com o lançamento da 0.11.10 segurado, outra sessão investigou todas as 20 sessões retomadas. Em todas elas, as 322 ferramentas estavam lá, sem nenhum servidor MCP com falha ou pendente (`failedMcpServers` e `pendingMcpServers` estavam vazios). Toda sessão que de fato chamou uma ferramenta depois do aviso teve sucesso, e uma delas fez 88 chamadas.

As 195 ferramentas que tinham sumido eram exatamente os nomes antigos por conta que tinham sido unificados. Multiplicar 39 funções pelas 5 cópias por conta removidas dá 195, o mesmo que 517 menos 322.

O aviso veio da forma como o Claude Code relata ferramentas adiadas (deferred tools) que somem ao retomar uma sessão. Se essas deferred tools não aparecem mais na lista, ele as marca como "MCP server disconnected", sem checar o estado real do servidor. Quando passam de 30, ele resume a lista para `mcp__yardlet__* (195)`. Ao lado de "MCP server disconnected", a linha dá toda a impressão de que o servidor inteiro caiu.

Das 20 sessões retomadas, 8 acharam que estavam desconectadas e nem tentaram fazer uma chamada. Em vez disso, passaram a improvisar em volta de ferramentas que funcionavam normalmente.

Uma sessão coordenadora tinha um deploy aprovado para passar à sessão dona daquele trabalho. Achando que as ferramentas tinham sumido, ela mesma fez o deploy. O resultado deu certo, só mudou quem executou. Minha sessão de divulgação disse que as ferramentas do navegador tinham desaparecido e adiou uma checagem no Search Console até outra sessão avisar que tudo continuava no ar.

## Um segundo problema nos registros de conversa

Ao olhar as sessões, apareceu um segundo efeito da renomeação. O Claude Code guarda as definições das ferramentas carregadas no registro da conversa (`deferred_tools_record`) e reutiliza tudo ao retomar. Sessões que já tinham carregado uma ferramenta do Google antes da atualização continuaram com a definição antiga, sem o argumento `account`, então a primeira chamada era rejeitada. Isso aconteceu em 3 de 17 sessões.

O Yardlet não mexe nos registros de conversa dos agentes para contornar isso, porque esses arquivos pertencem ao agente. Em vez disso, quando uma chamada é rejeitada, a resposta de erro já informa os valores válidos de `account`, e o agente se corrige logo na tentativa seguinte. Essa alteração entrou no [pull request #613](https://github.com/zzunkie/yardlet/pull/613), e o Yardlet 0.11.10 saiu naquela mesma noite. As notas da versão 0.11.10 também avisam que tarefas do Claude Code retomadas de antes da atualização podem dizer uma vez que as ferramentas do Yardlet desconectaram.

Vendo os registros daquela noite, ficou claro que renomear uma ferramenta mudou também o que o cliente contava ao agente, não só o que ele podia chamar. Aquelas 8 sessões confiaram na linha de status em vez de tentar uma chamada. Já nas chamadas rejeitadas, uma mensagem de erro dizendo exatamente o que enviar bastou para o agente se recuperar sozinho.
