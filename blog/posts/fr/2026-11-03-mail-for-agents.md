---
title: "Confier mes e-mails aux agents de codage, tout en gardant le bouton Envoyer"
slug: mail-for-agents
date: 2026-11-03
description: "Yardlet 0.11.8 ajoute une boîte mail pour les comptes Gmail, Outlook et IMAP. Les agents lisent un fil et rédigent la réponse en brouillon via le connecteur du compte ; chaque envoi passe par l'approbation de l'agent."
---

Je développe [Yardlet](https://github.com/zzunkie/yardlet), une application Mac gratuite et open source qui exécute des agents de codage comme Codex et Claude Code dans une seule fenêtre.

Avant, je gérais mes e-mails dans Apple Mail. En migrant vers un nouveau Mac cette semaine, mes comptes ne m'ont pas suivi, et en les reconfigurant je me suis rendu compte que cela faisait longtemps que je ne lisais plus mes messages ni ne rédigeais mes réponses dans Mail. Les agents dans Yardlet lisaient déjà les fils via ses connecteurs Gmail et Outlook et préparaient les réponses en brouillon. L'application de messagerie n'était plus l'endroit où je travaillais sur mes e-mails ; la messagerie avait donc sa place dans l'atelier, à côté des agents.

Yardlet 0.11.8 ajoute une boîte mail. Elle est désactivée par défaut. Réglages › Général › Boîte mail l'active, et la barre latérale affiche alors Mail à côté de Tâches et Agents personnels. Cet article détaille ce qu'elle conserve, comment un fil est transmis à un agent, qui clique sur Envoyer et pourquoi Naver Mail nécessitait IMAP.

## Elle lit le service et ne conserve presque rien

La boîte mail réutilise la connexion déjà établie par le connecteur. Gmail est lu via l'API Gmail avec la portée `gmail.modify` demandée par le connecteur, Outlook via Microsoft Graph avec `Mail.ReadWrite` et `Mail.Send`. Aucune autorisation supplémentaire n'est demandée, et le connecteur comme la boîte mail partagent un même jeton.

Les e-mails restent sur le service. La boîte mail charge une liste lorsqu'elle est affichée et la conserve en mémoire : la première page de chaque boîte de réception, les dossiers ouverts par une fenêtre et les 30 derniers fils. Sur disque, elle n'écrit qu'une seule information par compte : jusqu'où l'historique de la boîte a été lu (un history ID Gmail, un delta link Graph ou le prochain UID d'une boîte IMAP), afin que les messages arrivés pendant la fermeture de Yardlet soient tout de même signalés. Aucun objet, aucune adresse ni aucune ligne de message n'est écrit sur disque ou dans les journaux.

Les nouveaux messages sont vérifiés une fois par minute : `users.history.list` pour Gmail, ce qui coûte 2 unités de quota, la requête delta de la boîte de réception pour Outlook, et `STATUS` pour IMAP. Aucun modèle n'intervient. Un message arrivant dans l'onglet Principale de Gmail ou dans la boîte Prioritaire d'Outlook déclenche une notification.

Les e-mails HTML s'affichent sans scripts, sans cookies ni stockage, et avec une règle de contenu qui bloque tout chargement `http` et `https` tant que je ne clique pas sur **Afficher les images** pour ce message, afin qu'un pixel de suivi n'ait rien à signaler. Si la règle ne peut pas être compilée, le message s'affiche en texte brut.

## Transmettre un fil à un agent

Le bouton **Demander à un agent** sur un fil ouvre une nouvelle conversation en nommant le fil dans le champ de saisie :

```text Composer
Subject: October invoice
From: Dana Kim <dana@example.com>
Account: me@example.com · thread 19a3f0c2e1b4d5a6, read with `gmail_get_thread`
```

J'écris ensuite ce que je veux faire. Le message lui-même n'est pas collé dans le champ. L'agent le lit grâce à l'outil du connecteur indiqué sur cette ligne, ce qui lui garantit de voir le fil dans son état actuel sur le compte et évite que les mots d'un expéditeur externe se mêlent à mes propres instructions.

À partir de là, l'agent travaille avec les outils du connecteur comme d'habitude. Il peut faire des recherches dans le compte, lire d'autres fils pour avoir le contexte et rédiger une réponse avec `create_draft`. Le brouillon est enregistré dans le dossier Brouillons du compte, si bien qu'il apparaît dans le fil de la boîte mail sous une étiquette orange **Brouillon**, ainsi que dans toute autre application connectée au compte.

## Qui clique sur Envoyer

Sur un brouillon dans la boîte mail, je dispose des actions **Envoyer**, **Modifier** et **Supprimer**. Envoyer expédie le brouillon tel qu'il a été enregistré, ce qui permet d'envoyer telle quelle une réponse HTML rédigée par l'agent. Modifier permet de le poursuivre en texte brut avec ses destinataires, copies cachées et pièces jointes. Mon propre envoi attend cinq secondes, délai pendant lequel **Annuler** permet de récupérer le message.

