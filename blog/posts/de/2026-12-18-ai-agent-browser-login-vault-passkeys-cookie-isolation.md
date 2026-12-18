---
title: "KI-Agenten-Browser-Login ohne Passwort-Weitergabe: 2FA, Passkeys und Cookies"
slug: ai-agent-browser-login-vault-passkeys-cookie-isolation
date: 2026-12-18
keywords: "KI-Agent Browser-Login ohne Passwörter, Playwright MCP Zugangsdaten, Browser-Agent Cookie-Isolation, WebAuthn Passkey für KI-Agenten, KI-Browser-Agent 2FA CAPTCHA, CDP virtueller Authentifikator, Chromium Host-Only-Cookie"
description: "Wie sich Coding-Agenten auf echten Websites anmelden, ohne Passwörter, TOTP-Seeds oder private Passkey-Schlüssel in den LLM-Kontext zu leaken: 6 Seitenkanäle schließen, kurzlebige CDP-WebAuthn-Passkeys und Chromium-Cookie-Fallen."
---

Die meisten Setups, die Claude Code oder Codex über Playwright MCP einen Browser geben, lösen die Anmeldung auf einem von zwei Wegen: Entweder exportieren sie eine Klartext-Cookie-Datei wie `auth.json`, die bei jeder Token-Rotation bricht und unverschlüsselt auf der Platte liegt, oder sie reichen Zugangsdaten über Prompts und Umgebungsvariablen durch, wo sie dauerhaft in den Gesprächsprotokollen des Anbieters landen.

