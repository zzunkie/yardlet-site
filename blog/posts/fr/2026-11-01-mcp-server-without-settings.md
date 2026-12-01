---
title: "Fournir un serveur MCP aux agents de codage sans écrire dans leurs paramètres"
slug: mcp-server-without-settings
date: 2026-11-01
description: "Yardlet transmet son serveur MCP à Codex, Claude Code et aux agents ACP une session à la fois : un argument de lancement pour l'un, un champ de requête pour les autres. Rien n'est écrit dans leurs paramètres."
---

Je développe [Yardlet](https://github.com/zzunkie/yardlet), une application Mac gratuite et open source qui exécute des agents de codage comme Codex et Claude Code dans une seule fenêtre. Les agents y reçoivent quelques outils supplémentaires : un panneau de navigateur qu'ils peuvent piloter sous mes yeux, un aperçu de mes autres tâches et les connecteurs auxquels je me suis connecté une seule fois. Tout cela passe par un petit serveur MCP inclus dans le bundle de l'application, `yardlet-mcp`.

La manière habituelle de donner un serveur MCP à un agent consiste à l'enregistrer dans ses paramètres : `claude mcp add` pour Claude Code, ou une entrée `mcp_servers` dans `config.toml` pour Codex. Yardlet ne le fait pas. Il transmet le serveur à chaque session au démarrage, via le mécanisme qu'accepte cet agent pour une session isolée. Cet article explique pourquoi, et ce que chaque agent accepte.

## Pourquoi éviter le fichier de paramètres

Au début, j'avais envisagé des mécanismes qui auraient rendu Yardlet plus présent auprès de l'agent : un hook gérant les approbations, ou des indicateurs de performance envoyés à chaque tour. J'y ai renoncé. Yardlet exécute le propre CLI de chaque agent, et tout ce qu'il ajuste pour une session s'applique uniquement à ce processus, via un argument ou une variable d'environnement. Je tenais à deux garanties :

- Tout ce que Yardlet ajoute peut être désactivé dans ses réglages, sans que les fichiers propres à l'agent changent dans un cas comme dans l'autre.
- Quittez Yardlet ou glissez-le dans la Corbeille, et les agents, leurs connexions et leurs sessions restent exactement tels qu'ils étaient.

Un serveur inscrit dans les paramètres de l'agent briserait la seconde garantie. Chaque session, lancée dans Yardlet ou ailleurs, démarrerait le serveur. Une fois Yardlet fermé, il continuerait à annoncer ses outils de navigateur et répondrait à chaque appel par une erreur. Supprimez l'application, et l'entrée reste là, pointant vers une commande qui n'existe plus.

## Ce que chaque agent accepte pour une session

**Claude Code** accepte `--mcp-config <file>`. Yardlet écrit un fichier par session, contenant le serveur et le jeton de la session dans son environnement :

```json claude-<session>.json
{
  "mcpServers": {
    "yardlet": {
      "type": "stdio",
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      }
    }
  }
}
```

Passer du JSON en argument fonctionnerait aussi, mais le jeton apparaîtrait alors dans la liste des processus. Le fichier réside donc dans un dossier accessible uniquement à l'utilisateur, dans le répertoire temporaire de cette exécution de Yardlet. Il disparaît lorsque Yardlet se ferme ; si une exécution plante et le laisse sur place, le lancement suivant le supprime. L'argument est placé en dernier, car il accepte plusieurs valeurs, afin que rien de ce qui suit ne soit interprété comme l'une d'elles. Je ne passe pas `--strict-mcp-config`, qui éliminerait les serveurs que vous avez enregistrés vous-même. Ils se chargent donc à côté de celui de Yardlet, à une exception près : lorsqu'un connecteur Yardlet pointe vers la même adresse que l'un de vos serveurs Claude, ce serveur est exclu pour ce processus via `--settings`, afin que le même service ne soit pas proposé deux fois à l'agent. Là aussi, il s'agit d'un argument de lancement.

**Codex** fonctionne en mode App Server, et `thread/start`, `thread/resume` ainsi que `thread/fork` acceptent un objet `config` propre au fil :

```json config in thread/start
{
  "mcp_servers": {
    "yardlet": {
      "command": "/Applications/Yardlet.app/Contents/Helpers/yardlet-mcp",
      "args": [],
      "env": {
        "YARDLET_TOOLS_SOCKET": "…/tools.sock",
        "YARDLET_TOOLS_TOKEN": "…",
        "YARDLET_TOOLS_SESSION": "…",
        "YARDLET_TOOLS_APP_PID": "…"
      },
      "tool_timeout_sec": 1800
    }
  }
}
```

Codex fusionne cet objet par-dessus la configuration de l'utilisateur. Je l'ai vérifié avec un serveur personnel dans le `config.toml` d'un dossier personnel temporaire : `mcpServerStatus/list` a bien affiché les deux comme connectés. Le délai d'expiration est relevé parce qu'un appel navigateur peut attendre le chargement d'une page plus longtemps que la limite par défaut de Codex.

**Les agents ACP** (OpenCode, Kimi Code, Grok Build, Hermes) acceptent `mcpServers` dans `session/new` et `session/load`. Le protocole impose la prise en charge des serveurs stdio. Testé dans un dossier personnel temporaire, OpenCode a démarré le serveur à partir de ce champ et lui a demandé la liste des outils.

**Cursor Agent, Antigravity CLI, Pi et Muse Code** n'ont pas de mécanisme équivalent. Les interfaces via lesquelles Yardlet les exécute ne proposent aucun champ pour passer des serveurs MCP à une session ; ce qu'ils chargent provient uniquement de leur configuration. Leurs tâches dans Yardlet s'exécutent donc sans ces outils. Je préfère laisser ces tâches sans outils plutôt que d'écrire dans les paramètres des agents.

## Antigravity l'a chargé, mais en a gardé une trace

Antigravity a presque fonctionné. Son CLI charge `.agents/mcp_config.json` depuis tout dossier transmis via `--add-dir` ; Yardlet pouvait donc lui passer son propre dossier, et le serveur se chargeait bien. Puis j'ai regardé ce que le CLI enregistre. Il inscrit ce dossier dans les `workspace_uris` de la conversation, et lorsque vous poursuivez cette conversation dans un terminal, il recharge ce dossier et tente de démarrer à nouveau le serveur. Une conversation reprise hors de Yardlet continuait donc d'essayer de charger le serveur de Yardlet. J'ai annulé ce changement le jour même, avant qu'il n'atteigne une version publiée.

Depuis, la question que je me pose n'est plus seulement de savoir si le serveur se charge, mais ce que l'agent inscrit sur disque à son sujet. Pour les trois catégories ci-dessus, le serveur n'apparaît dans aucun de leurs fichiers. Leurs transcriptions conservent les appels d'outils effectués par l'agent, comme n'importe quel autre appel d'outil ; une session reprise hors de Yardlet n'a tout simplement plus accès à ces outils.

## Lier le jeton à sa session

Le serveur lui-même fait très peu de choses. Il demande à l'application en cours d'exécution la liste des outils de la tâche et relaie chaque appel via un socket local ; c'est l'application qui pilote le navigateur et les connecteurs. Chaque session reçoit un jeton aléatoire de 256 bits dans l'environnement du serveur. L'application n'exécute un appel que si le jeton et l'identifiant de tâche correspondent et si le processus connecté s'exécute bien sous l'agent lancé par Yardlet pour cette tâche : le processus Claude Code de cette tâche, l'un des serveurs Codex App Server démarrés par Yardlet, ou Yardlet lui-même pour un agent ACP. Un autre processus appartenant au même utilisateur pourrait lire le jeton dans l'environnement, mais pas l'utiliser depuis un autre contexte. Les approbations restent du ressort de l'agent — la carte d'autorisation de Claude ou la politique d'approbation de Codex ; Yardlet ne redemande jamais une seconde validation.

## Ce qui reste lorsque vous le supprimez

Rien dans les paramètres des agents. Les fichiers propres à Yardlet sont listés dans le README : `~/.yardlet` (tâches, brouillons), `~/Library/Application Support/Yardlet` (profils du navigateur), ses journaux et caches, ainsi que les éléments du trousseau nommés Yardlet pour les connecteurs. Si vous avez activé l'option permettant de garder les tâches actives lorsque le capot est fermé, désactivez-la avant de supprimer l'application : macOS conserve l'élément en arrière-plan même une fois l'application supprimée.
