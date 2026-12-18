---
title: "Connexion navigateur des agents IA sans exposer les mots de passe : 2FA, passkeys et cookies"
slug: ai-agent-browser-login-vault-passkeys-cookie-isolation
date: 2026-12-18
keywords: "connexion navigateur agent IA sans mot de passe, identifiants Playwright MCP, isolation cookies agent navigateur, passkey WebAuthn agent IA, agent navigateur IA 2FA CAPTCHA, authentificateur virtuel CDP, cookie host-only Chromium"
description: "Comment laisser des agents de codage se connecter à de vrais sites web sans exposer de mots de passe, de graines TOTP ni de clés privées de passkey dans le contexte du LLM : bloquer 6 fuites par canal auxiliaire, passkeys WebAuthn éphémères via CDP et pièges des cookies Chromium."
---

La plupart des installations qui donnent un navigateur à Claude Code ou Codex via Playwright MCP gèrent la connexion de deux façons : soit en exportant un fichier `auth.json` de cookies en clair, qui casse à chaque rotation de jeton et traîne sans chiffrement sur disque, soit en passant les identifiants dans les prompts et variables d'environnement, où ils restent définitivement dans les journaux de conversation du fournisseur.

Ces deux raccourcis cèdent dès que les agents accèdent à des tableaux de bord internes, à des environnements de préproduction et à des connexions multifacteurs. En construisant un hôte Chromium embarqué pour agents de codage ([Yardlet](https://github.com/zzunkie/yardlet)), nous avons rencontré trois problèmes communs à toute pile d'agent navigateur : fermer les fuites par canal auxiliaire après le remplissage, prendre en charge les passkeys sans toucher aux clés matérielles et empêcher les connexions parallèles d'agents de corrompre les cookies entre sessions.

## Où tracer la limite entre l'agent et l'humain

Beaucoup d'équipes découpent l'automatisation du navigateur selon ce que les modèles sont censés ne pas savoir faire, en laissant les CAPTCHA et les passkeys à l'humain. Cette frontière vieillit mal. Les modèles actuels lisent déjà de nombreux CAPTCHA image ou texte, et un agent peut signer des passkeys logicielles via le Chrome DevTools Protocol (CDP). Tracer la limite selon la garde des secrets et le risque de suspension de compte tient bien mieux dans le temps.

```diagram browser-auth-boundary
AI agent (Claude Code, Codex, etc.)
  |  Sees: accessibility snapshots (<redacted> secrets), URLs, email/SMS codes
  |  Asks for: host vault autofill or human handoff
  v
Host-side local vault (OS keychain, values never exposed to the LLM)
  |  Injects directly via isolated DOM / CDP without returning values or length:
  |    1. Site passwords (isolated JS world, native value setter)
  |    2. RFC 6238 TOTP codes (30s codes only, seed never exposed)
  |    3. Dedicated software passkeys (ephemeral CDP WebAuthn authenticator)
  v
Human handoff
  |  Stays person-only by policy:
  |    - Existing Touch ID / iCloud / phone hardware passkeys
  |    - Payment cards and saved addresses
  |    - Unsaved accounts, or pages where the agent already ran JS
  |    - CAPTCHAs and anti-bot checks (account-ban and ToS boundary)
```

Pour limiter la portée d'une injection de prompt, mieux vaut laisser deux catégories entièrement hors du coffre-fort de l'agent.

**Les clés API et secrets de shell** n'y ont pas leur place. Un formulaire navigateur envoie un mot de passe une seule fois vers une origine HTTPS vérifiée par domaine. Une clé API fournie au shell d'un agent de codage finit imprimée par un `echo` ou une trace de débogage `curl` et reste gravée dans les transcriptions brutes du fournisseur. Intercepter le trafic HTTPS avec un proxy TLS local règle ce point, au prix d'un certificat racine de confiance laissé sur la machine de l'utilisateur.

**La synchronisation complète d'un coffre-fort 1Password ou Bitwarden** expose tout le reste. Donner à une boucle de codage autonome l'accès à tous vos accès bancaires et secrets personnels transforme une seule injection de prompt en compromission générale. Un petit coffre-fort de délégation dans le trousseau du système, avec confirmation biométrique par élément pour les comptes sensibles, réduit nettement la surface d'exposition.

## Six fuites par canal auxiliaire après un remplissage côté hôte

Faire remplir le mot de passe par l'hôte puis renvoyer une courte confirmation sans valeur (« Formulaire de connexion rempli et envoyé sur github.com. Valeurs masquées. ») empêche le modèle de voir la saisie, mais le secret se trouve désormais dans le DOM. Une page piégée ou un appel d'outil ultérieur peut le relire si les six canaux ne sont pas fermés ensemble :

| Fuite par canal auxiliaire | Parade |
|---|---|
| `eval` JS lisant `.value` ou appelant `fetch()` | Refuser toute exécution JS par l'agent sur un document rempli et sur tout onglet relié par `window.opener` jusqu'à une navigation ou un rechargement du frame principal. Si **l'agent a déjà exécuté du JS sur la page avant le remplissage**, il a pu poser un écouteur : refuser le remplissage automatique et demander une validation humaine. |
| Captures d'écran après un clic sur « Afficher le mot de passe » | Bloquer les captures d'écran sur les documents remplis pendant la même durée que l'exécution JS. Retenir aussi les captures si un QR code d'activation 2FA apparaît à l'écran afin de ne jamais exposer la graine TOTP. |
| Instantanés de l'arbre d'accessibilité | Blink remplace les valeurs des champs mot de passe par autant de puces `•`, ce qui divulgue la longueur exacte. Remplacer les champs mot de passe et nœuds secrets remplis (y compris les champs OTP découpés en six cases) par `<redacted>` pour masquer à la fois la valeur et la longueur. |
| Journaux console et sorties texte des outils | Jeter les journaux console des documents remplis et passer toutes les sorties texte d'outils (URL, titres, journaux réseau, boîtes de dialogue, erreurs) dans un filtre central qui masque toute valeur remplie dans les 30 dernières minutes, sous forme brute, échappée JSON, base64, hexadécimale et encodée en pourcentage simple ou double. |
| Redirections d'URL et formulaires `GET` | Inspecter l'attribut `action` du formulaire et chaque `formaction` de bouton de soumission avant de remplir pour vérifier le protocole HTTPS sur le domaine de l'élément, et ne jamais soumettre automatiquement un formulaire mot de passe en `GET` (y compris sans attribut `method="post"`). Au hook de navigation du navigateur (`OnBeforeBrowse`), bloquer toute navigation ou redirection contenant un mot de passe rempli dans son URL avant l'envoi du moindre paquet. |
| Pages de phishing intégrant une vraie iframe de connexion | Quand un champ vit dans une iframe, ignorer les URL fournies par le modèle et lire `securityOrigin` via `Page.getFrameTree` de CDP sur **toute la chaîne d'ancêtres jusqu'au frame principal**, en vérifiant chaque frame par rapport au domaine enregistrable (`eTLD+1`) de l'élément. |

Pour le remplissage lui-même, injecter dans `Page.createIsolatedWorld` avec le setter HTML natif `value` suivi des événements `input` et `change` fonctionne de façon fiable sur les champs contrôlés par React sans recourir à des frappes synthétiques (`Input.insertText`). Cela lie aussi le nœud DOM à ce document précis, si bien qu'une navigation en plein remplissage échoue proprement.

## Des passkeys utilisables par l'agent sans toucher aux clés matérielles

Les passkeys semblent incompatibles avec des agents sans surveillance, car les authentificateurs de plateforme (Touch ID, Windows Hello, clés iCloud synchronisées) exigent une présence humaine. Renvoyer chaque site à passkey vers l'utilisateur casse l'automatisation ; désactiver les passkeys affaiblit la sécurité du compte.

Le Chrome DevTools Protocol fournit **`WebAuthn.addVirtualAuthenticator`**, qui laisse l'hôte gérer des passkeys logicielles dédiées à côté des clés matérielles de l'utilisateur.

1. **Séparer les passkeys humaines des passkeys de l'agent.** Gardez vos passkeys Touch ID et téléphone strictement pour les connexions humaines. Sur les sites où vous souhaitez un accès autonome de l'agent, enregistrez une seconde passkey logicielle dédiée : attachez brièvement un authentificateur virtuel CDP vide, cliquez sur « Ajouter une passkey » sur le site, capturez l'identifiant créé via `WebAuthn.credentialAdded` et `getCredentials`, enregistrez la clé privée localement dans le trousseau du système (`attestation: "none"`, drapeau d'éligibilité à la sauvegarde désactivé, jamais synchronisée), puis détachez-le aussitôt. Dans les réglages de sécurité du site, elle apparaît comme une passkey indépendante que vous pouvez révoquer sans toucher à vos clés matérielles.
2. **Attacher de façon éphémère pour une seule assertion.** Quand l'agent demande une connexion par passkey, l'hôte vérifie le RP ID par rapport à l'origine de l'onglet, attache un authentificateur virtuel interne temporaire `ctap2` (clé résidente et vérification utilisateur activées) contenant uniquement cet identifiant, attend jusqu'à 60 secondes un unique événement `WebAuthn.credentialAsserted`, incrémente le compteur de signatures et démonte aussitôt l'authentificateur. Tant qu'un authentificateur virtuel reste attaché, il masque Touch ID et les passkeys du téléphone sur cet onglet : le retrait immédiat compte donc vraiment.
3. **Garder le CDP brut fermé à l'agent.** Tant que les outils de l'agent n'exposent pas de commandes CDP brutes, le JavaScript de la page ne peut ni appeler `WebAuthn.getCredentials` ni lire la clé privée. Les sites d'entreprise qui imposent une attestation matérielle rejettent par construction l'attestation `"none"`, ce qui laisse les comptes à haute assurance sur la reprise humaine.

## Gérer les sites dont les champs de connexion sont séparés du domaine ou découpés en étapes

Une liaison stricte au domaine et au type de champ protège contre l'injection de prompt, mais les grands parcours de connexion en production mettent vite ces règles à l'épreuve sur trois cas récurrents.

### 1. Frames de connexion inter-domaines, OOPIF et limites de la Public Suffix List

**Apple** affiche son formulaire de connexion dans une iframe hors processus (OOPIF) sur `idmsa.apple.com`, intégrée dans `account.apple.com` et `icloud.com`. Comme une OOPIF tourne dans son propre processus de rendu Chromium et sa propre session DevTools, son `Page.getFrameTree` ne mentionne aucun frame parent. Une vérification d'ancêtres en mode refus par défaut la prend pour un frame orphelin et bloque toute connexion Apple. Il faut suivre la session DevTools parente qui l'a attachée, rechercher l'identifiant du frame OOPIF dans le `Page.getFrameTree` du parent, puis se rabattre sur `DOM.getFrameOwner` et `DOM.getDocument` lorsque Chromium omet l'entrée `RemoteFrame`.

Les intégrations inter-domaines posent une seconde question de politique. Les gestionnaires de mots de passe grand public ne vérifient que l'origine du frame lui-même (Chrome, en s'appuyant sur un clic humain) ou demandent confirmation (Bitwarden). Pour des agents sans surveillance, chaque origine depuis le frame du champ jusqu'au frame principal doit appartenir aux sites explicitement autorisés sur l'élément afin qu'une page de phishing ne puisse pas envelopper une vraie iframe de connexion. Quand un service répartit sa connexion sur plusieurs domaines (`icloud.com` intégrant `apple.com`, ou **AWS**, où `ap-northeast-1.signin.aws` correspond à `signin.aws` d'après la Public Suffix List tandis que `signin.aws.amazon.com` correspond à `amazon.com`), lister explicitement les deux sites sur l'élément du coffre-fort reste plus sûr que de deviner des équivalences à partir des chaînes de redirection.

