---
title: "Google Workspace MCP en détail : tarifs, OAuth Personal Mode, Form Elicitation et conditions IA 2027"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, tarifs Google Workspace MCP, Google Workspace MCP Personal Mode, OAuth Google Workspace MCP, is_agentic, Workspace AI Tools Addendum 2027, MCP Form Elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "Analyse sourcée des serveurs Workspace MCP officiels en GA : pourquoi 5,000 unités par jour ne représentent que 500 recherches Gmail, comment fonctionnent Scaled Tier et CASA, les limites d'OAuth en Personal Mode, le Form Elicitation sans état et l'AI Tools Addendum de février 2027."
---

Le 24 novembre 2026, Google a passé en disponibilité générale (GA) neuf serveurs officiels Workspace pour le Model Context Protocol (MCP) ainsi que la CLI Workspace (`gwscli`). L'annonce met en avant trois promesses séduisantes : un palier gratuit de 5,000 requêtes par jour, une configuration OAuth Personal Mode sur une seule page et une vérification OAuth allégée.

Lorsque nous avons migré un client d'agent de bureau local et audité la façon dont les applications d'agents multi-utilisateurs se connectent à Google Workspace, les sources primaires (`workspace.google.com/terms/ai-tools/`, `developers.google.com/workspace/guides/quota-pricing`, `gmail/api/guides/quotas`) ainsi que nos tests directs sur `/mcp/v1` ont révélé six contraintes d'architecture faciles à manquer tant qu'on n'est pas à mi-chemin de l'implémentation.

```diagram gws-mcp-tracks
Application OAuth publique partagée :
  Client is_agentic -> Standard Tier (5,000 unités/jour = 500 recherches Gmail au total) -> Scaled Tier (0 unité MCP gratuite, $5/1k recherches sur la carte du développeur + CASA annuel)

Personal Mode par compte + interface humaine séparée :
  Interface humaine (ID Standard, Calendar REST / IMAP) -> Personal Mode par compte (is_agentic=true, 5,000 unités gratuites/utilisateur) -> /mcp/v1 sans état + Form Elicitation ($0/an, sans CASA)
```

## Les neuf serveurs Workspace MCP en GA et la prise en charge des comptes `@gmail.com`

Nous avons interrogé directement tous les points de terminaison officiels en GA (`POST /mcp/v1`, `tools/list` et `/.well-known/oauth-protected-resource/mcp/v1`) le 28 novembre 2026.

| Service | Point de terminaison officiel | Outils `/mcp/v1` | Outils `/mcp/v1self` | `@gmail.com` personnel |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | Pris en charge |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | Pris en charge |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | Pris en charge |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | Pris en charge |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | Pris en charge |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | Pris en charge |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | Lecture seule (4 outils d'écriture exigent Workspace) |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | Pris en charge |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | Non proposé | Profil et contacts (`search_directory_people` exige Workspace) |

Trois petits détails évitent des heures de débogage :

- **Le nom d'hôte de People rompt la convention.** `peoplemcp.googleapis.com` renvoie 404 ; l'hôte actif est `people.googleapis.com/mcp/v1`.
- **Deux services restent en Developer Preview.** Classroom (`classroommcp.googleapis.com`) et Universal Search (`workspacemcp.googleapis.com`) demandent toujours une inscription à la preview.
- **Les comptes `@gmail.com` classiques fonctionnent presque partout.** Un domaine Google Workspace payant n'est plus requis pour utiliser Workspace MCP. Seuls cinq outils exigent un compte Workspace payant : les quatre outils d'écriture de Chat (`send_message`, `mark_as_read`, `mark_as_unread`, `update_notification_settings`) et `search_directory_people`.

## Tarifs et quotas : pourquoi « 5,000 requêtes/jour » équivalent à 500 recherches Gmail

Google découpe l'usage de Workspace MCP en deux paliers : **Standard Tier** (gratuit, sans compte de facturation) et **Scaled Tier** (facturation à l'usage à partir du 1er avril 2027).

Le plafond affiché du Standard Tier est de **5,000 unités de facturation par jour, par projet Google Cloud et par produit**. Dès que plusieurs utilisateurs partagent un même projet OAuth, deux clauses de la documentation des quotas bouleversent complètement le calcul :

