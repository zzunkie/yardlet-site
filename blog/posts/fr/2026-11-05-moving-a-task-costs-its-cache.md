---
title: "Ce que coûte le déplacement d'une tâche Claude Code vers un autre compte"
slug: moving-a-task-costs-its-cache
date: 2026-11-05
description: "Une tâche déplacée vers un autre compte laisse son cache de prompt derrière elle, et la requête suivante réécrit toute la conversation. Je l'ai mesuré sur 381 700 requêtes issues de mes propres transcriptions, et Yardlet ne déplace désormais une tâche que lorsque cela ne coûte rien ou qu'une limite l'a de toute façon arrêtée."
---

Je développe [Yardlet](https://github.com/zzunkie/yardlet), une application Mac gratuite et open source qui exécute des agents de codage comme Codex et Claude Code dans une seule fenêtre.

Dans l'[article précédent](https://yardlet.app/blog/accounts-with-room-left.html), j'expliquais que Yardlet démarre chaque nouvelle tâche sur le compte disposant de marge. Je n'avais pas précisé ce que cela impliquait pour une exécution planifiée qui poursuit une tâche Claude Code existante : si le compte de la tâche était presque épuisé, avec 10 % ou moins restant sur une fenêtre, l'exécution déplaçait d'abord la tâche vers un autre compte. La tâche conserve sa conversation dans tous les cas, puisque les dossiers de compte de Yardlet partagent l'historique de Claude Code. J'avais supposé que ce déplacement était gratuit. Il ne l'est pas, et j'ai voulu mesurer son coût réel avant de conserver cette règle.

## Le cache reste derrière

Claude Code envoie ses requêtes avec un cache de prompt. Dans mes transcriptions, la conversation principale utilise la durée de vie d'une heure depuis la mi-octobre, tandis que les sous-agents utilisent celle de cinq minutes. Ce cache appartient à l'espace de travail qui l'a écrit : un compte ne peut donc pas lire ce qu'un autre compte a mis en cache. Lorsqu'une tâche change de compte, sa première requête sur le nouveau compte réécrit toute la conversation dans le cache.

Sur Opus 5.5, l'entrée coûte 4 $ par million de jetons, une écriture en cache d'une heure coûte le double, et une lecture de cache un vingtième, soit 0,20 $. Les mêmes jetons coûtent donc environ quarante fois plus cher à écrire qu'à lire. Une partie survit tout de même au déplacement : Claude Code marque le premier bloc de son prompt système avec une portée de cache globale, et ce bloc continue d'être lu depuis le cache sur le nouveau compte. Dans les déplacements que j'ai examinés, cela représentait de 26 000 à 41 000 jetons ; j'utilise 30 000 dans le calcul ci-dessous. Tout ce qui suit est réécrit.

Déplacer une tâche une fois coûte donc environ `(contexte - 30 000) × 7,80 $ par million de jetons` :

- 100 000 jetons de contexte : environ 0,55 $
- 300 000 : environ 2,10 $
- 500 000 : environ 3,70 $
- 900 000 : environ 6,80 $

Pour les tâches que j'ai analysées, cette seule requête coûte autant qu'une trentaine de requêtes ordinaires de la même tâche.

## Ce que montrent 381 700 requêtes

Claude Code stocke chaque conversation au format JSONL sous `~/.claude/projects`, et chaque ligne d'assistant comporte `message.usage` avec les jetons d'entrée, les écritures en cache par durée de vie, les lectures de cache et la sortie. Depuis début octobre, la plupart des lignes incluent aussi `cache_miss_reason`, le motif indiqué par l'API lorsqu'une requête n'a pas lu le cache. `previous_message_not_found` dans l'heure est le signal que j'interprète comme un changement de compte. J'ai lu tous les fichiers de conversation modifiés depuis le 1er octobre : 3 472 fichiers et 381 700 requêtes après déduplication. Aucun tour de modèle, aucune connexion sollicitée.

Voici comment j'ai compté une perte de cache, dans les conversations principales uniquement : la requête précédente disposait d'au moins 30 000 jetons de contexte, la nouvelle en a lu moins de la moitié, le modèle était identique et le contexte n'avait pas diminué. Les jetons perdus correspondent au minimum entre ce que cette requête a écrit et ce que la précédente avait en cache, et le surcoût correspond à ces jetons facturés au prix d'écriture moins le prix de lecture.

- Déplacements entre comptes : 44 occurrences, soit 164 $ en équivalent API, 0,4 % des 41 099 $ cumulés sur ces cinq semaines.
- Caches ayant simplement expiré parce que la tâche est restée inactive plus d'une heure : 5 632 $, soit 13,7 %.
- Redémarrer le CLI sur le même compte préserve le cache. Sur 460 redémarrages intervenus moins d'une heure après la requête précédente, 374 ont lu le cache comme si de rien n'était ; 18 étaient des changements de compte, et 67 l'ont perdu parce que le prompt système, les messages ou les outils avaient changé.

Yardlet lui-même n'avait journalisé que six déplacements, effectués par ses exécutions planifiées, et trois d'entre eux concernaient des tâches inactives depuis cinq à neuf heures dont le cache avait déjà expiré avant le déplacement. Les 41 autres ont été repérés grâce aux diagnostics. L'un des déplacements journalisés illustre exactement le cas que je redoutais : le 2 novembre à 23 h 25, une exécution planifiée a repris une tâche 2,4 minutes après sa dernière requête, l'a déplacée, et la requête suivante a écrit 390 000 jetons, soit 3,02 $ (33 fois le coût d'une requête habituelle de cette tâche).

Sur les 15 déplacements ayant suivi une limite, 8 avaient une réinitialisation prévue dans 15 à 50 minutes. Attendre aurait gardé le cache actif. Les 7 autres faisaient face à une réinitialisation éloignée de plusieurs heures ou à une limite hebdomadaire. Le nouveau compte a bien payé l'écriture, mais attendre sur l'ancien aurait laissé passer l'heure et expirer le cache ; le déplacement n'a donc rien fait perdre qu'une attente aurait pu préserver.

La compaction automatique de Claude Code s'est déclenchée 167 fois au cours de ces semaines, ramenant une médiane de 970 000 jetons de contexte à 90 000, et la première requête qui suit réécrit le cache à neuf sur n'importe quel compte. Une tâche tout juste compactée pourrait donc changer de compte sans surcoût, même si Yardlet n'exploite pas encore ce cas : la compaction se produit au milieu d'un tour, et un déplacement n'interrompt jamais un tour. Attendre la fin du tour n'aide pas davantage : le délai du cache court à partir de la dernière requête, pas de la fin du tour.

## Ce que fait Yardlet désormais

Réglages › Comptes dispose d'un interrupteur, « Déplacer les tâches vers un compte ayant de la marge », activé par défaut, qui ne déplace une tâche Claude Code que lorsque le déplacement ne coûte rien ou que la tâche ne peut plus avancer sur son compte actuel :

- Une tâche inactive sur un compte presque épuisé est déplacée une fois son cache expiré, une heure après sa dernière requête, sans démarrer son CLI.
- Une tâche bloquée par une limite est déplacée et poursuit son exécution sur un compte ayant de la marge, sauf si la limite se réinitialise dans la journée et avant l'expiration du cache. Dans ce cas, la tâche reste sur place et reprend à la réinitialisation. Une carte que j'ai moi-même armée maintient aussi la tâche sur son compte.
- Une tâche dont le cache est encore actif reste où elle est jusqu'à ce qu'une limite l'arrête ou que l'heure soit écoulée. Une exécution planifiée qui poursuit cette tâche la laisse sur son compte.

Un déplacement n'interrompt jamais un tour en cours. Un second interrupteur juste à côté, « Reprendre automatiquement à la réinitialisation de la limite », est également activé par défaut : une tâche Claude Code stoppée par une limite qui se réinitialise dans la journée reprend d'elle-même au moment de la réinitialisation, comme le CLI dans un terminal, sans attendre que j'active un bouton sur la carte. Les deux options se complètent : une tâche dont la limite se réinitialise après l'expiration du cache passe tout de suite sur un compte ayant de la marge, et celle dont la limite se lève plus tôt attend.

Ce comportement est sur `main` et sera inclus dans la prochaine version.

## Ce que ces chiffres ne permettent pas d'affirmer

Les montants en dollars sont en équivalent API. Avec un abonnement, rien n'est facturé au jeton ; un déplacement consomme plutôt une fraction de fenêtre de limite et, selon mon estimation approximative, un déplacement de 500 000 jetons représente moins de 1 % d'une fenêtre de cinq heures et bien moins encore d'une fenêtre hebdomadaire.

Les 41 déplacements non journalisés sont déduits des diagnostics : un cache évincé prématurément par le serveur produirait le même signal. Enfin, Yardlet ne déplace pas les tâches Codex entre comptes, je n'ai donc effectué aucune mesure de ce côté.

La règle est documentée dans [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md) (« Moving tasks to an account with room »).