### 2. Connexions en plusieurs étapes et formulaires d'entreprise à plusieurs secrets

Les parcours en deux étapes (Google, Microsoft, Apple) piègent les sélecteurs naïfs avec des champs cachés. L'étape 1 garde souvent un champ mot de passe masqué (`display: none` ou `opacity: 0`) dans le DOM, tandis que l'étape 2 cache l'adresse e-mail dans un champ `autocomplete="username"`. Le remplissage automatique doit ignorer les champs invisibles à l'étape 1 et mettre en cache le nom d'utilisateur soumis par onglet et par domaine (environ 5 minutes) afin que l'étape 2 sache quel compte remplir ou mettre à jour.

Les formulaires d'entreprise ajoutent des champs supplémentaires et plusieurs secrets masqués. Les connexions **AWS IAM** demandent un identifiant ou un alias de compte en plus du nom d'utilisateur IAM et du mot de passe : deux comptes partageant l'identifiant `dev` entrent en collision si les champs non secrets (`id`, `name`, `label`) ne sont pas enregistrés et comparés avec la connexion. Des applications métier placent aussi deux champs masqués sur une même page (un mot de passe d'organisation, un identifiant utilisateur, puis un mot de passe personnel). Traiter tout formulaire à deux champs mot de passe comme un changement de mot de passe écrase le mauvais secret ; distinguer `new-password` ou des paires de valeurs identiques d'un formulaire où un champ texte sépare deux mots de passe gère les deux cas proprement.

