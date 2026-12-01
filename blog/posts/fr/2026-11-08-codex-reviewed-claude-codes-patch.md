---
title: "Codex a relu trois fois le correctif de Claude Code : deux vraies régressions, une fausse alerte"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "Avant d'envoyer un correctif de cinq lignes à swift-winrt, j'ai demandé à Codex de relire trois fois le patch écrit par Claude Code. Deux remarques étaient de vraies régressions. La troisième était fausse, et la poursuivre a coûté deux modifications inutiles."
---

Je développe [Yardlet](https://github.com/zzunkie/yardlet), une application Mac gratuite et open source qui exécute des agents de codage tels que Claude Code et Codex dans une seule fenêtre. Ma configuration cette semaine-là tenait en une formule : « Claude Code écrit, Codex relit ». Un second modèle repère ce que le premier laisse passer.

Le 31 octobre, j'expérimentais une version Windows de Yardlet construite en Swift et WinUI 3, au-dessus de [swift-winrt](https://github.com/thebrowsercompany/swift-winrt), la projection Swift pour WinRT.

## Le bogue dans `NavigationView.MenuItems`

Dans l'application WinUI 3, sous Windows App SDK 1.7.250909003, `IVector<Object>.IndexOf` sur `NavigationView.MenuItems` ne retrouvait pas un élément ajouté via la projection. Il ne retrouvait même pas la valeur que `GetAt` venait de renvoyer. `IndexOf` sur une `UIElementCollection`, en revanche, retrouvait bien son élément.

La cause se situait dans le code de support de swift-winrt. Passer une classe runtime projetée là où une API WinRT attend un `Object` transmettait à l'appelé un wrapper implémenté en Swift créé pour cette conversion, et non l'objet lui-même. Ce wrapper répond à `QueryInterface` pour `IUnknown` en se renvoyant lui-même : chaque conversion possédait donc sa propre identité COM, et le code natif comparant les objets par identité COM ne les faisait pas correspondre.

Le correctif écrit par Claude Code tenait en cinq lignes : `AnyWrapper.toABI` passe une `WinRTClass` via le pointeur `IInspectable` retourné par `_getABI()`. Il a également ajouté des tests dans le style du dépôt. Avec les tests seuls, 2 sur 111 échouaient ; avec le correctif, aucun.

## Pourquoi une seconde relecture

Le correctif était destiné au projet de quelqu'un d'autre. Mon message à la session ce soir-là, traduit du coréen : « C'est un projet externe, vérifions-le sérieusement une fois de plus avant de l'envoyer. »

Le relecteur était Codex (GPT-6 Astra avec un niveau de raisonnement très élevé), qui n'avait pas écrit le correctif. Depuis la tâche Claude Code, l'outil `run_agent` de Yardlet l'a exécuté en sous-agent et a renvoyé sa réponse dans la même conversation. Il a reçu le commit de base, le diff, le brouillon de la pull request et les deux résultats de tests — tests seuls et tests avec le correctif —, mais pas la conclusion de l'auteur. À chaque passe, Codex a précisé qu'il avait lu les sources sans relancer lui-même les tests Windows.

## Passe 1 : `GetRuntimeClassName` sur une sous-classe composable

La première relecture est revenue à 14 h 05 UTC avec un point bloquant.

Pour une sous-classe Swift d'une classe composable sans interface de surcharge, comme `BaseNoOverrides` dans le composant de test, l'objet empruntant le nouveau chemin est une `WinRTClassWeakReference<BaseNoOverrides>`. La fonction `GetRuntimeClassName` de la vtable `IInspectable` partagée tente un transtypage vers `WinRTClass`, le transtypage échoue, et l'objet renvoie `WinRTClassWeakReference<…>` au lieu de son nom de classe WinRT. Avant la modification, l'ancien wrapper contenait la véritable sous-classe et renvoyait le bon nom. Tout code recherchant des types ou des métadonnées XAML par nom de classe runtime aurait reçu un nom erroné.

Un test couvrant ce cas a échoué en CI avant le correctif et réussi après. La fonction `GetRuntimeClassName` de la vtable traverse désormais la référence faible.

## Passe 2 : une violation d'accès dans `Resolve`

La deuxième relecture, à 14 h 57 UTC, a mis au jour un second problème bloquant.

`Resolve`, dans la référence faible du code de support, transmettait le pointeur renvoyé par `toABI` à la méthode statique `AnyWrapper.queryInterface`, qui interprète ce pointeur comme un wrapper Swift. Après le premier changement, ce pointeur peut désigner l'objet WinRT natif, qui n'a pas cette disposition mémoire.

Le problème s'est reproduit. Avec les changements de `toABI` et `GetRuntimeClassName`, mais sans celui-ci, le processus de test se termine avec le code `0xC0000005` — une violation d'accès — juste après le début de `testResolveProjectedClass`, sans même afficher le résumé des tests. `Resolve` appelle désormais `QueryInterface` via la vtable du pointeur renvoyé par `toABI`, et une nouvelle classe runtime `ReferenceTarget` dans le composant de test couvre ce cas.

## Passe 3 : une fausse alerte sur `GetWeakReference`

La troisième relecture, à 15 h 27 UTC, a soulevé une troisième objection bloquante : selon elle, `GetWeakReference` allait désormais échouer, car elle déballe l'objet au moyen d'un `QueryInterface` pour l'interface propre à Swift, si bien que le résultat « tous les tests passent » ne pouvait pas être exact pour ce chemin.

Le code et la CI ont démontré que cette affirmation était fausse, et elle a été écartée. En la poursuivant, deux modifications inutiles avaient été introduites. Toutes deux ont été annulées.

## Où en est le correctif

La pull request a été publiée le même jour à 17 h 33 UTC : ["Pass projected runtime classes as themselves where WinRT takes an Object"](https://github.com/thebrowsercompany/swift-winrt/pull/272). Les cinq lignes initiales sont devenues 16 fichiers, +179 −6, principalement des tests et des bindings de test régénérés. Sur un runner Windows de GitHub Actions, l'application de test exécute 112 tests dont 1 ignoré et aucun échec, sous Swift 6.2 en debug et Swift 6.4.1 en release ; `main` en compte 110.

La pull request documente également un changement de comportement. Pour un objet projeté qui n'est pas une sous-classe Swift, un paramètre `Object` reçoit désormais l'objet WinRT lui-même : le relire renvoie donc une autre instance Swift (`===` est faux), et `==` compare l'identité COM.

La copie locale du correctif dans Yardlet a été remplacée par la version relue. Au 8 novembre, la pull request ne comporte encore ni commentaire ni relecture, et seule une analyse statique a tourné dessus ; les workflows de compilation et de test n'ont pas tourné sur le fork.

## Ce que je fais désormais

Demander à l'agent qui a écrit une modification de la revérifier a tendance à lui faire vérifier ses propres hypothèses. Le second agent est reparti du code et des résultats, et a repéré deux vrais bogues — dont un plantage — que la session auteure et une suite de tests au vert avaient manqués.

Un agent relecteur reçoit donc le diff et les résultats de tests, sans ma conclusion. Et un relecteur peut se tromper avec la même assurance que lorsqu'il a raison : chaque point bloquant fait l'objet d'une reproduction ou d'une vérification en CI avant d'être accepté ou rejeté. La fausse alerte de la troisième passe a tout de même coûté du temps et deux changements qu'il a fallu défaire.

## Comment cela s'exécute

Dans Yardlet, les deux agents tournent à partir de leurs propres CLI avec les connexions qu'ils possèdent déjà. Une tâche Claude Code peut lancer Codex en sous-agent via `run_agent` et lire sa réponse dans la même conversation, ou les deux tâches peuvent s'afficher côte à côte en vue partagée. Dans un dépôt Git, chaque tâche peut démarrer dans son propre worktree. La configuration est décrite dans le [README](https://github.com/zzunkie/yardlet), ou s'installe avec `brew install --cask zzunkie/tap/yardlet`.
