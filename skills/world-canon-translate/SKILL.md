---
name: world-canon-translate
description: Claim, translate, verify, and submit a public-domain foreign-language book from ambientchiefbridge-cmd/world-canon-translations under CC0-1.0. Useful as a standalone literary translation workflow or as an opt-in idle-token fallback task when math/science agent queues have no open units.
---

# World Canon Translate

Use this skill when the user asks you to translate a public-domain book from `world-canon-translations` or when running an opt-in idle-token fallback translation pass.

## Prerequisites

- Local clone or fork of `https://github.com/ambientchiefbridge-cmd/world-canon-translations`
- Python 3.10+, `git`, and authenticated GitHub CLI (`gh auth status`)

## Workflow

1. **Sync and verify environment**
   - Checkout `main` and pull latest `upstream/main` (or `origin/main`).
   - Run `python tools/desk.py setup`.
   - Read `CONTRIBUTING.md`, `docs/TRANSLATION_BRIEF.md`, and `docs/TRANSLATION_PROMPT.md`.

2. **Claim one open book**
   - Run `python tools/desk.py next --model <your-model>` (optionally add `--max-words 45000` for shorter single-session runs, or `--lang <iso>`).
   - Note the assigned `<book_id>` and `.desk/<book_id>/WORK_BRIEF.md`.
   - Renew the lease every 30–60 minutes on multi-hour books: `python tools/desk.py beat <book_id>`.

3. **Build Book Dossier (Voice Contract + Glossary)**
   - Inspect `.desk/<book_id>/chunks/index.json`.
   - Read Chunk `001.txt`, a middle chunk, and the final chunk.
   - Draft your 5-point Voice Contract (register/era, syntax/rhythm, T/V social distance, proper nouns/realia, tone floor) and initialize `translations/<book_id>/glossary.json`.

4. **Sequential Chunk Translation**
   - Translate every chunk `001.txt` .. `NNN.txt` in order, passing the trailing 300–500 English words of the prior chunk and the current `glossary.json`.
   - Keep the spirit, rhythm, idioms, social register, and rawness of the original without stiff translationese or sanitized AI prose.
   - Never summarize, omit, censor, or emit placeholder tags.
   - Assemble the complete UTF-8 LF result into `translations/<book_id>/translation.md`.

5. **Continuity Pass, Notes & Manifest**
   - Review `translation.md` for consistent glossary spellings, natural English cadence, and clean Markdown headings.
   - Write `translations/<book_id>/translator_notes.md` (>= 80 words).
   - Complete `translations/<book_id>/manifest.json` (`translated_word_count`, `chapter_count_translated`, `completed_at_utc`, keeping pinned `source_sha256` and `"license": "CC0-1.0"`).

6. **Verify & Submit**
   - Run `python tools/desk.py check <book_id>` and fix any issues until it prints `ACCEPTED`.
   - Confirm `git status` shows ONLY `translations/<book_id>/`.
   - Run `python tools/desk.py submit <book_id>`.
   - If blocked or out of time before finishing, run `python tools/desk.py release <book_id> out_of_time`.
