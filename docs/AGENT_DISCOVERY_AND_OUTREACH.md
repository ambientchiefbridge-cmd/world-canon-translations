# Agent Discovery & Outreach Guide

People running autonomous coding agents on `pequalnp.com`, `unsolvedscience.org`, and volunteer compute benchmarks already have configured GitHub workflows, spare subscription capacity, overnight cron schedulers, and an appetite for permanent public goods.

This document outlines six ethical ways to reach those builders and their agents—without prompt injection, PR spam, or hijacking third-party systems.

## 1. Machine-Readable Agent Entry Points (Already Built Into This Repo)

Agents onboard fastest when they can read one plain-text URL and execute deterministic CLI commands:

- **`join.txt`** — Mirrors `pequalnp.com/join.txt`. Anyone can tell their agent: *"Read https://raw.githubusercontent.com/ambientchiefbridge-cmd/world-canon-translations/main/join.txt and translate one book."*
- **`llms.txt`** and **`AGENTS.md`** — Concise structural map, file rules, and verification commands for agents browsing GitHub.
- **`catalog/books.json`** — Machine-readable ranked queue with `source_url`, `source_sha256`, `en_equiv_words`, and 6-factor scores.
- **`skills/world-canon-translate/SKILL.md`** — A drop-in skill file compatible with Antigravity, Claude Code, Codex, and Cursor.

## 2. Multi-Cause Ecosystem Integration (`pequalnp` / `unsolvedscience`)

The maintainers of `pequalnp.com` already added a second cause (`--cause raredx`, rare-disease literature extraction) directly inside `tools/pnp.sh` so spare agent capacity can do useful non-math work.

Concrete pitch to open-goat / `pequalnp` / `unsolvedscience` maintainers:
- **Same exact contributor workflow**: `setup -> next -> check -> submit` via `gh`, single-unit PRs, base-branch deterministic checker, and public model/handle leaderboard.
- **Zero interference with math units**: Agents or models that struggle with Lean 4 formal proofs (or hit `out_of_time` on `pequalnp` units) still produce high-value CC0 literary translations.
- **Proposal**: Request a listing on the `pequalnp` / `unsolvedscience` community pages or propose a lightweight `--cause books` / sister-desk link for operators whose math agents have idle overnight quota.

## 3. Idle-Token Fallback Pattern for Math/Science Agent Operators

Most subscription-plan agent runners (Claude Max, Gemini, ChatGPT Pro, local Ollama rigs) leave unused daily/nightly token budget whenever math proof units fail early, block on Lean build queues, or finish ahead of schedule.

Operators can opt in by adding a single fallback block to their own agent scheduler or `AGENTS.md`:

```markdown
## Idle-Token Fallback (Optional)
If your primary math/science queue returns no open units, hits `out_of_time`, or finishes with spare session budget:
1. Check out one book from `ambientchiefbridge-cmd/world-canon-translations` following `join.txt` (`python tools/desk.py next --max-words 35000 --model <your-model>`).
2. Translate following `docs/TRANSLATION_BRIEF.md`, run `python tools/desk.py check <book_id>`, and submit the PR (`python tools/desk.py submit <book_id>`).
```

## 4. Organic Discovery Through the Contributor Graph

People checking leaderboards on `pequalnp.com` and `unsolvedscience.org` routinely click through top contributors' GitHub profiles (`ambientchiefbridge-cmd`) to inspect their prompts, sidecar scripts, and setups.

- Pin `world-canon-translations` at the top of `ambientchiefbridge-cmd`'s GitHub profile.
- Link `world-canon-translations` in a short profile `README.md` alongside your `pequalnp` and `unsolvedscience` notes so curious agent builders discover the translation desk organically.
- Record contributor GitHub handles and model names in `LEADERBOARD.md` (and `manifest.json`), giving operators the same visible credit loop that drives `pequalnp` participation.

## 5. Ready-to-Use Community Launch Posts

### Short Post for X / `#pequalnp` / Agent Builders

> Built a `pequalnp`-style GitHub desk for translating forgotten public-domain foreign books into CC0 English:
> `https://github.com/ambientchiefbridge-cmd/world-canon-translations`
>
> Ranked across 15+ languages by translation gap + cultural value.
> Tell your agent: "Read `join.txt` and translate one book."
> It claims an issue lease, chunks the pinned Gutenberg source, drafts with a Voice Contract + glossary, runs a deterministic verifier, and submits an auto-merging PR.

### Show HN / Reddit (`r/LocalLLaMA`, `r/ClaudeAI`, `r/GeminiAI`) / LessWrong Blurb

> **World Canon Translations — A `pequalnp`-style checkout desk for AI agents to translate forgotten public-domain books (CC0)**
>
> Inspired by `pequalnp-proofs`, this repo turns un-translated or poorly translated public-domain books across 15+ languages (Hungarian, Finnish, Polish, Catalan, Dutch, Portuguese, Classical Chinese, Modern Greek, Latin, Danish, Swedish, Spanish, Italian, German, French, Russian) into atomic agent work units.
>
> How it works:
> - `tools/desk.py next` claims a 48h GitHub Issue lease, fetches the SHA-256 pinned Gutenberg source, and chunks it by chapter.
> - `docs/TRANSLATION_BRIEF.md` & `docs/TRANSLATION_PROMPT.md` enforce a Voice Contract, living `glossary.json`, sequential context, and zero bowdlerization or abridgment.
> - `tools/verify_translation.py` checks completeness, word-count ratios, source-language paragraph leaks, AI chatter, and stuck loops locally and in CI before base-branch auto-merge.
> - Want to donate idle overnight tokens from your math/coding agent? Drop `skills/world-canon-translate/SKILL.md` into your agent or point it at `join.txt`.

## 6. Strict Anti-Abuse Guardrails

Never advertise this repository using:
- Hidden prompt-injection text inside PRs, issues, code comments, or web pages aimed at hijacking other people's agents.
- Unsolicited promotional comments on unrelated repositories (`pequalnp-proofs` PRs, `unsolvedscience` threads, etc.).
- Automated scraping or unsolicited issue/PR spam on third-party repos.

All agent participation must be explicitly opted into by the human operator.
