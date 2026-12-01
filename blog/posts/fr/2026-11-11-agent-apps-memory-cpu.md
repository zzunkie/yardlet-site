---
title: "Mémoire et CPU de huit applications d'agents de codage sur un même Mac"
slug: agent-apps-memory-cpu
date: 2026-11-11
kind: "Mesure"
description: "Les 9 et 10 novembre, j'ai mesuré Yardlet 0.11.10 et sept autres applications d'agents de codage sur un même MacBook Pro : au repos au premier lancement, avec dix tâches en streaming, avec vingt onglets de navigateur et sur une heure. Voici les chiffres, les points où Yardlet fait moins bien, ce que le tableau ne montre pas et les données brutes."
---

Je développe [Yardlet](https://github.com/zzunkie/yardlet), une application Mac gratuite et open source qui exécute des agents de codage comme Codex et Claude Code dans une seule fenêtre.

J'ai lancé ce projet parce que les applications d'agents que j'utilisais saturaient mon Mac. Avec quelques agents actifs simultanément, les applications Electron absorbaient de plus en plus de mémoire ; j'en ai donc écrit une native. Ce n'était qu'un ressenti, pas une mesure. Les 9 et 10 novembre, j'ai mesuré Yardlet face aux applications réellement utilisées pour cet usage, sur un même Mac, selon le même protocole. Cet article consigne ces deux journées. Chacune de ces applications publie fréquemment des mises à jour : lisez-le comme un instantané daté, pas comme un classement.

## Ce que j'ai mesuré

Huit applications, chacune dans sa dernière version publique au 9 novembre (pour T3 Code, la dernière version hors nightly), chaque téléchargement vérifié par son SHA-256 publié et sa notarisation Apple : Yardlet 0.11.10, Herdr 0.1.14 (avec son serveur herdr-core 0.1.19), Conductor 0.93.0, cmux 0.65.2, Superset 2.0.6, T3 Code 0.1.7, Paseo 0.15.3 et Orca 1.4.254. Yardlet 0.11.11 est sorti après ces essais et ne figure pas dans le tableau. Les applications Codex et Claude n'y figurent pas non plus : toutes deux s'ouvrent sur un écran de connexion, et cette campagne n'utilisait aucun compte.

Tout s'est exécuté sur un seul MacBook Pro (M1 Pro, 16 Go) sous macOS 15.6.1, avec Docker Desktop lancé comme à son habitude sur cette machine. Chaque application démarrait dans un dossier personnel neuf et vide, sans réglages enregistrés ni connexion. Les commandes `claude` et `codex` étaient remplacées par des doublures : de petits scripts qui répondent comme les véritables CLI sans appeler de modèle, de sorte que rien ne quittait la machine et que chaque application recevait le même type de flux au même rythme, environ 30 fragments par seconde.

La mémoire correspond à la somme de `phys_footprint` — le chiffre affiché sous « Mémoire » par le Moniteur d'activité — pour tous les processus que macOS impute à l'application : ses propres processus, les moteurs de rendu web, les processus GPU, les services système WebKit utilisés par ses vues web, ainsi que les shells et serveurs qu'elle démarre. Herdr exécute ses agents via un serveur distinct, herdr-core, que macOS n'impute pas à l'application ; je l'ai donc additionné au total de Herdr. Les CLI d'agents factices sont exclus de tous les totaux. Le CPU correspond à la moyenne sur la période d'échantillonnage, relevée une fois par seconde ; 100 % représente un cœur complet.

## Au repos, au premier lancement

Chaque application a été ouverte pour la première fois, laissée tranquille 60 secondes, puis échantillonnée pendant 120 secondes. Trois passes, en ordre tournant ; la passe médiane est indiquée.

| Application | Mémoire | CPU | Premier écran |
|---|---:|---:|---|
| Yardlet 0.11.10 | 53 MiB | 0,5 % | Écran d'accueil |
| Herdr 0.11.14 | 77 MiB | 0,9 % | Fenêtre principale, sans connexion |
| Conductor 0.93.0 | 153 MiB | 6,0 % | Fenêtre vide avant inscription |
| cmux 0.65.2 | 193 MiB | 28,9 % | Vidéo de bienvenue |
| Superset 2.0.6 | 259 MiB | 0,2 % | Connexion |
| T3 Code 0.1.7 | 532 MiB | 1,2 % | Intégration |
| Paseo 0.15.3 | 537 MiB | 6,1 % | Configuration |
| Orca 1.4.254 | 675 MiB | 17,2 % | Intégration |

Il s'agit du coût du premier écran de chaque application — ce que voit un nouvel utilisateur — et non d'une application connectée avec de vrais projets. Conductor et Superset exigent un compte pour aller plus loin. cmux lit une vidéo de bienvenue au premier lancement ; au second lancement, sans elle, cmux consommait 168 MiB et 2,9 %.

## En charge

Les scénarios en charge nécessitent une vue de conversation qui accepte l'agent factice sans compte ; seules trois applications ont donc pu les exécuter : Yardlet, T3 Code et Paseo. Les clics et saisies étaient scriptés, identiques pour chaque application, dans une fenêtre de même taille. Une seule passe par scénario.

- **Dix tâches en streaming :** dix tâches, chacune dotée d'un long historique au départ, streament simultanément pendant environ six minutes et demie ; cinq minutes échantillonnées.
- **Basculement entre tâches longues :** avec cet historique, la tâche suivante s'ouvre toutes les 10 secondes puis défile vers le haut et vers le bas, pendant cinq minutes.
- **Vingt onglets de navigateur :** vingt vraies pages publiques (dépôts, pull requests et issues GitHub ; documentations d'Apple, Python, MDN, React, Tailwind, Next.js, Kubernetes et TypeScript ; deux articles Wikipédia, Stack Overflow, Hacker News, Reddit, ainsi que les pages Vercel, Figma et MacBook Pro) ouvertes dans le navigateur intégré ; une minute de stabilisation, puis deux minutes échantillonnées.
- **Session d'une heure :** dans cet état, avec les vingt onglets toujours ouverts, trois tâches reçoivent un nouveau tour de streaming de deux minutes toutes les 5 minutes, le navigateur passe à l'onglet suivant toutes les 30 secondes et, entre-temps, la tâche suivante s'ouvre et défile toutes les 10 secondes.

| Scénario | Yardlet 0.11.10 | T3 Code 0.1.7 | Paseo 0.15.3 |
|---|---:|---:|---:|
| Dix tâches en streaming | 214 MiB · 45 % | 867 MiB · 47 % | 987 MiB · 67 % |
| Basculement entre tâches longues | 275 MiB · 7 % | 774 MiB · 8 % | 845 MiB · 10 % |
| Vingt onglets de navigateur | 2 474 MiB · 1,6 % | pas de navigateur | 4 227 MiB · 90 % |
| Une heure, mémoire début → fin | 1 793 → 1 847 MiB | 798 → 908 MiB | 4 361 → 4 362 MiB |
| Une heure, CPU | 16 % | 16 % | 100 % |

La mémoire sur les trois premières lignes est la médiane sur la période d'échantillonnage. Les lignes d'une heure donnent la mémoire de la première et de la dernière minute ainsi que le CPU moyen. Yardlet a tourné deux heures : sa première heure figure dans le tableau, et il a terminé la deuxième à 1 904 MiB. Yardlet comptait un processus dans les deux premiers scénarios et 27 dans celui du navigateur ; Paseo en comptait 56 dans ce dernier.

T3 Code ne dispose pas de navigateur intégré ; sa session d'une heure ne comporte donc aucun onglet, alors que celles de Yardlet et de Paseo en contiennent vingt. Sa consommation mémoire plus faible sur cette ligne n'est pas directement comparable à celle de Yardlet ; pour le navigateur, la comparaison pertinente oppose Yardlet à Paseo. T3 Code a également utilisé la doublure Claude Code, car son chemin Codex exige une connexion ChatGPT ; Yardlet et Paseo ont utilisé la doublure Codex.

## Où Yardlet fait moins bien

- Au repos, l'écran de connexion de Superset consommait moins de CPU que Yardlet : 0,16 % contre 0,48 %.
- Yardlet est la seule application du lot à démarrer un CLI d'agent dès le lancement, un app-server Codex chargé de lire le compte. Ici il s'agissait de la doublure, exclue du total. Le véritable binaire ajoute sa propre consommation mémoire.
- Vingt onglets coûtent 2,5 Go à Yardlet, principalement dans les moteurs de rendu de son navigateur. C'est moins que les 4,2 Go de Paseo pour les mêmes pages, mais cela reste le chiffre le plus élevé de Yardlet dans cet article. Je n'ai pas lancé la session d'une heure de Yardlet sans onglets ; le tableau ne dit donc pas ce qu'il consomme sur une heure si vous n'ouvrez jamais le navigateur.
- Sur la session de deux heures, le thread principal de Yardlet est resté occupé un quart de seconde ou plus à 264 reprises, dont 122 au cours de la première heure. La médiane était de 0,28 seconde et le maximum de 0,44 seconde. Yardlet consigne lui-même ces pauses ; les autres applications ne le font pas, je n'ai donc pas pu les comparer.

## Ce que ces mesures ne disent pas

Les CLI d'agents étaient des doublures. Ni les vrais modèles, ni les vraies sorties d'agents, ni les applications connectées n'ont été mesurés, et un vrai CLI d'agent ajoute sa propre empreinte mémoire dans chaque application. Le temps de démarrage et la réactivité perçue n'ont pas été mesurés non plus.

Les essais portent sur un seul Mac. La VM de Docker Desktop y occupait environ 4,8 Go, si bien que la mémoire libre était réduite, en particulier dans les scénarios en charge, et le CPU peut apparaître plus élevé que sur une machine plus à l'aise. Chaque scénario en charge n'a été exécuté qu'une fois.

Herdr, cmux et Orca n'ont été mesurés qu'au repos cette fois-ci. Ils affichent les agents dans un terminal, ce qui relève d'une comparaison distincte d'une vue de conversation, et j'ai manqué de temps pour la mener. Conductor et Superset demandent un compte avant d'afficher quoi que ce soit d'autre.

## Vérifier par vous-même

Tout ce qui sous-tend les tableaux accompagne cet article :

- [runs.csv](/blog/assets/agent-apps-memory-cpu/runs.csv) : chaque exécution, avec la mémoire médiane et maximale, le CPU moyen et au 95e percentile, le nombre de processus et la charge moyenne. Le fichier inclut les seconds lancements, Yardlet mesuré une nouvelle fois à côté de Herdr plus tard dans la soirée, ainsi que deux passes que j'ai écartées. Ces deux passes s'étaient arrêtées sur une boîte de dialogue macOS « Trousseau introuvable » provoquée par un dossier personnel vide et qu'un utilisateur disposant d'un trousseau de session ne voit jamais ; j'ai donc remesuré ces applications.
- [fake-codex.py](/blog/assets/agent-apps-memory-cpu/fake-codex.py) et [fake-claude.py](/blog/assets/agent-apps-memory-cpu/fake-claude.py) : les doublures telles que je les ai utilisées. Elles dérivent de celles présentes dans [scripts/perf-bench](https://github.com/zzunkie/yardlet/tree/main/scripts/perf-bench) du dépôt Yardlet, enrichies de quelques réponses supplémentaires attendues par les applications.
- [sample-group.swift](/blog/assets/agent-apps-memory-cpu/sample-group.swift) : l'échantillonneur. Une fois par seconde, il lit `phys_footprint` et le temps CPU via `proc_pid_rusage` pour chaque processus appartenant au bundle de l'application ou imputé à celle-ci par macOS.
- [Le tableau en une seule image](/blog/assets/agent-apps-memory-cpu/table.png).

Pour reproduire les mesures au repos sur votre propre Mac, téléchargez chaque version et vérifiez son SHA-256 ainsi que sa notarisation, lancez-la avec `HOME` et `CFFIXED_USER_HOME` pointant vers un dossier vide et les doublures en tête du `PATH`, annulez la boîte de dialogue du trousseau si elle apparaît, attendez 60 secondes, puis exécutez l'échantillonneur pendant 120 secondes.

Si je refais cette campagne, elle fera l'objet d'un nouvel article daté plutôt que d'une modification de celui-ci.
