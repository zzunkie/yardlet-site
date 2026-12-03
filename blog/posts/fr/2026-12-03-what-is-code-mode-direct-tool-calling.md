---
title: "Qu'est-ce que « Code Mode » ? Appel direct d'outils contre scripts en bac à sable dans 10 CLI d'agents de codage"
slug: what-is-code-mode-direct-tool-calling
date: 2026-12-03
keywords: "qu est-ce que code mode, MCP Code Mode, Claude Code code mode, CLAUDE_CODE_EXPERIMENTAL_CODE_MODE, direct tool calling, appel direct d outils, CLI d agent de codage, ToolSearch, Codex, OpenCode, efficacité en jetons, Yardlet"
description: "Anthropic a ajouté un Code Mode expérimental à Claude Code (v2.1.323), tandis que Codex, OpenCode et Pi l'incluent déjà par défaut. Ce qu'est vraiment Code Mode, comment 10 CLI d'agents de codage gèrent les outils MCP et ce que 4,459 exécutions en production dans Yardlet ont mesuré."
---

À la mi-novembre, Anthropic a ajouté un **Code Mode** expérimental à Claude Code (`v2.1.323`, derrière `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`), permettant au modèle d'écrire du JavaScript pour exécuter plusieurs appels d'outils en une seule fois au lieu de les lancer tour après tour. Codex, OpenCode et Pi proposent déjà leurs propres versions activées par défaut.

Alors, qu'*est-ce* que Code Mode au juste ? Lorsqu'un agent de codage dialogue avec des outils externes via MCP (navigateurs, messagerie, Slack, suivi de tickets, bases de données), il existe désormais deux manières fondamentalement différentes d'appeler ces outils et d'en lire les résultats : **Direct Tool Calling** (l'appel direct d'outils) et **Code Mode**.

Ces deux approches sont souvent discutées autour du même problème mis en avant partout : des centaines de schémas d'outils qui saturent la fenêtre de contexte dès le premier tour. L'examen de la façon dont 10 CLI d'agents de codage chargent réellement les outils MCP aujourd'hui, combiné aux mesures de 4,459 exécutions de scripts en bac à sable en production, raconte pourtant une autre histoire. La plupart des CLI modernes ont déjà résolu l'inflation des schémas au premier tour. La véritable ligne de partage entre les deux approches porte sur **l'endroit où vivent les résultats intermédiaires des outils et la manière dont les lectures en plusieurs étapes traversent la fenêtre de contexte**.

```diagram tool-calling-modes
Direct Tool Calling (un appel par tour, le résultat brut entre dans le contexte du LLM)
  Modèle -> callTool(A) -> [12 KB brut dans le contexte] -> Modèle -> callTool(B) -> [résultat brut dans le contexte] -> Réponse

Code Mode (plusieurs appels dans le bac à sable, un résultat distillé entre dans le contexte du LLM)
  Modèle -> run_script(JS) -> [Bac à sable : callTool(A) -> filtrer -> callTool(B) -> distiller] -> [650 B de JSON dans le contexte] -> Réponse
```

## Direct Tool Calling contre Code Mode en un coup d'œil

| Dimension | Direct Tool Calling | Code Mode |
| --- | --- | --- |
| **Boucle d'exécution** | Le modèle émet un appel d'outil structuré par tour ; l'hôte l'exécute et renvoie le résultat brut dans le contexte | Le modèle écrit un court script ; le bac à sable enchaîne les appels `callTool()` et renvoie une unique valeur JSON distillée |
| **Où vivent les données intermédiaires** | Dans la fenêtre de contexte du LLM (relues à chaque tour suivant) | Dans la mémoire du bac à sable (libérées dès que le script se termine) |
| **Chargement des schémas** | Immédiat (tous les schémas au tour 1) ou différé via `ToolSearch` / `tool_load` | Deux méta-outils compacts (`search` + `run_script`) remplacent des centaines de schémas |
| **Granularité des approbations** | Approbation native par outil dans la CLI hôte | Doit se situer dans le broker d'outils pour chaque appel *interne* ; approuver l'enveloppe externe est trop grossier |
| **Images et outils à rendu UI** | Prise en charge native (captures d'écran, puces de suggestion et widgets intégrés s'affichent directement) | Peu adapté (les scripts renvoient du JSON distillé et regroupent les appels internes en une seule ligne) |
| **Idéal pour** | Actions ponctuelles, écritures externes exigeant une confirmation claire, captures d'écran, outils d'interface | Chaînes multi-étapes lecture-filtrage-lecture, instantanés volumineux, agrégation inter-services |

