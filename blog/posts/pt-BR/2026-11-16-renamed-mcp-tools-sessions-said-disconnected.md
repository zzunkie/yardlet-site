---
title: "Renomeei minhas ferramentas MCP e 8 de 20 sessões retomadas concluíram que o servidor tinha caído"
slug: renamed-mcp-tools-sessions-said-disconnected
date: 2026-11-16
description: "Depois que unifiquei ferramentas MCP por conta em ferramentas únicas, 8 de 20 sessões retomadas do Claude Code relataram que o servidor estava desconectado e pararam de chamar ferramentas, mesmo com o servidor funcionando o tempo todo."
---

Às 02:30 de 8 de novembro, instalei um build novo do [Yardlet](https://github.com/zzunkie/yardlet) no meu Mac e reiniciei o app. O Yardlet é um app gratuito e de código aberto para Mac que eu desenvolvo para rodar agentes de programação como Claude Code e Codex lado a lado em uma única janela. Depois do reinício, minhas sessões do Claude Code foram retomadas.

Às 03:10, escrevi em coreano para a minha sessão coordenadora (uma sessão de agente que distribui trabalho para as outras sessões): "As sessões estão todas dizendo que desconectaram. O que está acontecendo?" Às 03:13 escrevi de novo: "É a primeira vez que as sessões dizem isso ao retomar."

A coordenadora primeiro chamou de limpeza pós-reinício que se recuperaria sozinha. Depois voltou atrás, disse que estava errada e segurou o lançamento do Yardlet 0.11.10 instantes antes da publicação até entendermos a causa.

## Por que os nomes das ferramentas mudaram

O Yardlet executa seu próprio servidor MCP para os agentes que inicia, com conectores como Gmail, Google Calendar e Google Drive. Até 8 de novembro, cada conta de conector recebia sua própria cópia de cada ferramenta, com a conta embutida no nome. Eu tenho 6 contas Google conectadas. Ter 39 funções multiplicadas por 6 contas gerava 234 ferramentas só para o Google, o que representava 45% das 517 ferramentas no total.

Todas essas cópias atrapalhavam quando um agente pesquisava ferramentas. Em uma busca de ferramentas no Codex, 8 posições vinham ocupadas por cópias por conta da mesma função, empurrando para fora outras ferramentas de que o agente precisava.

A mudança foi expor uma única ferramenta por função, com um argumento obrigatório `account` em vez de colocar a conta no nome. Com isso, 517 ferramentas viraram 322, e a lista de nomes de ferramentas que o Claude Code carrega em toda sessão ficou 42% menor. O motivo principal foi precisão, não custo, embora listas de permissão e skills que citavam os nomes antigos precisassem migrar para os novos. Quando minha sessão coordenadora explicou a mudança em 6 de novembro, respondi: "Ah, então o jeito novo é bem melhor."

## O que as 20 sessões retomadas realmente viram

Com o lançamento da 0.11.10 segurado, uma sessão investigadora separada percorreu todas as 20 sessões retomadas. Em todas elas, as 322 ferramentas estavam lá, e não havia servidores MCP com falha ou pendentes (`failedMcpServers` e `pendingMcpServers` estavam vazios). Toda sessão que de fato chamou uma ferramenta depois do aviso teve sucesso, e uma delas fez 88 chamadas.

As ferramentas que haviam sumido eram 195, exatamente os nomes antigos por conta que tinham sido unificados. Multiplicar 39 funções pelas 5 cópias por conta removidas dá 195, o mesmo que 517 menos 322.

O aviso de desconexão veio de como o Claude Code descreve ferramentas adiadas (deferred tools) ausentes ao retomar uma sessão. Quando as deferred tools de uma sessão retomada não aparecem mais na lista de ferramentas, o Claude Code as descreve como ferramentas cujo "MCP server disconnected", independentemente do estado real do servidor. Quando há mais de 30 delas, ele encurta a lista para `mcp__yardlet__* (195)`. Ao lado de "MCP server disconnected", essa linha parece dizer que o servidor inteiro caiu.

Das 20 sessões retomadas, 8 afirmaram estar desconectadas e nem tentaram fazer uma chamada. Em vez disso, passaram a contornar ferramentas que estavam funcionando normalmente.

Uma sessão coordenadora tinha um deploy aprovado para repassar à sessão dona daquele trabalho. Acreditando que as ferramentas tinham sumido, executou o deploy ela mesma. O resultado deu certo, mudou apenas quem executou. Minha sessão de divulgação disse que as ferramentas do navegador tinham desaparecido e adiou uma verificação no Search Console, até outra sessão avisar que as ferramentas continuavam funcionando.

## Um segundo problema nos registros de conversa

Examinar as sessões revelou também um segundo efeito da renomeação. O Claude Code salva as definições de ferramentas que uma sessão carregou no registro da conversa (`deferred_tools_record`) e as reutiliza ao retomar. Sessões que já tinham carregado uma ferramenta do Google antes da atualização ainda mantinham a definição antiga sem o argumento `account`, então sua primeira chamada era rejeitada. Isso aconteceu em 3 de 17 sessões.

O Yardlet não edita os registros de conversa dos agentes para contornar isso, porque esses registros pertencem ao agente. Em vez disso, uma chamada rejeitada agora informa os valores válidos de `account` na resposta de erro, permitindo que a chamada seguinte se recupere em um único passo. Essa alteração entrou no [pull request #613](https://github.com/zzunkie/yardlet/pull/613), e o Yardlet 0.11.10 foi publicado naquela mesma noite. As notas da versão 0.11.10 também avisam que tarefas do Claude Code continuadas de antes da atualização podem relatar uma vez que as ferramentas do Yardlet desconectaram.

Olhando para os registros daquela noite, renomear uma ferramenta mudou o que o cliente dizia ao agente, não só o que o agente podia chamar. Aquelas 8 sessões confiaram na linha de status em vez de tentar uma chamada, enquanto nas chamadas rejeitadas uma mensagem de erro explicando o que enviar permitiu ao agente se recuperar sozinho.