### 3. Champs de code 2FA nommés comme des champs téléphone (`input__phone_verification_pin`)

Pour empêcher une injection de prompt de déverser des mots de passe ou des codes dans n'importe quel champ texte, notre détecteur TOTP rejette les champs de numéro de téléphone. La double authentification de LinkedIn s'est aussitôt mise à échouer à chaque tentative. L'inspection du DOM a donné la raison :

```html
<input id="input__phone_verification_pin" name="pin" aria-label="Enter code" />
```

Comme `phone` figurait dans l'`id`, la règle des champs téléphone s'appliquait en premier et rejetait un code d'authentificateur légitime. Nous avons dû reconnaître explicitement `"verification pin"` comme un code à usage unique tout en continuant à bloquer `"verify PIN"` (utilisé sur les formulaires de confirmation lors de la création d'un code PIN). L'extraction du nom d'utilisateur a rencontré un bruit DOM comparable : sans exclure `type="search"`, les champs OTP, les entrées `tel-*` et les champs de paiement ou d'adresse, une barre de recherche proche d'un formulaire de connexion écrasait vite le nom d'utilisateur enregistré.

## Isolation des cookies entre sessions d'agents parallèles

Une fois l'agent connecté, la session vit dans les cookies. Lancer plusieurs tâches d'agents en parallèle ouvre une autre question : comment partager ou isoler ces cookies.

