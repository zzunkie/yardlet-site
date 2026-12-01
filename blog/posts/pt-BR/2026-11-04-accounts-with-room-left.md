---
title: "Iniciando cada tarefa de agente na conta com folga"
slug: accounts-with-room-left
date: 2026-11-04
description: "Mantenho contas de trabalho e pessoais para Claude Code e Codex. O Yardlet lê os limites de cada conta direto pela CLI e inicia cada tarefa na que tem mais folga, em vez de me perguntar toda vez."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que executa agentes de programação como Codex e Claude Code em uma única janela.

Tenho mais de uma conta para ambos os agentes, de trabalho e pessoal, e costumo manter cerca de dez sessões abertas. Em 1º de novembro minhas sessões bateram no limite três vezes: um limite de cinco horas às 5h21 da manhã, "You've hit your weekly limit · resets 3am" às 21h27 da noite e outro limite de cinco horas às 22h57. Toda vez a pergunta era a mesma: qual conta ainda tem folga?

## Os limites de cada conta, lidos direto da CLI

Configurações › Contas lista cada login com suas janelas de cinco horas e semanal e o horário em que cada uma zera. O Yardlet não chama os provedores com um token próprio. Ele consulta cada CLI usando o login que ela já possui: o Claude Code via requisição de controle `get_usage`, que não dispara nenhum turno de modelo; o Codex pela leitura de rate limit do App Server; e a Antigravity CLI via `agy --print /usage`. Quando uma CLI não informa determinado limite, ele aparece como indisponível, nunca como zero.

## A tarefa escolhe a conta

O menu de conta de uma nova tarefa fica em Automático, a menos que eu escolha uma conta específica. Uma tarefa iniciada por um agente (uma tarefa filha ou um subagente), uma sugestão que eu aceito ou uma nova tarefa que eu abro em Automático vai para a conta com mais folga disponível, e tarefas iniciadas juntas são distribuídas entre as contas. O cartão da tarefa informa o que foi escolhido e o motivo:

```text Task card
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

A conta fica salva junto com a tarefa quando ela começa, então retomá-la depois usa a mesma conta.

Execuções agendadas fazem essa verificação antes de começar. Se a conta que uma execução usaria estiver com 10% ou menos sobrando em uma janela, a execução começa na conta com mais folga; se todas estiverem quase esgotadas, vai para a que libera primeiro. A linha da execução no histórico do agendamento registra qual conta foi usada e qual foi substituída.

Duas melhorias menores vieram de bater nos limites no dia a dia. Desde a 0.11.7, o cartão de limite do Claude oferece Retomar assim que o limite zera, para eu não precisar digitar "continue" quando volto. Desde a 0.11.8, escolher outra conta em uma tarefa em andamento passa a valer quando o turno atual termina, e qualquer mensagem que eu enviar nesse meio-tempo já vai para a nova conta. Antes, essa escolha era silenciosamente ignorada enquanto um turno estava rodando.

## Quais agentes aceitam mais de uma conta

- **Claude Code:** sim, uma pasta `CLAUDE_CONFIG_DIR` por conta. As pastas criadas pelo Yardlet compartilham o histórico de conversas da pasta padrão, então uma tarefa pode mudar para outra conta mantendo a conversa.
- **Codex:** sim, um `CODEX_HOME` por conta. Cada um guarda seu próprio histórico, então uma conta extra só entra na distribuição automática quando eu a incluo.
- **Kimi Code e Grok Build:** sim, com `KIMI_CODE_HOME` e `GROK_HOME`, do mesmo jeito que o Codex.
- **Cursor Agent e Antigravity CLI:** não. Cada um guarda seu login em um único item fixo no Keychain.

## O que ele não faz

Toda conta é uma conta na qual eu mesmo fiz login na CLI daquele agente. O Yardlet não cria contas, não copia logins de uma pasta para outra e não move um turno que já está em execução. Ele apenas decide onde a próxima tarefa começa.

As regras estão descritas em [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md) ("Automatic account assignment") e em [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md).
