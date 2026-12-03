---
title: "Memória e CPU de oito apps para agentes de programação em um mesmo Mac"
slug: agent-apps-memory-cpu
date: 2026-11-11
kind: "Medição"
description: "Em 9 e 10 de novembro, medi o Yardlet 0.11.10 e outros sete apps para agentes de programação em um mesmo MacBook Pro: em repouso na primeira abertura, com dez tarefas em streaming, com vinte abas no navegador e em uma sessão de uma hora. Aqui estão os números, onde o Yardlet perde, o que a tabela não mostra e os dados brutos."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que roda agentes de programação como Codex e Claude Code em uma única janela.

Comecei esse projeto porque os apps de agentes que eu usava viviam pesando no meu Mac. Bastava abrir poucos agentes ao mesmo tempo para os apps em Electron tomarem cada vez mais memória, então resolvi escrever um app nativo. Só que isso era impressão, não medição. Nos dias 9 e 10 de novembro, medi o Yardlet junto com os apps que as pessoas realmente usam para isso, no mesmo Mac e do mesmo jeito. Este post registra esses dois dias. Todos esses apps recebem atualizações frequentes, então leia isto como um retrato daquela data, não como um ranking definitivo.

## O que medi

Oito apps, cada um na versão pública mais recente em 9 de novembro (no caso do T3 Code, a mais recente que não fosse nightly), com cada download verificado pelo SHA-256 publicado e pela notarização da Apple: Yardlet 0.11.10, Herdr 0.1.14 (com seu servidor herdr-core 0.1.19), Conductor 0.93.0, cmux 0.65.2, Superset 2.0.6, T3 Code 0.1.7, Paseo 0.15.3 e Orca 1.4.254. O Yardlet 0.11.11 saiu depois desses testes e não está na tabela. Os apps do Codex e do Claude também ficaram de fora: os dois param na tela de login, e este teste não usou nenhuma conta.

Tudo rodou em um único MacBook Pro (M1 Pro, 16 GB) com macOS 15.6.1 e o Docker Desktop ativo, como costuma ficar nessa máquina. Cada app abriu em uma pasta home nova e vazia, sem configurações salvas e sem login. Os comandos `claude` e `codex` eram simuladores: scripts curtos que respondem no formato das CLIs reais sem chamar nenhum modelo. Assim nada saía da máquina, e cada app recebia o mesmo tipo de saída em streaming no mesmo ritmo, cerca de 30 fragmentos por segundo.

Memória é a soma de `phys_footprint` (o valor que o Monitor de Atividade mostra como Memória) de todo processo que o macOS atribui ao app: seus próprios processos, renderizadores web, helpers de GPU, serviços WebKit do sistema usados por suas web views e os shells e servidores que ele inicia. O Herdr roda seus agentes em um servidor separado, o herdr-core, que o macOS não conta dentro do app, então somei esse valor ao Herdr. As CLIs simuladas ficaram fora de todos os totais. CPU é a média durante a amostragem, coletada uma vez por segundo; 100% equivale a um núcleo inteiro.

## Em repouso, na primeira abertura

Cada app foi aberto pela primeira vez, ficou parado por 60 segundos e depois foi medido por 120 segundos. Foram três rodadas em ordem alternada; a tabela abaixo mostra a mediana.

| App | Memória | CPU | Primeira tela |
|---|---:|---:|---|
| Yardlet 0.11.10 | 53 MiB | 0.5% | Tela inicial |
| Herdr 0.1.14 | 77 MiB | 0.9% | Janela principal, sem login |
| Conductor 0.93.0 | 153 MiB | 6.0% | Janela vazia antes do cadastro |
| cmux 0.65.2 | 193 MiB | 28.9% | Vídeo de boas-vindas |
| Superset 2.0.6 | 259 MiB | 0.2% | Tela de login |
| T3 Code 0.1.7 | 532 MiB | 1.2% | Onboarding |
| Paseo 0.15.3 | 537 MiB | 6.1% | Configuração inicial |
| Orca 1.4.254 | 675 MiB | 17.2% | Onboarding |

Esse é o custo da primeira tela de cada app, o que um usuário novo vê, não o de um app logado com projetos reais. Conductor e Superset exigem login para avançar. O cmux toca um vídeo de boas-vindas na primeira abertura; na segunda abertura, sem o vídeo, usou 168 MiB e 2.9%.

## Sob carga

Os testes sob carga exigem uma interface de chat que aceite o agente simulado sem login, então só três apps entraram: Yardlet, T3 Code e Paseo. Cliques e digitação foram automatizados do mesmo jeito em todos eles, com o mesmo tamanho de janela e uma rodada por teste.

- **Dez tarefas em streaming:** dez tarefas, cada uma começando com um histórico longo, recebem streaming ao mesmo tempo por cerca de seis minutos e meio; cinco minutos entram na medição.
- **Alternando tarefas longas:** com esse histórico carregado, o teste abre a próxima tarefa a cada 10 segundos e rola para cima e para baixo, durante cinco minutos.
- **Vinte abas no navegador:** vinte páginas públicas reais (repositórios, pull requests e issues no GitHub; documentação de Apple, Python, MDN, React, Tailwind, Next.js, Kubernetes e TypeScript; dois artigos da Wikipédia, Stack Overflow, Hacker News, Reddit e as páginas da Vercel, Figma e MacBook Pro) abertas no navegador embutido do app; um minuto para estabilizar e depois dois minutos de medição.
- **Sessão de uma hora:** no mesmo estado, com as vinte abas abertas, três tarefas recebem um novo turno de streaming de dois minutos a cada 5 minutos, o navegador muda para a próxima aba a cada 30 segundos e, no intervalo, a próxima tarefa abre e rola a cada 10 segundos.

