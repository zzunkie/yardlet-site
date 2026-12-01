---
title: "Eu converso com uma sessão, e ela toca o resto"
slug: one-session-runs-the-rest
date: 2026-11-05
description: "Andrej Karpathy escreveu que hoje só conversa com o Claude e fez três coisas manualmente. O próprio desenvolvimento do Yardlet funciona assim há semanas: uma sessão duradoura com quem eu converso, sessões filhas que ela inicia e poucos pontos em que ainda digo sim. Quase nada do que chega até mim é aprovação. A maior parte é leitura."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que executa agentes de programação como Codex e Claude Code em uma única janela.

Na semana passada Andrej Karpathy [construiu o HackerTube](https://karpathy.bearblog.dev/hacker-tube/) em uma manhã e deixou uma nota sobre como trabalha hoje: "I don't actually do anything resembling traditional engineering anymore (read/write code, run commands in a terminal, or etc.), I only talk to Claude and have it do everything." O trabalho manual naquele projeto se resumiu a três coisas: uma chave de API em uma tela do Google Cloud, um VPS e um domínio. Soou muito familiar. É assim que venho trabalhando no próprio Yardlet há algumas semanas, então pedi a uma sessão que comparasse os dois fluxos e me dissesse onde eles diferem.

## Uma sessão com quem eu converso

Costumo manter cerca de dez tarefas abertas no Yardlet ao mesmo tempo. Uma delas é uma sessão coordenadora do projeto Yardlet, ativa desde meados de outubro. Eu não entrego código a ela. Digo coisas como "a lista de e-mails deveria começar recolhida quando houver várias contas" ou "a aprovação de comandos longos no celular está sendo corrigida?", e ela inicia tarefas filhas — cada uma sendo uma sessão independente em seu próprio worktree —, revisa o que elas devolvem, faz merge dos pull requests na `main`, gera um build assinado e deixa a atualização pronta nos meus Macs.

Dois números dos meus próprios logs mostram o quanto da minha conversa passa por essa única sessão. Entre 16 e 31 de outubro enviei 128 mensagens do celular para tarefas no Mac. 45 delas, 35%, foram para a sessão coordenadora; a segunda tarefa mais ativa recebeu 13. Nessas duas semanas respondi zero pedidos de aprovação e zero perguntas pelo celular.

A noite passada é uma boa amostra de um dia comum. Entre meu "instalei a atualização" e "arquive as concluídas", a sessão coordenadora integrou um lote de pull requests, compilou e preparou um build assinado e encaminhou dois defeitos relatados por tarefas filhas para novas tarefas filhas. O que voltou para mim naquele dia foi: colar a chave SSH deste Mac em um PC Windows, conferir se uma notificação realmente apareceu na tela, aprovar um e-mail de teste e instalar o build. A lista do Karpathy tinha uma chave de API, um servidor e um domínio. As duas listas se resumem a coisas que exigem minhas próprias mãos ou minhas próprias contas, feitas enquanto o agente trabalha.

## Onde os dois fluxos diferem

**Uma sessão que dura semanas.** O HackerTube levou cerca de duas horas. Minha sessão coordenadora carrega o projeto desde meados de outubro, e o que sustenta essa continuidade é um arquivo de handoff ao lado do código, não a memória da sessão: uma seção datada por dia com o que entrou na `main`, qual build está preparado em qual Mac, o que aguarda o CI e o que aguarda por mim. Um reinício ou uma compactação retoma a partir desse arquivo. Manter a sessão viva por tanto tempo consiste basicamente em manter esse arquivo em dia.

**Os executores são sessões independentes.** Karpathy fez o Claude distribuir chamadas ao Sonnet pelos comentários do Hacker News com o recurso Workflow do Claude Code, que executa os workers por dentro da sessão que os lançou. Minhas tarefas filhas são sessões completas, com worktree próprio e histórico próprio. Elas aparecem na barra lateral ao lado de todas as outras, e posso abrir qualquer uma para conversar diretamente sem passar pela coordenadora. Isso facilita intervir, e também explica de onde vem a leitura extra.

**Mantive alguns pontos onde eu digo sim.** Ele passou o IP do servidor para o Claude e deixou que fizesse deploy, o que funciona bem em um site pessoal sem contas e sem risco de quebrar nada para terceiros. Eu deixo a sessão coordenadora fazer merge e build por conta própria, mas deploy em produção, release público, qualquer coisa que outras pessoas vão ver e exclusão de dados ainda esperam um sim explícito meu, porque um erro ali atinge quem usa o app ou trabalha comigo. Em 28 de outubro um agente perguntou se uma frase deveria entrar no site e no README. Respondi com uma reflexão curta de uma linha que na verdade era uma pergunta; ele leu como um sim, publicou o site e fez merge da mudança no README. Desde então, um agente só age diante de um sim claro ou de uma instrução inequívoca.

## Até onde soltar a mão

Ao ler a nota dele, a pergunta que realmente me fiz foi se eu deveria soltar ainda mais o controle. Então pedi a uma sessão que contasse o que ainda caía no meu colo.

Não eram aprovações. Eu não havia aprovado nada pelo celular em duas semanas, e naquela manhã nenhuma tarefa aguardava um sim meu. Era leitura. Eu tinha onze tarefas não lidas na barra lateral, e sete delas eram tarefas filhas. Uma tarefa filha reporta seu resultado à sessão que a iniciou antes de terminar, então, quando eu abria a tarefa filha, o resultado já tinha chegado à coordenadora e voltado para mim no relatório dela. Eu estava lendo o mesmo resultado duas vezes.

A causa está na forma como o Yardlet marca algo como lido: o indicador de não lido só desaparece quando uma janela exibe a tarefa, e uma sessão ler o resultado de outra por meio de uma ferramenta não limpa esse indicador. Limpar o marcador quando a coordenadora lê uma filha resolveria minha barra lateral. Decidi não fazer isso. Mudaria o que todo usuário do Yardlet vê sem deixar sinal, e quem prefere ler resultados de tarefas filhas diretamente acabaria perdendo avisos. Isso combina com o meu jeito de trabalhar, mas outras pessoas podem não gostar, então fica fora do app.

A solução foi para o meu próprio arquivo de instruções: a sessão que iniciou uma tarefa filha a arquiva assim que o trabalho foi integrado e nada ali depende de mim, informando no relatório o que arquivou. As tarefas filhas continuam no arquivo morto caso eu queira consultá-las, e tarefas concluídas deixam de ocupar minha lista de não lidas.

O que sobra é bem próximo do que Karpathy descreveu: uma sessão com quem converso, uma lista curta de ações que só eu posso fazer entre um trabalho e outro e um sim meu nos pontos em que um erro atingiria outras pessoas. O Yardlet é a janela onde essas sessões vivem, e a sessão coordenadora comanda as demais usando exatamente as mesmas ferramentas de tarefa que qualquer agente recebe no Yardlet.
