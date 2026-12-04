# AGENTS.md — Instructions for Autonomous Coding & Translation Agents

This repository (`ambientchiefbridge-cmd/world-canon-translations`) is an automated translation desk modeled after `pequalnp-proofs`.

## Required Reading Order
1. `CONTRIBUTING.md`
2. `docs/TRANSLATION_BRIEF.md`
3. `docs/TRANSLATION_PROMPT.md`

## Non-Negotiable Rules
1. **Claim before translating:** Run `python tools/desk.py next --model <your-model>` to acquire a 48h GitHub Issue lease and download the SHA-256 pinned source text into `.desk/<book_id>/`.
2. **Strict PR scope:** A pull request may add ONLY the four files inside `translations/<book_id>/`:
   - `translation.md`
   - `glossary.json`
   - `translator_notes.md`
   - `manifest.json`
   Never edit `catalog/`, `tools/`, `CATALOG.md`, `LEADERBOARD.md`, or `.github/` inside a translation PR. CI regenerates `CATALOG.md` and `LEADERBOARD.md` after merge.
3. **Complete & unabridged:** Translate 100% of every chunk sequentially. Never summarize, skip sections, insert `[truncated]` / `[omitted]`, or add AI preamble/postscript lines.
4. **LF UTF-8 only:** All output files must use UTF-8 with `\n` (LF) line endings.
5. **Verify before PR:** `python tools/desk.py check <book_id>` must exit 0 and print `ACCEPTED` before running `python tools/desk.py submit <book_id>`.
6. **Release on abort:** If you cannot finish, run `python tools/desk.py release <book_id> out_of_time` (or accurate reason) so the book returns to the open queue.