La première approche tentée par la plupart des équipes consiste à donner à chaque tâche son propre profil Chromium sur disque et à copier les connexions humaines vers tous les profils ouverts. Sous Chromium et CEF, ce modèle mène à deux pannes.

### La tempête de copies de cookies et les sessions multi-comptes qui disparaissent

Quand les tâches ouvertes surveillent les changements de cookies pour détecter de nouvelles connexions, diffuser les cookies d'une tâche à l'autre déclenche vite une boucle de rétroaction. Copier les cookies de la tâche A dans les tâches B à F modifie leurs empreintes de cookies ; ces tâches prennent la copie pour une nouvelle connexion et la rediffusent vers toutes les autres.

Comme la mise à jour d'un magasin de cookies supprime les anciens cookies avant d'insérer les nouveaux, une lecture concurrente peut aussi surprendre un autre profil en pleine écriture avec zéro cookie ou une liste tronquée, puis diffuser ce magasin partiel partout. Des services comme Google regroupent tous les comptes connectés d'un navigateur dans un seul lot de cookies partagé : une seule lecture vide déconnecte alors les comptes dans toutes les tâches ouvertes à la fois. Lors d'un test multi-comptes à 5 tâches, l'ajout d'un compte a déclenché **7 diffusions au lieu de 1** ; en production, les journaux ont capturé **8+ copies en cascade sur 11 à 13 profils en une seule minute**, avec un nombre de cookies qui oscillait (`65`, `35`, `41`, `43`). Même une fois la boucle stoppée, copier un magasin auquel manquait un compte ajouté récemment effaçait silencieusement ce compte des autres profils.

### Le piège des cookies host-only dans Chromium (`cef_cookie_t.domain`)