| Cenário | Yardlet 0.11.10 | T3 Code 0.1.7 | Paseo 0.15.3 |
|---|---:|---:|---:|
| Dez tarefas em streaming | 214 MiB · 45% | 867 MiB · 47% | 987 MiB · 67% |
| Alternando tarefas longas | 275 MiB · 7% | 774 MiB · 8% | 845 MiB · 10% |
| Vinte abas no navegador | 2,474 MiB · 1.6% | sem navegador | 4,227 MiB · 90% |
| Uma hora, memória início → fim | 1,793 → 1,847 MiB | 798 → 908 MiB | 4,361 → 4,362 MiB |
| Uma hora, CPU | 16% | 16% | 100% |

A memória nas três primeiras linhas é a mediana da amostra. As linhas de uma hora mostram a memória do primeiro e do último minuto e a CPU média. O Yardlet rodou por duas horas; a primeira hora está na tabela, e ele terminou a segunda hora em 1,904 MiB. O Yardlet usou um processo nos dois primeiros testes e 27 no de navegador; o Paseo chegou a 56 ali.

O T3 Code não tem navegador embutido, então sua sessão de uma hora rodou sem abas, enquanto as do Yardlet e do Paseo mantiveram vinte abertas. A memória menor dele ali não serve de comparação direta com o Yardlet; a comparação com navegador é entre Yardlet e Paseo. O T3 Code também rodou o simulador do Claude Code, porque o fluxo do Codex pede login no ChatGPT; Yardlet e Paseo rodaram o do Codex.

## Onde o Yardlet se sai pior

- Em repouso, a tela de login do Superset usou menos CPU que o Yardlet: 0.16% contra 0.48%.
- O Yardlet é o único desses apps que inicia uma CLI de agente logo ao abrir (um app-server do Codex para ler a conta). Aqui era o simulador e ficou fora do total. O processo real soma sua própria memória.
- Vinte abas custaram 2.5 GB ao Yardlet, quase tudo nos renderizadores web do navegador. É menos que os 4.2 GB do Paseo para as mesmas páginas, mas é o maior número do Yardlet neste post. Não rodei a sessão de uma hora do Yardlet sem abas, então a tabela não diz quanto ele consome em uma hora se você nunca abrir o navegador.
- Na sessão de duas horas, a thread principal do Yardlet ficou ocupada por um quarto de segundo ou mais 264 vezes (122 na primeira hora). A mediana foi de 0.28 segundos e a maior pausa, 0.44 segundos. O próprio Yardlet registra essas pausas; os outros apps não, então não deu para comparar.

## O que isso não mostra

As CLIs dos agentes eram simuladores. Não medi modelos reais, saídas reais de agentes nem apps logados, e qualquer CLI real tem seu próprio custo de memória, independente do app. Também não medi tempo de abertura nem sensação de fluidez.

Tudo rodou em um único Mac. A VM do Docker Desktop já ocupava cerca de 4.8 GB, então sobrava pouca memória livre, principalmente nos testes sob carga, e o uso de CPU pode ter ficado mais alto do que em uma máquina com mais folga. Cada teste sob carga rodou uma vez.

Desta vez, medi Herdr, cmux e Orca só em repouso. Eles rodam agentes dentro de um terminal, o que pede uma comparação separada de uma interface de chat, e não tive tempo de fazer essa parte. Conductor e Superset exigem login antes de mostrar qualquer outra tela.

## Conferindo por conta própria

Tudo o que sustenta as tabelas está publicado junto com este post:

- [runs.csv](/blog/assets/agent-apps-memory-cpu/runs.csv): cada rodada, com memória mediana e máxima, CPU média e no percentil 95, contagem de processos e load average. Inclui as segundas aberturas, uma nova medição do Yardlet ao lado do Herdr mais tarde naquela noite e duas rodadas descartadas. Essas duas pararam no alerta "Keychain Not Found" do macOS, que aparece com uma pasta home vazia e nunca surge para quem tem um chaveiro de login, então repeti a medição desses apps.
- [fake-codex.py](/blog/assets/agent-apps-memory-cpu/fake-codex.py) e [fake-claude.py](/blog/assets/agent-apps-memory-cpu/fake-claude.py): os simuladores usados nos testes. Eles derivam dos scripts em [scripts/perf-bench](https://github.com/zzunkie/yardlet/tree/main/scripts/perf-bench) no repositório do Yardlet, com algumas respostas extras que os apps pedem.
- [sample-group.swift](/blog/assets/agent-apps-memory-cpu/sample-group.swift): o coletor. Uma vez por segundo ele lê `phys_footprint` e tempo de CPU com `proc_pid_rusage` de cada processo sob o bundle do app ou atribuído a ele pelo macOS.
- [A tabela em uma única imagem](/blog/assets/agent-apps-memory-cpu/table.png).

Para repetir as medições em repouso no seu Mac, baixe cada versão e valide o SHA-256 e a notarização, abra o app com `HOME` e `CFFIXED_USER_HOME` apontando para uma pasta vazia e os simuladores no início do `PATH`, cancele o alerta do Keychain se ele aparecer, espere 60 segundos e rode o coletor por 120.

Se eu repetir esse teste no futuro, ele vai sair em um post novo e datado, em vez de editar este.
