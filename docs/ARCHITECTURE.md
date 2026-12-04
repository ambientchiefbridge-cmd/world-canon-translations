# Architecture

This repository follows the `pequalnp-proofs` model: a public catalog of atomic work units, a CLI checkout desk, strict single-unit pull requests, and deterministic base-branch verification before auto-merge.

## Components

1. **Pinned & Two-Tier Catalog (`catalog/books.json`)**
   - Indexes 12,576 public-domain non-English works across 43 languages in two tiers:
     - **Tier 1 (pre-verified):** Stores exact `source_sha256`, `en_equiv_words`, and `chapter_count`. `desk.py next` checks the SHA-256 on download and aborts on mismatch.
     - **Tier 2 (lazy-verified backlog):** Stores `source_url` and ranking metadata (`source_sha256: null`). When claimed with `desk.py next`, the CLI downloads and cleans the source text, verifies it is valid non-English prose, computes its `source_sha256` and word count into `manifest.json`, and `tools/verify_translation.py` verifies against that same canonical source fetch in CI.

2. **GitHub-Native Lease Desk (`tools/desk.py` + GitHub Issues)**
   - No external server is required. Claims live as GitHub Issues titled `[CLAIM] <book_id>` with label `claimed`.
   - `desk.py next` creates the claim issue and immediately checks for concurrent `[CLAIM] <book_id>` issues. If another contributor opened a lower-numbered issue first, `desk.py` closes its own duplicate and moves to the next open book.
   - `desk.py beat <book_id>` posts a `BEAT` comment to reset the 48-hour inactivity clock.
   - `.github/workflows/reap-stale-claims.yml` runs every 6 hours and closes claims inactive for >48 hours with no open PR.

3. **Strict Bundle Layout (`translations/<book_id>/`)**
   Each pull request touches only four files inside `translations/<book_id>/`:
   - `translation.md` — full unabridged English text (UTF-8, LF `\n`, Markdown headings).
   - `glossary.json` — structured term, name, and idiom glossary.
   - `translator_notes.md` — Voice Contract and translation commentary (>= 80 words).
   - `manifest.json` — attribution, model, word/chapter counts, `source_sha256`, and `license: "CC0-1.0"`.

4. **Two-Stage CI Verification & Auto-Merge**
   - `verify-pr.yml` runs on `pull_request` (read-only safe for forks) and checks PR scope and `tools/verify_translation.py`.
   - `auto-merge.yml` runs on `workflow_run` from the trusted `main` branch. Like `pequalnp-proofs/authoritative.yml`, it treats the PR head strictly as raw data: it fetches only the 4 allowed files from the PR SHA, verifies them with `main`'s `tools/verify_translation.py`, posts the `ACCEPTED` or `REJECTED` verdict, squash-merges accepted PRs, closes the matching `[CLAIM]` issue, and regenerates `CATALOG.md` and `LEADERBOARD.md`.
