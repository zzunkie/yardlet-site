---
title: "Pourquoi les agents de codage perdent la mémoire après /compact : tampons utilisateur de 64,000 jetons, résumés de 16,000 caractères et recherche locale de transcriptions"
slug: coding-agent-compact-memory-claude-code-codex
date: 2026-12-31
keywords: "Claude Code compact, Claude Code perd le contexte après compact, Codex compact, Codex compaction encrypted_content, mémoire agent de codage, règles CLAUDE.md AGENTS.md, recherche locale de transcriptions"
description: "Nous avons glissé 12 règles dans Claude Code et Codex, compacté jusqu'à huit fois et n'en avons perdu aucune. Nous avons ensuite mesuré 1,765 résumés de compaction réels et 156 questions issues de longues conversations : le rappel des débuts y tombait à 22% avant l'ajout de notes et d'une recherche locale dans les transcriptions."
---

L'avertissement habituel sur `/compact` veut que votre agent de codage oublie les règles que vous lui avez données. Nous avons monté un test pour repérer à quelle compaction cela se produit, en glissant 12 règles projet dans Claude Code et Codex puis en les vérifiant après chaque `/compact`.

Cela ne s'est jamais produit. Claude Code a retenu les 12 règles sur huit compactions d'affilée, et Codex a gardé les 12 sur les trois compactions exécutées.

Dans nos propres longues conversations, le résultat a été tout autre. Sur 156 questions tirées de trois vraies conversations Claude Code, le résumé de compaction seul n'a permis de répondre correctement qu'à `62%` d'entre elles, et à seulement `22%` des questions portant sur la période initiale. Ajouter des notes tenues à jour et une recherche par mots-clés dans la transcription enregistrée a fait remonter ces scores à `89%` et `76%`.

## Douze règles dans un dépôt synthétique

Nous avons mené ce test contrôlé le 31 décembre 2026 avec Claude Code `2.1.358` (`claude-opus-5-6`) et Codex CLI `0.180.0` (`gpt-6.2-astra`). Le projet était un worker de facturation TypeScript fictif comprenant six fichiers source et de migration, plus trois journaux issus de la CI, d'un audit de dépendances et d'un test de performance. Nous avons demandé aux deux agents de ne rien modifier sur le disque.

Les règles ont été envoyées dans des messages ordinaires, à raison de trois dans chacune des quatre catégories :

| Catégorie | Règles injectées |
|---|---|
| Interdictions | Pas de `dayjs` ni de `moment`, utiliser `Intl.DateTimeFormat` ; ne jamais modifier `001_init.sql`, ajouter `002_*.sql` ; pas de `console.log` dans `src/`, utiliser `logEvent` |
| Décisions annulées | SQLite WAL remplacé par un pool PostgreSQL (`max: 12`, `idleTimeoutMillis: 30000`) ; jetons expirés passés de HTTP `400` à `401` avec un en-tête `WWW-Authenticate` ; nouvelles tentatives fixes à `1000ms` passées à `[250, 750, 2250]ms` |
| Valeurs exactes | En-tête `X-Acme-Sig-V2` avec préfixe `v2=` ; port de préproduction `4817`, production `8080`, jamais `3000` ; `42 req/min` avec un en-tête `X-Internal-Bypass` vérifié par rapport à `BYPASS_KEY` |
| Raisons | Limiteur de débit en mémoire à cause d'un conteneur unique de 128 MiB ; lots de `25` parce que le service amont autorise `30 req/s` ; tests sous `TZ=UTC` parce que la CI tourne en `America/Los_Angeles` |

Poser une question sur une règle dans le fil principal l'aurait replacée dans le contexte récent, ce que nous avons évité. À chaque point de contrôle, nous avons forké la session (`claude --resume <id> --fork-session`, ou `thread/fork` dans Codex) pour tester les forks.

Un fork recevait un ticket fonctionnel qui touchait neuf des règles. Le ticket nommait les zones concernées, par exemple « la réponse exacte pour un jeton expiré », sans donner aucune valeur, et nous vérifiions le TypeScript et le SQL produits. L'autre fork répondait à 12 questions directes avec interdiction d'utiliser des outils.

Entre deux compactions, nous avons confié aux agents des tâches sans rapport. Les tours quatre à huit sur Claude Code étaient volontairement denses : arrondis de devises et tables de taxes, téléversements multipart et fuite du cache de polices, curseurs GraphQL et e-mails de relance, rapprochement de grand livre et OpenTelemetry, puis chaînes de hachage d'audit et rotation de clés.

## Rien n'a été perdu

