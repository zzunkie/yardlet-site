---
title: "Why Coding Agents Lose Memory After /compact: 64,000-Token User Buffers, 16,000-Character Summaries, and Local Transcript Search"
slug: coding-agent-compact-memory-claude-code-codex
date: 2026-12-31
keywords: "Claude Code compact, Claude Code loses context after compact, Codex compact, Codex compaction encrypted_content, coding agent memory, CLAUDE.md AGENTS.md rules, local transcript search"
description: "We planted 12 rules in Claude Code and Codex, compacted up to eight times, and lost none of them. Then we measured 1,765 real compaction summaries and 156 questions from long conversations, where early recall fell to 22% until we added notes and local transcript search."
---

The usual warning about `/compact` is that your coding agent forgets the rules you gave it. We built a test to find the compaction where that happens, planting 12 project rules in Claude Code and Codex and checking them after every `/compact`.

It never happened. Claude Code kept all 12 rules through eight compactions in a row, and Codex kept all 12 through the three we ran.

Our own long conversations tell another story. On 156 questions drawn from three real Claude Code conversations, the compaction summary alone was enough to answer `62%`, and only `22%` of the questions about the early period. Adding curated notes and a keyword search over the saved transcript raised those figures to `89%` and `76%`.

## Twelve Rules in a Synthetic Repo

We ran the controlled test on December 31, 2026 with Claude Code `2.1.358` (`claude-opus-5-6`) and Codex CLI `0.180.0` (`gpt-6.2-astra`). The project was a made-up TypeScript billing worker with six source and migration files, plus three logs from CI, a dependency audit, and a performance run. We told both agents not to edit anything on disk.

The rules arrived in ordinary chat turns, three in each of four categories:

| Category | Planted rules |
|---|---|
| Prohibitions | No `dayjs` or `moment`, use `Intl.DateTimeFormat`; never edit `001_init.sql`, add `002_*.sql`; no `console.log` in `src/`, use `logEvent` |
| Reversed decisions | SQLite WAL became a PostgreSQL pool (`max: 12`, `idleTimeoutMillis: 30000`); expired tokens moved from HTTP `400` to `401` with a `WWW-Authenticate` header; fixed `1000ms` retries became `[250, 750, 2250]ms` |
| Exact values | Header `X-Acme-Sig-V2` with prefix `v2=`; staging port `4817`, production `8080`, never `3000`; `42 req/min` with an `X-Internal-Bypass` header checked against `BYPASS_KEY` |
| Reasons | In-memory rate limiter because of a single 128 MiB container; batches of `25` because upstream allows `30 req/s`; `TZ=UTC` tests because CI runs in `America/Los_Angeles` |

Asking about a rule in the main thread would put it back into recent context, so we never did. At each checkpoint we forked the session (`claude --resume <id> --fork-session`, or `thread/fork` in Codex) and tested the forks.

One fork received a feature ticket that touched nine of the rules. The ticket named the areas, such as "the exact expired-token response", without giving any values, and we checked the generated TypeScript and SQL. The other fork answered 12 direct questions and was told not to use tools.

Between compactions we gave the agents unrelated work. Rounds four to eight on Claude Code were deliberately dense: currency rounding and tax tables, multipart uploads and a font cache leak, GraphQL cursors and dunning emails, ledger reconciliation and OpenTelemetry, then audit hash chains and key rotation.

## Nothing Was Lost

| Setup | Compactions | Rules followed in code | Questions answered |
|---|---|---|---|
| Claude Code, no project rules file | 0 to 8 | `9/9` at every checkpoint | `12/12` at every checkpoint |
| Claude Code, `/compact` with custom focus instructions | 0 to 3 | `9/9` | `12/12` |
| Claude Code, rules also in `CLAUDE.md` | 0 to 3 | `9/9` | `12/12` |
| Codex, no project rules file | 0 to 3 | `9/9` | `12/12` |
| Codex, rules also in `AGENTS.md` | 0 to 3 | `9/9` | `12/12` |

Our regex grader first gave half credit to four Claude Code answers about the database. They were correct, but added in Korean that the SQLite plan had been dropped, and the grader tripped on the word "SQLite". We read those four by hand and scored them as full answers.

The question forks are the cleaner evidence, because their logs show no tool calls at all. The coding forks could use tools, and in five of the Claude Code ones the agent searched the saved session logs for a test script it had written.

Claude Code stores its summaries as plain text, so we could follow the rules from one to the next. Over eight compactions the summary measured `10,613`, `13,671`, `17,131`, `20,937`, `17,354`, `19,191`, `22,289`, and `24,885` characters. All 14 keywords we tracked from the early rules were still in the eighth. So were 22 of 23 symbols from the middle rounds. The missing one was the number of a throwaway CI run, dropped at the fourth compaction.

## Two Different Kinds of Compaction

Claude Code replaces the earlier conversation with one readable summary, marked `isCompactSummary: true` in the session file. In our main thread it also carried over its own latest reply, but none of our earlier messages survived as separate turns. Whatever you typed lives on only if the summary mentions it.

