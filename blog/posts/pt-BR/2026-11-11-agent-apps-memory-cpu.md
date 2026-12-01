---
title: "Memória e CPU de oito apps para agentes de programação em um mesmo Mac"
slug: agent-apps-memory-cpu
date: 2026-11-11
kind: "Medição"
description: "Em 9 e 10 de novembro medi o Yardlet 0.11.10 e outros sete apps para agentes de programação em um único MacBook Pro: em repouso na primeira abertura, com dez tarefas transmitindo, com vinte abas no navegador e ao longo de uma hora. Aqui estão os números, onde o Yardlet se sai pior, o que a tabela deixa de fora e os dados brutos."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que executa agentes de programação como Codex e Claude Code em uma única janela.

Comecei esse projeto porque os apps de agentes que eu usava viviam consumindo meu Mac. Com poucos agentes abertos ao mesmo tempo, os apps em Electron tomavam cada vez mais memória, então escrevi um app nativo. Isso era uma sensação, não uma medição. Nos dias 9 e 10 de novembro medi o Yardlet frente aos apps que as pessoas realmente usam para isso, no mesmo Mac e da mesma maneira. Este post registra esses dois dias. Todos esses apps recebem atualizações frequentes, portanto leia isto como um retrato datado, não como um ranking definitivo.

## O que medi

Oito apps, cada um na versão pública mais recente em 9 de novembro (no caso do T3 Code, a mais recente que não fosse nightly), com cada download verificado pelo SHA-256 publicado e pela notarização da Apple: Yardlet 0.11.10, Herdr 0.1.14 (com seu servidor herdr-core 0.1.19), Conductor 0.93.0, cmux 0.65.2, Superset 2.0.6, T3 Code 0.1.7, Paseo 0.15.3 e Orca 1.4.254. O Yardlet 0.11.11 saiu depois dessas execuções e não está na tabela. O app do Codex e o app do Claude também não estão: ambos param em uma tela de login, e este teste não usou nenhuma conta.

Tudo rodou em um único MacBook Pro (M1 Pro, 16 GB) com macOS 15.6.1 e o Docker Desktop ativo, como costuma ficar nessa máquina. Cada app iniciou em uma pasta pessoal nova e vazia, sem configurações salvas e sem login. Os comandos `claude` e `codex` eram simuladores: scripts curtos que respondem no formato das CLIs reais mas não chamam nenhum modelo, garantindo que nada saísse da máquina e que cada app recebesse o mesmo tipo de saída em streaming no mesmo ritmo, cerca de 30 fragmentos por segundo.

Memória é a soma de `phys_footprint` — o valor que o Monitor de Atividade mostra como Memória — para todo processo que o macOS atribui ao app: seus próprios processos, renderizadores web, helpers de GPU, serviços WebKit do sistema usados por suas web views e os shells e servidores que ele inicia. O Herdr executa seus agentes por um servidor separado, o herdr-core, que o macOS não contabiliza sob o app, então somei-o ao Herdr. As CLIs simuladas ficaram de fora de todos os totais. CPU é a média durante a amostragem, coletada uma vez por segundo; 100% equivale a um núcleo inteiro.

## Em repouso, na primeira abertura

Cada app foi aberto pela primeira vez, deixado parado por 60 segundos e então medido por 120 segundos. Três execuções em ordem alternada; a execução mediana aparece abaixo.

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

Esse é o custo da primeira tela de cada app, o que um usuário novo vê, não o de um app autenticado com projetos reais. Conductor e Superset exigem uma conta para ir adiante. O cmux reproduz um vídeo de boas-vindas na primeira abertura; em uma segunda abertura, sem o vídeo, o cmux usou 168 MiB e 2.9%.

## Sob carga

Os cenários de carga exigem uma interface de chat que aceite o agente simulado sem login, então apenas três apps os executaram: Yardlet, T3 Code e Paseo. Os cliques e a digitação foram automatizados da mesma forma para cada app, com o mesmo tamanho de janela. Uma execução por cenário.

- **Dez tarefas transmitindo:** dez tarefas, cada uma começando com um histórico longo, transmitem ao mesmo tempo por cerca de seis minutos e meio; cinco minutos medidos.
- **Alternando tarefas longas:** com esse histórico carregado, a próxima tarefa é aberta a cada 10 segundos com rolagem para cima e para baixo, por cinco minutos.
- **Vinte abas no navegador:** vinte páginas públicas reais (repositórios, pull requests e issues no GitHub; documentação de Apple, Python, MDN, React, Tailwind, Next.js, Kubernetes e TypeScript; dois artigos da Wikipédia, Stack Overflow, Hacker News, Reddit e as páginas da Vercel, Figma e MacBook Pro) no navegador integrado do app; um minuto para estabilizar e depois dois minutos medidos.
- **Sessão de uma hora:** nesse mesmo estado, com as vinte abas abertas, três tarefas recebem um novo turno de streaming de dois minutos a cada 5 minutos, o navegador muda para a próxima aba a cada 30 segundos e, no intervalo, a próxima tarefa abre e rola a cada 10 segundos.

