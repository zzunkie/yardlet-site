---
title: "What Burns Your Claude Code Limit: Measuring Each Token Type Separately"
slug: claude-code-subscription-limit-tokens-measured
date: 2026-12-26
keywords: "Claude Code rate limit, Claude Code weekly limit, Claude Code prompt cache read limit, Opus 5.6 vs Sonnet 5.6 subscription limit, Claude Code utilization_precise, Claude Code token weight"
description: "We isolated fresh input, 1-hour cache writes, cache reads, and output tokens across Claude Opus 5.6 and Sonnet 5.6 at 0.1% meter resolution. Cache reads count, 1-hour cache writes burn near the 5-minute rate, and Sonnet uses ~0.65x to 0.74x of Opus per token."
---

Public advice on Claude Code's weekly limit contradicts itself. Some posts say prompt cache reads barely count toward a subscription cap. Others assume the cap follows API list prices dollar for dollar, or claim Opus drains a weekly allowance 2x to 11x faster than Sonnet.

Anthropic does not publish subscription rate-limit weights, and mixed coding logs cannot separate them cleanly. On December 26, 2026, we ran controlled workloads on `claude 2.1.358` across `claude-opus-5-6` and `claude-sonnet-5-6`, spending one token type at a time (fresh input, 1-hour cache writes, cache reads, and output) and recording the seven-day limit before and after each block.

Cache reads do count toward the weekly limit, with roughly a 45% discount beyond API list price. Reading `140.8M` cached tokens on Opus 5.6 raised the seven-day meter by `+0.5%`, and reading `176.5M` on Sonnet 5.6 raised it by `+0.5%`. On Opus, that works out to roughly `0.027x` of uncached input per token, lighter than the `0.05x` API list ratio, yet large enough to show up in long sessions.

One-hour cache writes burned quota near the 5-minute cache rate. Uncached input and output tracked their 1:5 API list ratio (`~$3.0` per `0.1%` on Opus 5.6). One-hour cache writes carry a `2.0x` API list price, yet burned only `1.16x` to `1.29x` of uncached input (`~$5.2` per `0.1%` on Opus), matching the `1.25x` 5-minute cache multiplier.

Switching from Opus 5.6 to Sonnet 5.6 trimmed quota per token by roughly `26%` to `35%`, even though Sonnet 5.6 is half the API list price (`0.50x`). Across all four token types, Sonnet 5.6 consumed roughly `0.65x` to `0.74x` as much quota per token as Opus 5.6. Per `1%` of weekly quota, Opus 5.6 delivered roughly `1.3x` to `1.5x` more list-price dollar value than Sonnet 5.6.

## Measuring at 0.1% Resolution

The `/usage` screen rounds plan usage up to whole percentages, hiding small deltas. Sending Claude Code's internal `get_usage` control request (the same local call `/usage` makes, with zero model turns) returns `seven_day.utilization_precise` in `0.1%` steps along with a server `as_of` timestamp that updates every 60 to 90 seconds.

All runs used one personal Claude subscription on December 26, 2026 (`seven_day` window only, `five_hour: null`, `Claude Code` at 100% of its usage breakdown, `claude 2.1.358`). Anthropic's published API list prices on that date matched the `total_cost_usd` reported by the CLI to the seventh decimal place:

| Model | Fresh input (`/1M`) | 5m cache write (`/1M`) | 1h cache write (`/1M`) | Cache read (`/1M`) | Output (`/1M`) |
|---|---|---|---|---|---|
| `claude-opus-5-6` | `$4.00` | `$5.00` | `$8.00` | `$0.20` | `$20.00` |
| `claude-sonnet-5-6` | `$2.00` | `$2.50` | `$4.00` | `$0.10` | `$10.00` |

To isolate each token bucket, we ran four workloads via `/opt/homebrew/bin/claude -p --output-format stream-json --strict-mcp-config --no-session-persistence` and waited for a fresh `as_of` reading before and after each block.

