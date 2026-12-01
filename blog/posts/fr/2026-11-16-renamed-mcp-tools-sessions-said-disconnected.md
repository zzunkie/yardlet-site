---
title: "J'ai renommé mes outils MCP, et 8 sessions reprises sur 20 ont cru que le serveur était tombé"
slug: renamed-mcp-tools-sessions-said-disconnected
date: 2026-11-16
description: "Après avoir fusionné des outils MCP par compte en outils uniques, 8 sessions Claude Code reprises sur 20 ont annoncé que le serveur était déconnecté et ont cessé d'appeler les outils, alors que le serveur n'est jamais tombé."
---

Le 8 novembre à 2 h 30, j'ai installé une nouvelle build de [Yardlet](https://github.com/zzunkie/yardlet) sur mon Mac et redémarré l'application. Yardlet est une application Mac gratuite et open source que je développe pour exécuter des agents de codage tels que Claude Code et Codex côte à côte dans une seule fenêtre. Après le redémarrage, mes sessions Claude Code ont repris.

À 3 h 10, j'ai écrit en coréen à ma session coordinatrice (une session d'agent qui répartit le travail entre les autres sessions) : « Toutes les sessions disent qu'elles ont été déconnectées. Que se passe-t-il ? » À 3 h 13, j'ai ajouté : « C'est la première fois que les sessions disent cela en reprenant. »

La coordinatrice a d'abord parlé d'un nettoyage post-redémarrage censé se résoudre tout seul. Puis elle s'est ravisée, a reconnu que c'était faux et a retenu la sortie de Yardlet 0.11.10 juste avant sa publication, le temps de comprendre la cause exacte.

## Pourquoi les noms d'outils ont changé

Yardlet exécute son propre serveur MCP pour les agents qu'il lance, avec des connecteurs comme Gmail, Google Calendar et Google Drive. Jusqu'au 8 novembre, chaque compte connecté recevait sa propre copie de chaque outil, avec le nom du compte intégré au nom de l'outil. J'ai 6 comptes Google connectés. Multiplier 39 fonctions par 6 comptes produisait à lui seul 234 outils Google, soit 45 % des 517 outils au total.

Toutes ces copies gênaient la recherche d'outils par les agents. Dans une recherche d'outils Codex, 8 emplacements se remplissaient de copies par compte de la même fonction, évinçant d'autres outils dont l'agent avait besoin.

La modification a consisté à exposer un seul outil par fonction, muni d'un paramètre `account` obligatoire au lieu d'inclure le compte dans le nom. Avec ce changement, 517 outils sont passés à 322, et la liste de noms d'outils que Claude Code charge dans chaque session s'est raccourcie de 42 %. La raison principale était la précision, pas le coût, même s'il fallait mettre à jour les listes d'autorisations et les skills citant les anciens noms. Lorsque ma session coordinatrice m'a présenté ce changement le 6 novembre, j'ai répondu : « Ah, cette nouvelle approche est nettement meilleure. »

## Ce que les 20 sessions reprises ont réellement vu

Une fois la version 0.11.10 mise en pause, une session d'enquête distincte a passé en revue les 20 sessions reprises. Dans chacune d'elles, les 322 outils étaient bien présents, et aucun serveur MCP n'était en échec ou en attente (`failedMcpServers` et `pendingMcpServers` étaient vides). Toutes les sessions qui ont réellement appelé un outil après l'avis ont réussi, et l'une d'elles a effectué 88 appels.

Les outils disparus étaient au nombre de 195, et il s'agissait uniquement des anciens noms par compte qui avaient été fusionnés. Multiplier 39 fonctions par 5 copies par compte supprimées donne 195, soit exactement 517 moins 322.

L'avis de déconnexion venait de la façon dont Claude Code décrit des outils différés manquants lors d'une reprise. Quand les outils différés d'une session reprise ne figurent plus dans la liste des outils, Claude Code les présente comme des outils dont « MCP server disconnected », quel que soit l'état réel du serveur. Lorsqu'il y en a plus de 30, il raccourcit la liste en `mcp__yardlet__* (195)`. Accolée à « MCP server disconnected », cette ligne donne l'impression que l'ensemble du serveur a décroché.

Sur les 20 sessions reprises, 8 ont annoncé être déconnectées et n'ont tenté aucun appel. À la place, elles ont contourné des outils qui fonctionnaient pourtant parfaitement.

Une session coordinatrice devait confier un déploiement approuvé à la session propriétaire de cette tâche. Croyant les outils indisponibles, elle a exécuté le déploiement elle-même. Le résultat était correct ; seul l'auteur de l'action a changé. Ma session dédiée à la promotion a affirmé que les outils de navigateur avaient disparu et a reporté une vérification sur la Search Console, jusqu'à ce qu'une autre session lui écrive que les outils fonctionnaient toujours.

## Un second problème dans les journaux de conversation

L'inspection des sessions a également mis en évidence un second problème lié au renommage. Claude Code stocke dans le journal de conversation (`deferred_tools_record`) les définitions d'outils chargées par une session et les réutilise à la reprise. Les sessions qui avaient chargé un outil Google avant la mise à jour conservaient donc l'ancienne définition sans paramètre `account`, et leur premier appel était rejeté. Cela s'est produit dans 3 sessions sur 17.

Yardlet ne modifie pas les journaux de conversation propres aux agents pour corriger cela, car ces fichiers appartiennent à l'agent. À la place, un appel rejeté liste désormais les valeurs `account` valides dans sa réponse d'erreur, afin que l'appel suivant se rétablisse en une seule étape. Cette modification est entrée dans la [pull request #613](https://github.com/zzunkie/yardlet/pull/613), et Yardlet 0.11.10 est sorti publiquement le soir même. Les notes de version de la 0.11.10 précisent également que les tâches Claude Code poursuivies d'avant la mise à jour peuvent indiquer une fois que les outils de Yardlet se sont déconnectés.

Avec le recul sur les journaux de cette nuit-là, renommer un outil a changé ce que le client disait à l'agent, pas seulement ce que l'agent pouvait appeler. Ces 8 sessions ont fait confiance à la ligne d'état au lieu de tenter un seul appel, tandis que sur les appels rejetés, un message d'erreur indiquant quoi envoyer a suffi à l'agent pour se corriger tout seul.