| Cenário | Yardlet 0.11.10 | T3 Code 0.1.7 | Paseo 0.15.3 |
|---|---:|---:|---:|
| Dez tarefas transmitindo | 214 MiB · 45% | 867 MiB · 47% | 987 MiB · 67% |
| Alternando tarefas longas | 275 MiB · 7% | 774 MiB · 8% | 845 MiB · 10% |
| Vinte abas no navegador | 2,474 MiB · 1.6% | sem navegador | 4,227 MiB · 90% |
| Uma hora, memória início → fim | 1,793 → 1,847 MiB | 798 → 908 MiB | 4,361 → 4,362 MiB |
| Uma hora, CPU | 16% | 16% | 100% |

A memória nas três primeiras linhas é a mediana da amostra. As linhas de uma hora mostram a memória do primeiro e do último minuto e a CPU média. O Yardlet rodou por duas horas; a primeira hora está na tabela, e ele terminou a segunda hora em 1,904 MiB. O Yardlet contou um processo nos dois primeiros cenários e 27 no cenário de navegador; o Paseo contou 56 ali.

O T3 Code não tem navegador integrado, portanto sua sessão de uma hora rodou sem abas, enquanto as do Yardlet e do Paseo carregavam vinte. A memória menor dele ali não é uma comparação direta com o Yardlet; a comparação com navegador é entre Yardlet e Paseo. O T3 Code também rodou o simulador do Claude Code, porque seu fluxo do Codex pede login no ChatGPT; Yardlet e Paseo rodaram o do Codex.

## Onde o Yardlet se sai pior

- Em repouso, a tela de login do Superset usou menos CPU que o Yardlet: 0.16% contra 0.48%.
- O Yardlet é o único desses apps que inicia uma CLI de agente ao abrir — um app-server do Codex que lê a conta. Aqui era o simulador e ficou fora do total. O processo real adiciona memória própria.
- Vinte abas custaram 2.5 GB ao Yardlet, quase tudo nos renderizadores web do navegador. É menos do que os 4.2 GB do Paseo para as mesmas páginas, mas é o maior número do Yardlet neste post. Não rodei a sessão de uma hora do Yardlet sem abas, então a tabela não diz quanto ele consome em uma hora se você nunca abrir o navegador.
- Na sessão de duas horas, a thread principal do Yardlet ficou ocupada por um quarto de segundo ou mais 264 vezes, sendo 122 na primeira hora. A mediana foi de 0.28 segundos e a maior pausa, 0.44 segundos. O próprio Yardlet registra essas pausas; os outros apps não, então não pude compará-los.

## O que isso não mostra

As CLIs dos agentes eram simuladores. Modelos reais, saídas reais de agentes e apps autenticados não foram medidos, e uma CLI real de agente tem custo próprio de memória em qualquer app. Tempo de abertura e percepção de fluidez também não foram medidos.

Foi um único Mac. A VM do Docker Desktop ocupava cerca de 4.8 GB nele, então a memória livre era baixa, sobretudo nos cenários de carga, e o uso de CPU pode parecer mais alto do que em um Mac com mais folga. Cada cenário de carga rodou uma vez.

Herdr, cmux e Orca foram medidos apenas em repouso desta vez. Eles exibem agentes em um terminal, o que pede uma comparação separada de uma interface de chat, e fiquei sem tempo para fazê-la. Conductor e Superset exigem conta antes de exibir qualquer outra coisa.

## Conferindo por conta própria

Tudo o que sustenta as tabelas está publicado junto deste post:

- [runs.csv](/blog/assets/agent-apps-memory-cpu/runs.csv): cada execução, com memória mediana e máxima, CPU média e no percentil 95, contagem de processos e load average. Inclui as segundas aberturas, uma nova medição do Yardlet ao lado do Herdr mais tarde naquela noite e duas execuções que excluí. Essas duas pararam em um diálogo "Keychain Not Found" do macOS que surge com uma pasta pessoal vazia e nunca aparece para quem tem um chaveiro de login, então repeti a medição desses apps.
- [fake-codex.py](/blog/assets/agent-apps-memory-cpu/fake-codex.py) e [fake-claude.py](/blog/assets/agent-apps-memory-cpu/fake-claude.py): os simuladores exatamente como usados. Eles derivam dos scripts em [scripts/perf-bench](https://github.com/zzunkie/yardlet/tree/main/scripts/perf-bench) no repositório do Yardlet, com algumas respostas extras que os apps solicitam.
- [sample-group.swift](/blog/assets/agent-apps-memory-cpu/sample-group.swift): o coletor. Uma vez por segundo ele lê `phys_footprint` e tempo de CPU com `proc_pid_rusage` para cada processo sob o bundle do app ou atribuído a ele pelo macOS.
- [A tabela em uma única imagem](/blog/assets/agent-apps-memory-cpu/table.png).

Para repetir as medições em repouso no seu Mac, baixe cada versão e valide o SHA-256 e a notarização, inicie o app com `HOME` e `CFFIXED_USER_HOME` apontando para uma pasta vazia e os simuladores no início do `PATH`, cancele o diálogo do Keychain se ele aparecer, aguarde 60 segundos e rode o coletor por 120.

Se eu repetir esse teste no futuro, ele vai sair em um post novo e datado, não como edição deste.
