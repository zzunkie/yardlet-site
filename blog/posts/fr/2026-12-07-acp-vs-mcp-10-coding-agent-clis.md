---
title: "ACP, MCP et protocoles natifs : comment 10 CLI d'agents de codage parlent aux éditeurs et applications de bureau"
slug: acp-vs-mcp-10-coding-agent-clis
date: 2026-12-07
keywords: "ACP vs MCP, Agent Client Protocol, protocole CLI agent de codage, Claude Code stream-json, Codex app-server, OpenCode ACP, Antigravity ACP, Pi RPC, injection MCP par session, Yardlet"
description: "La plupart des explications s'arrêtent à « MCP pour les outils, ACP pour les éditeurs ». L'examen de 10 CLI d'agents de codage en production montre quatre familles de protocoles, les écarts entre implémentations ACP sur l'injection MCP et les permissions, et comment brancher des outils sans éditer la configuration utilisateur."
---

La plupart des articles qui comparent **ACP (Agent Client Protocol)** et **MCP (Model Context Protocol)** s'arrêtent à un schéma propre : MCP relie un agent à des outils et des données, tandis qu'ACP relie un éditeur de code ou une application de bureau à l'agent lui-même.

Sur le papier, cette séparation tient. Dès que vous reliez dix CLI d'agents de codage dans une même application de bureau native sans modifier les fichiers de configuration de chaque CLI, la réalité devient plus contrastée. Seules six des dix CLI parlent ACP, les deux plus répandues (**Claude Code** et **Codex**) emploient chacune leur propre protocole JSON, et même parmi les six implémentations ACP, l'injection MCP par session, le chargement différé des outils, les permissions et les mises à jour de plan diffèrent assez pour casser un client naïf.

```diagram protocol-layers
Desktop App / Editor (UI, approvals, session list, worktrees)
  |
  |-- Host-to-Agent Protocol (4 wire families in production)
  |     1. ACP (JSON-RPC/stdio): OpenCode, Antigravity, Kimi, Grok, Hermes, Kiro
  |     2. Codex App Server (JSON-RPC/stdio): codex app-server --stdio
  |     3. Stream-JSON NDJSON: Claude Code, Cursor Agent (--print)
  |     4. Pi RPC (JSON-RPC/stdio): pi --mode rpc
  |
  v
Coding Agent CLI (owns model loop, sign-in, local session store)
  |
  |-- Agent-to-Tool Protocol: MCP (stdio / HTTP / 2026-07-28 stateless)
  v
External & Local Tools (browsers, GitHub, Slack, Google Workspace, databases)
```

## Pourquoi les protocoles structurés ont remplacé la lecture du terminal

Les premiers espaces de travail multi-agents lançaient chaque CLI dans un pseudo-terminal (PTY) et analysaient la sortie d'écran ANSI. Un wrapper PTY va vite à prototyper, mais il montre ses limites dès qu'une application hôte veut afficher des diffs natifs, des cartes d'approbation structurées, la consommation de jetons par tour ou l'avancement d'une liste de tâches. Chaque CLI remanie régulièrement sa mise en page dans le terminal, et un flux PTY ne sépare pas proprement les arguments d'outils, les choix de permission et le texte de l'assistant.

Les protocoles structurés sur stdio règlent ce contrat. L'application hôte lance le binaire CLI installé par l'utilisateur avec une option lisible par machine, échange des trames JSON sur `stdin` et `stdout`, et laisse `stderr` aux diagnostics. L'agent garde sa propre connexion, sa boucle modèle et son stockage de sessions natif, tandis que l'hôte reçoit des événements typés pour les fragments de texte, les appels d'outils, les demandes de permission et les étapes de plan.

## Comment 10 CLI d'agents de codage parlent réellement à un hôte

