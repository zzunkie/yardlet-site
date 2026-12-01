---
title: "Quanto custa mover uma tarefa do Claude Code para outra conta"
slug: moving-a-task-costs-its-cache
date: 2026-11-05
description: "Uma tarefa que muda para outra conta deixa o cache de prompt para trás, e a próxima requisição grava a conversa inteira novamente. Medi isso em 381,700 requisições dos meus próprios transcritos, e agora o Yardlet só move uma tarefa quando isso não custa nada ou quando um limite já a bloqueou."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que executa agentes de programação como Codex e Claude Code em uma única janela.

No [post anterior](https://yardlet.app/blog/accounts-with-room-left.html) escrevi que o Yardlet inicia cada nova tarefa na conta com folga. Não cheguei a comentar o que isso significava para uma execução agendada que continua uma tarefa existente do Claude Code: se a conta da tarefa estivesse quase esgotada, com 10% ou menos sobrando em uma janela, a execução movia a tarefa para outra conta antes de continuar. A tarefa mantém a conversa de qualquer forma, porque as pastas de conta do Yardlet compartilham o histórico do Claude Code. Eu tinha assumido que essa troca era gratuita. Não é, e eu queria saber exatamente quanto custava antes de manter a regra.

## O cache fica para trás

O Claude Code envia suas requisições com cache de prompt. Nos meus transcritos, a conversa principal vem usando cache com validade de uma hora desde meados de outubro, enquanto subagentes usam a validade de cinco minutos. O cache pertence ao workspace que o gravou, então uma conta não consegue ler o que outra conta colocou em cache. Quando uma tarefa muda de conta, sua primeira requisição na conta nova grava toda a conversa no cache novamente.

No Opus 5.5, entrada custa $4 por milhão de tokens, uma gravação de cache de uma hora custa o dobro disso, e uma leitura de cache custa um vigésimo, $0.20. Os mesmos tokens custam cerca de quarenta vezes mais para gravar do que para ler. Uma parte sobrevive à mudança: o Claude Code marca o primeiro bloco do seu system prompt com escopo global de cache, e esse bloco continua sendo lido do cache na conta nova. Nas trocas que analisei, ele tinha entre 26,000 e 41,000 tokens; uso 30,000 nas contas abaixo. Todo o restante é gravado novamente.

Assim, mover uma tarefa uma vez custa cerca de `(context - 30,000) × $7.80 por milhão de tokens`:

- 100,000 tokens de contexto: cerca de $0.55
- 300,000: cerca de $2.10
- 500,000: cerca de $3.70
- 900,000: cerca de $6.80

Nas tarefas que analisei, essa única requisição custa quase o mesmo que cerca de trinta requisições comuns da tarefa.

## O que 381,700 requisições mostraram

O Claude Code salva cada conversa em JSONL dentro de `~/.claude/projects`, e cada linha do assistente traz `message.usage` com tokens de entrada, gravações de cache por duração, leituras de cache e saída. Desde o início de outubro a maioria das linhas também inclui `cache_miss_reason`, o motivo informado pela API para a requisição não ter lido o cache. `previous_message_not_found` dentro da janela de uma hora é o sinal que interpretei como mudança de conta. Li todos os arquivos de conversa modificados desde 1º de outubro: 3,472 arquivos e 381,700 requisições após remover duplicatas. Nenhum turno de modelo, nenhum login tocado.

Uma perda de cache, conforme contabilizei, apenas em conversas principais: a requisição anterior tinha pelo menos 30,000 tokens de contexto, a atual leu menos da metade disso, o modelo era o mesmo e o contexto não encolheu. Os tokens perdidos correspondem ao menor valor entre o que esta requisição gravou e o que a anterior tinha em cache, e o custo extra é esse total multiplicado pelo preço de gravação menos o preço de leitura.

- Mudanças entre contas: 44 ocorrências, $164 em custo equivalente de API, 0.4% dos $41,099 somados nessas cinco semanas.
- Caches que simplesmente expiraram porque a tarefa ficou ociosa por mais de uma hora: $5,632, 13.7%.
- Reiniciar a CLI na mesma conta preserva o cache. De 460 reinicializações dentro de uma hora após a requisição anterior, 374 leram o cache como se nada tivesse acontecido; 18 foram trocas de conta e 67 perderam o cache porque o system prompt, as mensagens ou as ferramentas mudaram.

O próprio Yardlet havia registrado apenas seis trocas, feitas por execuções agendadas, e três delas eram tarefas paradas havia cinco a nove horas, então o cache já tinha expirado antes da troca. As outras 41 encontrei pelos diagnósticos. Uma das registradas era justamente o caso que me preocupava: em 2 de novembro às 23h25 uma execução agendada retomou uma tarefa 2.4 minutos após sua última requisição, moveu-a de conta e a requisição seguinte gravou 390,000 tokens, $3.02, 33 vezes o custo normal daquela tarefa.

Das 15 trocas feitas após bater em um limite, 8 tinham o reset previsto em 15 a 50 minutos. Esperar teria mantido o cache vivo. As outras 7 enfrentavam um reset dali a horas ou um limite semanal. A nova conta ainda pagou a gravação, mas esperar na conta antiga teria deixado a hora passar e o cache expirar, então a troca não desperdiçou nada que esperar teria preservado.

A compactação automática do Claude Code rodou 167 vezes nessas semanas, reduzindo uma mediana de 970,000 tokens de contexto para 90,000, e a primeira requisição depois dela grava o cache do zero em qualquer conta. Uma tarefa recém-compactada poderia mudar de conta sem custo extra, embora o Yardlet ainda não aproveite isso: a compactação acontece no meio de um turno, e uma troca nunca interrompe um turno. O que não ajuda é esperar o turno acabar: o relógio do cache conta a partir da última requisição, não do fim do turno.

## O que o Yardlet faz agora

Configurações › Contas tem a opção "Mover tarefas para uma conta com folga", ativada por padrão, que só move uma tarefa do Claude Code quando a troca não custa nada ou quando a tarefa não pode continuar onde está:

- Uma tarefa ociosa em uma conta quase esgotada é movida depois que seu cache expira, uma hora após sua última requisição, sem iniciar a CLI.
- Uma tarefa parada por um limite é movida e continua em uma conta com folga, a menos que o limite zere ainda no mesmo dia e antes de o cache expirar. Nesse caso, ela fica onde está e continua no reset. Um cartão que eu mesmo armei para retomar também mantém a tarefa na conta atual.
- Uma tarefa com cache ainda ativo permanece onde está até bater em um limite ou a hora passar. Uma execução agendada que continua essa tarefa mantém a conta atual.

Uma troca nunca interrompe um turno em andamento. Uma segunda opção ao lado, "Continuar automaticamente após limite de uso", também vem ativada por padrão: uma tarefa do Claude Code parada por um limite que zera no mesmo dia continua sozinha no reset, como a CLI faz no terminal, sem esperar que eu clique em um botão no cartão. As duas trabalham juntas: se o limite só zera depois que o cache expiraria, a tarefa muda imediatamente para uma conta com folga; se zera antes, ela espera.

Isso já está na `main` e entra no próximo lançamento.

## O que não dá para concluir daqui

Os valores em dólar são equivalentes de API. Em uma assinatura não existe cobrança por token; uma troca consome parte de uma janela de limite e, pela minha estimativa aproximada, uma troca de 500,000 tokens consome menos de um por cento de uma janela de cinco horas e bem menos ainda da janela semanal.

As 41 trocas não registradas foram inferidas a partir dos diagnósticos, então um cache descartado cedo pelo servidor teria a mesma aparência. E o Yardlet não move tarefas do Codex entre contas, portanto não há medições para ele.

A regra está documentada em [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md) ("Moving tasks to an account with room").