Au sein de **Direct Tool Calling**, les clients se répartissent à leur tour entre **chargement immédiat (eager)** (injecter tous les schémas d'outils MCP au premier tour) et **chargement différé (deferred)** (garder les schémas derrière un outil de recherche à la demande jusqu'à ce que le modèle les réclame).

## Comment 10 harness d'agents de codage gèrent réellement les outils MCP

Avant de décider si un serveur MCP ou un espace de travail devrait ajouter Code Mode, il est utile de regarder ce que font déjà les CLI elles-mêmes. L'inspection du code source, des binaires installés et de la documentation de 10 harness d'agents de codage (à la fin novembre 2026) montre que **8 sur 10 évitent déjà le chargement immédiat des schémas MCP par défaut**, répartis en trois groupes :

| Harness | Mode MCP par défaut | Autres modes pris en charge | Détail clé / contrainte |
| --- | --- | --- | --- |
| **Codex** | **Code Mode natif** + différé (`tool_search`) | Appels MCP directs au sein de son propre runtime `exec` | Enchaîne déjà nativement les appels d'outils ; ajouter une enveloppe Code Mode externe en imbrique une dans une autre |
| **OpenCode** (2.4.1) | **Code Mode natif** (`execute` + catalogue d'environ ~2k jetons) | Exposition directe via `codemode: false` par serveur dans la configuration utilisateur | Bascule vers un `search(...)` global lorsque le catalogue déborde ; `codemode: false` ne peut pas être transmis via ACP |
| **Pi** (1.6.1) | **Code Mode natif** (`searchTools()`) | Mode `deferred` (`tool_search`) et mode direct via configuration ou extension | N'ajoute par défaut qu'une seule ligne par serveur MCP au prompt système |
| **Claude Code** | **Direct différé** (`ToolSearch`) | Code Mode local expérimental (`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, `v2.1.323+`, terminal interactif uniquement) ; `anthropic/alwaysLoad: true` ; serveurs MCP Code Mode externes | Code Mode local désactivé par défaut ; dans les sessions standard ou SDK, seuls les outils `alwaysLoad` chargent leurs schémas complets au premier tour |
| **Grok Build** (1.0.92) | **Direct différé** (`search_tool` / `use_tool`) | Toujours activé en mode local ; injecte le résumé `instructions` du serveur | Recherche de schémas BM25 top-5 ; aucun indicateur de métadonnées `alwaysLoad` |
| **Hermes** (0.21.2) | **Direct différé** (`tool_search: auto`) | Peut être désactivé dans `config.yaml` (retour au chargement immédiat) | L'index différé est plafonné au minimum entre 4,000 jetons et 5% du contexte |
| **Kiro CLI** (3.6.1, V3) | **Direct différé** (`tool_load` / `tool_call`) | Épinglage d'outils précis via `toolSearch.neverDefer` dans la configuration utilisateur | Charge les schémas d'outils MCP à la demande par défaut ; ne lit pas `_meta` `alwaysLoad` |
| **Cursor Agent** | **Direct différé** (`get_mcp_tools` / `call_mcp_tool`) | MCP par fichier de configuration (`mcp.json`) et `session/new` via ACP | Écrit les fichiers JSON de schémas d'outils dans le dossier MCP du projet |
| **Antigravity CLI** (1.5.17) | **Paresseux pour les fichiers de configuration ; immédiat pour ACP `session/new`** | Chargement paresseux `call_mcp_tool` + `antigravity/alwaysLoad` sur les serveurs `mcp_config.json` | Les serveurs ACP sont forcés en chargement immédiat et partagent un `customization-token-budget` de 20,000 jetons avec les skills et les sous-agents ; en cas de dépassement, il supprime silencieusement les éléments *les plus volumineux* en premier |
| **Kimi Code** (0.36.0) | **Direct immédiat** | `tool-select` expérimental sur option (`KIMI_CODE_EXPERIMENTAL_TOOL_SELECT`) | Envoie tous les schémas d'outils MCP à chaque tour sauf si l'indicateur expérimental et la capacité du fournisseur sont activés |

Ce détail d'Antigravity sur ACP passe facilement inaperçu jusqu'au jour où il casse une session en direct. Comme son budget partagé de 20,000 jetons couvre à la fois les skills, les workflows, les sous-agents et les serveurs MCP, et que sa routine de troncature supprime d'abord les éléments les plus gros, l'ajout de quelques centaines d'octets dans des descriptions de paramètres a suffi une fois à faire dépasser le budget restant et à supprimer silencieusement nos 12 outils les plus volumineux (`create_task`, `create_scheduled_task`, `spawn_task`, `run_agent`, `browser_snapshot`, `list_tasks` et six autres) sans aucune erreur.

## Le MCP Code Mode de Yardlet et ce que 9 jours de mesures ont montré

Dans [Yardlet](https://github.com/zzunkie/yardlet) (une application Mac native, gratuite et open source qui exécute ces CLI côte à côte), un espace de travail peut se connecter à des services MCP locaux et distants aux côtés des outils de navigateur, de session et de planification propres à Yardlet. Comme le Code Mode expérimental d'Anthropic est limité aux sessions de terminal interactif et ne fonctionne ni en `stream-json` ni dans les sessions encapsulées sur bureau, et que des harness comme Antigravity CLI et Kimi Code n'ont aucun Code Mode natif, nous avons implémenté Code Mode au niveau du serveur MCP (`CodeModeToolCatalog.swift` et `CodeModeRunner.swift`) :

- **`search_yardlet_tools` :** renvoie du JSON structuré (`{count, groups, tools}`), incluant le `inputSchema` complet dès que 10 outils ou moins correspondent, et des résumés compacts sur une ligne sinon.
- **`run_yardlet_script` :** exécute le JavaScript rédigé par le modèle dans un bac à sable macOS `JavaScriptCore` isolé avec un pont synchrone `callTool(name, args)`, sans API système de fichiers ni réseau, un plafond de 20 appels et un délai d'expiration par défaut de 30 secondes (60s maximum).

Lorsque Code Mode est actif, les outils de connecteurs sont remplacés dans `tools/list` par ces deux méta-outils, tandis que les outils principaux de Yardlet restent exposés directement (et `callTool()` peut toujours appeler aussi bien les outils principaux que les connecteurs).

### Jetons du premier tour : un `tools/list` réduit de 90%, presque 0% d'économie au tour 1

Avec 9 services connectés (Gmail, Calendar, Drive/Docs/Sheets/Slides, Mail, Slack, Linear, Notion, GitHub et Stripe) totalisant 280 outils de connecteurs plus 58 outils principaux, activer Code Mode a fait chuter `tools/list` de **644.3 KB** (~160k à 184k jetons) à **65.3 KB**, soit une baisse de **89.9%**.

Pourtant, lorsque nous avons mesuré des sessions comparables avant et après activation de Code Mode (en dédupliquant les chemins de transcription liés symboliquement via `realpath`), les jetons d'entrée réels du premier tour ont à peine bougé :

| Harness | Taille de `tools/list` (9 services) | Médiane des jetons d'entrée au tour 1 (OFF -> ON) | Pourquoi |
| --- | --- | --- | --- |
| **Claude Code** | 644.3 KB -> 65.3 KB (-89.9%) | 62,864 -> 61,482 (-2.2%, création de cache 34,825 -> 32,579) | `ToolSearch` natif retenait déjà 336 schémas sur 338 ; Code Mode n'a retiré que des lignes de noms différés |
| **Codex** | 643.4 KB -> 64.4 KB (-90.0%) | 24,568 -> 25,220 (0% d'économie) | Exécute déjà son propre code mode natif et diffère les schémas MCP |
| **Antigravity CLI** | 39.5 KB -> 39.7 KB (+0.5%) | Aucune réduction de schémas | Les connecteurs y étaient déjà regroupés derrière une passerelle à 2 outils |

Cela correspond exactement à l'audit des 10 CLI ci-dessus : si votre CLI hôte diffère déjà les schémas, Code Mode ne vous apportera pas de gain spectaculaire en jetons au premier tour.

### Résultats en cours de conversation : 4,459 exécutions et des charges utiles 5.3x plus petites

Le vrai gain est apparu *pendant* les conversations, pas au premier tour. Sur 9 jours de transcriptions de production sur mon Mac Studio (du 24 novembre à 19:35 KST au 3 décembre, dédupliquées par `realpath` et `tool_use.id`), Code Mode a enregistré **4,459 exécutions de scripts en bac à sable** :

| Harness (24 nov au 3 déc) | Appels `run_yardlet_script` | Appels `search_yardlet_tools` | Sessions utilisant Code Mode |
| --- | --- | --- | --- |
| **Claude Code** | **3,548** | **590** | **145** |
| **Antigravity CLI** | **911** | **597** | **192** |
| **Codex** | **0** | **0** | **0** |

En regardant de près les **3,548 exécutions de Claude Code** :

- **60.0% (2,130 sur 3,548)** ont enchaîné au moins deux appels `callTool()` ou exécuté une boucle en un seul tour (`6,577` appels internes statiques au total).
- **Le taux d'erreur était de 2.4%** (84 sur 3,547 résultats d'outils).
- **La charge utile moyenne des résultats a chuté de 81.1% (5.3x plus petite) :** `run_yardlet_script` a renvoyé une moyenne de **2,278 octets** (médiane **651 B**, p90 **6,462 B**), contre une moyenne de **12,028 octets** (médiane **178 B**, p90 **13,328 B**) sur **79,307** appels directs `mcp__yardlet__*` au cours de la même période.

Une nuance honnête sur cette comparaison : les appels directs affichent une médiane minuscule (178 B) parce que des actions simples comme des clics ou de courtes attentes renvoient des accusés de réception minimaux. L'engorgement du contexte provient de la longue traîne d'instantanés de navigateur, de fils d'e-mails et d'historiques Slack qui pousse la moyenne directe à 12 KB et le p90 à 13.3 KB. Code Mode coupe cette traîne en deux tout en regroupant les chaînes multi-étapes lecture-filtrage-lecture en un seul tour.

Plus révélateur encore : *quels* outils Claude Code a choisi d'appeler dans `run_yardlet_script` :

| Préfixe d'outil interne dans `run_yardlet_script` | Nombre statique de `callTool()` (Claude Code, 9 jours) |
| --- | --- |
| `browser_*` | **3,129** |
| `gmail_*` | **794** |
| `slack_*` | **742** |
| `list_*` (tâches, projets, planifications) | **662** |
| `send_*` (messages inter-tâches) | **466** |
| `read_*` (tâches, terminal) | **291** |
| `wait_*` / `linear_*` / `archive_*` / `create_*` | **280** cumulés |

Nous avions initialement ajouté Code Mode pour masquer les schémas de connecteurs. Pourtant, **près de la moitié de tous les appels internes depuis des scripts concernaient des outils `browser_*`**, même si tous les outils de navigateur restaient exposés directement sur `tools/list`. Avec les deux options disponibles, le modèle a spontanément fait passer l'inspection d'instantanés bruyants et les lectures multi-onglets par JavaScript, tout en laissant les actions simples ponctuelles sur des appels directs.

Codex a appelé `run_yardlet_script` **0** fois sur ces mêmes 9 jours, confirmant qu'imbriquer une enveloppe MCP Code Mode dans un harness doté de son propre code mode natif n'apporte rien.

## Trois limites structurelles de Code Mode

Le déploiement de Code Mode en production a également révélé trois contraintes que Direct Tool Calling ne rencontre pas :

1. **L'autorisation doit passer à l'intérieur du broker pour chaque appel interne.** En Direct Tool Calling, la CLI hôte distingue `gmail_read_thread` de `gmail_send_message` et sollicite l'utilisateur en conséquence. En Code Mode, l'hôte ne voit que `run_yardlet_script`. Si un utilisateur accorde une approbation au niveau de la session sur un script en lecture seule, la CLI externe ne peut plus séparer les lectures ultérieures des écritures externes. Dans Yardlet, chaque `callTool()` interne passe donc par l'autorisation propre du broker : les services en lecture seule demandent une fois par tâche, chaque écriture externe, modification de planification ou remplissage d'identifiants demande à chaque appel (sans autorisation globale de session), et les tâches `Plan` / `:read-only` refusent strictement les appels internes modifiant l'état, même à l'intérieur d'un script.
2. **Le double chargement différé gaspille des tours supplémentaires.** Au départ, `search_yardlet_tools` et `run_yardlet_script` n'étaient pas marqués `alwaysLoad: true` et les recherches par catégorie renvoyaient du texte brut. Claude Code dépensait un tour `ToolSearch` supplémentaire rien que pour trouver l'outil de recherche, et les scripts attendant du JSON recevaient `{text: "..."}`. Marquer les deux méta-outils `alwaysLoad: true` et renvoyer du JSON structuré (avec `inputSchema` intégré lorsque 10 outils ou moins correspondent) a supprimé ce saut inutile.
3. **Les images et les outils à rendu UI doivent rester directs.** Un pont de script qui distille la sortie en JSON retire les images binaires (captures d'écran) et dissimule les appels individuels derrière une seule ligne `run_script`. Les outils dont l'appel direct dessine de l'interface dans la transcription, comme les puces de suggestion de tâches (`spawn_task`) et les widgets HTML intégrés (`show_widget`), ne s'affichent pas depuis un script. Yardlet les exclut de `search_yardlet_tools` et les refuse dans `callTool()` afin que le modèle les appelle directement.

## Choisir entre les deux

Aucun mode ne remplace l'autre :

| Situation | Meilleur choix |
| --- | --- |
| Action ponctuelle, écriture externe demandant une confirmation claire, capture d'écran ou outil à rendu UI | **Direct Tool Calling** |
| Chaîne multi-étapes lecture-filtrage-lecture sur des instantanés volumineux, journaux, e-mails ou fils Slack | **Code Mode** |
| La CLI hôte dispose déjà d'un code mode natif (Codex, OpenCode, Pi) | **Direct / natif** (ne pas imbriquer d'enveloppes) |
| La CLI hôte charge les schémas MCP de façon immédiate (Antigravity ACP, Kimi Code) ou branche 30+ outils de connecteurs sur une CLI différée | **Code Mode** (avec approbations du broker par appel interne) |

C'est pourquoi le réglage de Yardlet `Settings > General > Tasks > MCP Code Mode` (`CodeModePreference`) est défini par défaut sur **`Auto`** plutôt que comme un interrupteur global : **Off** pour Codex et Pi, **On** à partir de 30+ outils de connecteurs pour Claude Code, et **On** dès le premier connecteur pour Antigravity et les autres harness. L'implémentation est open source dans [Yardlet](https://github.com/zzunkie/yardlet) ([yardlet.app](https://yardlet.app)).
