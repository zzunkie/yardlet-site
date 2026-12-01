---
title: "98 % de nos jetons Claude Code étaient des lectures de cache, mais seulement 52 % du coût"
slug: claude-code-tokens-cache-reads-cost
date: 2026-11-23
description: "Sur 8 jours de transcriptions Claude Code sur mon Mac, les lectures de cache représentaient 98 % des jetons mais 52 % du coût équivalent API, tandis que les écritures en cache et la sortie comptaient pour 35 % et 13 %."
---

Le 3 novembre à 18 h 39 (heure de Corée), j'ai écrit en coréen à ma session coordinatrice (une session d'agent qui distribue le travail aux autres sessions) : « On dirait que les gens aiment bien suivre leur consommation de jetons. Devrait-on l'afficher sur l'écran d'accueil ou ailleurs là où ça a du sens ? » À 18 h 49, j'ai ajouté : « Regardons ce que les gens apprécient et comparons l'existant. »

[Yardlet](https://github.com/zzunkie/yardlet) est une application Mac gratuite et open source que je développe pour exécuter des agents de codage tels que Claude Code et Codex côte à côte dans une seule fenêtre. Une session a examiné les pages de consommation des applications officielles des agents ainsi que les outils communautaires qui comblent ce manque. Les pages officielles mettent d'abord en avant les limites du forfait (pourcentage utilisé sur les fenêtres de 5 heures et hebdomadaire) et l'heure de réinitialisation. Elles omettent quelle tâche ou quel projet a consommé les jetons, quand une limite sera atteinte au rythme actuel et le coût équivalent API — des éléments que couvrent les outils communautaires.

Quatre décisions sont revenues : ajouter un bandeau de consommation sur l'écran d'accueil, y afficher aussi le coût équivalent API, activer le comptage par défaut et conserver les relevés pendant un an. Je les ai laissées à la coordinatrice, qui a retenu l'option recommandée pour chacune.

## Ce que montrent 8 jours de transcriptions

Avant de coder quoi que ce soit, la session a lu 8 jours de transcriptions Claude Code sur mon Mac, du 27 octobre au 3 novembre, en lecture seule.

Sur ces 8 jours, 98 % des jetons Claude Code étaient des lectures de cache, mais celles-ci ne représentaient que 52 % du coût équivalent API. Les écritures en cache comptaient pour 2 % des jetons et 35 % du coût, la sortie pour 0,2 % des jetons et 13 % du coût, et les nouvelles entrées (non mises en cache) pour moins de 0,01 % des deux. Le 17 novembre, une session a recompté les mêmes 8 jours avec les compteurs de la fonctionnalité publiée et a retrouvé exactement les mêmes parts. Sur les deux semaines suivantes, du 4 au 16 novembre, le même calcul plaçait les lectures de cache à 98 % des jetons et 49 % du coût. Les écritures en cache représentaient 35 % du coût, et la sortie 16 %.

| Catégorie | Part des jetons | Part du coût équivalent API |
| --- | --- | --- |
| Lectures de cache | 98 % | 52 % |
| Écritures en cache | 2 % | 35 % |
| Sortie | 0,2 % | 13 % |
| Nouvelles entrées | moins de 0,01 % | moins de 0,01 % |

Claude Opus 5.5 représentait 99,6 % de ces jetons. Sur la page tarifaire publique d'Anthropic (telle que copiée dans Yardlet le 3 novembre), ses tarifs par million de jetons sont de 4 $ en entrée, 5 $ pour une écriture en cache de 5 minutes ou 8 $ pour une écriture d'une heure, 0,20 $ pour une lecture de cache et 20 $ en sortie. Une lecture de cache coûte donc 1/20 d'une nouvelle entrée, une écriture en cache coûte 25 à 40 fois une lecture de cache, et la sortie coûte 100 fois une lecture de cache.

Ces dollars sont un équivalent API. Un abonnement ne les facture pas ; il fonctionne avec des limites de forfait, et l'application libelle ce chiffre « API equivalent ». Sur le bandeau d'accueil et la page de consommation, nous avons tracé les barres en coût équivalent API plutôt qu'en jetons, et affiché deux barres pour la répartition par catégorie — celle des jetons au-dessus de celle du coût — afin de voir les deux réalités côte à côte.

## Où le comptage s'est trompé

Claude Code écrit une ligne de transcription par bloc de contenu d'une réponse, et chacune de ces lignes porte la consommation de la réponse pendant que la sortie augmente jusqu'à son total final. Chaque réponse (`message.id`) est donc comptée une seule fois, en retenant sa sortie la plus élevée.

Une conversation forkée ou branchée copie les réponses antérieures dans un nouveau fichier. Notre première idée était de repérer les copies grâce à la date de création du fichier, ce qui n'a pas fonctionné. Parmi les fichiers des 3 derniers jours, 94 sur 222 contenaient une première réponse plus ancienne que la date de création du fichier, par exemple après le rangement de dossiers de comptes. À la place, nous conservons les 14 derniers jours d'identifiants de réponse dans une petite base SQLite, et un identifiant déjà vu n'ajoute que la sortie non encore comptabilisée. Le même identifiant est apparu dans deux fichiers 152 fois sur environ 79 000.

Codex écrit des totaux cumulés : chaque mesure correspond donc à l'écart avec la précédente, et le fichier d'un sous-agent Codex rejoue d'abord l'historique de son parent, que nous ignorons.

## Lire les limites des forfaits

Nous n'estimons jamais les limites de forfait à partir des jetons locaux et n'affichons que les relevés renvoyés par le fournisseur lui-même. Notre estimation « épuisé dans » repose sur deux relevés du fournisseur portant sur la même fenêtre, espacés d'au moins 15 minutes au cours de la dernière heure. Interroger les limites toutes les 5 minutes pendant que l'écran d'accueil était ouvert lançait les CLI de trois comptes 36 fois par heure ; nous avons donc espacé la vérification à toutes les 15 minutes.

Le comptage a été livré activé par défaut dans Yardlet 0.11.9, et le désactiver supprime le dossier des compteurs (`~/.yardlet/usage/`).
