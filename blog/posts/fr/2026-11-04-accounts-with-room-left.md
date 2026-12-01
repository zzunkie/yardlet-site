---
title: "Démarrer chaque tâche d'agent sur le compte qui a de la marge"
slug: accounts-with-room-left
date: 2026-11-04
description: "J'utilise des comptes professionnels et personnels pour Claude Code et Codex. Yardlet lit les limites de chaque compte directement auprès du CLI et démarre la tâche sur celui qui a encore de la marge, au lieu de me le demander chaque fois."
---

Je développe [Yardlet](https://github.com/zzunkie/yardlet), une application Mac gratuite et open source qui exécute des agents de codage comme Codex et Claude Code dans une seule fenêtre.

J'ai plusieurs comptes pour chacun de ces deux agents — un professionnel et un personnel — et je garde généralement une dizaine de sessions ouvertes en même temps. Le 1er novembre, mes sessions ont atteint une limite trois fois dans la même journée : une limite de cinq heures à 5 h 21 du matin, « You've hit your weekly limit · resets 3am » à 21 h 27, puis une autre limite de cinq heures à 22 h 57. À chaque fois, la même question revenait : quel compte dispose encore de marge ?

## Les limites de chaque compte, lues depuis le CLI

Réglages › Comptes liste chaque connexion avec ses fenêtres de cinq heures et hebdomadaire ainsi que leur heure de réinitialisation. Yardlet n'appelle pas les fournisseurs avec un jeton propre. Il interroge chaque CLI avec la connexion dont ce CLI dispose déjà : Claude Code via sa requête de contrôle `get_usage`, qui ne lance aucun tour de modèle, Codex via la lecture des limites de son App Server, et Antigravity CLI via `agy --print /usage`. Une limite qu'un CLI ne renvoie pas s'affiche comme indisponible, jamais comme zéro.

## La tâche choisit le compte

Le menu de compte d'une nouvelle tâche indique Automatique tant que je n'en sélectionne pas un moi-même. Une tâche lancée par un agent (une tâche enfant ou un sous-agent), une suggestion que j'accepte ou une nouvelle tâche que je démarre en mode Automatique est attribuée au compte disposant de la plus grande marge restante, et les tâches lancées en même temps se répartissent entre les comptes. La carte de la tâche précise ce qui a été choisi et pourquoi :

```text Task card
work@example.com · Chosen automatically · 5 hour limit 12% used · Resets 3:00 PM
```

Le compte est enregistré avec la tâche au démarrage, de sorte qu'une reprise ultérieure réutilise le même.

Les exécutions planifiées vérifient la marge avant de démarrer. Si le compte qu'une exécution devrait utiliser dispose de 10 % ou moins sur une fenêtre, l'exécution démarre à la place sur le compte ayant le plus de marge — et si tous les comptes sont presque épuisés, sur celui qui se libère en premier. La ligne de l'exécution dans l'historique du planning indique le compte retenu et celui qu'il a remplacé.

Deux autres ajustements sont venus de mes propres blocages sur les limites. Depuis la version 0.11.7, une carte de limite Claude propose Reprendre dès que la limite est réinitialisée, ce qui m'évite de taper « continue » en revenant. Depuis la version 0.11.8, choisir un autre compte sur une tâche en cours prend effet dès la fin de son tour, et les messages que j'envoie entre-temps partent vers le nouveau compte. Auparavant, ce choix était silencieusement ignoré pendant qu'un tour tournait.

## Quels agents prennent en charge plusieurs comptes

- **Claude Code :** oui, avec un dossier `CLAUDE_CONFIG_DIR` par compte. Les dossiers créés par Yardlet partagent l'historique des conversations du dossier par défaut, si bien qu'une tâche peut changer de compte tout en conservant sa conversation.
- **Codex :** oui, avec un `CODEX_HOME` par compte. Chacun conserve son propre historique ; un compte supplémentaire ne participe donc à l'attribution automatique que si je l'y inclus.
- **Kimi Code et Grok Build :** oui, via `KIMI_CODE_HOME` et `GROK_HOME`, sur le même principe que Codex.
- **Cursor Agent et Antigravity CLI :** non. Chacun stocke sa connexion dans un seul élément fixe du trousseau.

## Ce qu'il ne fait pas

Chaque compte est un compte auquel je me suis moi-même connecté dans le CLI propre de l'agent. Yardlet ne crée pas de comptes, ne copie pas une connexion d'un dossier à un autre et ne déplace pas un tour déjà en cours d'exécution. Il choisit simplement où démarre la tâche suivante.

Les règles sont documentées dans [docs/NATIVE_SESSION_STORAGE.md](https://github.com/zzunkie/yardlet/blob/main/docs/NATIVE_SESSION_STORAGE.md) (« Automatic account assignment ») et [docs/PROVIDER_CONNECTIONS.md](https://github.com/zzunkie/yardlet/blob/main/docs/PROVIDER_CONNECTIONS.md).