L'examen des binaires installés, du code source et des adaptateurs en production sur 10 CLI d'agents de codage (au début décembre 2026, lors du développement de [Yardlet](https://github.com/zzunkie/yardlet)) fait apparaître quatre familles de protocoles distinctes plutôt qu'un standard unique :

| CLI (vérifiée déc. 2026) | Commande de lancement | Protocole filaire | Voie MCP par session (sans éditer la config) | Instructions système par session | Événement de plan / liste de tâches |
| --- | --- | --- | --- | --- | --- |
| **Codex** (`0.174.0`) | `codex app-server --stdio` | JSON-RPC spécifique (`app-server`) | `config` de thread (`mcp_servers`) dans `thread/start`, `resume`, `fork` | Champ d'instructions du thread | `tools.update_plan` (désactivé par défaut depuis `0.152.0`) |
| **Claude Code** (`2.1.337`) | `claude --input-format stream-json --output-format stream-json --permission-prompt-tool stdio` | NDJSON spécifique (`stream-json`) | `--mcp-config <private.json>` + `--settings` (`deniedMcpServers`) | `--append-system-prompt` | Appels natifs à l'outil `TaskCreate` |
| **OpenCode** (`2.4.5`) | `opencode acp` | ACP (JSON-RPC / stdio) | `mcpServers` dans `session/new` et `session/load` (`stdio`, `http`) | Aucune sans fichiers | Mise à jour ACP standard `plan` |
| **Antigravity CLI** (`1.5.25`) | `agy acp` (à partir de `1.4.11+`) | ACP (JSON-RPC / stdio) | `mcpServers` dans `session/new` et `session/load` | `systemPrompt.append` | Appels à l'outil `update_steps` (pas `plan` ACP) |
| **Kimi Code** (`0.36.0`) | `kimi acp` | ACP (JSON-RPC / stdio) | `mcpServers` éphémères dans `session/new` (`session/fork` les ignore) | Aucune sans fichiers | Mise à jour ACP standard `plan` |
| **Grok Build** (`1.0.104`) | `grok agent stdio` (aussi `serve` / `headless` / `leader`) | ACP (JSON-RPC / stdio) | `mcpServers` dans `session/new` et `session/load` ; `--plugin-dir` par processus | `_meta.rules` (ACP) / `--rules` | Mise à jour ACP standard `plan` |
| **Hermes Agent** (`0.21.2`) | `hermes acp` | ACP (JSON-RPC / stdio) | `mcpServers` dans `session/new`, `load`, `resume` (portée session) | Aucune sans fichiers | Mise à jour ACP standard `plan` |
| **Kiro CLI** (`3.8.2`, V3) | `kiro-cli acp --agent-engine v3` | ACP (JSON-RPC / stdio) | `mcpServers` dans `session/new` et `session/load` | Aucune sans fichiers | Mise à jour ACP standard `plan` |
| **Pi** (`1.6.1`) | `pi --mode rpc` | JSON-RPC spécifique (`--mode rpc`) | `pi -e <private.cjs>` appelant `pi.registerMcpServer()` | `--append-system-prompt` | Événements d'extension / d'outils |
| **Cursor CLI** (`agent` / `cursor-agent`, `2026.11.22`) | `agent --print --output-format stream-json` (plus `agent acp` masqué) | NDJSON spécifique (`stream-json`) + sous-commande ACP masquée | Aucune en mode `--print` (`agent acp` accepte `mcpServers`) | Aucune en mode `--print` | Événements de flux d'outils |

Deux constats ressortent tout de suite de ce tableau. D'abord, **JSON-RPC sur stdio a remporté la couche transport**, même là où les schémas diffèrent. Ensuite, **les instructions système par session restent rares** : seules cinq des dix CLI laissent un hôte transmettre des consignes temporaires pour la session sans écrire de fichiers dans le dépôt ou dans le répertoire personnel de l'utilisateur.

## Là où les implémentations ACP divergent en pratique

ACP spécifie un cycle de vie clair (`initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel` et `session/request_permission`) et exige des serveurs MCP stdio dans `mcpServers`. Faire tourner six CLI ACP côte à côte met au jour cinq écarts concrets dont la spécification seule ne prévient pas.

### 1. OpenCode rattache les serveurs MCP ACP au dossier, pas à la session

ACP passe `mcpServers` dans `session/new`, ce qui laisse attendre une isolation par session. Dans OpenCode `2.4.1`, `sessions.ts` enregistre ces serveurs via `mcp.add({ server, location: { directory: cwd }, config })` et stocke les surcharges dans une table par répertoire, indexée par nom de serveur (`overrides.set(name, config)`).

Si un hôte de bureau partage un seul processus `opencode acp` entre deux tâches situées dans le même dépôt, le `session/new` de la seconde tâche écrase silencieusement la configuration MCP `yardlet` et le jeton de tâche de la première. Comme OpenCode partage aussi les listes d'outils par répertoire, renommer le serveur par tâche laisse malgré tout les sessions voisines voir les outils les unes des autres. La seule parade fiable côté hôte consiste à lancer un processus `opencode acp` distinct pour chaque tâche concurrente dans un même espace de travail. Surveillez aussi les types de transport : le service ACP d'OpenCode accepte `stdio` et `http`, et rejette la requête entière dès qu'une entrée `sse` y figure.

### 2. Antigravity ACP contourne le chargement différé MCP et applique un budget commun de 20k jetons

Antigravity CLI (`1.5.17`) prend en charge le chargement différé MCP (`call_mcp_tool`) pour les serveurs déclarés dans `~/.gemini/config/mcp_config.json`. Quand un serveur arrive via ACP `session/new` à la place, le chargement différé ne s'active pas : chaque schéma d'outil charge d'emblée au premier tour.

En parallèle, la CLI applique un `customization-token-budget` partagé (20,000 jetons par défaut) qui cumule les skills, les workflows, les sous-agents et l'ensemble des serveurs MCP. Quand le total des déclarations dépasse ce budget, sa routine de troncature supprime d'abord les éléments les plus volumineux. Ajouter quelques centaines d'octets dans des descriptions d'outils a suffi une fois à faire déborder notre surface de 52 outils au-delà du budget restant et à supprimer silencieusement nos 12 plus gros outils (`create_task`, `spawn_task`, `run_agent`, `browser_snapshot` et huit autres) sans aucune erreur visible. Ramener nos outils principaux à une passerelle de 5 outils (environ 1.2k jetons) a éliminé ce seuil sans toucher à `~/.gemini/config/mcp_config.json`.

### 3. Kimi Code oublie `mcpServers` lors de `session/fork` et charge tous les schémas immédiatement

Kimi Code (`0.36.0`) implémente proprement `mcpServers` en ACP sous forme de serveurs éphémères par session qui ne sont jamais écrits sur disque. Deux pièges accompagnent ce comportement : `session/fork` ignore complètement `mcpServers` (les sessions dérivées perdent donc les outils injectés par l'hôte si on ne les rattache pas autrement), et le chargement différé des outils (`tool-select`) reste désactivé par défaut derrière une option expérimentale. Envoyer 50 à 60 outils MCP à plat à Kimi ajoute environ 12k à 16k jetons à chaque requête.

### 4. Les tours en arrière-plan et le mode Bypass brisent l'hypothèse d'un processus ACP unique

Dans `agy acp`, `session/request_permission` n'est diffusé que tant qu'une requête `session/prompt` est active, et les tours autonomes déclenchés entre deux prompts utilisateur (comme le réveil d'une tâche en arrière-plan ou le retour d'un sous-agent) ne passent pas du tout sur ACP. Pour garder la chronologie à jour, notre adaptateur lit en continu le stockage local des conversations d'Antigravity entre les prompts. De même, faire tourner une session en mode Bypass pendant qu'une autre demande confirmation impose des voies de processus ACP séparées (`agy acp` contre `agy acp --dangerously-skip-permissions`), car la politique de permissions est figée au démarrage du processus.

### 5. ACP ne propose pas encore de champ pour plusieurs racines d'espace de travail

Le travail sur un monorepo ou sur plusieurs dépôts rattache souvent deux ou trois dossiers à une même tâche. Claude Code, Cursor CLI (`agent`) et Grok Build au niveau racine acceptent tous `--add-dir`, et Codex gère plusieurs racines. ACP `session/new` ne prend toujours qu'un seul chemin `cwd`, sans champ standard pour des dossiers supplémentaires. Une tâche multi-racines sur ACP doit donc se rabattre sur des références de chemins explicites ou des consignes fournies par l'hôte.

## Brancher des outils MCP sans modifier la configuration utilisateur

Un raccourci courant dans les wrappers de bureau consiste à inscrire leur propre serveur MCP dans `~/.claude.json`, `~/.codex/config.toml` ou `~/.cursor/mcp.json`. Cette méthode pose vite problème : elle modifie la CLI autonome de l'utilisateur en dehors de l'application, laisse des réglages obsolètes si l'application est désinstallée et partage un unique jeton statique entre toutes les tâches.

Sur les dix CLI, quatre schémas d'injection sans écriture dans la configuration globale fonctionnent proprement par session.

### Claude Code (`--mcp-config <file>`)

Écrivez l'entrée du serveur stdio et le jeton propre à la tâche dans un fichier JSON temporaire lisible uniquement par l'utilisateur (`0600`) au lieu de passer du JSON brut en ligne de commande, ce qui exposerait le jeton dans `ps`. Associez-le à `--settings` (`deniedMcpServers`) quand un connecteur de l'hôte remplace un serveur MCP distant en doublon pour ce processus uniquement.

### Codex (`config` par thread)

Passez `mcp_servers` dans `thread/start`, `thread/resume` et `thread/fork`, avec `tool_timeout_sec` (le délai par défaut de Codex est trop court pour les actions lentes dans le navigateur ou les attentes inter-tâches). Une subtilité dans Codex `0.174.0` : la `config` du thread surcharge `~/.codex/config.toml`. Quand nous avons réactivé `tools.update_plan.enabled = true` (que Codex a désactivé par défaut dans `0.152.0`), nous avons dû lire `~/.codex/config.toml` au préalable afin de ne l'activer que si l'utilisateur n'a pas explicitement écrit `enabled = false`.

### ACP (`mcpServers` dans `session/new` et `session/load`)

Passez directement le descripteur stdio dans les paramètres JSON-RPC, en gardant le jeton dans les variables d'environnement du processus sans rien écrire sur disque.

### Pi (`pi -e <file.cjs>`)

Le mode RPC de Pi n'a pas de paramètre `mcpServers` ; l'hôte génère donc une minuscule extension temporaire qui appelle `pi.registerMcpServer(name, config)`. Veillez à nommer le fichier en `.cjs` (CommonJS). Lors de nos tests avec des extensions en module ES, le chargeur `jiti` de Pi écrivait des copies transpilées contenant le jeton de tâche dans le cache partagé `$TMPDIR/jiti` ; CommonJS se charge directement sans laisser de copie en cache.

Cursor CLI (`agent`, anciennement `cursor-agent`, `2026.11.22`) reste le cas à part en mode `--print --output-format stream-json` : elle n'expose aucune option MCP par session, et son chemin `--plugin-dir` est bloqué par une règle de refus systématique en mode print. Pour y prendre en charge des outils par session, il faut passer à `agent acp` (absent de la section `Commands:` de `agent --help`, bien que `agent acp --help` confirme qu'il lance un serveur ACP), qui continue toutefois d'écrire des fichiers JSON de schémas d'outils sous `~/.cursor/projects/`.

## Approbations et plans : les deux couches qui trahissent le protocole

Même quand le transport et l'injection MCP fonctionnent, deux fonctions d'interface exposent aussitôt les coutures entre protocoles.

### Approbations

Sous Claude Code (`--permission-prompt-tool stdio`), la CLI émet des requêtes de contrôle `can_use_tool` sur `stream-json`. Sous Codex, `app-server` envoie des requêtes d'approbation JSON-RPC typées (`command`, `fileChange`, `mcpToolCall`). Sous ACP, l'agent envoie `session/request_permission` avec des identifiants d'options choisis par le fournisseur. Le piège apparaît dès qu'on introduit un outil MCP enveloppe (comme un lanceur de scripts Code Mode ou une passerelle à appel unique) : la CLI ne voit que le nom de l'enveloppe externe, donc autoriser cette enveloppe pour toute la session contourne silencieusement les validations d'écriture sur les appels internes. L'hôte doit autoriser automatiquement l'enveloppe externe à la frontière de la CLI et appliquer les approbations par appel interne dans son propre broker MCP.

### Listes de tâches et plans

Une application hôte qui affiche une liste de tâches en direct doit relier quatre dialectes différents : la notification standard `plan` d'ACP (OpenCode, Kimi, Grok, Hermes, Kiro), les appels `update_steps` d'Antigravity, `tools.update_plan` de Codex (sur option depuis `0.152.0`) et l'outil intégré `TaskCreate` de Claude Code. Après la mise en ligne de notre panneau de suivi, nous avons constaté que la plomberie protocolaire seule ne suffisait pas : sur 469 longues sessions Claude Code en cinq jours, `TaskCreate` s'est déclenché **0 fois** alors que `ToolSearch` s'est déclenché **745 fois**, parce que 56 outils MCP hôtes à plat évinçaient les outils natifs de Claude Code dans la liste différée. Réduire notre surface MCP (de 52 à 60 outils) à 5 (`spawn_task`, `show_widget`, `search_yardlet_tools`, `call_yardlet_tool`, `run_yardlet_script`) a rétabli la découverte des outils intégrés dans Claude Code et libéré du même coup le budget de jetons immédiat d'Antigravity.

## Liste de contrôle pratique si vous construisez un hôte ou une CLI

Si vous construisez une **CLI d'agent de codage** :
- Proposez ACP sur stdio (`<cli> acp`), prenez en charge `session/load` et `session/fork` avec `mcpServers`, et isolez `mcpServers` par **identifiant de session**, pas par répertoire de travail.
- Appliquez aux serveurs `session/new` d'ACP le même chargement différé MCP qu'aux serveurs issus des fichiers de configuration.
- Ajoutez un champ temporaire d'instructions système par session ainsi que le support de plusieurs racines d'espace de travail, afin que les applications hôtes n'aient jamais à modifier le fichier `AGENTS.md` ni la configuration de l'utilisateur.

Si vous construisez un **plugin d'éditeur ou un hôte de bureau** :
- Gardez un petit contrat interne dans votre application hôte (dans [Yardlet](https://github.com/zzunkie/yardlet), nous avons documenté le nôtre sous le nom [Yardlet Harness Protocol v1](https://github.com/zzunkie/yardlet/blob/main/docs/YARDLET_HARNESS_PROTOCOL_V1.md)) pour que votre interface ne dépende jamais directement des particularités d'ACP, de `stream-json` ou d'`app-server`.
- N'écrivez jamais de serveurs MCP de l'hôte dans les configurations CLI globales lorsqu'une voie par session existe, et gardez le nombre d'outils MCP injectés petit (à un chiffre) pour ne pas évincer les outils intégrés de l'agent ni saturer des budgets cachés de chargement immédiat.
- Placez les approbations d'écriture dans votre broker MCP dès qu'une enveloppe ou une passerelle relaie plusieurs actions internes.