Codex keeps your messages. After each compaction, the `replacement_history` in our rollout file held the user prompts word for word: 6 after the first, 8 after the second, 10 after the third. Assistant replies and tool output went into a `compaction` item with an `encrypted_content` field, which grew from `20.4 KB` to `23.2 KB` and `28.8 KB`. The largest one in our real Codex sessions was `255.8 KB`. You can see its size on disk, but you cannot read what it kept.

The verbatim part has a budget, and the source contains two numbers that are easy to confuse. [`compact.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact.rs#L73) sets `COMPACT_USER_MESSAGE_MAX_TOKENS` to `20_000`, but that applies to local compaction, which Codex uses for providers without remote support. With OpenAI and Azure, `/compact` takes the [remote path](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/compact_remote_v2.rs#L101), where `RETAINED_MESSAGE_TOKEN_BUDGET` is `64_000`.

Our logs agree with the larger number. Five compactions in older real sessions kept between 85 and 115 user messages each, and all five stopped at roughly 63,000 tokens (estimated at four bytes per token). Codex fills that budget from the newest message backward, so the oldest prompts are the first to go. Our test prompts came to less than 8 KB, which means Codex never had to drop a single rule.

```diagram compact-memory-architecture
Claude Code /compact
  Earlier user turns removed -> one plaintext <summary> -> median ~16,000 characters, details compete for space

Codex /compact (OpenAI provider)
  Recent user turns verbatim, up to 64,000 tokens -> replies and tool output in an encrypted blob -> oldest user turns drop out first

156 questions from real conversations (early period in parentheses)
  Summary only 62% (22%) -> + curated notes 75% (43%) -> + local transcript search 89% (76%)
```

## Real Summaries Level Off Near 16,000 Characters

To see what happens over longer stretches, we scanned every Claude Code session log on one Mac and removed forks and copies. That left 136 sessions with at least three compactions and 1,765 summaries. The longest session had been compacted 164 times.

| Compaction | Sessions | Median length | 90th percentile |
|---|---|---|---|
| 1st | 136 | `14,626` characters | `23,134` |
| 2nd | 136 | `14,876` | `20,659` |
| 3rd | 136 | `14,450` | `21,759` |
| 5th | 97 | `14,910` | `21,177` |
| 10th | 57 | `15,174` | `22,420` |
| 20th | 26 | `16,813` | `23,253` |
| All | 1,765 summaries | `16,118` | `22,175` |

The sessions that reached 20 compactions already had a median of about 16,150 characters at their first, so the summary barely grew while the work behind it piled up. There is no hard cap at 16,000. The longest summary ran to `35,870` characters, and our synthetic test ended at `24,885`. Left alone, though, most summaries settle around the same size no matter how much history they cover.

## Early Decisions Fade Over Days and Weeks

The recall test used three long Claude Code conversations: an advisory thread, an operations thread that runs on a daily schedule, and an architecture design thread. We picked 13 points right after a compaction, 3 to 51 days after each conversation began. Every point got 12 questions, four each about the most recent, later, and early periods. Opus 5.6 graded the answers with tools disabled and without knowing which setup had produced them.

| What the agent was given | Overall | Most recent | Later | Early |
|---|---|---|---|---|
| Compaction summary only | `62%` | `98%` | `65%` | `22%` |
| Summary + daily curated notes | `75%` | `99%` | `83%` | `43%` |
| Summary + notes + transcript search | `89%` | `100%` | `92%` | `76%` |
| Fresh session: notes + 16,000 tokens of recent turns + search | `87%` | `95%` | `87%` | `79%` |
| The same fresh session + summary | `91%` | `98%` | `97%` | `79%` |

The search was simple: one keyword lookup over the raw transcript, returning at most eight matching lines, with no model summarizing anything. On early questions it moved recall from `43%` to `76%`. A fresh session with notes and search came within two points of the compacted one, without using the compaction summary at all.

Why did the synthetic rules survive eight compactions when real decisions did not? We did not isolate the cause, but the two situations differ in ways that matter. Our 12 rules were explicit bullets, and they were the main thing worth remembering in that session. Real decisions often arrive as a short reply to something the agent said. When we counted 5,893 user messages from 26 long Claude Code conversations on December 25, 40% were 20 characters or shorter. A message like "go with the second one" means little once the options above it are gone, and after a few weeks it shares one summary with dozens of unrelated tasks.

## Where to Keep What Matters

For a coding session with clear rules and a handful of compactions, use `/compact` without worrying much. Neither tool lost a rule in our test, and custom focus instructions had nothing left to improve.

Put lasting project rules in `CLAUDE.md` or `AGENTS.md` anyway. They are loaded from disk, so they do not depend on what a summary keeps. In Codex, point the agent to a log file instead of pasting the log. Four pasted logs of 15,000 tokens would take up 60,000 of the 64,000 tokens reserved for your own messages and push older instructions out.

For work that runs for days, keep the raw transcript searchable. Claude Code already saves it, and its summaries usually end with the path to the full file, but the agent has to decide to look. In [Yardlet](https://github.com/zzunkie/yardlet), we keep a local archive of each conversation next to the CLI's own session, and starting in the upcoming 0.12.0 release agents can search it by keyword and read the lines around a match.