For fresh input (`in`), we set `DISABLE_PROMPT_CACHING=1` so `cache_creation_input_tokens` and `cache_read_input_tokens` stayed at `0`, then sent unique synthetic 565K-token prompts (`12` turns on Opus, `24` turns on Sonnet) asking for `"OK"` (4 output tokens).

For one-hour cache writes (`cc_1h`), we kept default caching on (Claude Code subscriptions apply 1-hour ephemeral caching automatically) and sent unique prompts in fresh sessions at two sizes (`160K` below 200K, and `554K` above it), putting `99.8%+` of list cost into `ephemeral_1h_input_tokens`.

For cache reads (`cr`), we opened one persistent `stream-json` session, warmed a `687K`-token corpus once, waited for a fresh `as_of` baseline after warmup to exclude the write, and sent `200` (Opus) or `250` (Sonnet) consecutive `"Ping N: reply with only OK"` turns so `99.7%` of post-warmup cost came from `cache_read_input_tokens`.

For output (`out`), we ran `14` parallel fresh sessions generating `~50K` output tokens per turn (`1` turn per worker on Opus = `705K` output; `2` turns per worker on Sonnet = `1.39M` output), keeping `85%` to `88%` of list cost in `output_tokens` and subtracting the fixed `17K` system-prompt cache write per turn.

A 54-minute idle control with zero requests stayed flat (`10.1% -> 10.1%`, `+0.0%`). Because `seven_day.utilization_precise` steps by `0.1%`, each delta has `+-0.05%` rounding margin (roughly `+-10%` on a `+0.5%` run and `+-5%` on `+0.9%` to `+1.2%`). We also audited local `~/.claude/projects` JSONL files for every window to report any concurrent background spend on the same account. Plan tiers, regions, peak load, or future Anthropic server changes can shift both absolute dollars per `1%` and relative weights.

## Results Across All 10 Runs

| Run | Model | Token type | Main tokens | List cost | Background on account | `7d precise` delta | List `$` per `0.1%` | Quota per `1M` tokens |
|---|---|---|---|---|---|---|---|---|
| 1 | Opus 5.6 | Fresh input (`565K x 12`) | `6.786M` | `$27.15` | `$0.25` | `12.9 -> 13.8` (`+0.9%`) | `$3.02` | `0.1326%` |
| 2 | Opus 5.6 | 1h cache write (`554K x 6`) | `3.321M` | `$26.59` | `$0.00` | `7.3 -> 7.8` (`+0.5%`) | `$5.32` | `0.1505%` |
| 3 | Opus 5.6 | 1h cache write (`160K x 20`) | `3.206M` | `$25.70` | `$0.80` | `10.9 -> 11.4` (`+0.5%`) | `$5.14` | `0.1560%` |
| 4 | Opus 5.6 | Cache read (`700K x 200`) | `140.820M` | `$28.26` | `$0.73` | `7.9 -> 8.4` (`+0.5%`) | `$5.65` | `0.0036%` |
| 5 | Opus 5.6 | Output (`50K x 14`) | `0.705M` | `$16.09` (`$14.11` out) | `$2.98` | `11.4 -> 11.9` (`+0.5%`) | `~$3.3` (net out) | `~0.61%` |
| 6 | Sonnet 5.6 | Fresh input (`565K x 24`) | `13.581M` | `$27.17` | `$0.64` | `13.8 -> 15.0` (`+1.2%`) | `$2.26` | `0.0884%` |
| 7 | Sonnet 5.6 | 1h cache write (`554K x 12`) | `6.649M` | `$26.61` | `$1.55` | `8.5 -> 9.3` (`+0.8%`) | `$3.33` | `0.1203%` |
| 8 | Sonnet 5.6 | 1h cache write (`160K x 40`) | `6.426M` | `$25.75` | `$0.79` | `10.2 -> 10.9` (`+0.7%`) | `$3.68` | `0.1089%` |
| 9 | Sonnet 5.6 | Cache read (`706K x 250`) | `176.509M` | `$17.71` | `$3.37` | `15.8 -> 16.3` (`+0.5%`) | `~$4.1` (net cr) | `~0.0024%` |
| 10 | Sonnet 5.6 | Output (`50K x 28`) | `1.387M` | `$15.89` (`$13.87` out) | `$6.09` | `15.0 -> 15.7` (`+0.7%`) | `~$2.6` (net out) | `~0.39%` |