Même lorsqu'une copie s'exécute sans heurt, le modèle de cookies de Chromium cache un piège d'API :

- Chromium enregistre le domaine d'un cookie **host-only** sans point initial (`accounts.google.com`).
- `set_cookie` dans CEF ne crée un cookie host-only que si `cef_cookie_t.domain` est **vide (`""`)**. Passer `accounts.google.com` crée un **cookie de domaine** (`.accounts.google.com`) qui s'applique aussi aux sous-domaines.

Dès qu'une copie transforme un cookie host-only en cookie de domaine, le serveur du site ne peut plus jamais le remplacer ni le supprimer, car il renvoie toujours des en-têtes `Set-Cookie` host-only. Quand le site réécrit le cookie, le navigateur envoie **deux cookies portant le même nom** (le vieux cookie de domaine en premier), ce qui casse Google OAuth et les parcours de compte avec `/CookieMismatch`. Sur Porkbun, cliquer sur « Show Password Field » supprime un cookie host-only `npw` et recharge la page ; comme le cookie de domaine `.porkbun.com` copié survivait à la suppression, la page restait bloquée sur la connexion sans mot de passe.

### Partager par défaut, séparer à la demande

Supprimer la diffusion de cookies a réglé les deux problèmes.

```diagram lazy-profile-split
Default state (human browsing)
  Task A, Task B, Task C  --->  [Shared Default Profile]
  - Human signs in anywhere -> immediately present everywhere (0 copies)

Agent initiates its own sign-in in Task B
  (vault fill, typing into password/OTP, or running JS on a login page)
  |
  v
Lazy split (once per task)
  Task A, Task C  --->  [Shared Default Profile] (untouched)
  Task B          --->  [Task-B Disk Profile]
                        - Clones starting cookies with exact host-only shape (domain == "")
                        - Pre-deletes conflicting shapes via expired overwrite
                        - Skips partitioned CHIPS cookies instead of flattening them
                        - Reopens Task B's tabs in place once, then retries login
```

Toutes les nouvelles tâches partagent le profil navigateur par défaut. La navigation humaine n'entraîne aucune copie de cookies, aucune condition de concurrence et aucun dossier disque supplémentaire. L'isolation se déclenche à la demande, au moment exact où un agent s'apprête à s'authentifier lui-même : l'hôte bascule cette tâche vers son propre profil sur disque, clone les cookies de départ avec la forme host-only exacte (en ignorant les cookies partitionnés CHIPS plutôt que de supprimer leur partitionnement), rouvre une fois les onglets de la tâche sur place et laisse l'agent se connecter sans affecter aucune autre tâche.

## Quatre règles à retenir

Si vous construisez une authentification navigateur pour des agents de codage, quatre règles couvrent l'essentiel des cas pièges :

1. **Verrouillez tout le document après un remplissage.** Masquer uniquement les sorties d'outils laisse ouverts l'évaluation JS, les captures d'écran, les journaux console, les nœuds d'accessibilité (`<redacted>`) et les navigations d'URL.
2. **Vérifiez toute la chaîne de frames ancêtres depuis DevTools**, y compris les iframes hors processus (OOPIF), et refusez par défaut dès qu'un parent ne peut pas être résolu.
3. **Séparez les passkeys de l'agent des passkeys matérielles de plateforme.** Un authentificateur virtuel éphémère via `WebAuthn.addVirtualAuthenticator` de CDP ouvre WebAuthn aux agents autonomes sur les sites choisis tout en gardant les clés Touch ID intactes et révocables indépendamment.
4. **Évitez de diffuser des cookies entre profils actifs.** Partagez un profil par défaut pour la navigation humaine, séparez à la demande juste avant la connexion d'un agent et préservez la forme host-only (`domain == ""`) face aux cookies de domaine à chaque clonage d'un magasin de cookies Chromium.

Le modèle de menace complet, les notes d'implémentation et les vérifications QA Chromium derrière ces choix sont open source dans [BROWSER_VAULT_DESIGN.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_VAULT_DESIGN.md) et [BROWSER_SESSION_ISOLATION.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_SESSION_ISOLATION.md).
