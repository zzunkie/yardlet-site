---
title: "AI Agent Browser Login Without Exposing Passwords: 2FA, Passkeys, and Cookies"
slug: ai-agent-browser-login-vault-passkeys-cookie-isolation
date: 2026-12-18
keywords: "AI agent browser login without exposing passwords, Playwright MCP login credentials, browser agent cookie isolation, WebAuthn passkey for AI agents, AI browser agent 2FA CAPTCHA, CDP virtual authenticator, Chromium host-only cookie"
description: "How to let coding agents log into real websites without leaking passwords, TOTP seeds, or passkey private keys into LLM context: blocking 6 side-channel leaks, ephemeral CDP WebAuthn passkeys, and Chromium cookie traps."
---

Most setups that give Claude Code or Codex a browser via Playwright MCP handle login in one of two ways: exporting a plaintext `auth.json` cookie dump that breaks on token rotation and sits unencrypted on disk, or passing credentials through prompts and environment variables where they stay in provider conversation logs permanently.

Both shortcuts break down once agents touch work dashboards, staging environments, and multi-factor logins. While building an embedded Chromium host for coding agents ([Yardlet](https://github.com/zzunkie/yardlet)), we ran into three problems that show up in any browser-agent stack: blocking side-channel leaks after autofill, supporting passkeys without touching hardware keys, and keeping parallel agent logins from corrupting cookies across sessions.

## Where to Draw the Line Between Agent and Human

Teams often split browser automation by what models supposedly cannot do, leaving CAPTCHAs and passkeys for the human. That split ages quickly. Frontier models already read many image and text CAPTCHAs, and an agent can sign software passkeys over Chrome DevTools Protocol (CDP). Dividing the boundary by secret custody and account-ban risk holds up much better.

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

To limit what a prompt injection can reach, two categories are better left out of an agent vault altogether:

- **API keys and shell secrets.** A browser form sends a password once to a domain-checked HTTPS origin. An API key handed to a coding agent shell gets printed by a stray `echo` or `curl` debug trace and lands forever in unedited provider transcripts. Intercepting HTTPS through a local TLS proxy solves that problem at the cost of leaving a trusted root certificate on the user's machine.
- **Whole 1Password or Bitwarden vault sync.** Giving an autonomous coding loop access to every bank login and personal secret turns a single prompt injection into a full-account incident. Keeping a small delegation vault in the OS keychain, with per-item biometric confirmation for sensitive accounts, limits exposure.

## Six Side-Channel Leaks After the Host Fills a Password

Having the host fill a password and return a short confirmation without the value ("Filled the login on github.com and submitted it. Values are not shown.") stops the model from seeing the input, but the secret is now sitting in the DOM. Any injected page or follow-up tool call can read it back unless six channels are closed together:

| Side-channel leak | How to block it |
|---|---|
| JS `eval` reading `.value` or calling `fetch()` | Refuse agent JS execution on any filled document and any `window.opener`-linked tab until main-frame navigation or reload. If **the agent already ran JS on the page before filling**, it could have planted a listener, so refuse automatic fill and require human confirmation. |
| Screenshots after clicking "show password" | Block screenshots on filled documents for the same lifetime as JS execution. Also withhold screenshots if a two-factor setup QR code is detected on screen so the TOTP seed never leaks. |
| Accessibility tree snapshots | Blink replaces password input values with same-length `•` bullets, leaking exact length. Replace password fields and filled secret nodes (including split six-box OTP inputs) with `<redacted>` to hide both value and length. |
| Console logs and text tool outputs | Drop console logs from filled documents, and run one central scrubber over all text tool outputs (URLs, titles, network logs, dialogs, errors) that masks any value filled in the last 30 minutes across raw text, JSON-escaped, base64, hex, and single/double percent-encoded variants. |
| URL redirects and `GET` form submissions | Inspect the form's `action` and every submit button's `formaction` before filling to verify HTTPS on the item's domain, and never auto-submit `GET` password forms (including forms missing `method="post"`). At the browser navigation hook (`OnBeforeBrowse`), block any navigation or redirect carrying a filled password in its URL before a packet leaves. |
| Phishing pages embedding a real login iframe | When a field lives inside an iframe, ignore URLs supplied by the model and read `securityOrigin` from CDP `Page.getFrameTree` across the **entire ancestor chain up to the main frame**, checking every frame against the item's registrable domain (`eTLD+1`). |

For the fill itself, injecting inside `Page.createIsolatedWorld` with the native HTML `value` setter plus `input` and `change` events works reliably on React-controlled inputs without falling back to synthetic keystrokes (`Input.insertText`), and binds the DOM node to that exact document so a mid-fill navigation fails cleanly.

## Agent-Usable Passkeys Without Touching Hardware Keys

Passkeys look incompatible with unattended agents because platform authenticators (Touch ID, Windows Hello, synced iCloud keys) require human presence. Handing every passkey site back to the user breaks automation; turning passkeys off weakens account security.

Chrome DevTools Protocol provides **`WebAuthn.addVirtualAuthenticator`**, which lets a host run dedicated software passkeys alongside the user's hardware keys.

1. **Separate human passkeys from agent passkeys.** Leave existing Touch ID and phone passkeys exclusively for human sign-ins. On sites where you want unattended agent access, register a second, dedicated software passkey: attach an empty CDP virtual authenticator briefly, click the site's "Add a passkey", capture the created credential via `WebAuthn.credentialAdded` and `getCredentials`, save the private key locally in the OS keychain (`attestation: "none"`, backup-eligible flag off, never synced), and detach immediately. On the site's security settings page, it appears as an independent passkey you can revoke without touching your hardware keys.
2. **Attach ephemerally for a single assertion.** When an agent requests a passkey login, the host verifies the RP ID against the tab's origin, attaches a temporary `ctap2` internal virtual authenticator (resident key and user verification enabled) with only that single credential, waits up to 60 seconds for one `WebAuthn.credentialAsserted` event, increments the signature counter, and immediately tears the authenticator down. While attached, a virtual authenticator masks Touch ID and phone passkeys on that tab, so immediate removal matters.
3. **Keep raw CDP closed to the agent.** As long as agent tools never expose raw CDP commands, page JavaScript cannot invoke `WebAuthn.getCredentials` or read the private key. Enterprise sites that enforce hardware attestation reject `"none"` attestation by design, keeping high-assurance accounts on human handoff.

## Handling Sites Where Login Inputs Live Apart From the Domain or Split Across Steps

Strict domain binding and field-kind checks are necessary against prompt injection, and large production login flows immediately test their edge cases in three recurring ways.

### 1. Cross-Domain Sign-In Frames, OOPIFs, and Public Suffix Boundaries

**Apple** renders its sign-in form inside an `idmsa.apple.com` out-of-process iframe (OOPIF) embedded in `account.apple.com` and `icloud.com`. Because an OOPIF runs in its own Chromium renderer process and DevTools session, its `Page.getFrameTree` lists no parent frame. A fail-closed ancestor check treats it as an orphan frame and blocks every Apple login. You have to track the attaching parent DevTools session, look up the OOPIF's frame ID in the parent's `Page.getFrameTree`, and fall back to `DOM.getFrameOwner` plus `DOM.getDocument` when Chromium omits the `RemoteFrame` entry.

Cross-domain embeds raise a second policy question. Consumer password managers either match only the frame's own origin (Chrome, relying on a human click) or prompt the user (Bitwarden). For unattended agents, every origin from the input's frame up to the top-level main frame must belong to the item's explicitly allowed sites so a phishing page cannot wrap a real login iframe. When a service splits domains across sign-in (`icloud.com` embedding `apple.com`, or **AWS**, where `ap-northeast-1.signin.aws` maps to `signin.aws` under the Public Suffix List while `signin.aws.amazon.com` maps to `amazon.com`), listing both sites explicitly on the vault item is safer than guessing equivalences from redirect chains.

### 2. Multi-Step Sign-Ins and Multi-Secret Enterprise Forms

Two-step flows (Google, Microsoft, Apple) trip naive single-form selectors with hidden inputs. Step 1 often keeps a hidden `display: none` or `opacity: 0` password field in the DOM, while step 2 hides the email inside an `autocomplete="username"` field. Autofill needs to skip invisible fields on step 1 and cache the submitted username per tab and domain (for around 5 minutes) so step 2 still knows which account to fill or update.

Enterprise forms add extra fields and multiple masked secrets. **AWS IAM** logins take an Account ID or alias alongside the IAM username and password, so two accounts sharing the username `dev` collide unless non-secret extra fields (`id`, `name`, `label`) are stored and matched with the login. Business apps also put two masked fields on one page (an organization password, a user ID, then a personal password). Treating any two-password form as a password-change screen overwrites the wrong secret; separating `new-password` or matching-value pairs from two password inputs with a text field between them handles both cleanly.

### 3. Two-Factor Code Fields Named Like Phone Inputs (`input__phone_verification_pin`)

To stop prompt injection from dumping passwords or codes into arbitrary text inputs, our TOTP matcher rejects phone number fields. Then LinkedIn's two-step verification failed every time. Inspecting the DOM explained why:

```html
<input id="input__phone_verification_pin" name="pin" aria-label="Enter code" />
```

Because `phone` appeared inside the `id`, the phone-field rule matched first and rejected a legitimate authenticator code. We had to recognize `"verification pin"` explicitly as a one-time code while still blocking `"verify PIN"` (used on PIN-setup confirmation forms). Username extraction ran into similar DOM noise: without excluding `type="search"`, OTP fields, `tel-*` inputs, and payment/address fields, a search bar near a login form easily overwrote the saved username.

## Cookie Isolation Across Parallel Agent Sessions

Once an agent signs in, the session lives in cookies. Running several agent tasks in parallel raises a separate question: how those cookies are shared or isolated.

The first approach most teams try is giving each task its own Chromium disk profile and copying human sign-ins into all open task profiles. In Chromium and CEF, that design runs into two failures.

### The Cookie Copy Storm and Vanishing Multi-Account Sessions

When open tasks watch for cookie changes to detect new sign-ins, broadcasting cookies across tasks easily triggers a feedback loop. Copying task A's cookies into tasks B through F changes their cookie digests; those tasks mistake the copy for a fresh sign-in and broadcast back to every other task.

Because updating a jar deletes old cookies before inserting new ones, a concurrent read can also catch another profile mid-write with zero or partial cookies and broadcast that truncated jar everywhere. Services like Google keep all signed-in accounts for a browser inside one shared cookie bundle, so one empty read signs accounts out across every open task simultaneously. In a 5-task multi-account test, adding one account triggered **7 broadcasts instead of 1**; production logs captured **8+ cascading copies across 11 to 13 profiles in a single minute**, with cookie counts oscillating (`65`, `35`, `41`, `43`). Even after stopping the loop, copying a jar that lacked a recently added account silently wiped that account from other profiles.

### Chromium's Host-Only Cookie Trap (`cef_cookie_t.domain`)

Even when a copy runs cleanly, Chromium's cookie model has a subtle API trap:

- Chromium stores a **host-only** cookie's domain without a leading dot (`accounts.google.com`).
- CEF's `set_cookie` creates a host-only cookie only when `cef_cookie_t.domain` is **empty (`""`)**. Passing `accounts.google.com` creates a **domain cookie** (`.accounts.google.com`) that also matches subdomains.

Once a copy turns a host-only cookie into a domain cookie, the website's server can never replace or delete it, because the server always emits host-only `Set-Cookie` headers. When the site sets the cookie again, the browser sends **two cookies with the same name** (the stale domain cookie first), breaking Google OAuth and account flows with `/CookieMismatch`. On Porkbun, clicking "Show Password Field" deletes a host-only `npw` cookie and reloads; because the copied `.porkbun.com` domain cookie survived the delete, the page stayed stuck on passwordless login.

### Share by Default, Split Lazily

Removing cookie broadcasting solved both problems.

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

All new tasks share the default browser profile. Human browsing involves zero cookie copying, zero races, and zero extra disk folders. Isolation happens lazily, at the exact moment an agent is about to authenticate on its own: the host forks that task into its own disk profile, clones the starting cookies with exact host-only semantics (skipping partitioned CHIPS cookies rather than unpartitioning them), reopens that task's tabs once in place, and lets the agent sign in without affecting any other task.

## Summary

If you are building browser authentication for coding agents, four rules cover most of the hard edges:

1. **Lock down the entire document after a fill.** Masking tool output alone leaves JS evaluation, screenshots, console logs, accessibility nodes (`<redacted>`), and URL navigations open.
2. **Verify the full ancestor frame chain from DevTools**, including out-of-process iframes (OOPIFs), and fail closed when a parent cannot be resolved.
3. **Separate agent passkeys from hardware platform passkeys.** An ephemeral CDP `WebAuthn.addVirtualAuthenticator` lets unattended agents use WebAuthn on chosen sites while keeping Touch ID keys untouched and revocable independently.
4. **Avoid broadcasting cookies across live profiles.** Share a default profile for human browsing, split lazily right before an agent signs in, and preserve host-only (`domain == ""`) versus domain cookie shapes whenever you clone a Chromium cookie jar.

The full threat model, implementation notes, and Chromium QA checks behind these patterns are open source in [BROWSER_VAULT_DESIGN.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_VAULT_DESIGN.md) and [BROWSER_SESSION_ISOLATION.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_SESSION_ISOLATION.md).
