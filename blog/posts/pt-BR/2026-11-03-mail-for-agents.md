---
title: "Entreguei meu e-mail aos agentes de programação, mas mantive o botão Enviar comigo"
slug: mail-for-agents
date: 2026-11-03
description: "O Yardlet 0.11.8 adiciona uma caixa de entrada para contas Gmail, Outlook e IMAP. Os agentes leem a conversa e salvam a resposta como rascunho pelo conector da conta; todo envio passa pela aprovação do agente."
---

Eu desenvolvo o [Yardlet](https://github.com/zzunkie/yardlet), um app gratuito e de código aberto para Mac que roda agentes de programação como Codex e Claude Code em uma única janela.

Antes eu usava o Apple Mail no dia a dia. Quando troquei para um Mac novo nesta semana, minhas contas não vieram junto. Enquanto reconfigurava tudo, percebi que já fazia um bom tempo que eu não lia mensagens nem escrevia respostas por lá: os agentes no Yardlet já estavam lendo as conversas pelos conectores do Gmail e do Outlook e salvando as respostas como rascunhos. Se o trabalho com e-mail já acontecia ali, fazia mais sentido trazer a caixa de entrada para a mesma bancada, ao lado dos agentes.

O Yardlet 0.11.8 traz uma caixa de entrada, desativada por padrão. Ao ligar em Configurações › Geral › Caixa de entrada, a barra lateral ganha E-mail ao lado de Tarefas e Agentes pessoais. Abaixo mostro o que ela guarda, como uma conversa chega ao agente, quem aperta Enviar e por que o Naver Mail precisou de IMAP.

## Lê direto do serviço e quase não guarda nada

A caixa de entrada usa o login que o conector já tem. O Gmail é lido pela Gmail API com o escopo `gmail.modify` que o conector pediu; o Outlook, pelo Microsoft Graph com `Mail.ReadWrite` e `Mail.Send`. Nenhuma permissão extra é pedida, e o conector e a caixa de entrada compartilham o mesmo token.

Os e-mails ficam no servidor. Ao abrir, o app busca a listagem e guarda em memória só a primeira página de cada conta, as pastas abertas na janela e as últimas 30 conversas. Em disco, salva um único dado por conta: até onde leu o histórico (um history ID do Gmail, um delta link do Graph ou o próximo UID de uma caixa IMAP), para ainda notificar mensagens que cheguem com o Yardlet fechado. Nenhum assunto, endereço ou trecho de mensagem vai para o disco ou para o log.

Novos e-mails são verificados uma vez por minuto: `users.history.list` no Gmail, que consome 2 unidades de cota, a consulta delta da caixa de entrada no Outlook e `STATUS` no IMAP. Nenhum modelo entra nisso. Mensagens que caem na aba Principal do Gmail ou na caixa Destaques do Outlook geram notificação.

E-mails em HTML renderizam com scripts desligados, sem cookies nem armazenamento e com uma regra de conteúdo que bloqueia qualquer requisição `http` e `https` até eu clicar em **Mostrar imagens** naquela mensagem. Assim, pixels de rastreamento não têm nada a reportar. Se a compilação da regra falhar, a mensagem abre como texto simples.

## Passando uma conversa para um agente

Clicar em **Perguntar a um agente** em uma conversa abre um novo chat com a conversa referenciada na caixa de mensagem:

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

Depois escrevo o que quero fazer. O texto do e-mail não vai colado no prompt: o agente lê o conteúdo pela ferramenta do conector indicada ali. Assim, ele vê a conversa exatamente como está na conta naquele instante, sem misturar o texto de um remetente externo com as minhas instruções.

A partir daí, o agente usa as ferramentas do conector como sempre. Pode pesquisar na conta, ler outras conversas para contexto e escrever uma resposta com `create_draft`. O rascunho fica salvo na pasta Rascunhos da própria conta, então aparece na conversa dentro da caixa de entrada, marcado em laranja como **Rascunho**, e em qualquer outro app conectado àquela conta.

## Quem aperta Enviar

Em um rascunho, aparecem **Enviar**, **Editar** e **Descartar**. Enviar dispara o rascunho do jeito que foi salvo, preservando uma resposta em HTML escrita pelo agente. Editar continua a edição em texto simples com destinatários, cópias ocultas e anexos. Quando eu mesmo clico em Enviar, há uma janela de cinco segundos em que **Desfazer** cancela o envio.

O agente também pode enviar, mas não por conta própria. As ferramentas de envio (`send_draft` e `send_message`) ficam na lista de ferramentas que exigem aprovação a cada uso. No Claude Code, o cartão de permissão não traz a opção "Sempre permitir". No Gmail e no Outlook, o cartão mostra os destinatários, o assunto e os primeiros 1,200 caracteres do corpo; quando o agente tenta enviar um rascunho do Gmail pelo ID, o Yardlet busca o rascunho primeiro e exibe o conteúdo em vez do ID. O Codex decide pelas configurações de aprovação da tarefa e pelas anotações das ferramentas, e os agentes ACP usam a própria aprovação de MCP. O Yardlet não mantém regras próprias de aprovação: uma tarefa rodando com permissões ignoradas não pergunta, nem para essas ferramentas nem para qualquer outra.

## O Naver Mail não tem API

Gmail e Outlook têm APIs. Boa parte dos e-mails na Coreia fica no Naver, Daum ou Kakao, e nenhum deles tem uma API para o Yardlet ler mensagens. O que todos eles têm é IMAP e SMTP com senha de app, do jeito que o Apple Mail e o Thunderbird conectam. Por isso surgiu o terceiro tipo de conta: Configurações › Conectores › Adicionar conector › **E-mail (IMAP)**.

Eu digito o endereço e ele identifica o serviço: servidores IMAP e SMTP, nome de usuário (no iCloud, a parte antes do `@`) e o que o provedor exige configurar no site antes, passo a passo com link. Em geral, envolve ativar a verificação em duas etapas, gerar uma senha de app e, no Naver, Daum, Kakao e Zoho, habilitar o IMAP. NAVER WORKS, iCloud, Yahoo, AOL, Fastmail e Proton Mail Bridge também estão na lista, e **Outro servidor IMAP** permite preencher os servidores manualmente.

Ao clicar em **Conectar**, o app faz login uma vez no servidor IMAP e uma vez no SMTP e encerra a sessão, sem ler nem enviar nada. A conta só é adicionada se ambos aceitarem a senha. A senha de app vai para o Keychain e só para lá, nunca para um arquivo, log ou linha de comando. Os servidores e o endereço não são segredos, então ficam no registro do conector. Toda conexão usa TLS desde o primeiro byte ou faz upgrade com STARTTLS antes do login, validando o certificado contra o nome do servidor; servidores sem nenhum dos dois são recusados.

O IMAP deixa mais trabalho para o cliente do que as APIs. Não existem threads, então cada mensagem aparece como uma linha independente. As pastas são descobertas pelas flags special-use ou pelos nomes que os serviços usam em inglês e coreano (보낸편지함, 임시보관함, 스팸편지함, 휴지통), codificados no UTF-7 modificado do IMAP. As mensagens são lidas com `BODY.PEEK`, para não marcá-las como lidas a menos que eu as abra na caixa de entrada. Um rascunho é uma mensagem anexada à pasta Drafts com `From`, `Date` e `Message-ID` próprios. O envio sai por SMTP para todos os destinatários sem o cabeçalho Bcc, e uma cópia vai para Sent caso o servidor ainda não tenha colocado uma lá (a checagem usa o `Message-ID`).

Os agentes recebem cinco ferramentas para esse tipo de conta, com nomes no estilo do Outlook: `search_messages`, `get_message`, `list_folders`, `create_draft` e `send_draft`. Não existe exclusão, e `send_draft` pede aprovação antes de cada chamada.

## Desativando o recurso

Desativar a caixa de entrada interrompe a verificação periódica, fecha o que estiver aberto, limpa todas as listas, conversas e mensagens em edição da memória e apaga os marcadores de histórico do disco. Os conectores e seus itens no Keychain continuam lá, porque ficam em Configurações › Conectores, onde remover uma conta IMAP também apaga a senha. A senha de app em si continua válida no provedor até você revogá-la lá.

A caixa de entrada está documentada em [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md), e a parte de conectores em [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md).