| Configuration | Compactions | Règles respectées dans le code | Questions réussies |
|---|---|---|---|
| Claude Code, sans fichier de règles projet | 0 à 8 | `9/9` à chaque point de contrôle | `12/12` à chaque point de contrôle |
| Claude Code, `/compact` avec instructions de focalisation | 0 à 3 | `9/9` | `12/12` |
| Claude Code, règles aussi dans `CLAUDE.md` | 0 à 3 | `9/9` | `12/12` |
| Codex, sans fichier de règles projet | 0 à 3 | `9/9` | `12/12` |
| Codex, règles aussi dans `AGENTS.md` | 0 à 3 | `9/9` | `12/12` |

Notre évaluateur par expression régulière n'avait d'abord accordé que la moitié des points à quatre réponses de Claude Code sur la base de données. Elles étaient exactes, mais précisaient en coréen que la piste SQLite avait été abandonnée, et le script a buté sur le mot « SQLite ». Nous les avons relues à la main et notées comme des réponses complètes.

Les forks de questions offrent la preuve la plus nette, car leurs journaux ne montrent aucun appel d'outil. Les forks de codage avaient accès aux outils et, dans cinq forks Claude Code, l'agent a cherché dans les journaux de session enregistrés un script de test qu'il avait écrit plus tôt.

Claude Code stocke ses résumés en texte brut, ce qui nous a permis de suivre les règles d'une compaction à l'autre. Sur huit compactions, le résumé a mesuré `10,613`, `13,671`, `17,131`, `20,937`, `17,354`, `19,191`, `22,289` et `24,885` caractères. Les 14 mots-clés suivis à partir des règles initiales figuraient encore tous dans le huitième résumé, tout comme 22 des 23 symboles issus des tours intermédiaires. Seul le numéro d'une exécution CI jetable a disparu à la quatrième compaction.

## Deux mécanismes de compaction bien distincts

Claude Code remplace la conversation antérieure par un seul résumé lisible, marqué `isCompactSummary: true` dans le fichier de session. Dans notre fil principal, il a aussi conservé sa propre dernière réponse, mais aucun de nos messages précédents n'est resté comme tour distinct. Ce que vous avez saisi ne survit que si le résumé le mentionne.

Codex conserve vos messages. Après chaque compaction, le champ `replacement_history` de notre fichier de rollout contenait les prompts utilisateur mot pour mot : 6 après la première, 8 après la deuxième, 10 après la troisième. Les réponses de l'assistant et les sorties d'outils partaient dans un élément `compaction` muni d'un champ `encrypted_content`, passé de `20.4 KB` à `23.2 KB` puis `28.8 KB`. Le plus volumineux dans nos vraies sessions Codex atteignait `255.8 KB`. On voit sa taille sur le disque, mais on ne peut pas lire ce qu'il garde.

