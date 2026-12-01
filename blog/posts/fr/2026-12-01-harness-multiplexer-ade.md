---
title: "Que signifie « harness » ? Les 4 couches d'une pile d'agents de codage"
slug: harness-multiplexer-ade
date: 2026-12-01
keywords: "coding agent harness, qu est-ce qu un harness IA, environnement de développement agentique, ADE, multiplexeur d agents, MCP, ACP, AGENTS.md, Claude Code, Codex, OpenCode, Yardlet"
description: "On emploie « harness », « multiplexeur », « orchestrateur » et « ADE » pour désigner différentes parties d'un même dispositif. Découper la pile d'agents de codage en quatre couches explique pourquoi ces termes se chevauchent, pourquoi les contournements de couche 3 périment vite et quel rôle devrait réellement jouer la couche 4."
---

Le 30 novembre, Theo Browne a [publié](https://x.com/theo/status/2127339634900578580) : « J'abandonne. Vous pouvez appeler T3 Code un harness. » Cette seule phrase résume à quel point le vocabulaire autour des agents de codage est devenu confus. On appelle « harness » un runtime CLI. On appelle « harness » un ensemble de skills, de hooks et de règles de prompt. Et une application de bureau qui exécute Claude Code et Codex côte à côte se voit tour à tour appelée « un harness pour vos harness », orchestrateur, multiplexeur d'agents, surface de contrôle, atelier ou ADE (Agentic Development Environment).

![Publication X de Theo Browne : « I give up. You can call T3 Code a harness. »](/blog/assets/theo-harness-tweet.png)

Un même mot ne cesse de s'étirer parce qu'une installation moderne d'agents de codage comporte en réalité **quatre couches distinctes**, et qu'en pratique ces couches débordent fréquemment les unes sur les autres.

```diagram 4-layers
Layer 4  Outer Workspace   PTY multiplexers, protocol workbenches, session bridges
         -- ACP (emerging Layer 2 <-> Layer 4 protocol) --
Layer 3  Sub-Harness       Version patches, taste rules, workflow plugins, domain context & hooks
         -- AGENTS.md / SKILL.md (emerging shared file conventions) --
Layer 2  Core Harness      Provider-shipped CLIs (Claude Code, Codex) / independent CLIs (OpenCode, Pi)
Layer 1  Model             Frontier and open-weight LLMs

Cross-cutting tool standard: MCP (connects external tools across Layers 2, 3, and 4)
```

## Les 4 couches en un coup d'œil

| Couche | Ce qu'elle gère | Exemples |
| --- | --- | --- |
| **Couche 1 : Modèle** | Poids, raisonnement, génération brute de jetons | Claude, GPT, Gemini, modèles open-weight |
| **Couche 2 : Core Harness** | La boucle d'agent : exécution d'outils, édition de fichiers, commandes shell, compaction de contexte, demandes d'autorisation, historique de sessions | Fournis par le labo : Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build. Indépendants : OpenCode, Pi, Hermes Agent |
| **Couche 3 : Sub-Harness (surcouche de workflow)** | Tout ce qui se superpose à un core harness sans remplacer son binaire : règles, skills, hooks, contexte métier et workflows d'orchestration | `AGENTS.md`, `CLAUDE.md`, packs de skills, hooks, `superpowers`, `oh-my-claudecode`, `oh-my-opencode`, `gstack` |
| **Couche 4 : Espace de travail externe** | Organiser plusieurs sessions, comptes, diffs, navigateurs, connecteurs MCP partagés ou appareils distants autour des couches 1 à 3 | Multiplexeurs PTY (`tmux`, `cmux`), ateliers pilotés par protocole (`Yardlet`, `T3 Code`), passerelles de sessions distantes ou d'équipe |

## Couche 1 et couche 2 : modèles et core harnesses

Un **core harness** est l'architecture d'agent elle-même : le runtime qui transforme un modèle de langage en agent de codage en exécutant la boucle, en appelant des outils, en compactant le contexte, en appliquant les autorisations et en enregistrant les sessions sur disque.

Les core harnesses se répartissent déjà en deux familles distinctes :

- **Les harnesses fournis par le fournisseur**, où un laboratoire livre conjointement le modèle et son runtime (Claude Code, Codex, Antigravity CLI, Kimi Code, Grok Build). Le cache de prompt, la compaction et les évolutions de chargement d'outils ajustés aux modèles de ce laboratoire arrivent généralement ici en premier.
- **Les harnesses indépendants**, qui accèdent aux modèles via API ou connexions existantes et implémentent la boucle d'agent de zéro (OpenCode, Pi, Hermes Agent). Les développeurs les choisissent lorsqu'ils veulent changer librement de modèle, lire directement le code de la boucle ou personnaliser le runtime.

Les deux appartiennent à la couche 2 parce que tous deux contrôlent la boucle du modèle.

Les benchmarks récents montrent d'ailleurs qu'il n'existe pas un unique « meilleur » harness pour tous les modèles de pointe. Dans le [benchmark MultiVerse](https://arxiv.org/abs/2611.37957) de Google DeepMind (12 modèles évalués sur 35 services simulés et 809 outils, sous une boucle minimale et quatre harnesses utilisateurs : OpenCode, OpenClaw, OpenHands et Hermes), aucun harness ne s'est imposé partout. En moyenne, les harnesses complets ont obtenu des résultats presque identiques à une simple boucle modèle + outils, tout en produisant des gains marqués sur certains couples modèle-environnement et des pertes sur d'autres. Les modèles solides ne dépendent pas d'un harness magique, et un harness qui aide un modèle peut en pénaliser un autre.

## Couche 3 : le sub-harness (et pourquoi quatre choses très différentes s'y mélangent)

La couche 3 est la plus dense et la plus mouvante de toute la pile. Presque personne n'entraîne un modèle de couche 1, et relativement peu d'équipes maintiennent un runtime CLI de couche 2. La couche 3, en revanche, se compose surtout de Markdown brut, de scripts et de hooks ; les développeurs publient donc chaque semaine sur GitHub de nouveaux packs de skills, boucles de relecture et dispositifs multi-agents en les appelant « mon harness ».

Aujourd'hui, lorsqu'on parle de « harness engineering », on désigne le plus souvent la couche 3. Pourtant, classer cette couche par type de fichier masque l'essentiel. Il est bien plus éclairant de la découper selon **le problème résolu et sa durée de vie** :

| Type en couche 3 | Problème résolu | Exemples | Durée de vie |
| --- | --- | --- | --- |
| **1. Contournements de version modèle ou CLI** | Corrige les travers, bogues ou manques d'une génération précise de modèle ou d'une version de CLI | Hooks empêchant un modèle de s'arrêter trop tôt, shims tiers de mémoire ou de recherche d'outils pour anciens CLI, contournements de prompt propres à un CLI | **La plus courte.** Expire souvent dès la mise à jour suivante du modèle ou du CLI, et peut nuire aux modèles plus récents |
| **2. Correction des biais par défaut et goût** | Contre les habitudes génériques des LLM qui persistent même lorsque les modèles progressent | Skills de style rédactionnel anti-clichés, règles de finition d'interface, conventions de code et de tests | **Longue.** Des modèles plus capables convergent toujours vers un style moyen ; vos préférences doivent donc rester explicites |
| **3. Workflows complexes et orchestration** | Découpe un travail en plusieurs étapes : spécifications, plans, tests, relectures indépendantes et passages de relais | `superpowers`, `gstack`, `oh-my-claudecode`, `oh-my-opencode`, pipelines coordinateur-exécutants sur mesure | **Moyenne à longue, forme évolutive.** Les boucles génériques finissent absorbées par la couche 2 ; les points de contrôle propres à l'équipe demeurent |
| **4. Contexte métier et garde-fous stricts** | Fournit les faits locaux, les règles du dépôt et les limites de sécurité qu'aucun poids de modèle ne peut contenir | `AGENTS.md` du dépôt, contexte d'entreprise, check-lists de déploiement, hooks déterministes bloquant les commandes destructrices | **Permanente.** Aucun futur modèle ne connaîtra votre code privé, votre équipe ou vos règles de déploiement sans cela |

Une grande part de l'instabilité de la couche 3 vient du fait de mélanger ces quatre catégories dans un même dossier. Les fichiers d'instructions simples voyagent assez bien entre Claude Code, Codex et OpenCode. Les contournements liés à une version, les formats de hooks et les API de plugins restent étroitement couplés à un seul core harness et se dégradent vite dès que la couche 1 ou la couche 2 évolue.

## Couche 4 : l'espace de travail externe

Dès que vous exécutez plusieurs sessions sur différents dépôts ou comptes, vous avez besoin d'une couche externe pour les organiser. La couche 4 s'est déjà scindée en au moins trois formes :

- **Les multiplexeurs PTY** (`tmux`, volets Ghostty, terminaux pensés pour les agents comme `cmux`). Chaque harness tourne dans un volet de terminal, et l'outil externe surveille la sortie ou les séquences d'échappement OSC pour détecter les états d'attente. Vous bénéficiez d'une latence d'adaptation nulle et de la TUI native de chaque CLI, au prix de ne disposer que de texte de terminal plutôt que d'événements typés.
- **Les ateliers pilotés par protocole** (applications de bureau connectées aux protocoles structurés des CLI). Au lieu de lire un PTY, l'application parle le protocole machine de chaque harness. En construisant [Yardlet](https://github.com/zzunkie/yardlet), nous avons intégré 10 harnesses natifs sur 6 transports : `codex app-server --stdio` (Codex), `stream-json` (Claude Code, Cursor Agent), ACP (OpenCode, Antigravity CLI, Kimi Code, Grok Build, Hermes Agent), MSP (Muse Code) et RPC (Pi). Les événements structurés rendent possibles les cartes d'approbation natives, la validation depuis un téléphone, le routage multi-comptes selon les quotas et des panneaux partagés, au prix d'une maintenance des adaptateurs à mesure que les CLI évoluent.
- **Les passerelles de sessions et surfaces distantes**, qui exposent des sessions CLI en cours vers un téléphone, un navigateur ou un fil de discussion d'équipe au lieu de chercher à devenir un IDE complet.

## Les protocoles qui émergent entre les couches

Si ces frontières deviennent plus faciles à nommer, c'est aussi parce que plusieurs briques sortent des harnesses individuels pour devenir des protocoles ou conventions partagés entre couches :

- **MCP (Model Context Protocol)** traverse les couches 2, 3 et 4. À la manière de LSP pour les éditeurs, il n'appartient plus à aucun harness en particulier. Les runtimes de couche 2 le parlent nativement, les workflows de couche 3 appellent ses outils, et les espaces de couche 4 peuvent attacher des serveurs MCP partagés à tous les CLI.
- **ACP (Agent Client Protocol)** vise la frontière entre la couche 2 et la couche 4. Cinq des dix harnesses intégrés dans Yardlet (OpenCode, Antigravity CLI, Kimi Code, Grok Build et Hermes Agent) parlent déjà ACP, tandis que d'autres conservent leurs propres transports (`app-server`, `stream-json`, MSP, RPC). À mesure qu'ACP mûrit, le coût d'adaptation pour prendre en charge plusieurs harnesses en couche 4 diminue.
- **`AGENTS.md` et `SKILL.md`** ne sont pas des protocoles réseau, mais jouent un rôle analogue en couche 3 en permettant aux instructions de dépôt et aux skills réutilisables de circuler d'un CLI à l'autre sans être réécrits pour chacun.

À mesure que ces standards transversaux se stabilisent, remplacer une couche sans toucher aux autres devient beaucoup plus simple.

## Pourquoi les couches se brouillent et interfèrent en pratique

Un schéma propre donne l'impression d'une pile bien ordonnée, mais les outils réels franchissent constamment ces frontières. C'est ce chevauchement qui maintient le flou dans le vocabulaire.

**Les couches 2 et 3 tirent sans cesse l'une sur l'autre.** Des mécanismes nés sous forme de plugins ou de contournements de prompt en couche 3 (fichiers mémoire, chargement de skills, délégation à des sous-agents, recherche d'outils, hooks de cycle de vie) finissent régulièrement absorbés en couche 2 comme fonctionnalités intégrées au CLI. En parallèle, de lourds plugins de couche 3 utilisent des hooks et des instructions injectées pour remplacer la boucle par défaut de la couche 2, si bien qu'une mise à jour mineure du CLI peut casser toute une installation de couche 3 du jour au lendemain.

**Les outils de couche 4 descendent souvent dans les couches 2 et 3.** Pour suivre l'état des sessions, déclencher des notifications ou imposer des choix dans le workflow, beaucoup d'espaces de travail externes écrivent des hooks dans `~/.claude/settings.json`, déposent des fichiers de skills globaux dans le dossier de configuration d'un harness ou modifient des fichiers MCP partagés. Dès qu'une application de couche 4 modifie vos fichiers des couches 2 et 3, elle commence à se comporter comme un sub-harness, entre en conflit avec les règles que vous avez déjà écrites et laisse des traces derrière elle si vous essayez un autre outil.

## À quoi sert vraiment la couche 4 (et comment cela a façonné Yardlet)

Dans mon travail personnel comme professionnel, je change et j'expérimente sans cesse aux couches 2 et 3. Des tâches différentes appellent des modèles et des harnesses différents, les vieux contournements de version sont supprimés et les règles de dépôt évoluent chaque semaine.

Parce que les couches 1, 2 et 3 continuent de bouger, je ne pense pas que la couche 4 doive tenter d'enfermer tout le monde dans un seul ADE lourd et rigide. Les workflows au-dessus de la couche 2 divergent déjà fortement d'une personne à l'autre : certains développeurs sont parfaitement à l'aise dans `tmux`, d'autres préfèrent quelques petits outils indépendants et, comme les agents de codage rendent le logiciel sur mesure peu coûteux à produire, beaucoup façonneront leur propre environnement externe.

Ce qui compte vraiment en couche 4, c'est de rester une **couche légère et discrète qui vous laisse interchanger librement les couches 1, 2 et 3, tout en apportant un vrai confort au quotidien autour d'elles**. Concrètement, cela signifie passer des configurations et des serveurs MCP éphémères par processus au lancement (`--mcp-config`, `config` de fil, `mcpServers` ACP), ne jamais écrire dans `~/.claude` ou `~/.codex`, et garder les fonctionnalités de confort (cartes d'approbation structurées, routage multi-comptes selon les quotas, panneaux partagés de diff, navigateur et simulateur, accès distant sur téléphone) proprement à l'écart des fichiers de chaque CLI. Si un multiplexeur de terminal ou un autre outil vous convient mieux le mois prochain, retirer la couche 4 doit laisser intacts vos runtimes de couche 2 et vos règles de couche 3.

C'est exactement ce principe qui a façonné [Yardlet](https://github.com/zzunkie/yardlet), l'atelier open source en Swift et AppKit que j'ai conçu pour mon propre travail quotidien sur macOS (licence MIT, présentation sur [yardlet.app](https://yardlet.app)). Je ne pars pas du principe qu'un seul ADE convient à tout le monde. Je l'ai construit pour qu'il reste léger et hors du chemin des couches 1, 2 et 3, afin que quiconque souhaite le confort du niveau protocole sans réécrire des adaptateurs pour six transports CLI puisse démarrer avec lui et s'en détacher proprement à tout moment.
