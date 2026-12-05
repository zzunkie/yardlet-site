---
title: "Google Workspace MCP na prática: preços, OAuth no Personal Mode, Form Elicitation e os termos de IA de 2027"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, preços Google Workspace MCP, Google Workspace MCP Personal Mode, Google Workspace MCP OAuth, is_agentic, Workspace AI Tools Addendum 2027, MCP form elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "Uma análise baseada nas fontes primárias dos servidores GA de Google Workspace MCP: por que 5,000 unidades diárias viram 500 buscas no Gmail, como funcionam o Scaled Tier e o CASA, os limites de OAuth no Personal Mode, Form Elicitation stateless e o AI Tools Addendum de fevereiro de 2027."
---

Em 24 de novembro de 2026, o Google promoveu nove servidores oficiais de Google Workspace para Model Context Protocol (MCP) e a CLI do Workspace (`gwscli`) para General Availability (GA). O anúncio chama atenção por três pontos: uma faixa gratuita de 5,000 requisições por dia, uma configuração de OAuth em Personal Mode em uma única página e verificação de OAuth simplificada.

Quando migramos um cliente local de agentes para desktop e auditamos como apps multiusuário de agentes se conectam ao Google Workspace, a documentação primária (`workspace.google.com/terms/ai-tools/`, `developers.google.com/workspace/guides/quota-pricing`, `gmail/api/guides/quotas` e testes diretos em `/mcp/v1`) expôs seis restrições de arquitetura fáceis de deixar passar até a metade da implementação.

```diagram gws-mcp-tracks
Shared Public OAuth App:
  is_agentic Client -> Standard Tier (5,000 units/day = 500 Gmail searches globally) -> Scaled Tier (0 free MCP units, $5/1k searches on dev card + annual CASA)

Per-Account Personal Mode + Separate Human UI:
  Human UI (Standard ID, Calendar REST / IMAP) -> Per-account Personal Mode (is_agentic=true, 5,000 free units/user) -> Stateless /mcp/v1 + Form Elicitation ($0/yr, no CASA)
```

## Os nove servidores GA de Workspace MCP e o suporte a contas pessoais `@gmail.com`

Testamos todos os endpoints oficiais em GA diretamente (`POST /mcp/v1`, `tools/list` e `/.well-known/oauth-protected-resource/mcp/v1`) em 28 de novembro de 2026.

| Serviço | Endpoint oficial | Ferramentas em `/mcp/v1` | Ferramentas em `/mcp/v1self` | Conta pessoal `@gmail.com` |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | Suportado |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | Suportado |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | Suportado |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | Suportado |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | Suportado |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | Suportado |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | Somente leitura (4 ferramentas de escrita exigem Workspace) |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | Suportado |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | Não oferecido | Perfil e contatos (`search_directory_people` exige Workspace) |

Três detalhes pequenos poupam horas de depuração:

- **O hostname do People foge do padrão.** `peoplemcp.googleapis.com` retorna 404; o host real é `people.googleapis.com/mcp/v1`.
- **Dois serviços continuam em Developer Preview.** Classroom (`classroommcp.googleapis.com`) e Universal Search (`workspacemcp.googleapis.com`) ainda exigem inscrição no preview.
- **Contas `@gmail.com` comuns funcionam em quase tudo.** Você não precisa mais de um domínio pago do Google Workspace para usar o Workspace MCP. Apenas cinco ferramentas exigem uma conta paga do Workspace: as quatro ferramentas de escrita do Chat (`send_message`, `mark_as_read`, `mark_as_unread`, `update_notification_settings`) e `search_directory_people`.

## Preços e cotas: por que "5,000 requisições/dia" significam 500 buscas no Gmail

O Google divide o uso do Workspace MCP em duas faixas: **Standard Tier** (gratuito, sem necessidade de conta de faturamento) e **Scaled Tier** (cobrança por uso a partir de 1º de abril de 2027).

A cota anunciada do Standard Tier é de **5,000 unidades de faturamento por dia, por projeto do Google Cloud e por produto**. Duas cláusulas na documentação de cotas mudam totalmente a conta quando vários usuários dividem o mesmo projeto OAuth:

