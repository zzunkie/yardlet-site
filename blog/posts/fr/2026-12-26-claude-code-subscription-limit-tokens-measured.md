---
title: "Ce qui consomme votre limite Claude Code : chaque type de jeton mesuré séparément"
slug: claude-code-subscription-limit-tokens-measured
date: 2026-12-26
keywords: "limite Claude Code, limite hebdomadaire Claude Code, limite lecture cache prompt Claude Code, abonnement Opus 5.6 vs Sonnet 5.6, Claude Code utilization_precise, poids des jetons Claude Code"
description: "Nous avons isolé les nouvelles entrées, les écritures en cache de 1 heure, les lectures de cache et la sortie sur Claude Opus 5.6 et Sonnet 5.6 à une résolution de 0.1%. Les lectures de cache comptent, les écritures de 1 heure consomment presque au tarif de 5 minutes, et Sonnet utilise ~0.65x à 0.74x d'Opus par jeton."
---

Les conseils publics sur la limite hebdomadaire de Claude Code se contredisent. Certains articles affirment que les lectures du cache de prompt comptent à peine dans le plafond d'abonnement. D'autres supposent que ce plafond suit les tarifs publics de l'API dollar pour dollar, ou avancent qu'Opus épuise le quota hebdomadaire 2x à 11x plus vite que Sonnet.

Anthropic ne publie pas les coefficients de limite des abonnements, et des journaux de développement mixtes ne permettent pas de les séparer proprement. Le 26 décembre 2026, nous avons lancé des charges contrôlées sur `claude 2.1.358` avec `claude-opus-5-6` et `claude-sonnet-5-6`, en consommant un seul type de jeton à la fois (nouvelles entrées, écritures en cache de 1 heure, lectures de cache et sortie) et en relevant la limite sur sept jours avant et après chaque bloc.

Les lectures de cache comptent bien dans la limite hebdomadaire, avec une remise supplémentaire d'environ 45% par rapport au tarif public de l'API. Lire `140.8M` de jetons en cache sur Opus 5.6 a fait monter le compteur sur sept jours de `+0.5%`, et lire `176.5M` sur Sonnet 5.6 l'a aussi monté de `+0.5%`. Sur Opus, cela revient à environ `0.027x` d'une entrée non mise en cache par jeton : plus léger que le ratio public API de `0.05x`, mais suffisant pour peser sur les longues sessions.

Les écritures en cache d'une heure ont consommé le quota près du taux de 5 minutes. Les entrées non mises en cache et la sortie ont suivi leur ratio tarifaire API de 1:5 (`~$3.0` par `0.1%` sur Opus 5.6). Les écritures en cache d'une heure affichent `2.0x` sur la grille API, mais n'ont consommé que `1.16x` à `1.29x` des entrées non mises en cache (`~$5.2` par `0.1%` sur Opus), ce qui correspond au multiplicateur `1.25x` du cache de 5 minutes.

Passer d'Opus 5.6 à Sonnet 5.6 a réduit la consommation de quota par jeton d'environ `26%` à `35%`, alors même que Sonnet 5.6 coûte moitié moins cher sur la grille API (`0.50x`). Sur les quatre types de jetons, Sonnet 5.6 a consommé environ `0.65x` à `0.74x` du quota par jeton d'Opus 5.6. Par `1%` de quota hebdomadaire, Opus 5.6 a fourni environ `1.3x` à `1.5x` plus de valeur au tarif public API que Sonnet 5.6.

## Mesurer avec une résolution de 0.1%

L'écran `/usage` arrondit l'utilisation du forfait au pourcent entier supérieur et masque les petits écarts. Envoyer la requête de contrôle interne `get_usage` de Claude Code (le même appel local que `/usage`, sans aucun tour de modèle) renvoie `seven_day.utilization_precise` par pas de `0.1%` ainsi qu'un horodatage serveur `as_of` mis à jour toutes les 60 à 90 secondes.