1. **Chaque recherche Gmail consomme 10 unités.** Dans [Quotas de l'API Gmail et du serveur MCP](https://developers.google.com/workspace/gmail/api/guides/quotas), `search_threads` et `list_drafts` coûtent 10 unités de facturation par appel. Sur un projet partagé en Standard Tier, tous les utilisateurs réunis disposent de **500 recherches Gmail par jour** avant que toute l'application ne reçoive `429 RESOURCE_EXHAUSTED`.
2. **Le Scaled Tier ramène le quota MCP gratuit à zéro.** Les API REST directes conservent de vastes enveloppes gratuites quotidiennes en Scaled Tier (par exemple entre 1 million et 70 millions d'unités par jour pour Gmail REST, et 1 million pour Calendar REST). Dès qu'un projet passe en Scaled Tier, **les serveurs MCP Gmail, Calendar et Drive tombent à 0 unité gratuite par jour** : la facturation au compteur démarre dès le tout premier appel `2xx` (`$0.10` à `$0.50` pour 1,000 unités de facturation, soit `$5.00` pour 1,000 appels `search_threads`).

Pour un SaaS cloud payant, on peut plafonner les clients et intégrer le coût du Scaled Tier dans l'abonnement. Pour une application desktop gratuite ou open source, embarquer un projet OAuth commun mène droit dans le mur : le Standard Tier plafonne à 500 recherches Gmail globales par jour, et le Scaled Tier impute les boucles d'agents d'inconnus directement sur la carte bancaire du mainteneur.

## OAuth, `is_agentic`, CASA et limites du Personal Mode

### Pas de Dynamic Client Registration (RFC 7591 / CIMD)

Le serveur d'autorisation de Google (`accounts.google.com/.well-known/oauth-authorization-server`) n'expose ni `registration_endpoint` ni CIMD. Chaque client MCP doit s'appuyer sur un client OAuth Google Cloud pré-enregistré.

### Séparation obligatoire entre identifiants Agentic et Standard

La console Google Cloud ajoute une case à cocher sur les clients OAuth : **Use this client for an AI-powered agent** (`is_agentic`). Les clients `Desktop app` (boucle locale `127.0.0.1` + PKCE, jetons de rafraîchissement hors ligne par défaut) et `Web application` la prennent tous les deux en charge.

- Si vous appelez `/mcp/v1` avec un client OAuth standard (`is_agentic = false`), l'échange de jetons réussit (`200 OK`), puis les appels MCP échouent sur une erreur d'authentification (`invalid token`).
- Si votre produit combine une interface pilotée par un humain (comme une boîte de réception ou un onglet agenda classique appelant les API REST) et des flux d'agents IA, la politique OAuth de Google impose **deux identifiants client distincts** : un identifiant Standard pour l'interface humaine et un identifiant Agentic réservé aux appels d'agents et MCP.

### Les serveurs MCP officiels ne dispensent pas les apps External publiques de CASA

L'article GA indique que les serveurs MCP officiels « facilitent la vérification OAuth, les évaluations Cloud Application Security Assessments et les revues de sécurité en entreprise ». Faciliter ne veut pas dire exempter.

Selon la [Google Workspace User Data and Developer Policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy) (qui mentionne explicitement les **MCP** aux côtés des API), toute application External publique demandant des scopes restreints (`gmail.modify`, `drive.readonly`) reste soumise à une vérification OAuth complète et à un audit de sécurité **CASA** annuel (à partir d'environ $500 à $675+ par an au niveau AL1, davantage si Google bascule l'application en AL2). Les applications MCP publiques doivent aussi filtrer les prompts et les réponses contre l'injection de prompt, via Google Cloud Model Armor ou via une défense interne documentée assortie d'une acceptation explicite du risque par l'utilisateur.

Un détail opérationnel de la FAQ OAuth prend souvent les équipes par surprise : si une application en cours de vérification est **rejetée** (par exemple après un délai CASA dépassé), Google ne revient pas simplement au plafond non vérifié de 100 utilisateurs. L'accès OAuth aux scopes sensibles ou restreints non approuvés cesse tout simplement de fonctionner.

### Personal Mode : prise en main rapide, mais une contrainte stricte

Pour un usage individuel, Google fournit un lien direct Personal Mode sur une seule page. Il crée ou sélectionne un projet, active les API Workspace et les services MCP, coche `is_agentic` et délivre un client OAuth Desktop sans vérification d'application, sans CASA, sans écran d'avertissement « application non vérifiée » et sans expiration de 7 jours des jetons de rafraîchissement :

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Le Personal Mode donne à chaque utilisateur son propre quota Standard Tier gratuit de 5,000 unités par jour et par produit. La contrepartie est stricte : **un client Personal Mode n'accepte que la connexion du compte Google exact qui l'a créé.** Tenter d'autoriser un deuxième compte `@gmail.com` ou professionnel sur le même client échoue immédiatement avec `error=client_user_mismatch`. Ce choix est irréversible (un projet Personal ne peut pas devenir External ni Internal par la suite), et les administrateurs Workspace d'entreprise qui bloquent la création de projets GCP (`resourcemanager.projects.create`) imposent toujours une application interne d'organisation ou une validation administrateur.

Tout outil desktop qui gère plusieurs comptes Google doit donc stocker les identifiants du client OAuth **par compte Google**, et non sous la forme d'un identifiant global unique.

## Calendrier du Workspace AI Tools Addendum 2027

Le [Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/) (mis à jour le 24 novembre 2026) fixe trois échéances fermes :

| Date | Étape | Effet concret |
| --- | --- | --- |
| **2026-11-24** | Lancement GA | 9 serveurs MCP et `gwscli` en GA ; Standard Tier à 5,000 unités/jour actif. |
| **2027-02-01** | Entrée en vigueur et application | Les agents IA et les harness IA doivent accéder aux services Workspace via Google MCP ou `gwscli` (les appels REST directs et l'obfuscation sont interdits). Les appels REST directs agentiques sont ramenés aux quotas Standard Tier même sur les projets Scaled. |
| **2027-04-01** | Quotas complets et facturation Scaled | Les projets non migrés retombent sous les limites Standard (`403`/`429`). La facturation à l'usage du Scaled Tier démarre, avec 0 unité MCP gratuite par jour sur Gmail, Calendar et Drive. |

Deux articles de l'Addendum pèsent sur l'architecture au-delà du transport :

- **Périmètre de « GWS Service » et d'« AI Harness ».** La section 1 couvre tout agent IA ou toute couche d'orchestration (« AI Harness ») qui accède aux services Workspace (Gmail, Drive, Docs, Sheets, Slides, Calendar, Chat, Tasks, Meet, Keep, Forms). Google Analytics et Google Ads ne sont pas des services Workspace et ne sont pas concernés. Les onglets d'interface humaine sans modèle dans la boucle peuvent continuer à appeler les API REST directes via un identifiant client Standard séparé.
- **Plafond de 30 jours sur les données techniques dérivées et purge immédiate à la déconnexion.** La section 2 interdit de conserver des données utilisateur Workspace en dehors des tâches actives autorisées par l'utilisateur, plafonne la conservation des informations techniques dérivées (embeddings, index mémoire, graphes d'organisation) à **30 jours**, interdit l'entraînement ou la distillation de modèles et exige la suppression des données utilisateur et des informations techniques dérivées dès qu'un utilisateur se déconnecte ou révoque l'accès.

La rédaction de cette section 2 laisse une vraie zone grise aux développeurs. La plupart des utilisateurs partent naturellement du principe que les e-mails et fichiers stockés dans Gmail et Drive leur appartiennent, ou appartiennent à leur entreprise, et veulent qu'un agent s'en souvienne ou les indexe sur plusieurs semaines de travail. L'Addendum trace pourtant une limite face à tout outil IA tiers qui réplique des données Workspace dans une mémoire persistante ou un index RAG durable, et le texte ne mentionne aucune exemption explicite pour la mémoire interne d'un agent propre à une organisation ni pour les fichiers de transcription locaux d'un agent de codage sur le Mac d'un utilisateur. Tant que Google ne clarifie pas ces cas limites, l'architecture la plus sûre consiste à appliquer le TTL de 30 jours et la purge immédiate à la déconnexion sur chaque cache, index et jeton que votre application contrôle, et à privilégier des lectures à la demande sans état via `/mcp/v1` plutôt qu'une synchronisation continue en arrière-plan.

## Quatre pièges protocolaires rencontrés sur `/mcp/v1`

Même une fois OAuth et la facturation réglés, appeler les points de terminaison `/mcp/v1` de Google fait ressortir quatre particularités qu'il vaut mieux traiter dès le départ.

1. **Protocole sans état en `POST` uniquement et déclaration d'elicitation obligatoire dans `_meta`.** `/mcp/v1` rejette `GET` (`405`), n'utilise aucun `Mcp-Session-Id`, attend `MCP-Protocol-Version: 2026-07-28` et exige `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }` sur chaque `tools/call`. Sans cette déclaration, tout appel sensible (envoyer un e-mail externe, modifier un événement partagé ou mettre un fichier à la corbeille) échoue aussitôt avec l'erreur JSON-RPC `-32021` (`MissingRequiredClientCapability`). Basculer sur `/mcp/v1self` évite l'elicitation, mais le `/mcp/v1self` de Gmail retire cinq outils dont `send_message`, `reply` et `forward`. Les plateformes multi-utilisateurs qui refusent par principe les invites `input_required` pilotées par le serveur se heurtent frontalement à ce compromis.
2. **Double carte d'approbation et format peu intuitif du payload `DENY_ONCE`.** Lorsque `/mcp/v1` renvoie `resultType: "input_required"`, il joint une invite Markdown, un jeton `requestState` et des choix (`ALLOW_ONCE`, `DENY_ONCE`, `ALLOW_TOOL_ALWAYS`, `ALLOW_AUDIENCE_ALWAYS`, `ALLOW_RESOURCE_ALWAYS` valables jusqu'à 90 jours). Si votre client affiche déjà sa propre carte de confirmation d'écriture avant d'appeler `/mcp/v1`, l'utilisateur voit deux cartes par e-mail et l'invite locale bloque les autorisations de 90 jours de Google. Le payload de relance demande aussi de la vigilance : choisir `DENY_ONCE` envoie tout de même `"action": "accept"` avec `"content": { "approval_choice": "DENY_ONCE" }`, tandis que fermer la carte envoie `"action": "cancel"`, et la deuxième requête doit renvoyer exactement les mêmes `name` et `arguments` avant l'expiration de `requestState`.
3. **Double activation d'API et dump de schéma `403` de 50 KB.** Un projet Google Cloud doit activer **à la fois** l'API REST du produit (`gmail.googleapis.com`) et le service MCP associé (`gmailmcp.googleapis.com`). Si l'un des deux est désactivé, `/mcp/v1` peut renvoyer un HTTP `403` contenant un dump complet `{"result":{"tools":[...]}}` dans le corps de l'erreur. Tronquez ce payload avant de le journaliser ou de renvoyer l'erreur au modèle.
4. **Aucune suppression définitive et jeux d'outils Docs/Slides réduits.** Google bloque la suppression définitive pour les agents tiers côté serveur (la mise à la corbeille demande toujours confirmation une fois). Vérifiez aussi la parité des outils avant de migrer des intégrations REST existantes : `docsmcp` n'expose que 2 outils et `slidesmcp` seulement 4, bien moins que les API REST complètes de Docs et Slides.

## Choisir la bonne architecture selon le type d'application

| Type d'application | Configuration OAuth et transport recommandée | Principal compromis |
| --- | --- | --- |
| **Application desktop gratuite / open source** | Retirer les scopes restreints de toute application OAuth intégrée (ne garder que les scopes d'interface humaine gratuits et sans CASA, comme Calendar REST si besoin). Router tous les outils Workspace d'agent vers `/mcp/v1` via des **liens Personal Mode par compte** (`clientType=desktop&isAgent=true`) et prendre en charge les mots de passe d'application IMAP pour un onglet messagerie humain. | L'utilisateur parcourt une seule fois une configuration Google Cloud d'une page par compte, en échange d'un coût de $0, d'aucun CASA, d'aucun écran d'avertissement et de 5,000 unités gratuites par jour et par compte. |
| **Agent interne d'une seule entreprise** | Créer un unique client OAuth Google Workspace **Internal** (`is_agentic = true`) dans l'organisation GCP de l'entreprise. | Exempté de vérification OAuth et de CASA, mais nécessite la facturation Scaled Tier si le trafic de l'organisation dépasse 5,000 unités/jour/produit, ainsi que les contrôles de conservation de 30 jours et de purge à la déconnexion de la section 2. |
| **SaaS cloud multi-tenant payant** | Application OAuth External publique avec clients Standard (interface) et Agentic (MCP) séparés, audit CASA AL1/AL2 annuel, filtrage contre l'injection de prompt et interface Form Elicitation `/mcp/v1`. | Connexion directe en un clic pour les clients, mais vous assumez les frais annuels CASA et les frais MCP à l'appel du Scaled Tier dès le 1er avril 2027. |

Nous avons retenu la première architecture dans [Yardlet](https://yardlet.app/fr/), une application Mac native gratuite sous licence MIT qui fait tourner côte à côte Claude Code, Codex, Antigravity, OpenCode et d'autres CLI d'agents de codage : l'interface Agenda intégrée reste sur un client REST Standard gratuit, tandis que les six services Workspace utilisés par les agents se connectent directement aux serveurs `/mcp/v1` de Google avec un OAuth Personal Mode par compte et des cartes natives d'approbation Form Elicitation.