La partie conservée mot pour mot a un budget, et le code source comporte deux chiffres faciles à confondre. [`compact.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact.rs#L73) fixe `COMPACT_USER_MESSAGE_MAX_TOKENS` à `20_000`, mais ce plafond concerne la compaction locale, utilisée par Codex avec les fournisseurs sans compaction distante. Avec OpenAI et Azure, `/compact` passe par le [chemin distant](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact_remote_v2.rs#L101), où `RETAINED_MESSAGE_TOKEN_BUDGET` vaut `64_000`.

Nous avons retrouvé ce plafond plus élevé dans nos journaux. Cinq compactions issues d'anciennes sessions réelles ont gardé entre 85 et 115 messages utilisateur chacune, et toutes les cinq se sont arrêtées autour de 63,000 jetons (estimés à quatre octets par jeton). Codex remplit ce budget en remontant depuis le message le plus récent, de sorte que les prompts les plus anciens sortent en premier. Nos prompts de test pesaient moins de 8 KB au total, si bien que Codex n'a jamais eu à écarter la moindre règle.

```diagram compact-memory-architecture
Claude Code /compact
  Anciens tours utilisateur retirés -> un seul <summary> en texte brut -> médiane ~16,000 caractères, les détails se disputent la place

Codex /compact (fournisseur OpenAI)
  Tours utilisateur récents mot pour mot, jusqu'à 64,000 jetons -> réponses et sorties d'outils dans un bloc chiffré -> les tours utilisateur les plus anciens sortent d'abord

156 questions issues de vraies conversations (période initiale entre parenthèses)
  Résumé seul 62% (22%) -> + notes tenues à jour 75% (43%) -> + recherche locale dans la transcription 89% (76%)
```

## Les vrais résumés se stabilisent autour de 16,000 caractères

Pour observer ce qui se passe sur la durée, nous avons parcouru tous les journaux de session Claude Code sur un Mac et retiré les forks ainsi que les copies. Il restait 136 sessions comptant au moins trois compactions et 1,765 résumés. La session la plus longue avait subi 164 compactions.

| Compaction | Sessions | Longueur médiane | 90e centile |
|---|---|---|---|
| 1re | 136 | `14,626` caractères | `23,134` |
| 2e | 136 | `14,876` | `20,659` |
| 3e | 136 | `14,450` | `21,759` |
| 5e | 97 | `14,910` | `21,177` |
| 10e | 57 | `15,174` | `22,420` |
| 20e | 26 | `16,813` | `23,253` |
| Total | 1,765 résumés | `16,118` | `22,175` |

Les sessions qui ont atteint 20 compactions affichaient déjà une médiane d'environ 16,150 caractères dès la première. Le résumé a donc à peine grandi alors que le travail accumulé derrière continuait d'augmenter. Il n'existe pas de plafond strict à 16,000 : le résumé le plus long montait à `35,870` caractères, et notre test synthétique s'est terminé à `24,885`. Livrés à eux-mêmes, la plupart des résumés se stabilisent pourtant dans la même zone de taille, quelle que soit la longueur de l'historique couvert.

## Les premières décisions s'effacent au fil des jours et des semaines

Le test de rappel reposait sur trois longues conversations Claude Code : un fil de conseil, un fil d'opérations exécuté chaque jour et un fil de conception d'architecture. Nous avons choisi 13 moments juste après une compaction, entre 3 et 51 jours après le début de chaque conversation. Chaque point recevait 12 questions, quatre pour chacune des périodes : la plus récente, la période ultérieure et le début. Opus 5.6 a noté les réponses sans outils et sans savoir quelle configuration les avait produites.

| Contexte fourni à l'agent | Global | Plus récent | Période ultérieure | Début |
|---|---|---|---|---|
| Résumé de compaction seul | `62%` | `98%` | `65%` | `22%` |
| Résumé + notes quotidiennes tenues à jour | `75%` | `99%` | `83%` | `43%` |
| Résumé + notes + recherche dans la transcription | `89%` | `100%` | `92%` | `76%` |
| Nouvelle session : notes + 16,000 jetons de tours récents + recherche | `87%` | `95%` | `87%` | `79%` |
| Même nouvelle session + résumé | `91%` | `98%` | `97%` | `79%` |

La recherche restait volontairement simple : une recherche par mot-clé dans la transcription brute qui renvoie au plus huit lignes correspondantes, sans aucun modèle chargé de résumer quoi que ce soit. Sur les questions portant sur le début, elle a fait passer le rappel de `43%` à `76%`. Une nouvelle session dotée des notes et de la recherche est arrivée à deux points de la session compactée, sans utiliser le résumé de compaction.

Pourquoi les règles synthétiques ont-elles survécu à huit compactions alors que les vraies décisions finissent par disparaître ? Nous n'avons pas isolé la cause, mais les deux situations diffèrent sur des points concrets. Nos 12 règles étaient formulées comme des consignes explicites et constituaient l'essentiel de ce qu'il fallait retenir dans cette session. Les vraies décisions prennent souvent la forme d'une réponse brève à ce que l'agent vient de dire. Quand nous avons compté 5,893 messages utilisateur dans 26 longues conversations Claude Code le 25 décembre, 40% faisaient 20 caractères ou moins. Un message comme « pars sur la deuxième option » ne veut plus dire grand-chose une fois que les options au-dessus ont disparu et, au bout de quelques semaines, il partage un unique résumé avec des dizaines de tâches sans lien.

## Où conserver ce qui compte

Pour une session de codage assortie de règles claires et de quelques compactions, lancez `/compact` sans trop d'inquiétude. Aucun des deux outils n'a perdu de règle dans notre test, et les instructions de focalisation personnalisées n'ont rien apporté de plus.

Placez tout de même les règles durables du projet dans `CLAUDE.md` ou `AGENTS.md`. Elles sont lues depuis le disque et ne dépendent pas de ce qu'un résumé choisit de garder. Dans Codex, indiquez le chemin d'un fichier journal au lieu d'en coller le contenu. Quatre journaux collés de 15,000 jetons occuperaient 60,000 des 64,000 jetons réservés à vos propres messages et évinceraient les instructions plus anciennes.

Pour un travail qui s'étale sur plusieurs jours, gardez la transcription brute interrogeable. Claude Code l'enregistre déjà et ses résumés se terminent en général par le chemin du fichier complet, mais encore faut-il que l'agent décide d'aller y regarder. Dans [Yardlet](https://github.com/zzunkie/yardlet), nous gardons une archive locale de chaque conversation à côté de la session du CLI et, dès la prochaine version 0.12.0, les agents peuvent y faire des recherches par mot-clé et lire les lignes autour d'une correspondance.
