---
title: "Login no navegador para agentes de IA sem expor senhas: 2FA, passkeys e cookies"
slug: ai-agent-browser-login-vault-passkeys-cookie-isolation
date: 2026-12-18
keywords: "login navegador agente IA sem expor senhas, Playwright MCP credenciais login, isolamento cookies agente navegador, WebAuthn passkey agentes IA, agente navegador IA 2FA CAPTCHA, autenticador virtual CDP, cookie host-only Chromium"
description: "Como deixar agentes de programação fazerem login em sites reais sem vazar senhas, seeds TOTP ou chaves privadas de passkeys para o contexto do LLM: bloqueio de 6 vazamentos por canal lateral, passkeys WebAuthn efêmeras via CDP e armadilhas de cookies no Chromium."
---

A maioria das configurações que dá um navegador ao Claude Code ou ao Codex via Playwright MCP resolve o login de um de dois jeitos: exporta um dump de cookies em texto plano (`auth.json`) que quebra na rotação de tokens e fica sem criptografia no disco, ou passa credenciais em prompts e variáveis de ambiente, onde elas permanecem para sempre nos logs de conversa do provedor.

Os dois atalhos quebram assim que os agentes encostam em painéis de trabalho, ambientes de staging e logins com autenticação em dois fatores. Ao desenvolver um host Chromium embarcado para agentes de programação ([Yardlet](https://github.com/zzunkie/yardlet)), encontramos três problemas que aparecem em qualquer stack de agente com navegador: bloquear vazamentos por canal lateral depois do autopreenchimento, suportar passkeys sem encostar nas chaves de hardware e impedir que logins paralelos de agentes corrompam cookies entre sessões.

## Onde traçar a fronteira entre agente e humano

Muitas equipes dividem a automação de navegador pelo que os modelos supostamente não conseguem fazer e deixam CAPTCHAs e passkeys para a pessoa. Essa divisão envelhece rápido. Modelos de fronteira já leem vários CAPTCHAs de imagem e texto, e um agente consegue assinar passkeys de software via Chrome DevTools Protocol (CDP). Traçar a fronteira pela custódia de segredos e pelo risco de banimento de conta se sustenta muito melhor.

```diagram browser-auth-boundary
AI agent (Claude Code, Codex, etc.)
  |  Sees: accessibility snapshots (<redacted> secrets), URLs, email/SMS codes
  |  Asks for: host vault autofill or human handoff
  v
Host-side local vault (OS keychain, values never exposed to the LLM)
  |  Injects directly via isolated DOM / CDP without returning values or length:
  |    1. Site passwords (isolated JS world, native value setter)
  |    2. RFC 6238 TOTP codes (30s codes only, seed never exposed)
  |    3. Dedicated software passkeys (ephemeral CDP WebAuthn authenticator)
  v
Human handoff
  |  Stays person-only by policy:
  |    - Existing Touch ID / iCloud / phone hardware passkeys
  |    - Payment cards and saved addresses
  |    - Unsaved accounts, or pages where the agent already ran JS
  |    - CAPTCHAs and anti-bot checks (account-ban and ToS boundary)
```

Para limitar o alcance de uma injeção de prompt, duas categorias ficam melhor totalmente fora do cofre do agente.

A primeira são chaves de API e segredos de shell. Um formulário no navegador envia uma senha uma única vez para uma origem HTTPS com domínio verificado. Já uma chave de API entregue ao shell de um agente de programação acaba impressa por um `echo` perdido ou por um trace de depuração do `curl` e vai parar para sempre nas transcrições sem edição do provedor. Interceptar HTTPS com um proxy TLS local resolve esse ponto, mas exige deixar um certificado raiz confiável instalado na máquina do usuário.

A segunda é sincronizar o cofre inteiro do 1Password ou do Bitwarden. Dar a um loop autônomo de programação acesso a todos os logins bancários e segredos pessoais transforma uma única injeção de prompt em um incidente em todas as contas. Manter um cofre pequeno de delegação no chaveiro do sistema operacional, com confirmação biométrica por item nas contas sensíveis, reduz a exposição.

## Seis vazamentos por canal lateral depois que o host preenche uma senha

Fazer o host preencher uma senha e devolver uma confirmação curta sem o valor ("Filled the login on github.com and submitted it. Values are not shown.") impede que o modelo veja o que foi digitado, mas o segredo agora está no DOM. Qualquer página injetada ou chamada seguinte de ferramenta consegue ler esse valor de volta se seis canais não forem fechados juntos:

| Vazamento por canal lateral | Como bloquear |
|---|---|
| `eval` em JS lendo `.value` ou chamando `fetch()` | Recuse a execução de JS pelo agente em qualquer documento preenchido e em qualquer aba ligada por `window.opener` até a navegação do frame principal ou recarregamento. Se **o agente já executou JS na página antes do preenchimento**, ele pode ter instalado um listener; recuse o autopreenchimento e peça confirmação humana. |
| Capturas de tela após clicar em "mostrar senha" | Bloqueie capturas de tela em documentos preenchidos pelo mesmo tempo de vida da execução de JS. Retenha também capturas de tela se um QR code de configuração de dois fatores aparecer na tela, para que a seed TOTP nunca vaze. |
| Snapshots da árvore de acessibilidade | O Blink troca valores de campos de senha por pontos `•` do mesmo tamanho, o que vaza o comprimento exato. Substitua campos de senha e nós secretos preenchidos (incluindo campos OTP divididos em seis caixas) por `<redacted>` para esconder valor e comprimento. |
| Logs de console e saídas de texto das ferramentas | Descarte logs de console de documentos preenchidos e passe todas as saídas de texto das ferramentas (URLs, títulos, logs de rede, diálogos, erros) por um único sanitizador central que mascara qualquer valor preenchido nos últimos 30 minutos em texto puro, escapado em JSON, base64, hexadecimal e codificação percentual simples ou dupla. |
| Redirecionamentos de URL e envios de formulários `GET` | Inspecione o `action` do formulário e o `formaction` de cada botão de envio antes de preencher para confirmar HTTPS no domínio do item, e nunca envie automaticamente formulários de senha `GET` (incluindo formulários sem `method="post"`). No hook de navegação do navegador (`OnBeforeBrowse`), bloqueie qualquer navegação ou redirecionamento que carregue uma senha preenchida na URL antes que qualquer pacote saia. |
| Páginas de phishing que embutem um iframe de login real | Quando um campo fica dentro de um iframe, ignore URLs informadas pelo modelo, leia `securityOrigin` no `Page.getFrameTree` do CDP em **toda a cadeia de ancestrais até o frame principal** e valide cada frame contra o domínio registrável do item (`eTLD+1`). |

Para o preenchimento em si, injetar dentro de `Page.createIsolatedWorld` com o setter nativo `value` do HTML junto com eventos `input` e `change` funciona de forma confiável em campos controlados pelo React sem recorrer a teclas sintéticas (`Input.insertText`). Esse caminho também vincula o nó do DOM àquele documento exato, de modo que uma navegação no meio do preenchimento falha de forma limpa.

## Passkeys utilizáveis por agentes sem encostar nas chaves de hardware

Passkeys parecem incompatíveis com agentes autônomos porque autenticadores de plataforma (Touch ID, Windows Hello, chaves sincronizadas do iCloud) exigem presença humana. Devolver todo site com passkey para o usuário quebra a automação; desligar passkeys enfraquece a segurança da conta.

O Chrome DevTools Protocol oferece **`WebAuthn.addVirtualAuthenticator`**, que deixa o host operar passkeys de software dedicadas ao lado das chaves de hardware do usuário.

1. Separe passkeys humanas das passkeys do agente. Deixe as chaves existentes do Touch ID e do celular apenas para logins humanos. Nos sites em que você quer acesso autônomo do agente, registre uma segunda passkey de software dedicada: conecte rapidamente um autenticador virtual CDP vazio, clique na opção de adicionar passkey do site, capture a credencial criada via `WebAuthn.credentialAdded` e `getCredentials`, salve a chave privada localmente no chaveiro do sistema operacional (`attestation: "none"`, flag de elegibilidade de backup desligada, sem sincronização) e desconecte logo em seguida. Na página de segurança do site, ela aparece como uma passkey independente que pode ser revogada sem encostar nas suas chaves de hardware.
2. Conecte de forma efêmera para uma única asserção. Quando um agente pede login por passkey, o host confere o RP ID contra a origem da aba, conecta um autenticador virtual interno `ctap2` temporário (com resident key e user verification ativados) com apenas aquela credencial, espera até 60 segundos por um único evento `WebAuthn.credentialAsserted`, incrementa o contador de assinaturas e desmonta o autenticador na hora. Enquanto está conectado, um autenticador virtual oculta Touch ID e passkeys do celular naquela aba, então a remoção imediata faz diferença.
3. Mantenha o CDP bruto fechado para o agente. Enquanto as ferramentas do agente nunca expuserem comandos CDP brutos, o JavaScript da página não consegue chamar `WebAuthn.getCredentials` nem ler a chave privada. Sites corporativos que exigem atestação de hardware rejeitam `"none"` por definição, o que mantém contas de alta garantia sob entrega humana.

## Lidando com sites em que os campos de login ficam fora do domínio ou divididos em etapas

Amarrar domínios com rigor e checar o tipo de campo são medidas necessárias contra injeção de prompt, e grandes fluxos de login em produção testam logo seus casos extremos de três maneiras recorrentes.

### 1. Frames de login entre domínios, OOPIFs e fronteiras da Public Suffix List

A **Apple** renderiza o formulário de login dentro de um iframe fora de processo (OOPIF) em `idmsa.apple.com`, embutido em `account.apple.com` e `icloud.com`. Como um OOPIF roda no próprio processo de renderização do Chromium e na própria sessão do DevTools, o `Page.getFrameTree` dele não lista nenhum frame pai. Uma checagem de ancestrais fail-closed trata esse frame como órfão e bloqueia todo login da Apple. É preciso rastrear a sessão pai do DevTools que fez o anexo, localizar o ID do frame do OOPIF no `Page.getFrameTree` do pai e recorrer a `DOM.getFrameOwner` junto com `DOM.getDocument` quando o Chromium omite a entrada `RemoteFrame`.

Iframes entre domínios trazem uma segunda questão de política. Gerenciadores de senhas voltados ao consumidor combinam só a origem do próprio frame (Chrome, apoiado no clique humano) ou perguntam ao usuário (Bitwarden). Para agentes autônomos, toda origem desde o frame do campo até o frame principal no topo precisa pertencer aos sites explicitamente liberados no item, para que uma página de phishing não envolva um iframe de login real. Quando um serviço divide domínios no login (`icloud.com` embutindo `apple.com`, ou a **AWS**, onde `ap-northeast-1.signin.aws` mapeia para `signin.aws` na Public Suffix List enquanto `signin.aws.amazon.com` mapeia para `amazon.com`), listar os dois sites explicitamente no item do cofre é mais seguro do que adivinhar equivalências a partir de cadeias de redirecionamento.

### 2. Logins em várias etapas e formulários corporativos com vários segredos

Fluxos em duas etapas (Google, Microsoft, Apple) derrubam seletores simples de formulário único por causa de campos ocultos. A etapa 1 costuma manter um campo de senha escondido com `display: none` ou `opacity: 0` no DOM, enquanto a etapa 2 esconde o e-mail em um campo `autocomplete="username"`. O autopreenchimento precisa pular campos invisíveis na etapa 1 e guardar em cache o usuário enviado por aba e domínio (por cerca de 5 minutos) para que a etapa 2 ainda saiba qual conta preencher ou atualizar.

Formulários corporativos somam campos extras e vários segredos mascarados. Logins no **AWS IAM** pedem um Account ID ou alias junto com usuário e senha IAM, então duas contas com o mesmo usuário `dev` colidem se campos extras não secretos (`id`, `name`, `label`) não forem salvos e conferidos com o login. Aplicações empresariais também colocam dois campos mascarados na mesma página (uma senha da organização, um ID de usuário e depois uma senha pessoal). Tratar qualquer formulário com duas senhas como tela de troca de senha sobrescreve o segredo errado; separar pares com `new-password` ou valores iguais de dois campos de senha com um campo de texto entre eles resolve os dois casos de forma limpa.

### 3. Campos de código de dois fatores com nome de campo de telefone (`input__phone_verification_pin`)

Para impedir que uma injeção de prompt despeje senhas ou códigos em campos de texto arbitrários, nosso detector de TOTP rejeita campos de número de telefone. A verificação em duas etapas do LinkedIn passou a falhar todas as vezes. Inspecionar o DOM explicou o motivo:

```html
<input id="input__phone_verification_pin" name="pin" aria-label="Enter code" />
```

Como `phone` aparecia dentro do `id`, a regra de campo de telefone casava primeiro e rejeitava um código legítimo de autenticador. Precisamos reconhecer `"verification pin"` explicitamente como código de uso único e manter o bloqueio para `"verify PIN"` (usado em formulários de confirmação ao configurar um PIN). A extração de usuário sofreu ruído parecido no DOM: sem excluir `type="search"`, campos OTP, entradas `tel-*` e campos de pagamento ou endereço, uma barra de busca perto de um formulário de login sobrescrevia com facilidade o usuário salvo.

## Isolamento de cookies entre sessões paralelas de agentes

Depois que o agente faz login, a sessão vive nos cookies. Rodar várias tarefas de agentes em paralelo abre outra questão: como esses cookies são compartilhados ou isolados.

A primeira abordagem que a maioria das equipes tenta é dar a cada tarefa o próprio perfil em disco do Chromium e copiar logins humanos para todos os perfis abertos. No Chromium e no CEF, esse desenho esbarra em duas falhas.

### A tempestade de cópias de cookies e sessões multiconta que somem

Quando tarefas abertas observam mudanças de cookies para detectar novos logins, propagar cookies entre tarefas dispara fácil um loop de retroalimentação. Copiar os cookies da tarefa A para as tarefas B até F altera o resumo de cookies delas; essas tarefas confundem a cópia com um login novo e propagam tudo de volta para todas as outras.

Como atualizar um conjunto de cookies apaga os antigos antes de inserir os novos, uma leitura concorrente também pode pegar outro perfil no meio da gravação com zero ou poucos cookies e espalhar esse conjunto truncado por todo lado. Serviços como o Google guardam todas as contas conectadas de um navegador em um único pacote compartilhado de cookies, então uma única leitura vazia derruba sessões em todas as tarefas abertas ao mesmo tempo. Em um teste multiconta com 5 tarefas, adicionar uma conta disparou **7 propagações em vez de 1**; logs de produção registraram **8+ cópias em cascata em 11 a 13 perfis em um único minuto**, com a contagem de cookies oscilando (`65`, `35`, `41`, `43`). Mesmo depois de parar o loop, copiar um conjunto em que faltava uma conta recém-adicionada apagou em silêncio essa conta de outros perfis.

### A armadilha de cookies host-only no Chromium (`cef_cookie_t.domain`)

Mesmo quando a cópia roda sem erro, o modelo de cookies do Chromium esconde uma armadilha sutil na API:

- O Chromium guarda o domínio de um cookie **host-only** sem ponto inicial (`accounts.google.com`).
- O `set_cookie` do CEF cria um cookie host-only apenas quando `cef_cookie_t.domain` está **vazio (`""`)**. Passar `accounts.google.com` cria um **cookie de domínio** (`.accounts.google.com`) que também casa com subdomínios.

Assim que uma cópia transforma um cookie host-only em cookie de domínio, o servidor do site nunca mais consegue substituí-lo nem apagá-lo, porque sempre emite cabeçalhos `Set-Cookie` host-only. Quando o site grava o cookie de novo, o navegador envia **dois cookies com o mesmo nome** (o cookie de domínio obsoleto primeiro), o que quebra o Google OAuth e os fluxos de conta com `/CookieMismatch`. No Porkbun, clicar em "Show Password Field" apaga um cookie host-only `npw` e recarrega a página; como o cookie de domínio copiado `.porkbun.com` sobrevivia à exclusão, a página ficava presa no login sem senha.

### Compartilhar por padrão e separar sob demanda

Remover a propagação de cookies resolveu os dois problemas.

```diagram lazy-profile-split
Default state (human browsing)
  Task A, Task B, Task C  --->  [Shared Default Profile]
  - Human signs in anywhere -> immediately present everywhere (0 copies)

Agent initiates its own sign-in in Task B
  (vault fill, typing into password/OTP, or running JS on a login page)
  |
  v
Lazy split (once per task)
  Task A, Task C  --->  [Shared Default Profile] (untouched)
  Task B          --->  [Task-B Disk Profile]
                        - Clones starting cookies with exact host-only shape (domain == "")
                        - Pre-deletes conflicting shapes via expired overwrite
                        - Skips partitioned CHIPS cookies instead of flattening them
                        - Reopens Task B's tabs in place once, then retries login
```

Todas as tarefas novas compartilham o perfil padrão do navegador. A navegação humana não envolve nenhuma cópia de cookies, nenhuma condição de corrida e nenhuma pasta extra no disco. O isolamento acontece sob demanda, no momento exato em que um agente está prestes a se autenticar por conta própria: o host bifurca aquela tarefa para o próprio perfil em disco, clona os cookies iniciais com semântica host-only exata (sem incluir cookies particionados CHIPS, em vez de remover o particionamento), reabre as abas daquela tarefa uma vez no mesmo lugar e deixa o agente fazer login sem afetar nenhuma outra tarefa.

## Quatro regras práticas

Se você está desenvolvendo autenticação no navegador para agentes de programação, quatro regras cobrem a maior parte dos pontos críticos:

1. Trave o documento inteiro depois de um preenchimento. Mascarar só a saída das ferramentas deixa abertas a execução de JS, capturas de tela, logs de console, nós de acessibilidade (`<redacted>`) e navegações por URL.
2. Valide toda a cadeia de frames ancestrais pelo DevTools, incluindo iframes fora de processo (OOPIFs), e adote comportamento fail-closed quando não for possível resolver um pai.
3. Separe passkeys de agentes das passkeys de hardware da plataforma. Um `WebAuthn.addVirtualAuthenticator` efêmero via CDP deixa agentes autônomos usarem WebAuthn nos sites escolhidos sem encostar nas chaves do Touch ID, com revogação independente.
4. Evite propagar cookies entre perfis ativos. Compartilhe um perfil padrão para a navegação humana, faça o split sob demanda logo antes de um agente fazer login e preserve o formato host-only (`domain == ""`) versus cookie de domínio sempre que clonar um conjunto de cookies do Chromium.

O modelo de ameaças completo, as notas de implementação e as verificações de QA no Chromium por trás desses padrões estão em código aberto em [BROWSER_VAULT_DESIGN.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_VAULT_DESIGN.md) e [BROWSER_SESSION_ISOLATION.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_SESSION_ISOLATION.md).