1. **Cada busca no Gmail consome 10 unidades.** Em [Gmail API and MCP server quotas](https://developers.google.com/workspace/gmail/api/guides/quotas), `search_threads` e `list_drafts` consomem 10 unidades de faturamento por chamada. Em um projeto compartilhado no Standard Tier, todos os usuários somados têm **500 buscas no Gmail por dia** antes de o app inteiro bater em `429 RESOURCE_EXHAUSTED`.
2. **O Scaled Tier zera a cota gratuita de MCP.** As APIs REST diretas mantêm faixas gratuitas diárias altas no Scaled Tier (por exemplo, de 1 milhão a 70 milhões de unidades diárias para Gmail REST e 1 milhão para Calendar REST). Já quando um projeto muda para o Scaled Tier, **os servidores MCP de Gmail, Calendar e Drive passam a ter 0 unidades diárias gratuitas**: a cobrança por uso começa na primeira chamada `2xx` (`$0.10` a `$0.50` por 1,000 unidades de faturamento, o que deixa `search_threads` em `$5.00` por 1,000 chamadas).

Em um SaaS pago na nuvem, dá para impor limites por cliente e embutir o Scaled Tier na assinatura. Para um app desktop local gratuito ou open source, embutir um único projeto OAuth compartilhado é um beco sem saída: o Standard Tier trava em 500 buscas globais no Gmail por dia, enquanto o Scaled Tier joga os loops de agentes de terceiros direto no cartão de crédito do mantenedor.

## OAuth, `is_agentic`, CASA e os limites do Personal Mode

### Sem Dynamic Client Registration (RFC 7591 / CIMD)

O servidor de autorização do Google (`accounts.google.com/.well-known/oauth-authorization-server`) não expõe `registration_endpoint` nem CIMD. Todo cliente MCP precisa usar um cliente OAuth pré-registrado no Google Cloud.

### Client IDs Agentic e Standard precisam ficar separados

O Google Cloud Console agora tem uma caixa de seleção nos clientes OAuth: **Use this client for an AI-powered agent** (`is_agentic`). Tanto clientes `Desktop app` (loopback `127.0.0.1` + PKCE, com refresh tokens offline por padrão) quanto `Web application` suportam a opção.

- Se você chamar `/mcp/v1` com um cliente OAuth padrão (`is_agentic = false`), a troca de token passa (`200 OK`) e as chamadas MCP falham com erro de autenticação (`invalid token`).
- Se o produto tem interface guiada por humanos (como uma caixa de entrada tradicional ou aba de agenda chamando APIs REST) e fluxos de agentes de IA, a política de clientes OAuth do Google exige **dois client IDs separados**: um Standard para a interface humana e um Agentic exclusivo para chamadas de agentes e MCP.

### O MCP oficial não isenta apps External públicos do CASA

O post de lançamento em GA diz que os servidores MCP oficiais "ajudam a simplificar a verificação OAuth, os Cloud Application Security Assessments e as revisões de segurança corporativas". Simplificar não é isentar.

Pela [Google Workspace User Data and Developer Policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy) (que cita explicitamente **MCPs** ao lado de APIs), qualquer app External público que peça escopos restritos (`gmail.modify`, `drive.readonly`) continua precisando de verificação OAuth completa e avaliação anual de segurança **CASA** (a partir de cerca de $500 a $675+ por ano em AL1, subindo se o Google mover o app para AL2). Apps MCP públicos também precisam filtrar prompts e respostas contra prompt injection, seja via Google Cloud Model Armor ou por uma defesa própria documentada com aceite explícito de risco pelo usuário.

Um detalhe operacional do FAQ de OAuth pega equipes desprevenidas: se um app em verificação for **rejeitado** (por exemplo, por perder um prazo do CASA), o Google não volta simplesmente para o teto de 100 usuários de apps não verificados. O acesso OAuth aos escopos sensíveis ou restritos não aprovados para de funcionar de vez.

### Personal Mode: configuração rápida, uma restrição dura

Para uso individual, o Google oferece um link direto do Personal Mode em uma única página que cria ou seleciona um projeto, ativa as APIs do Workspace e os serviços MCP, marca `is_agentic` e emite um cliente OAuth Desktop sem verificação de app, sem CASA, sem a tela de aviso de "app não verificado" e sem a expiração de 7 dias dos refresh tokens:

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

O Personal Mode dá a cada usuário sua própria cota gratuita de 5,000 unidades diárias no Standard Tier por produto. A pegadinha é rígida: **um cliente do Personal Mode só aceita login da conta exata do Google que o criou.** Tentar autorizar uma segunda conta `@gmail.com` ou uma conta corporativa no mesmo cliente falha na hora com `error=client_user_mismatch`. A escolha também é irreversível (um projeto Personal não pode virar External nem Internal depois), e administradores de Workspace corporativo que bloqueiam a criação de projetos GCP (`resourcemanager.projects.create`) ainda precisam de um app Internal da organização ou aprovação do administrador.

Qualquer ferramenta desktop com suporte a múltiplas contas do Google precisa, assim, armazenar credenciais de cliente OAuth **por conta do Google**, e não como um único client ID global.

## O cronograma do Workspace AI Tools Addendum de 2027

O [Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/) (atualizado em 24 de novembro de 2026) define três datas fixas:

| Data | Marco | Efeito prático |
| --- | --- | --- |
| **2026-11-24** | Lançamento GA | 9 servidores MCP e `gwscli` em GA; Standard Tier de 5,000 unidades/dia ativo. |
| **2027-02-01** | Vigência e aplicação do Addendum | Agentes de IA e AI harnesses devem acessar os serviços do Workspace via Google MCP ou `gwscli` (chamadas REST diretas e ofuscação ficam proibidas). Chamadas REST diretas feitas por agentes caem para as cotas do Standard Tier mesmo em projetos Scaled. |
| **2027-04-01** | Cotas plenas e cobrança Scaled | Projetos não migrados voltam aos limites Standard (`403`/`429`). Começa a cobrança por uso do Scaled Tier, com 0 unidades diárias gratuitas de MCP no Gmail, Calendar e Drive. |

Duas seções do Addendum pesam na arquitetura para além do transporte:

- **Escopo de "GWS Service" e "AI Harness".** A Seção 1 cobre qualquer agente de IA ou camada de orquestração ("AI Harness") que toque serviços do Workspace (Gmail, Drive, Docs, Sheets, Slides, Calendar, Chat, Tasks, Meet, Keep, Forms). Google Analytics e Google Ads não são serviços do Workspace e não são afetados. Abas de interface humana sem modelo no loop podem continuar usando APIs REST diretas com um client ID Standard separado.
- **Teto de 30 dias para dados técnicos derivados e exclusão imediata ao desconectar.** A Seção 2 proíbe reter dados de usuário do Workspace fora de tarefas ativas autorizadas pelo usuário, limita informações técnicas derivadas (como embeddings, índices de memória e grafos organizacionais) a **30 dias**, proíbe treino ou destilação de modelos e exige apagar dados do usuário e informações técnicas derivadas assim que o usuário desconecta ou revoga o acesso.

Esse texto da Seção 2 deixa uma zona cinzenta real para quem desenvolve produtos. A maioria dos usuários presume que os e-mails e arquivos no Gmail e no Drive pertencem a eles ou à empresa, e quer que o agente lembre ou indexe esse conteúdo ao longo de semanas de trabalho. O Addendum, no entanto, barra qualquer ferramenta de IA de terceiros de replicar dados do Workspace em memória persistente ou em um índice RAG de longa duração, e o texto não traz exceções explícitas para a memória interna de um agente da própria organização nem para arquivos locais de transcrição de agentes de programação no Mac do usuário. Enquanto o Google não esclarece esses casos, a arquitetura mais segura é aplicar TTL de 30 dias e limpeza imediata na desconexão em todo cache, índice e token sob controle do app, e priorizar leituras stateless sob demanda via `/mcp/v1` em vez de sincronização contínua em segundo plano.

## Quatro armadilhas de protocolo que encontramos em `/mcp/v1`

Mesmo depois de resolver OAuth e cobrança, chamar os endpoints `/mcp/v1` do Google revelou quatro peculiaridades de protocolo que vale tratar desde o início.

1. **Protocolo stateless somente `POST` e declaração obrigatória de elicitation em `_meta`.** `/mcp/v1` rejeita `GET` (`405`), não usa `Mcp-Session-Id`, espera `MCP-Protocol-Version: 2026-07-28` e exige `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }` em toda chamada `tools/call`. Sem essa declaração, qualquer ação sensível (como enviar e-mail externo, alterar um evento compartilhado ou mover um arquivo para a lixeira) falha na hora com o erro JSON-RPC `-32021` (`MissingRequiredClientCapability`). Recorrer a `/mcp/v1self` evita o elicitation, mas o `/mcp/v1self` do Gmail corta cinco ferramentas, incluindo `send_message`, `reply` e `forward`. Plataformas multiusuário que recusam deliberadamente prompts `input_required` vindos do servidor batem de frente nesse dilema.
2. **Cartões duplos de aprovação e formato pouco óbvio do payload de `DENY_ONCE`.** Quando `/mcp/v1` retorna `resultType: "input_required"`, ele envia um prompt em Markdown, um token `requestState` e opções (`ALLOW_ONCE`, `DENY_ONCE`, `ALLOW_TOOL_ALWAYS`, `ALLOW_AUDIENCE_ALWAYS`, `ALLOW_RESOURCE_ALWAYS` por até 90 dias). Se o seu cliente exibe um cartão próprio de confirmação de escrita antes de chamar `/mcp/v1`, o usuário vê dois cartões por e-mail e os avisos locais bloqueiam as opções de aprovação de 90 dias do Google. Fique atento também ao payload da nova tentativa: escolher `DENY_ONCE` continua enviando `"action": "accept"` com `"content": { "approval_choice": "DENY_ONCE" }`, enquanto dispensar o cartão envia `"action": "cancel"`, e a segunda requisição precisa reenviar exatamente o mesmo `name` e os mesmos `arguments` antes que `requestState` expire.
3. **Ativação dupla de APIs e dump de schema de 50 KB no erro `403`.** Um projeto do Google Cloud precisa ativar **tanto** a API REST do produto (`gmail.googleapis.com`) quanto o serviço MCP correspondente (`gmailmcp.googleapis.com`). Se um dos dois estiver desligado, `/mcp/v1` pode devolver HTTP `403` com um dump completo de `{"result":{"tools":[...]}}` dentro do corpo do erro. Trunque esse payload antes de gravar em log ou repassar o erro ao modelo.
4. **Sem exclusão permanente e conjuntos enxutos no Docs e no Slides.** O Google bloqueia a exclusão permanente para agentes de terceiros no servidor (mover para a lixeira sempre pede confirmação uma vez). Confira também a paridade de ferramentas antes de migrar integrações REST existentes: `docsmcp` expõe apenas 2 ferramentas e `slidesmcp` expõe 4, bem menos que as APIs REST completas de Docs e Slides.

## Escolhendo a arquitetura certa por tipo de app

| Tipo de app | Configuração recomendada de OAuth e transporte | Principal contrapartida |
| --- | --- | --- |
| **App desktop gratuito / open source** | Remova escopos restritos de qualquer app OAuth embutido (mantenha apenas escopos gratuitos sem CASA para UI humana, como Calendar REST se necessário). Direcione todas as ferramentas de Workspace dos agentes para `/mcp/v1` com links de **Personal Mode por conta** (`clientType=desktop&isAgent=true`) e aceite senhas de app IMAP para uma aba humana de caixa de entrada. | Usuários passam uma vez por uma tela única de configuração do Google Cloud por conta, em troca de custo $0, sem CASA, sem tela de aviso e 5,000 unidades diárias gratuitas por conta. |
| **Agente interno de uma única empresa** | Crie um cliente OAuth **Internal** do Google Workspace (`is_agentic = true`) dentro da organização GCP da empresa. | Isento de verificação OAuth e CASA, mas precisa de faturamento Scaled Tier se o tráfego da organização passar de 5,000 unidades/dia/produto, mais os controles de retenção de 30 dias e exclusão ao desconectar da Seção 2. |
| **SaaS pago multi-tenant na nuvem** | App External público com clientes Standard (UI) e Agentic (MCP) separados, CASA anual AL1/AL2, proteção contra prompt injection e UI de Form Elicitation para `/mcp/v1`. | Login em um clique para os clientes, mas você banca o custo anual do CASA e paga as tarifas por chamada do Scaled Tier para MCP a partir de 1º de abril de 2027. |

Adotamos a primeira arquitetura no [Yardlet](https://yardlet.app/pt-BR/), um app nativo gratuito para Mac sob licença MIT que roda Claude Code, Codex, Antigravity, OpenCode e outras CLIs de agentes de programação lado a lado: a UI integrada de Calendar fica em um cliente REST Standard gratuito, enquanto todos os seis serviços de Workspace para agentes falam direto com os servidores `/mcp/v1` do Google usando OAuth em Personal Mode por conta e cartões nativos de aprovação por Form Elicitation.
