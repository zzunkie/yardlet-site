---
title: "O Codex revisou o patch do Claude Code três vezes: duas regressões reais, um alarme falso"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "Antes de enviar uma correção de cinco linhas para o swift-winrt, pedi ao Codex que revisasse o patch escrito pelo Claude Code três vezes. Dois apontamentos eram regressões reais. O terceiro estava errado, e ir atrás dele custou duas alterações desnecessárias."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que executa agentes de programação como Claude Code e Codex em uma única janela. Minha rotina naquela semana, nas palavras que usei na época: "claude code escreve, codex revisa". Um segundo modelo pega detalhes que o primeiro deixa passar.

Em 31 de outubro eu estava experimentando uma versão Windows do Yardlet construída com Swift e WinUI 3 sobre o [swift-winrt](https://github.com/thebrowsercompany/swift-winrt), a projeção Swift para WinRT.

## O bug em `NavigationView.MenuItems`

No app WinUI 3, com Windows App SDK 1.7.250909003, `IVector<Object>.IndexOf` em `NavigationView.MenuItems` não encontrava um item adicionado através da projeção. Não encontrava nem mesmo o valor que `GetAt` tinha acabado de devolver. Já `IndexOf` em uma `UIElementCollection` encontrava seu elemento normalmente.

A causa estava no código de suporte do swift-winrt. Passar uma classe runtime projetada onde uma API WinRT espera `Object` entregava ao destinatário um wrapper implementado em Swift criado para aquela conversão, e não o objeto original. O wrapper respondia a `QueryInterface` para `IUnknown` com ele mesmo, de modo que cada conversão tinha sua própria identidade COM, e código nativo que compara objetos pela identidade COM não os reconhecia como iguais.

A correção que o Claude Code escreveu tinha cinco linhas: `AnyWrapper.toABI` passa um `WinRTClass` como o ponteiro `IInspectable` retornado por `_getABI()`. Ele também escreveu testes no estilo do repositório. Só com os testes, 2 de 111 falhavam; com a correção, nenhum falhou.

## Por que pedir uma segunda revisão

O patch iria para o projeto de outra pessoa. Minha nota para a sessão naquela noite, traduzida do coreano: "É um trabalho externo, então vamos conferir direito mais uma vez antes de enviar."

O revisor foi o Codex (GPT-6 Astra em esforço de raciocínio extra-high), que não havia escrito a correção. A partir da tarefa do Claude Code, a ferramenta `run_agent` do Yardlet executou o Codex como subagente e trouxe a resposta para a mesma conversa. Ele recebeu o commit base, o diff, o rascunho do texto do pull request e os dois resultados de teste (só testes e testes com a correção), sem a conclusão do autor. Em todas as rodadas, o Codex informou que leu o código-fonte e não reexecutou os testes no Windows por conta própria.

## Rodada 1: `GetRuntimeClassName` em uma subclasse composable

A primeira revisão voltou às 14:05 UTC com um apontamento bloqueante.

Para uma subclasse Swift de uma classe composable sem interface de overrides, como `BaseNoOverrides` no componente de teste, o objeto passado pelo novo caminho é um `WinRTClassWeakReference<BaseNoOverrides>`. O `GetRuntimeClassName` da vtable compartilhada de `IInspectable` tenta fazer cast dele para `WinRTClass`, o cast falha e o objeto passa a reportar `WinRTClassWeakReference<…>` em vez do nome da sua classe WinRT. Antes da mudança, o wrapper antigo guardava a subclasse real e retornava o nome correto. Código que busca tipos ou metadados XAML pelo nome da classe em tempo de execução receberia o nome errado.

Um teste para esse caso falhou no CI antes da correção e passou depois dela. O `GetRuntimeClassName` da vtable agora segue através da referência fraca.

## Rodada 2: violação de acesso em `Resolve`

A segunda revisão, às 14:57 UTC, encontrou outro problema bloqueante.

`Resolve`, na referência fraca do código de suporte, passava o ponteiro retornado por `toABI` para a função estática `AnyWrapper.queryInterface`, que interpreta esse ponteiro como um wrapper Swift. Depois da primeira mudança, o ponteiro pode ser o objeto WinRT nativo, que não tem esse layout em memória.

O erro se reproduziu. Com as alterações de `toABI` e `GetRuntimeClassName`, mas sem esta correção, o processo de teste encerrava com `0xC0000005`, uma violação de acesso, logo após iniciar `testResolveProjectedClass`, sem imprimir resumo de testes. `Resolve` agora chama `QueryInterface` pela vtable do ponteiro retornado por `toABI`, e uma nova classe runtime `ReferenceTarget` no componente de teste cobre esse caminho.

## Rodada 3: alarme falso sobre `GetWeakReference`

A terceira revisão, às 15:27 UTC, levantou um terceiro bloqueio: que `GetWeakReference` passaria a falhar porque faz unwrap do objeto por meio de um `QueryInterface` para a interface própria do Swift, de modo que o resultado "todos os testes passaram" não poderia ser válido para esse caminho.

O código e o CI mostraram que a afirmação estava errada, e ela foi rejeitada. Enquanto investigávamos o ponto, duas alterações desnecessárias chegaram a ser feitas. Ambas foram revertidas.

## Como ficou

O pull request foi aberto às 17:33 UTC do mesmo dia: ["Pass projected runtime classes as themselves where WinRT takes an Object"](https://github.com/thebrowsercompany/swift-winrt/pull/272). As cinco linhas viraram 16 arquivos, +179 −6, em grande parte testes e bindings de teste regenerados. Em um runner Windows do GitHub Actions, o app de testes executa 112 testes com 1 ignorado e nenhuma falha, em Swift 6.2 em debug e Swift 6.4.1 em release; a `main` tem 110.

O pull request também deixa explícita uma mudança de comportamento. Para um objeto projetado que não seja uma subclasse Swift, um parâmetro `Object` agora recebe o próprio objeto WinRT, então lê-lo de volta produz outra instância Swift (`===` é falso) e `==` compara identidade COM.

A cópia local do patch usada pelo Yardlet foi substituída pela versão revisada. Até 8 de novembro o pull request não tinha comentários nem revisões, e apenas uma análise estática havia rodado nele; os workflows de build e teste não rodaram no fork.

## O que faço agora

Pedir ao mesmo agente que escreveu uma mudança para verificá-la de novo tende a revalidar as próprias suposições dele. O segundo agente partiu do código e dos resultados e encontrou dois bugs reais, um deles um crash, que a sessão autora e uma suíte de testes verde tinham deixado passar.

Por isso, o agente revisor recebe o diff e os resultados dos testes, nunca a minha conclusão. E um revisor pode errar com exatamente a mesma convicção de quando acerta: todo apontamento bloqueante passa por reprodução ou validação no CI antes de ser aceito ou descartado. O alarme falso da terceira rodada ainda custou tempo e duas mudanças que precisaram ser desfeitas.

## Como isso roda na prática

No Yardlet, os dois agentes rodam a partir das próprias CLIs, com os logins que já possuem. Uma tarefa do Claude Code pode chamar o Codex como subagente com `run_agent` e ler a resposta na mesma conversa, ou as duas tarefas podem ficar lado a lado em visualização dividida. Em um repositório Git, cada tarefa pode começar em seu próprio worktree. As instruções estão no [README](https://github.com/zzunkie/yardlet), ou instale com `brew install --cask zzunkie/tap/yardlet`.