L'agent peut aussi envoyer, mais jamais de sa propre initiative. Les outils d'envoi (`send_draft` et `send_message`) figurent sur la liste des outils qui passent systématiquement par l'approbation de l'agent. Dans Claude Code, la carte de demande ne propose pas « Toujours autoriser ». Pour Gmail et Outlook, elle affiche les destinataires, l'objet et les 1 200 premiers caractères du corps ; lorsque l'agent envoie un brouillon Gmail par son identifiant, Yardlet récupère d'abord le brouillon sur Gmail pour l'afficher au lieu du simple identifiant. Codex tranche selon les paramètres d'approbation de la tâche et les annotations des outils, et les agents ACP appliquent leur propre approbation MCP. Yardlet ne maintient aucune règle d'approbation propre. Une tâche lancée avec le contournement des autorisations ne demande rien, pour ces outils comme pour tous les autres.

## Naver Mail n'a pas d'API

Gmail et Outlook disposent d'API. En Corée, beaucoup d'e-mails se trouvent chez Naver, Daum ou Kakao, et aucun de ces services n'offre d'API permettant à Yardlet de lire les messages. Ce qu'ils proposent tous, en revanche, c'est IMAP et SMTP avec un mot de passe d'application, comme dans Apple Mail et Thunderbird. C'est donc le troisième type de compte : Réglages › Connecteurs › Ajouter un connecteur › **Mail (IMAP)**.

Je saisis l'adresse, et celle-ci détermine automatiquement le service : ses serveurs IMAP et SMTP, le nom d'utilisateur (pour iCloud, la partie avant le `@`) ainsi que les étapes préalables à effectuer sur le site du fournisseur, chacune accompagnée d'un lien. Il s'agit généralement d'activer la validation en deux étapes, de créer un mot de passe d'application et, pour Naver, Daum, Kakao et Zoho, d'activer IMAP. NAVER WORKS, iCloud, Yahoo, AOL, Fastmail et Proton Mail Bridge figurent aussi dans la liste, et **Autre serveur IMAP** permet de saisir les serveurs manuellement.

**Connecter** s'authentifie une fois sur le serveur IMAP et une fois sur le serveur SMTP puis se déconnecte aussitôt, sans rien lire ni envoyer. Le compte n'est ajouté que si les deux acceptent le mot de passe. Le mot de passe d'application est stocké dans le trousseau et nulle part ailleurs : ni dans un fichier, ni dans les journaux, ni sur une ligne de commande. Les serveurs et l'adresse n'étant pas secrets, ils figurent dans la fiche du connecteur. Chaque connexion utilise TLS dès le premier octet ou passe en STARTTLS avant l'authentification, avec vérification du certificat par rapport au nom du serveur ; un serveur ne proposant ni l'un ni l'autre est refusé.

IMAP laisse davantage de travail au client que les API. Il n'y a pas de fils de discussion : chaque message forme sa propre ligne. Les dossiers sont identifiés grâce à leurs indicateurs d'usage spécial ou aux noms utilisés par les services en anglais et en coréen (보낸편지함, 임시보관함, 스팸편지함, 휴지통), et leurs noms arrivent encodés dans l'UTF-7 modifié d'IMAP. Les messages sont lus avec `BODY.PEEK`, de sorte qu'ouvrir un message ne le marque pas comme lu tant que je ne l'ai pas ouvert dans la boîte mail. Un brouillon est un message ajouté au dossier Brouillons avec ses propres en-têtes `From`, `Date` et `Message-ID`. L'envoi passe par SMTP vers tous les destinataires après retrait de la ligne Bcc, et une copie est placée dans Envoyés sauf si le serveur l'y a déjà déposée, ce qui est détecté via son `Message-ID`.

Les agents reçoivent cinq outils pour ce type de compte, nommés sur le modèle d'Outlook : `search_messages`, `get_message`, `list_folders`, `create_draft` et `send_draft`. Il n'existe aucun outil de suppression, et `send_draft` demande confirmation avant chaque appel.

## La désactiver

Désactiver la boîte mail arrête la vérification périodique, ferme les vues ouvertes, efface de la mémoire toutes les listes, tous les fils et tout message en cours de rédaction, et supprime les marqueurs d'historique sur disque. Les connecteurs et leurs éléments du trousseau restent en place, car ils dépendent de Réglages › Connecteurs, où la suppression d'un compte IMAP efface également son mot de passe. Le mot de passe d'application lui-même reste actif chez le fournisseur tant que vous ne le révoquez pas sur son site.

La boîte mail est documentée dans [docs/MAILBOX.md](https://github.com/zzunkie/yardlet/blob/main/docs/MAILBOX.md), et la partie connecteurs dans [docs/CONNECTORS.md](https://github.com/zzunkie/yardlet/blob/main/docs/CONNECTORS.md).