Beide Abkürzungen scheitern, sobald Agenten auf interne Dashboards, Staging-Umgebungen und Mehrfaktor-Anmeldungen treffen. Beim Bau eines eingebetteten Chromium-Hosts für Coding-Agenten ([Yardlet](https://github.com/zzunkie/yardlet)) sind wir auf drei Probleme gestoßen, die in jedem Browser-Agenten-Stack auftauchen: Seitenkanal-Leaks nach dem Ausfüllen schließen, Passkeys unterstützen ohne Hardware-Schlüssel anzutasten, und parallele Agenten-Logins davon abhalten, Cookies über Sitzungen hinweg zu beschädigen.

## Wo die Grenze zwischen Agent und Mensch verläuft

Viele Teams teilen Browser-Automatisierung danach auf, was Modelle angeblich nicht können, und überlassen CAPTCHAs und Passkeys dem Menschen. Diese Grenze veraltet schnell. Aktuelle Modelle lösen bereits viele Bild- und Text-CAPTCHAs, und ein Agent kann Software-Passkeys über das Chrome DevTools Protocol (CDP) signieren. Deutlich haltbarer ist eine Trennung nach Geheimnisverwaltung und dem Risiko einer Kontosperre.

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

Um den Schaden einer Prompt-Injection zu begrenzen, bleiben zwei Kategorien besser ganz außerhalb eines Agenten-Tresors.

**API-Schlüssel und Shell-Secrets** gehören nicht hinein. Ein Browser-Formular schickt ein Passwort einmalig an eine domain-geprüfte HTTPS-Origin. Ein API-Schlüssel in der Shell eines Coding-Agenten rutscht leicht über ein versehentliches `echo` oder eine `curl`-Debug-Ausgabe in die unredigierten Gesprächsprotokolle des Anbieters. Den HTTPS-Verkehr über einen lokalen TLS-Proxy abzufangen löst das Problem zwar, hinterlässt aber ein vertrauenswürdiges Root-Zertifikat auf dem Rechner des Nutzers.

**Eine vollständige Synchronisierung von 1Password oder Bitwarden** vergrößert die Angriffsfläche unnötig. Bekommt eine autonome Coding-Schleife Zugriff auf sämtliche Bank-Logins und privaten Geheimnisse, reicht eine einzige Prompt-Injection für eine vollständige Kontoübernahme. Ein kleiner Delegations-Tresor im Schlüsselbund des Betriebssystems, bei sensiblen Konten ergänzt um biometrische Freigabe pro Eintrag, hält das Risiko eng begrenzt.

## Sechs Seitenkanal-Leaks nach dem Ausfüllen durch den Host

Lässt man den Host ein Passwort eintragen und lediglich eine kurze Bestätigung ohne Wert zurückgeben („Anmeldung auf github.com ausgefüllt und abgeschickt. Werte werden nicht angezeigt.“), sieht das Modell die Eingabe zunächst nicht. Das Geheimnis steckt aber jetzt im DOM. Jede manipulierte Seite oder ein nachfolgender Tool-Aufruf kann es wieder auslesen, wenn nicht alle sechs Kanäle zusammen abgeriegelt werden:

| Seitenkanal-Leak | Gegenmaßnahme |
|---|---|
| JS-`eval` liest `.value` oder ruft `fetch()` auf | Jede Agenten-JS-Ausführung auf dem ausgefüllten Dokument und auf jedem über `window.opener` verknüpften Tab sperren, bis der Hauptframe neu navigiert oder neu lädt. Hat **der Agent schon vor dem Ausfüllen JS auf der Seite ausgeführt**, könnte er einen Listener installiert haben; automatisches Ausfüllen dann ablehnen und menschliche Bestätigung verlangen. |
| Screenshots nach einem Klick auf „Passwort anzeigen“ | Screenshots auf ausgefüllten Dokumenten für dieselbe Lebensdauer sperren wie die JS-Ausführung. Screenshots ebenfalls zurückhalten, wenn ein QR-Code zur 2FA-Einrichtung auf dem Bildschirm erkannt wird, damit der TOTP-Seed nicht abfließt. |
| Snapshots des Accessibility-Baums | Blink ersetzt Passwortwerte durch gleich lange `•`-Punkte und verrät damit die exakte Länge. Passwortfelder und ausgefüllte Secret-Knoten (einschließlich geteilter sechsteiliger OTP-Felder) durch `<redacted>` ersetzen, um Wert und Länge zu verbergen. |
| Konsolen-Logs und Textausgaben von Tools | Konsolen-Logs ausgefüllter Dokumente verwerfen und alle Textausgaben von Tools (URLs, Titel, Netzwerk-Logs, Dialoge, Fehlermeldungen) durch einen zentralen Scrubber schicken, der jeden in den letzten 30 Minuten eingetragenen Wert maskiert, ob als Klartext, JSON-escaped, Base64, Hex oder einfach sowie doppelt prozentkodiert. |
| URL-Weiterleitungen und `GET`-Formulare | Vor dem Ausfüllen das `action`-Attribut des Formulars und jedes `formaction` auf Submit-Buttons prüfen, damit HTTPS auf der Domain des Eintrags sichergestellt ist, und `GET`-Passwortformulare (auch ohne `method="post"`) nie automatisch absenden. Im Browser-Navigations-Hook (`OnBeforeBrowse`) jede Navigation oder Weiterleitung blockieren, die ein ausgefülltes Passwort in der URL trägt, noch bevor ein Paket den Rechner verlässt. |
| Phishing-Seiten mit eingebettetem echtem Login-iframe | Steckt ein Feld in einem iframe, vom Modell gelieferte URLs ignorieren und `securityOrigin` über CDP `Page.getFrameTree` entlang der **gesamten Vorfahrenkette bis zum Hauptframe** auslesen. Jeder Frame muss zur registrierbaren Domain (`eTLD+1`) des Eintrags passen. |

Für das eigentliche Ausfüllen arbeitet die Injektion innerhalb von `Page.createIsolatedWorld` mit dem nativen HTML-`value`-Setter plus `input`- und `change`-Events zuverlässig auch bei React-gesteuerten Eingabefeldern, ohne auf synthetische Tastatureingaben (`Input.insertText`) ausweichen zu müssen. Gleichzeitig bindet sie den DOM-Knoten an genau dieses Dokument, sodass eine Navigation während des Ausfüllens sauber fehlschlägt.

## Passkeys für Agenten, ohne Hardware-Schlüssel anzutasten

Passkeys wirken auf den ersten Blick unvereinbar mit unbeaufsichtigten Agenten, weil Plattform-Authentifikatoren (Touch ID, Windows Hello, synchronisierte iCloud-Schlüssel) menschliche Präsenz verlangen. Jede Passkey-Website an den Menschen zurückzugeben unterbricht die Automatisierung; Passkeys abzuschalten schwächt die Kontosicherheit.

Das Chrome DevTools Protocol bietet **`WebAuthn.addVirtualAuthenticator`**. Damit kann ein Host dedizierte Software-Passkeys parallel zu den Hardware-Schlüsseln des Nutzers verwalten.

1. **Menschliche Passkeys und Agenten-Passkeys trennen.** Bestehende Touch-ID- und Smartphone-Passkeys bleiben ausschließlich für manuelle Anmeldungen reserviert. Auf Websites, auf denen ein Agent selbstständig arbeiten soll, registriert man einen zweiten, dedizierten Software-Passkey: kurz einen leeren virtuellen CDP-Authentifikator anhängen, auf der Website „Passkey hinzufügen“ anklicken, die erzeugte Credential über `WebAuthn.credentialAdded` und `getCredentials` erfassen, den privaten Schlüssel lokal im Betriebssystem-Schlüsselbund speichern (`attestation: "none"`, Backup-Flag aus, nie synchronisiert) und den Authentifikator sofort wieder trennen. In den Sicherheitseinstellungen der Website erscheint er als eigenständiger Passkey, der sich jederzeit widerrufen lässt, ohne die eigenen Hardware-Schlüssel anzufassen.
2. **Kurzlebig für genau eine Anmeldung anhängen.** Fordert ein Agent einen Passkey-Login an, prüft der Host die RP-ID gegen die Origin des Tabs, hängt einen temporären internen `ctap2`-Authentifikator (mit Resident Key und User Verification) mit genau dieser einen Credential an, wartet bis zu 60 Sekunden auf ein einzelnes `WebAuthn.credentialAsserted`-Event, zählt den Signaturzähler hoch und baut den Authentifikator sofort wieder ab. Solange ein virtueller Authentifikator aktiv ist, verdeckt er Touch ID und Smartphone-Passkeys in diesem Tab; das sofortige Entfernen ist daher Pflicht.
3. **Rohes CDP für den Agenten verschlossen halten.** Solange Agenten-Tools keine rohen CDP-Befehle freigeben, kann Seiten-JavaScript weder `WebAuthn.getCredentials` aufrufen noch den privaten Schlüssel lesen. Unternehmens-Websites, die Hardware-Attestierung erzwingen, lehnen `"none"`-Attestierung von sich aus ab und halten besonders geschützte Konten automatisch im menschlichen Handover.

## Wenn Login-Felder auf fremden Domains liegen oder sich über mehrere Schritte verteilen

Strikte Domain-Bindung und Feldtyp-Prüfungen schützen vor Prompt-Injection, doch große produktive Login-Strecken testen diese Regeln sofort an drei wiederkehrenden Grenzfällen.

### 1. Domainübergreifende Login-Frames, OOPIFs und Public-Suffix-Grenzen

**Apple** rendert sein Anmeldeformular in einem Out-of-Process-iframe (OOPIF) unter `idmsa.apple.com`, eingebettet in `account.apple.com` und `icloud.com`. Da ein OOPIF in einem eigenen Chromium-Renderer-Prozess und einer eigenen DevTools-Sitzung läuft, nennt sein `Page.getFrameTree` keinen Eltern-Frame. Eine Fail-Closed-Prüfung der Vorfahrenkette hält ihn für einen verwaisten Frame und blockiert jede Apple-Anmeldung. Der Host muss sich die anhängende Eltern-DevTools-Sitzung merken, die Frame-ID des OOPIF im `Page.getFrameTree` des Eltern-Frames nachschlagen und auf `DOM.getFrameOwner` plus `DOM.getDocument` ausweichen, wenn Chromium den `RemoteFrame`-Eintrag weglässt.

Domainübergreifende Einbettungen werfen noch eine zweite Richtlinienfrage auf. Klassische Passwortmanager prüfen entweder nur die Origin des Frames selbst (Chrome, gestützt auf den Klick eines Menschen) oder fragen nach (Bitwarden). Bei unbeaufsichtigten Agenten muss jede Origin vom Frame des Eingabefelds bis hinauf zum Hauptframe zu den ausdrücklich erlaubten Websites des Eintrags gehören, damit keine Phishing-Seite ein echtes Login-iframe einrahmen kann. Verteilt ein Dienst die Anmeldung über mehrere Domains (`icloud.com` mit eingebettetem `apple.com`, oder **AWS**, wo `ap-northeast-1.signin.aws` nach der Public Suffix List auf `signin.aws` abbildet, während `signin.aws.amazon.com` zu `amazon.com` gehört), ist es sicherer, beide Websites ausdrücklich am Tresor-Eintrag zu hinterlegen, statt Gleichwertigkeiten aus Redirect-Ketten zu raten.

### 2. Mehrstufige Anmeldungen und Unternehmensformulare mit mehreren Geheimnissen

Zweistufige Abläufe (Google, Microsoft, Apple) bringen naive Ein-Formular-Selektoren mit versteckten Eingabefeldern durcheinander. Schritt 1 hält oft ein unsichtbares Passwortfeld (`display: none` oder `opacity: 0`) im DOM, während Schritt 2 die E-Mail-Adresse in einem `autocomplete="username"`-Feld versteckt. Autofill muss unsichtbare Felder in Schritt 1 überspringen und den abgeschickten Nutzernamen pro Tab und Domain zwischenspeichern (etwa 5 Minuten lang), damit Schritt 2 noch weiß, welches Konto ausgefüllt oder aktualisiert werden soll.

Unternehmensformulare bringen zusätzliche Felder und mehrere maskierte Geheimnisse mit. **AWS IAM**-Anmeldungen verlangen neben dem IAM-Nutzernamen und Passwort eine Account-ID oder einen Alias; zwei Konten mit demselben Nutzernamen `dev` kollidieren, wenn nicht-geheime Zusatzfelder (`id`, `name`, `label`) nicht mitgespeichert und abgeglichen werden. Manche Business-Apps setzen auch zwei maskierte Felder auf eine Seite (ein Organisationspasswort, eine Nutzer-ID und danach ein persönliches Passwort). Wer jedes Formular mit zwei Passwortfeldern als Passwortänderung behandelt, überschreibt das falsche Geheimnis. Erst die Trennung zwischen `new-password`- oder paarweise gleichen Feldern einerseits und zwei Passwortfeldern mit einem Textfeld dazwischen andererseits deckt beide Muster sauber ab.

### 3. Zweifaktor-Codefelder mit Telefon-Namen (`input__phone_verification_pin`)

Damit eine Prompt-Injection keine Passwörter oder Codes in beliebige Textfelder kippt, lehnt unser TOTP-Matcher Telefonnummernfelder ab. Daraufhin scheiterte die zweistufige Verifizierung bei LinkedIn jedes Mal. Ein Blick ins DOM lieferte die Erklärung:

```html
<input id="input__phone_verification_pin" name="pin" aria-label="Enter code" />
```

Weil `phone` in der `id` stand, griff zuerst die Regel für Telefonfelder und wies einen regulären Authentifikator-Code ab. Wir mussten `"verification pin"` ausdrücklich als Einmalcode zulassen und gleichzeitig `"verify PIN"` weiter blockieren (das auf Bestätigungsformularen beim Einrichten einer PIN vorkommt). Die Extraktion von Nutzernamen stieß auf ähnliches DOM-Rauschen: Ohne Ausschluss von `type="search"`, OTP-Feldern, `tel-*`-Eingaben sowie Zahlungs- und Adressfeldern überschrieb eine Suchleiste neben einem Login-Formular rasch den gespeicherten Nutzernamen.

## Cookie-Isolation über parallele Agenten-Sitzungen hinweg

Sobald sich ein Agent angemeldet hat, steckt die Sitzung in Cookies. Laufen mehrere Agenten-Tasks parallel, stellt sich eine eigene Frage: wie diese Cookies geteilt oder voneinander abgeschottet werden.

Der erste Ansatz vieler Teams besteht darin, jedem Task ein eigenes Chromium-Profil auf der Platte zu geben und menschliche Anmeldungen in alle offenen Task-Profile zu kopieren. In Chromium und CEF läuft dieses Modell in zwei Ausfälle.

### Der Cookie-Kopiersturm und verschwindende Multi-Account-Sitzungen

Beobachten offene Tasks Cookie-Änderungen, um neue Anmeldungen zu erkennen, löst das Verteilen von Cookies zwischen Tasks schnell eine Rückkopplungsschleife aus. Kopiert der Host die Cookies von Task A in die Tasks B bis F, ändern sich deren Cookie-Digests; diese Tasks halten die Kopie für eine frische Anmeldung und verteilen sie an alle anderen Tasks zurück.

Da beim Aktualisieren eines Cookie-Speichers alte Cookies vor dem Einfügen neuer gelöscht werden, kann ein gleichzeitiger Lesevorgang ein anderes Profil mitten im Schreibvorgang mit null oder halben Cookies erwischen und diesen abgeschnittenen Bestand überallhin verteilen. Dienste wie Google legen alle angemeldeten Konten eines Browsers in einem gemeinsamen Cookie-Bündel ab; ein einziger leerer Lesevorgang meldet Konten dann in allen offenen Tasks gleichzeitig ab. In einem Multi-Account-Test mit 5 Tasks löste das Hinzufügen eines Kontos **7 Verteilungen statt 1** aus; Produktiv-Logs zeichneten **8+ kaskadierende Kopien über 11 bis 13 Profile in einer einzigen Minute** auf, während die Cookie-Zahlen schwankten (`65`, `35`, `41`, `43`). Selbst nachdem die Schleife gestoppt war, löschte das Kopieren eines Bestands ohne ein kürzlich hinzugefügtes Konto dieses Konto stillschweigend aus anderen Profilen.

### Chromiums Host-Only-Cookie-Falle (`cef_cookie_t.domain`)

Selbst wenn eine Kopie sauber durchläuft, enthält das Cookie-Modell von Chromium eine tückische API-Falle:

- Chromium speichert die Domain eines **Host-Only**-Cookies ohne führenden Punkt (`accounts.google.com`).
- `set_cookie` in CEF erzeugt ein Host-Only-Cookie nur dann, wenn `cef_cookie_t.domain` **leer (`""`)** ist. Übergibt man `accounts.google.com`, entsteht ein **Domain-Cookie** (`.accounts.google.com`), das auch für Subdomains gilt.

Sobald eine Kopie aus einem Host-Only-Cookie ein Domain-Cookie macht, kann der Server der Website es nie wieder ersetzen oder löschen, weil er stets Host-Only-`Set-Cookie`-Header sendet. Setzt die Website das Cookie erneut, schickt der Browser **zwei Cookies mit demselben Namen** (das veraltete Domain-Cookie zuerst), was Google OAuth und Kontoabläufe mit `/CookieMismatch` abbricht. Bei Porkbun löscht ein Klick auf „Show Password Field“ ein Host-Only-Cookie `npw` und lädt die Seite neu; weil das kopierte Domain-Cookie `.porkbun.com` das Löschen überlebte, blieb die Seite dauerhaft in der passwortlosen Anmeldung hängen.

### Standardmäßig teilen, erst bei Bedarf abspalten

Das Abschaffen der Cookie-Verteilung löste beide Probleme.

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

Alle neuen Tasks teilen sich das Standard-Browserprofil. Beim menschlichen Surfen fallen weder Cookie-Kopien noch Race Conditions noch zusätzliche Ordner auf der Platte an. Isolation passiert erst verzögert, genau in dem Moment, in dem sich ein Agent selbst anmelden will: Der Host zweigt diesen Task in ein eigenes Profil auf der Platte ab, klont die Start-Cookies mit exakter Host-Only-Semantik (und überspringt partitionierte CHIPS-Cookies, statt ihre Partitionierung aufzuheben), öffnet die Tabs dieses Tasks einmalig an Ort und Stelle neu und lässt den Agenten sich anmelden, ohne andere Tasks zu beeinflussen.

## Vier Regeln für die Praxis

Wer eine Browser-Authentifizierung für Coding-Agenten baut, deckt mit vier Regeln die meisten heiklen Fälle ab:

1. **Nach dem Ausfüllen das gesamte Dokument absichern.** Allein Tool-Ausgaben zu maskieren lässt JS-Ausführung, Screenshots, Konsolen-Logs, Accessibility-Knoten (`<redacted>`) und URL-Navigationen offen.
2. **Die gesamte Frame-Vorfahrenkette über DevTools prüfen**, einschließlich Out-of-Process-iframes (OOPIFs), und im Zweifel abbrechen, wenn sich kein Eltern-Frame auflösen lässt.
3. **Agenten-Passkeys von Plattform-Passkeys auf Hardware trennen.** Ein kurzlebiger virtueller Authentifikator über CDP `WebAuthn.addVirtualAuthenticator` erlaubt unbeaufsichtigten Agenten WebAuthn auf ausgewählten Websites, während Touch-ID-Schlüssel unberührt und getrennt widerrufbar bleiben.
4. **Cookies nicht zwischen laufenden Profilen verteilen.** Beim menschlichen Surfen ein Standardprofil teilen, erst unmittelbar vor einem Agenten-Login abspalten und beim Klonen eines Chromium-Cookie-Speichers sauber zwischen Host-Only- (`domain == ""`) und Domain-Cookies unterscheiden.

Das vollständige Bedrohungsmodell, Implementierungsdetails und die Chromium-QA-Prüfungen zu diesen Mustern sind Open Source in [BROWSER_VAULT_DESIGN.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_VAULT_DESIGN.md) und [BROWSER_SESSION_ISOLATION.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_SESSION_ISOLATION.md).