Tous les essais ont tourné sur un seul abonnement Claude personnel le 26 décembre 2026 (fenêtre `seven_day` uniquement, `five_hour: null`, `Claude Code` à 100% de la répartition d'usage, `claude 2.1.358`). Les tarifs API publiés par Anthropic à cette date correspondaient au `total_cost_usd` renvoyé par le CLI jusqu'à la septième décimale :

| Modèle | Nouvelle entrée (`/1M`) | Écriture cache 5m (`/1M`) | Écriture cache 1h (`/1M`) | Lecture cache (`/1M`) | Sortie (`/1M`) |
|---|---|---|---|---|---|
| `claude-opus-5-6` | `$4.00` | `$5.00` | `$8.00` | `$0.20` | `$20.00` |
| `claude-sonnet-5-6` | `$2.00` | `$2.50` | `$4.00` | `$0.10` | `$10.00` |

Pour isoler chaque catégorie de jetons, nous avons exécuté quatre charges via `/opt/homebrew/bin/claude -p --output-format stream-json --strict-mcp-config --no-session-persistence` et attendu un relevé `as_of` frais avant et après chaque bloc.

Pour les nouvelles entrées (`in`), nous avons défini `DISABLE_PROMPT_CACHING=1` afin de maintenir `cache_creation_input_tokens` et `cache_read_input_tokens` à `0`, puis envoyé des prompts synthétiques uniques de 565K jetons (`12` tours sur Opus, `24` tours sur Sonnet) demandant `"OK"` (4 jetons de sortie).

Pour les écritures en cache d'une heure (`cc_1h`), nous avons laissé le cache par défaut actif (les abonnements Claude Code appliquent automatiquement le cache éphémère de 1 heure) et envoyé des prompts uniques dans de nouvelles sessions selon deux tailles (`160K` sous les 200K, et `554K` au-dessus). Cela plaçait `99.8%+` du coût tarifaire dans `ephemeral_1h_input_tokens`.

Pour les lectures de cache (`cr`), nous avons ouvert une session `stream-json` persistante, préchauffé une fois un corpus de `687K` jetons, attendu une ligne de base `as_of` fraîche après le préchauffage pour exclure l'écriture, puis envoyé `200` (Opus) ou `250` (Sonnet) tours consécutifs `"Ping N: reply with only OK"`. Ainsi, `99.7%` du coût après préchauffage provenait de `cache_read_input_tokens`.

Pour la sortie (`out`), nous avons lancé `14` nouvelles sessions en parallèle générant `~50K` jetons de sortie par tour (`1` tour par worker sur Opus = `705K` de sortie ; `2` tours par worker sur Sonnet = `1.39M` de sortie). Cette configuration gardait `85%` à `88%` du coût tarifaire dans `output_tokens`, et nous avons soustrait l'écriture fixe en cache de `17K` du prompt système à chaque tour.

Un témoin au repos de 54 minutes sans aucune requête est resté plat (`10.1% -> 10.1%`, `+0.0%`). Comme `seven_day.utilization_precise` avance par pas de `0.1%`, chaque écart comporte une marge d'arrondi de `+-0.05%` (environ `+-10%` sur un essai à `+0.5%` et `+-5%` sur `+0.9%` à `+1.2%`). Nous avons aussi vérifié les fichiers JSONL locaux dans `~/.claude/projects` sur chaque fenêtre pour comptabiliser toute dépense parallèle en arrière-plan sur le même compte. Les paliers d'abonnement, les régions, la charge de pointe ou d'éventuelles modifications serveur côté Anthropic peuvent faire varier aussi bien les dollars absolus par `1%` que les poids relatifs.

## Résultats sur les 10 essais

| Essai | Modèle | Type de jeton | Jetons principaux | Coût tarifaire | Arrière-plan sur le compte | Delta `7d precise` | `$` tarifaire par `0.1%` | Quota par `1M` jetons |
|---|---|---|---|---|---|---|---|---|
| 1 | Opus 5.6 | Nouvelle entrée (`565K x 12`) | `6.786M` | `$27.15` | `$0.25` | `12.9 -> 13.8` (`+0.9%`) | `$3.02` | `0.1326%` |
| 2 | Opus 5.6 | Écriture cache 1h (`554K x 6`) | `3.321M` | `$26.59` | `$0.00` | `7.3 -> 7.8` (`+0.5%`) | `$5.32` | `0.1505%` |
| 3 | Opus 5.6 | Écriture cache 1h (`160K x 20`) | `3.206M` | `$25.70` | `$0.80` | `10.9 -> 11.4` (`+0.5%`) | `$5.14` | `0.1560%` |
| 4 | Opus 5.6 | Lecture cache (`700K x 200`) | `140.820M` | `$28.26` | `$0.73` | `7.9 -> 8.4` (`+0.5%`) | `$5.65` | `0.0036%` |
| 5 | Opus 5.6 | Sortie (`50K x 14`) | `0.705M` | `$16.09` (`$14.11` out) | `$2.98` | `11.4 -> 11.9` (`+0.5%`) | `~$3.3` (net out) | `~0.61%` |
| 6 | Sonnet 5.6 | Nouvelle entrée (`565K x 24`) | `13.581M` | `$27.17` | `$0.64` | `13.8 -> 15.0` (`+1.2%`) | `$2.26` | `0.0884%` |
| 7 | Sonnet 5.6 | Écriture cache 1h (`554K x 12`) | `6.649M` | `$26.61` | `$1.55` | `8.5 -> 9.3` (`+0.8%`) | `$3.33` | `0.1203%` |
| 8 | Sonnet 5.6 | Écriture cache 1h (`160K x 40`) | `6.426M` | `$25.75` | `$0.79` | `10.2 -> 10.9` (`+0.7%`) | `$3.68` | `0.1089%` |
| 9 | Sonnet 5.6 | Lecture cache (`706K x 250`) | `176.509M` | `$17.71` | `$3.37` | `15.8 -> 16.3` (`+0.5%`) | `~$4.1` (net cr) | `~0.0024%` |
| 10 | Sonnet 5.6 | Sortie (`50K x 28`) | `1.387M` | `$15.89` (`$13.87` out) | `$6.09` | `15.0 -> 15.7` (`+0.7%`) | `~$2.6` (net out) | `~0.39%` |

*(Pour les essais 5, 9 et 10, la colonne « net » soustrait l'écriture fixe en cache du prompt système et la dépense d'arrière-plan du compte au taux de cache mesuré sur Opus. Les cinq essais principaux courts 1, 2, 3, 6 et 8 présentaient `$0.00` à `$0.80` de dépense en arrière-plan, soit moins de `0.02%` de quota. Les chiffres bruts vont dans le même sens pour chaque type de jeton.)*

```diagram claude-limit-weights
Opus 5.6 (quota par 1M jetons, normalisé sur nouvelle entrée = 1.00x)
  Nouvelle entrée $4.00/M -> 0.133% / 1M  (1.00x mesuré | 1.00x tarif API)
  Sortie         $20.00/M -> ~0.61% / 1M  (~4.6x mesuré | 5.00x tarif API)
  Écriture 1h     $8.00/M -> 0.153% / 1M  (1.16x mesuré | 2.00x tarif API -> ~taux 5m)
  Lecture cache   $0.20/M -> 0.0036%/ 1M  (0.027x mesuré| 0.05x tarif API -> ~45% remise en plus)

Sonnet 5.6 vs Opus 5.6 (même valeur tarifaire API = ~$26)
  Nouvelle entrée $27.15 Opus -> +0.9% | $27.17 Sonnet -> +1.2% (Sonnet = 0.67x/jeton)
  Écriture 1h     $25.70 Opus -> +0.5% | $25.75 Sonnet -> +0.7% (Sonnet = 0.70-0.74x/jeton)
  Lecture cache   $28.26 Opus -> +0.5% | $17.71 Sonnet -> +0.5% (Sonnet = ~0.68x/jeton)
```

## Les lectures de cache comptent, avec environ 45% de remise supplémentaire

Sur l'API, les lectures de cache sur Opus 5.6 coûtent 95% moins cher que les entrées non mises en cache (`$0.20/M` contre `$4.00/M`, un ratio de `0.05x`). Comme les limites API de jetons d'entrée par minute excluent aussi les jetons en cache sur plusieurs modèles, de nombreux articles ont transposé cette règle aux abonnements Claude et affirmé que les lectures de cache comptaient à peine.

Elles comptent bien. Envoyer 200 petits pings `"OK"` sur un contexte préchauffé de `700K` jetons a produit `140.82M` jetons lus en cache (`$28.26` au tarif public) et fait passer `seven_day.utilization_precise` de `7.9%` à `8.4%` (`+0.5%`). Répéter le test sur Sonnet 5.6 avec 250 pings (`176.51M` jetons lus en cache, `$17.71` au tarif public) a fait passer le compteur de `15.8%` à `16.3%` (`+0.5%`).

Comparer `0.0036% / 1M` aux `0.1326% / 1M` des nouvelles entrées place les lectures de cache autour de `0.027x` d'une entrée non mise en cache sur les deux modèles. Par dollar au tarif public, c'est environ 45% plus léger que les nouvelles entrées ou la sortie, ce qui explique pourquoi les sessions au cache chaud durent bien plus longtemps que les prompts à froid. Malgré tout, `0.0036%` par million de jetons finit par peser dans les boucles d'agent : 200 tours d'appels d'outils sur un contexte de `500K` jetons brûlent `100M` de lectures de cache (`~0.36%` sur Opus) rien qu'en relecture du contexte, avant même de compter les nouvelles écritures ou le code généré.

## Les écritures en cache d'une heure se comportent comme des écritures de 5 minutes

Les abonnements Claude Code activent par défaut le cache éphémère de 1 heure (`ephemeral_1h_input_tokens`), affiché à `2.0x` de l'entrée de base sur l'API (`$8/M` sur Opus 5.6, `$4/M` sur Sonnet 5.6). Si les abonnements facturaient `2.0x` dans le compteur hebdomadaire, `3.32M` de jetons d'écritures en cache de 1 heure sur Opus (`$26.59`) consommeraient `~0.88%`, au niveau de `6.79M` de jetons de nouvelles entrées (`$27.15 -> +0.9%`).

Les deux essais d'écritures en cache de 1 heure sur Opus n'ont consommé que `+0.5%` :

- Taille de prompt `554K` (`3.321M` jetons, `$26.59`, `$0.00` en arrière-plan) : `7.3% -> 7.8%` (`+0.5%`, `0.1505% / 1M`)
- Taille de prompt `160K` (`3.206M` jetons, `$25.70`, `$0.80` en arrière-plan) : `10.9% -> 11.4%` (`+0.5%`, `0.1560% / 1M`)

Diviser `0.153% / 1M` par les `0.1326% / 1M` des nouvelles entrées donne `1.16x`. Sur Sonnet 5.6 (`0.114% / 1M` contre `0.0884% / 1M`), le ratio atteint `1.29x`. Les deux se situent près de `1.25x`, le multiplicateur API des écritures en cache de 5 minutes (`$5/M` sur Opus, `$2.50/M` sur Sonnet).

Comparer les paires à `160K` et `554K` n'a montré aucun supplément au-delà de `200K` jetons d'entrée, ni sur Opus 5.6 (`$5.14` contre `$5.32` par `0.1%`), ni sur Sonnet 5.6 (`$3.68` contre `$3.33` par `0.1%`).

## Sonnet 5.6 réduit la consommation de ~30% par jeton malgré un prix API divisé par deux

Sur la grille tarifaire API d'Anthropic, Sonnet 5.6 coûte moitié moins cher qu'Opus 5.6 dans chaque colonne (`$2/$4/$0.10/$10` contre `$4/$8/$0.20/$20`). Nous nous attendions donc à ce qu'un montant API identique (`~$26`) sur les deux modèles entraîne la même baisse en pourcentage.

Lors de deux essais consécutifs espacés d'une minute, à taille de prompt identique de `160K` et dépense tarifaire quasi égale (`$25.75` contre `$25.70`, arrière-plan `$0.79` contre `$0.80`), Sonnet 5.6 a fait monter le compteur de `+0.7%` contre `+0.5%` pour Opus 5.6. L'écart s'est maintenu sur les quatre types de jetons :

| Type de jeton | Opus 5.6 (`$ tarif / 1%`) | Sonnet 5.6 (`$ tarif / 1%`) | Valeur dollar Opus / Sonnet par `1%` | Quota Sonnet / Opus par jeton |
|---|---|---|---|---|
| Nouvelle entrée | `$30.2` | `$22.6` | `1.34x` | `0.67x` |
| Écriture cache 1h | `$52.3` | `$35.0` | `1.49x` | `0.74x` |
| Lecture cache | `$56.5` | `~$41` | `~1.38x` | `~0.68x` |
| Sortie | `~$33` | `~$26` | `~1.27x` | `~0.65x` |

Anthropic n'indique pas pourquoi Sonnet 5.6 pèse davantage par dollar API qu'Opus 5.6 dans le quota (que les pondérations d'abonnement reposent encore sur une ancienne base Sonnet à `$3/$15` ou sur des coûts d'infrastructure internes). Quelle que soit la formule interne, passer d'Opus 5.6 à Sonnet 5.6 a réduit la consommation de quota par jeton d'environ `26%` à `35%`, loin des `50%` suggérés par la grille tarifaire.

## Comment économiser votre quota hebdomadaire

Réinitialisez ou compactez les longues sessions quand vous changez de tâche. Garder une transcription de `500K` jetons active sur des centaines d'appels d'outils grignote du quota hebdomadaire rien que par la relecture du contexte (`~0.36%` par 200 tours sur Opus). Traîner les logs de débogage de la veille coûte donc plus cher que repartir sur une session propre.

Protégez les préfixes de cache de prompt et gardez les réponses concises. Les entrées non mises en cache et la sortie consomment le quota environ `1.6x` à `1.8x` plus vite par dollar tarifaire API que les requêtes en cache (`~$3.0` par `0.1%` contre `~$5.2` à `$5.6` par `0.1%`). Modifier le début d'un prompt provoque des défauts de cache, et demander de longues explications ou des affichages complets de fichiers tape dans la tranche la plus lourde du compteur (`~0.61%` par `1M` de jetons de sortie sur Opus 5.6).

Ne basculez sur Sonnet que s'il termine en un nombre de tours comparable. Comme Sonnet 5.6 économise `~30%` par jeton au lieu de `50%`, toute tâche où Sonnet a besoin de deux tours de reprise supplémentaires pour corriger ce qu'Opus 5.6 règle du premier coup finit par consommer plus de quota hebdomadaire.

N'estimez pas le quota d'abonnement restant à partir de dollars équivalents API. Sur ce seul compte, `1%` de quota hebdomadaire allait de `$22.6` (nouvelles entrées Sonnet) à `$56.5` (lectures de cache Opus), un écart de `2.5x` qui dépend uniquement du modèle et de la part de cache. C'est pourquoi nous affichons séparément les coûts locaux en équivalent API et les limites serveur en direct issues de `get_usage` dans la vue d'utilisation de [Yardlet](https://github.com/zzunkie/yardlet), plutôt que de convertir l'un en l'autre.
