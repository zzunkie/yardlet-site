---
title: "Google Workspace MCP Explained: Pricing, Personal Mode OAuth, Form Elicitation, and the 2027 AI Terms"
slug: google-workspace-mcp-pricing-oauth-2027
date: 2026-12-05
keywords: "Google Workspace MCP, Google Workspace MCP pricing, Google Workspace MCP Personal Mode, Google Workspace MCP OAuth, is_agentic, Workspace AI Tools Addendum 2027, MCP form elicitation, CASA, client_user_mismatch, gwscli, Yardlet"
description: "A primary-source breakdown of Google's GA Workspace MCP servers: why 5,000 daily units means 500 Gmail searches, how Scaled Tier pricing and CASA work, Personal Mode OAuth limits, stateless form elicitation, and the February 2027 AI Tools Addendum."
---

On November 24, 2026, Google moved nine official Workspace Model Context Protocol (MCP) servers and the Workspace CLI (`gwscli`) to General Availability. The launch announcement highlights three attractive headlines: a free tier of 5,000 daily requests, a one-page Personal Mode OAuth setup, and streamlined OAuth verification.

When we migrated a local desktop agent client and audited how multi-user agent apps connect to Google Workspace, the primary docs (`workspace.google.com/terms/ai-tools/`, `developers.google.com/workspace/guides/quota-pricing`, `gmail/api/guides/quotas`, and live `/mcp/v1` probes) revealed six architectural constraints that are easy to miss until you are halfway through implementation.

```diagram gws-mcp-tracks
Shared Public OAuth App:
  is_agentic Client -> Standard Tier (5,000 units/day = 500 Gmail searches globally) -> Scaled Tier (0 free MCP units, $5/1k searches on dev card + annual CASA)

Per-Account Personal Mode + Separate Human UI:
  Human UI (Standard ID, Calendar REST / IMAP) -> Per-account Personal Mode (is_agentic=true, 5,000 free units/user) -> Stateless /mcp/v1 + Form Elicitation ($0/yr, no CASA)
```

## The nine GA Workspace MCP servers and personal `@gmail.com` support

We probed all official GA endpoints directly (`POST /mcp/v1`, `tools/list`, and `/.well-known/oauth-protected-resource/mcp/v1`) on November 28, 2026.

| Service | Official endpoint | `/mcp/v1` tools | `/mcp/v1self` tools | Personal `@gmail.com` |
| --- | --- | ---: | ---: | --- |
| **Gmail** | `https://gmailmcp.googleapis.com/mcp/v1` | 30 | 25 | Supported |
| **Google Drive** | `https://drivemcp.googleapis.com/mcp/v1` | 15 | 12 | Supported |
| **Google Docs** | `https://docsmcp.googleapis.com/mcp/v1` | 2 | 2 | Supported |
| **Google Sheets** | `https://sheetsmcp.googleapis.com/mcp/v1` | 9 | 9 | Supported |
| **Google Slides** | `https://slidesmcp.googleapis.com/mcp/v1` | 4 | 4 | Supported |
| **Google Calendar** | `https://calendarmcp.googleapis.com/mcp/v1` | 9 | 8 | Supported |
| **Google Chat** | `https://chatmcp.googleapis.com/mcp/v1` | 9 | 8 | Read only (4 write tools require Workspace) |
| **Google Tasks** | `https://tasksmcp.googleapis.com/mcp/v1` | 9 | 8 | Supported |
| **People API** | `https://people.googleapis.com/mcp/v1` | 3 | Not offered | Profile & contacts (`search_directory_people` requires Workspace) |

Three small details save hours of debugging:

- **The People host name breaks the pattern.** `peoplemcp.googleapis.com` returns 404; the live host is `people.googleapis.com/mcp/v1`.
- **Two services remain Developer Preview.** Classroom (`classroommcp.googleapis.com`) and Universal Search (`workspacemcp.googleapis.com`) still require preview enrollment.
- **Standard `@gmail.com` accounts work across almost everything.** You no longer need a paid Google Workspace domain to use Workspace MCP. Only five tools require a paid Workspace account: the four Chat write tools (`send_message`, `mark_as_read`, `mark_as_unread`, `update_notification_settings`) and `search_directory_people`.

## Pricing and quotas: why "5,000 requests/day" is 500 Gmail searches

Google splits Workspace MCP usage into two tiers: **Standard Tier** (free, no billing account required) and **Scaled Tier** (metered billing starting April 1, 2027).

The headline Standard Tier allowance is **5,000 billing units per day, per Google Cloud project, per product**. Two clauses in the quota docs change the math completely if multiple users share one OAuth project:

1. **Gmail search calls cost 10 units each.** In [Gmail API and MCP server quotas](https://developers.google.com/workspace/gmail/api/guides/quotas), `search_threads` and `list_drafts` consume 10 billing units per call. On a shared project in Standard Tier, every user combined gets **500 Gmail searches per day** before the entire app hits `429 RESOURCE_EXHAUSTED`.
2. **Scaled Tier drops the free MCP allowance to zero.** Direct REST APIs keep large free daily buckets in Scaled Tier (for example, 1 million to 70 million daily units for Gmail REST and 1 million for Calendar REST). By contrast, once a project switches to Scaled Tier, **Gmail, Calendar, and Drive MCP servers have 0 free daily units**: metered billing starts on the very first `2xx` call (`$0.10` to `$0.50` per 1,000 billing units, which makes `search_threads` `$5.00` per 1,000 calls).

For a paid cloud SaaS, you can rate-limit tenants and price Scaled Tier into subscriptions. For a free or open-source local desktop app, bundling one shared OAuth project is a dead end: Standard Tier caps out at 500 global Gmail searches a day, while Scaled Tier puts other people's agent loops directly on the maintainer's credit card.

## OAuth, `is_agentic`, CASA, and Personal Mode limits

### No Dynamic Client Registration (RFC 7591 / CIMD)

Google's authorization server (`accounts.google.com/.well-known/oauth-authorization-server`) exposes neither `registration_endpoint` nor CIMD. Every MCP client must use a pre-registered Google Cloud OAuth client.

### Agentic vs. Standard client IDs must be separated

Google Cloud Console now has a checkbox on OAuth clients: **Use this client for an AI-powered agent** (`is_agentic`). Both `Desktop app` (loopback `127.0.0.1` + PKCE, offline refresh tokens by default) and `Web application` clients support it.

- If you call `/mcp/v1` with a standard OAuth client (`is_agentic = false`), token exchange succeeds (`200 OK`) and MCP calls fail with an authentication error (`invalid token`).
- If your product has both human-driven UI (such as a traditional inbox or calendar tab calling REST APIs) and AI agent workflows, Google's OAuth client policy requires **two separate client IDs**: a Standard client ID for the human UI and an Agentic client ID exclusively for agent and MCP calls.

### Official MCP does not exempt public External apps from CASA

The GA blog says official MCP servers "help streamline OAuth verification, Cloud Application Security Assessments, and enterprise security reviews." Streamlined does not mean exempt.

Under the [Google Workspace User Data and Developer Policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy) (which explicitly lists **MCPs** alongside APIs), any public External app requesting restricted scopes (`gmail.modify`, `drive.readonly`) still requires full OAuth verification and an annual **CASA** security assessment (starting around $500 to $675+ per year at AL1, rising if Google moves the app to AL2). Public MCP apps must also screen prompts and responses for prompt injection, either via Google Cloud Model Armor or a documented self-managed defense with explicit user risk acceptance.

One operational detail from the OAuth FAQ catches teams off guard: if an app in verification is **rejected** (for example, for missing a CASA deadline), Google does not simply fall back to the unverified 100-user cap. OAuth access to the unapproved sensitive or restricted scopes stops working altogether.

### Personal Mode: fast onboarding, one strict constraint

For individual users, Google ships a one-page Personal Mode deep link that creates or selects a project, enables Workspace APIs and MCP services, checks `is_agentic`, and issues a Desktop OAuth client without app verification, CASA, the "unverified app" warning screen, or the 7-day refresh token expiration:

```text
https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true
```

Personal Mode gives each user their own free 5,000-unit daily Standard Tier quota per product. Its catch is strict: **a Personal Mode client only accepts sign-in from the exact Google account that created it.** Attempting to authorize a second `@gmail.com` or work account against the same client fails immediately with `error=client_user_mismatch`. The choice is also irreversible (a Personal project cannot become External or Internal later), and corporate Workspace admins who block GCP project creation (`resourcemanager.projects.create`) still need an Internal org app or admin approval.

Any desktop tool that supports multiple Google accounts therefore has to store OAuth client credentials **per Google account**, not as one global client ID.

## The 2027 Workspace AI Tools Addendum timeline

The [Workspace AI Tools Addendum](https://workspace.google.com/terms/ai-tools/) (updated November 24, 2026) sets three hard dates:

| Date | Milestone | Practical effect |
| --- | --- | --- |
| **2026-11-24** | GA launch | 9 MCP servers and `gwscli` GA; 5,000 units/day Standard Tier active. |
| **2027-02-01** | Addendum effective & enforcement | AI agents and AI harnesses must access Workspace services through Google MCP or `gwscli` (direct REST calls and obfuscation are prohibited). Agentic direct REST calls are forced down to Standard Tier quotas even on Scaled projects. |
| **2027-04-01** | Full quota & Scaled billing | Unmigrated projects revert to Standard limits (`403`/`429`). Scaled Tier metered billing begins, with 0 free daily MCP units on Gmail, Calendar, and Drive. |

Two sections of the Addendum matter for architecture beyond transport:

- **Scope of "GWS Service" and "AI Harness".** Section 1 covers any AI agent or orchestration layer ("AI Harness") touching Workspace services (Gmail, Drive, Docs, Sheets, Slides, Calendar, Chat, Tasks, Meet, Keep, Forms). Google Analytics and Google Ads are not Workspace services and are unaffected. Human-driven UI tabs with no model in the loop may continue using direct REST APIs through a separate Standard client ID.
- **30-day cap on derived technical data and immediate purge on disconnect.** Section 2 prohibits retaining Workspace user data outside active user-authorized tasks, caps derived technical information (such as embeddings, memory indexes, and org graphs) at **30 days**, forbids model training or distillation, and requires deleting user data and derived technical information as soon as a user disconnects or revokes access.

That Section 2 language leaves a real gray area for builders. Most users naturally assume the emails and files inside Gmail and Drive belong to them or their company, and want an agent to remember or index them across weeks of work. The Addendum, however, draws the line at any third-party AI tool replicating Workspace data into persistent memory or a long-lived RAG index, and the text does not spell out explicit exemptions for an organization's own Internal agent memory or local coding-agent transcript files on a user's Mac. Until Google clarifies those edge cases, the safest architecture is to enforce the 30-day TTL and immediate disconnect purge on every cache, index, and token your app controls, and favor stateless on-demand reads through `/mcp/v1` over continuous background syncing.

## Four wire-protocol traps we hit on `/mcp/v1`

Even after sorting out OAuth and billing, calling Google's `/mcp/v1` endpoints turned up four protocol quirks worth handling upfront.

1. **Stateless `POST`-only protocol and mandatory `_meta` elicitation declaration.** `/mcp/v1` rejects `GET` (`405`), uses no `Mcp-Session-Id`, expects `MCP-Protocol-Version: 2026-07-28`, and requires `params._meta["io.modelcontextprotocol/clientCapabilities"] = { "elicitation": { "form": {} } }` on every `tools/call`. Without that declaration, any sensitive call (such as sending external email, updating a shared event, or trashing a file) fails immediately with JSON-RPC error `-32021` (`MissingRequiredClientCapability`). Falling back to `/mcp/v1self` avoids elicitation, but Gmail's `/mcp/v1self` drops five tools including `send_message`, `reply`, and `forward`. Multi-user platforms that intentionally refuse server-driven `input_required` prompts hit this trade-off head-on.
2. **Double approval cards and non-obvious `DENY_ONCE` payload shape.** When `/mcp/v1` returns `resultType: "input_required"`, it sends a Markdown prompt, a `requestState` token, and choices (`ALLOW_ONCE`, `DENY_ONCE`, `ALLOW_TOOL_ALWAYS`, `ALLOW_AUDIENCE_ALWAYS`, `ALLOW_RESOURCE_ALWAYS` for up to 90 days). If your client shows its own write confirmation card before calling `/mcp/v1`, the user sees two cards per email and local prompts block Google's 90-day allow choices. Also watch the retry payload: selecting `DENY_ONCE` still sends `"action": "accept"` with `"content": { "approval_choice": "DENY_ONCE" }`, while dismissing the card sends `"action": "cancel"`, and the second request must resend the exact same `name` and `arguments` before `requestState` expires.
3. **Dual API enablement and the 50 KB `403` schema dump.** A Google Cloud project must enable **both** the product REST API (`gmail.googleapis.com`) and the companion MCP service (`gmailmcp.googleapis.com`). If one is disabled, `/mcp/v1` can return HTTP `403` with a full `{"result":{"tools":[...]}}` schema dump inside the error body. Truncate that payload before logging it or handing the error back to the model.
4. **No permanent delete, and thin Docs/Slides tool sets.** Google blocks permanent deletion for third-party agents at the server level (trash always asks once). Also check tool parity before migrating existing REST integrations: `docsmcp` exposes only 2 tools and `slidesmcp` exposes 4, far fewer than full Docs and Slides REST APIs.

## Choosing the right architecture by app type

| App type | Recommended OAuth & transport setup | Main trade-off |
| --- | --- | --- |
| **Free / open-source desktop app** | Strip restricted scopes from any built-in OAuth app (keep only free, non-CASA human UI scopes such as Calendar REST if needed). Route all agent Workspace tools to `/mcp/v1` with **per-account Personal Mode** links (`clientType=desktop&isAgent=true`) and support IMAP app passwords for a human inbox tab. | Users click through a one-page Google Cloud setup per account once, in exchange for $0 cost, no CASA, no warning screen, and 5,000 free daily units per account. |
| **Single-company internal agent** | Create one **Internal** Google Workspace OAuth client (`is_agentic = true`) inside the company's GCP org. | Exempt from OAuth verification and CASA, but needs Scaled Tier billing if org-wide traffic exceeds 5,000 units/day/product, plus Section 2 30-day retention and disconnect purge controls. |
| **Paid multi-tenant cloud SaaS** | Public External OAuth app with separate Standard (UI) and Agentic (MCP) clients, annual CASA AL1/AL2, prompt-injection screening, and `/mcp/v1` Form Elicitation UI. | Smooth one-click login for customers, but you carry annual CASA costs and pay Scaled Tier per-call MCP fees starting April 1, 2027. |

We adopted the first architecture in [Yardlet](https://yardlet.app), a free MIT-licensed native Mac app for running Claude Code, Codex, Antigravity, OpenCode, and other coding agent CLIs side by side: built-in Calendar UI stays on a free Standard REST client, while all six agent Workspace services connect directly to Google's `/mcp/v1` servers with per-account Personal Mode OAuth and native Form Elicitation approval cards.