*(For runs 5, 9, and 10, the "net" column subtracts the fixed system-prompt cache write and background account spend at the measured Opus cache rate. The five short core runs 1, 2, 3, 6, and 8 had `$0.00` to `$0.80` of background spend, under `0.02%` of quota. Raw numbers point in the same direction across every token type.)*

```diagram claude-limit-weights
Opus 5.6 (quota per 1M tokens, normalized to fresh input = 1.00x)
  Fresh input   $4.00/M  -> 0.133% / 1M  (1.00x measured | 1.00x API list)
  Output       $20.00/M  -> ~0.61% / 1M  (~4.6x measured | 5.00x API list)
  1h write      $8.00/M  -> 0.153% / 1M  (1.16x measured | 2.00x API list -> ~5m rate)
  Cache read    $0.20/M  -> 0.0036%/ 1M  (0.027x measured| 0.05x API list -> ~45% extra off)

Sonnet 5.6 vs Opus 5.6 (same API list dollars = ~$26)
  Fresh input   $27.15 Opus -> +0.9%  |  $27.17 Sonnet -> +1.2%  (Sonnet = 0.67x/tok)
  1h write      $25.70 Opus -> +0.5%  |  $25.75 Sonnet -> +0.7%  (Sonnet = 0.70-0.74x/tok)
  Cache read    $28.26 Opus -> +0.5%  |  $17.71 Sonnet -> +0.5%  (Sonnet = ~0.68x/tok)
```

## Cache Reads Count, With Roughly a 45% Extra Discount

On the API, Opus 5.6 cache reads cost 95% less than uncached input (`$0.20/M` vs `$4.00/M`, a `0.05x` ratio). Because API input-token-per-minute limits also exclude cached tokens on several models, many articles carried that rule over to Claude subscriptions and claimed cache reads barely count.

They do count. Sending 200 tiny `"OK"` pings against a warmed `700K`-token context produced `140.82M` cache read tokens (`$28.26` list price) and moved `seven_day.utilization_precise` from `7.9%` to `8.4%` (`+0.5%`). Repeating the test on Sonnet 5.6 with 250 pings (`176.51M` cache read tokens, `$17.71` list price) moved the meter from `15.8%` to `16.3%` (`+0.5%`).

Comparing `0.0036% / 1M` against `0.1326% / 1M` for fresh input puts cache reads at roughly `0.027x` of uncached input on both models. Per dollar of list price, that is roughly 45% lighter than fresh input or output, which explains why warm cached sessions stretch much further than cold prompts. Still, `0.0036%` per million tokens adds up in agent loops: 200 tool-call turns at a `500K`-token context burn `100M` cache reads (`~0.36%` on Opus) from context replay alone, before counting new writes or generated code.

## One-Hour Cache Writes Behave Like 5-Minute Writes

Claude Code subscriptions apply 1-hour ephemeral prompt caching (`ephemeral_1h_input_tokens`) by default, which lists at `2.0x` base input on the API (`$8/M` on Opus 5.6, `$4/M` on Sonnet 5.6). If subscriptions charged `2.0x` inside the weekly meter, `3.32M` tokens of Opus 1-hour cache writes (`$26.59`) would burn `~0.88%`, matching `6.79M` tokens of fresh input (`$27.15 -> +0.9%`).

Both Opus 1-hour cache write runs burned `+0.5%` instead:

- `554K` prompt size (`3.321M` tokens, `$26.59`, `$0.00` background): `7.3% -> 7.8%` (`+0.5%`, `0.1505% / 1M`)
- `160K` prompt size (`3.206M` tokens, `$25.70`, `$0.80` background): `10.9% -> 11.4%` (`+0.5%`, `0.1560% / 1M`)

Dividing `0.153% / 1M` by fresh input's `0.1326% / 1M` gives `1.16x`. On Sonnet 5.6 (`0.114% / 1M` vs `0.0884% / 1M`), the ratio is `1.29x`. Both land near `1.25x`, the API multiplier for 5-minute cache writes (`$5/M` on Opus, `$2.50/M` on Sonnet).

Comparing the `160K` and `554K` pairs showed no extra surcharge past `200K` input tokens on either Opus 5.6 (`$5.14` vs `$5.32` per `0.1%`) or Sonnet 5.6 (`$3.68` vs `$3.33` per `0.1%`).

## Sonnet 5.6 Cuts Quota by ~30% Per Token Despite Half the API Price

On Anthropic's API pricing table, Sonnet 5.6 is half the price of Opus 5.6 across every column (`$2/$4/$0.10/$10` vs `$4/$8/$0.20/$20`). We expected equal API dollar amounts (`~$26`) on both models to produce the same percentage drop.

In back-to-back paired runs one minute apart at identical `160K` prompt sizes and nearly identical list spend (`$25.75` vs `$25.70`, background `$0.79` vs `$0.80`), Sonnet 5.6 moved the meter `+0.7%` while Opus 5.6 moved it `+0.5%`. The gap held across all four token types:

| Token type | Opus 5.6 (`$ list / 1%`) | Sonnet 5.6 (`$ list / 1%`) | Opus / Sonnet dollar value per `1%` | Sonnet / Opus quota per token |
|---|---|---|---|---|
| Fresh input | `$30.2` | `$22.6` | `1.34x` | `0.67x` |
| 1h cache write | `$52.3` | `$35.0` | `1.49x` | `0.74x` |
| Cache read | `$56.5` | `~$41` | `~1.38x` | `~0.68x` |
| Output | `~$33` | `~$26` | `~1.27x` | `~0.65x` |

Anthropic does not publish why Sonnet 5.6 carries a higher quota weight per API dollar than Opus 5.6 (whether subscription weights still reflect an older `$3/$15` Sonnet baseline or internal serving costs). Whatever the internal formula, switching from Opus 5.6 to Sonnet 5.6 trimmed quota burn per token by roughly `26%` to `35%`, short of the `50%` implied by the price sheet.

## How to Save Weekly Quota

Reset or compact long sessions when you switch tasks. Keeping a `500K`-token transcript alive across hundreds of tool calls drains real weekly quota from context replay alone (`~0.36%` per 200 turns on Opus), so carrying yesterday's debug logs forward costs more than starting clean.

Protect prompt cache prefixes and keep generated output concise. Uncached input and output burn quota roughly `1.6x` to `1.8x` faster per API list dollar than cached traffic (`~$3.0` per `0.1%` vs `~$5.2` to `$5.6` per `0.1%`). Changing early prompt text forces cache misses, and asking for verbose explanations or full file dumps hits the steepest part of the meter (`~0.61%` per `1M` output tokens on Opus 5.6).

Only switch down to Sonnet when it finishes in roughly the same number of turns. Because Sonnet 5.6 saves `~30%` per token instead of `50%`, any task where Sonnet needs two extra retry turns to catch what Opus 5.6 fixes on the first pass burns more weekly quota.

Do not project remaining subscription quota from API-equivalent dollars. On this single account, `1%` of weekly quota ranged from `$22.6` (Sonnet fresh input) to `$56.5` (Opus cache reads), a `2.5x` spread depending solely on model and cache share. That is why we display local API-equivalent token costs and live server `get_usage` limits separately in [Yardlet](https://github.com/zzunkie/yardlet)'s usage view rather than converting one into the other.
