#!/usr/bin/env python3
"""GitHub-native lease desk CLI for world-canon-translations."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from chunk_source import (  # noqa: E402
    clean_gutenberg_text,
    count_words_and_equiv,
    looks_predominantly_english,
    sha256_text,
    write_chunks,
)
from verify_translation import ALLOWED_FILENAMES, verify_submission  # noqa: E402
from verify_translation_gap import audit_one_book, load_english_pg_index  # noqa: E402

UPSTREAM_REPO = os.environ.get("WORLD_CANON_UPSTREAM", "ambientchiefbridge-cmd/world-canon-translations")
STATE_DIR = ROOT / ".desk"
USER_AGENT = f"world-canon-translations/1.0 (https://github.com/{UPSTREAM_REPO})"
LEASE_HOURS = 48


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(cmd: list[str], cwd: Path = ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, encoding="utf-8", capture_output=True, check=check)


def _gh(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return _run(["gh", *args], cwd=ROOT, check=check)


def _gh_user() -> str:
    res = _gh(["api", "user", "--jq", ".login"], check=False)
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError("gh is not authenticated; run gh auth login")
    return res.stdout.strip()


def _load_catalog() -> list[dict[str, Any]]:
    cat_path = ROOT / "catalog" / "books.json"
    if not cat_path.is_file():
        raise RuntimeError(f"Missing catalog file: {cat_path}")
    data = json.loads(cat_path.read_text(encoding="utf-8"))
    return list(data.get("books", []))


def _completed_ids() -> set[str]:
    done: set[str] = set()
    trans_dir = ROOT / "translations"
    if not trans_dir.is_dir():
        return done
    for d in trans_dir.iterdir():
        if d.is_dir() and (d / "translation.md").is_file() and (d / "manifest.json").is_file():
            done.add(d.name)
    return done


def _fetch_open_claims_and_prs() -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    claims: dict[str, list[dict[str, Any]]] = {}
    open_prs: dict[str, str] = {}

    res = _gh(
        [
            "issue", "list", "--repo", UPSTREAM_REPO, "--state", "open",
            "--label", "claimed", "--limit", "200", "--json", "number,title,url,author,updatedAt",
        ],
        check=False,
    )
    if res.returncode == 0 and res.stdout.strip():
        for iss in json.loads(res.stdout):
            m = re.search(r"\[CLAIM\]\s+([a-z0-9-]+)", iss.get("title", ""))
            if m:
                claims.setdefault(m.group(1), []).append(iss)

    pr_res = _gh(
        [
            "pr", "list", "--repo", UPSTREAM_REPO, "--state", "open",
            "--limit", "200", "--json", "number,url,files",
        ],
        check=False,
    )
    if pr_res.returncode == 0 and pr_res.stdout.strip():
        for pr in json.loads(pr_res.stdout):
            for f in pr.get("files") or []:
                m = re.match(r"^translations/([a-z0-9-]+)/", f.get("path", ""))
                if m:
                    open_prs[m.group(1)] = pr.get("url", "")
    return claims, open_prs


def _download_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read()


def _write_work_brief(book: dict[str, Any], chunk_index: dict[str, Any], out_dir: Path, handle: str, model: str, issue_url: str | None, actual_sha: str, en_equiv_words: int) -> None:
    brief = f"""# Work Brief: {book['title']}

- **Book ID**: `{book['book_id']}`
- **Author**: {book['author']}
- **Language**: `{book['language']}`
- **Rank / Importance Score**: #{book['rank']} (`{book['importance_score']}`)
- **English Availability**: `{book['english_availability']}`
- **Source URL**: {book['source_url']}
- **Pinned Source SHA-256**: `{actual_sha}`
- **Estimated English Words**: ~{en_equiv_words:,}
- **Detected Chapters / Chunks**: {chunk_index['detected_sections']} sections / {chunk_index['total_chunks']} chunks
- **Contributor Handle**: `{handle}`
- **Model**: `{model}`
- **Claim Issue**: {issue_url or 'none (--no-claim)'}

## Output Files Required

Write ONLY inside `translations/{book['book_id']}/`:
1. `translation.md` — Complete, unabridged English translation in UTF-8 LF.
2. `glossary.json` — Living term/name/idiom glossary (`{{"entries": [{{"source": "...", "translation": "...", "notes": "..."}}]}}`).
3. `translator_notes.md` — Voice contract, stylistic choices, and hardest translation problems (>= 80 words).
4. `manifest.json` — Metadata pinning `source_sha256` (`{actual_sha}`) and `license` (`"CC0-1.0"`).

## Source Chunks

Read sequentially from `.desk/{book['book_id']}/chunks/001.txt` through `{chunk_index['total_chunks']:03d}.txt` (index in `chunks/index.json`).
Follow `docs/TRANSLATION_BRIEF.md` and `docs/TRANSLATION_PROMPT.md` strictly.
"""
    (out_dir / "WORK_BRIEF.md").write_text(brief, encoding="utf-8", newline="\n")


def cmd_setup(_args: argparse.Namespace) -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Python: {sys.version.split()[0]}")
    git_v = _run(["git", "--version"]).stdout.strip()
    print(f"Git:    {git_v}")
    gh_v = _gh(["--version"]).stdout.splitlines()[0].strip()
    print(f"GH CLI: {gh_v}")
    try:
        login = _gh_user()
        print(f"GitHub: authenticated as {login} (upstream: {UPSTREAM_REPO})")
    except RuntimeError as exc:
        print(f"GitHub: NOT READY ({exc})", file=sys.stderr)
        return 1
    books = _load_catalog()
    print(f"Catalog: {len(books)} verified books in catalog/books.json")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    books = _load_catalog()
    done = _completed_ids()
    claims, open_prs = ({}, {}) if args.offline else _fetch_open_claims_and_prs()

    rows = []
    for b in books:
        bid = b["book_id"]
        if bid in done:
            st = "done"
        elif bid in open_prs:
            st = "in_review"
        elif bid in claims:
            st = "claimed"
        else:
            st = "open"

        if args.lang and str(b.get("language", "")).split(";")[0].lower() != args.lang.lower():
            continue
        if args.verified_only and not b.get("source_sha256"):
            continue
        if args.max_words:
            w_val = b.get("en_equiv_words")
            if w_val is None or int(w_val) > args.max_words:
                continue
        if args.status != "all":
            if args.status == "claimed" and st not in ("claimed", "in_review"):
                continue
            if args.status in ("open", "done") and st != args.status:
                continue
        rows.append((b, st))

    total_matches = len(rows)
    rows = rows[: args.top]
    print(f"{'Rank':>5}  {'Score':>6}  {'Status':<9}  {'Lang':<4}  {'Words':>7}  {'Gap':<17}  {'Book ID':<38}  Title")
    print("-" * 122)
    for b, st in rows:
        w_val = b.get("en_equiv_words")
        w_str = f"{int(w_val):>7,}" if w_val is not None else f"{'tbd':>7}"
        print(
            f"{b['rank']:>5}  {b['importance_score']:>6.2f}  {st:<9}  {b['language']:<4}  "
            f"{w_str}  {b['english_availability']:<17}  {b['book_id']:<38}  {b['title'][:42]}"
        )
    print(f"\nShowing {len(rows)} of {total_matches} matching books ({len(books)} total in catalog).")
    return 0


def _create_claim_issue(book: dict[str, Any], handle: str, model: str) -> tuple[int, str]:
    now = _now_utc()
    exp = now + timedelta(hours=LEASE_HOURS)
    payload = {
        "book_id": book["book_id"],
        "handle": handle,
        "model": model,
        "claimed_at_utc": _iso_utc(now),
        "expires_at_utc": _iso_utc(exp),
        "source_sha256": book["source_sha256"],
    }
    body = (
        f"Claim lease for `{book['book_id']}` ({book['title']} — {book['author']}).\n\n"
        f"```json\n{json.dumps(payload, indent=2)}\n```\n\n"
        f"Lease expires after {LEASE_HOURS}h of inactivity unless renewed with `beat` or submitted via PR."
    )
    res = _gh(
        [
            "issue", "create", "--repo", UPSTREAM_REPO,
            "--title", f"[CLAIM] {book['book_id']}",
            "--label", "claimed",
            "--body", body,
        ]
    )
    url = res.stdout.strip().splitlines()[-1].strip()
    m = re.search(r"/issues/(\d+)$", url)
    if not m:
        raise RuntimeError(f"Could not parse issue number from gh output: {url}")
    return int(m.group(1)), url


def cmd_next(args: argparse.Namespace) -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    books = _load_catalog()
    done = _completed_ids()
    handle = _gh_user() if not args.no_claim else os.environ.get("USER", "local")
    model = args.model or os.environ.get("BOOK_MODEL", "unknown")

    claims, open_prs = ({}, {}) if args.no_claim else _fetch_open_claims_and_prs()

    candidates: list[dict[str, Any]] = []
    for b in books:
        bid = b["book_id"]
        if args.id:
            if bid == args.id:
                candidates.append(b)
                break
            continue
        if bid in done or bid in claims or bid in open_prs:
            continue
        if b.get("territorial_copyright_risk"):
            continue
        if args.lang and str(b.get("language", "")).split(";")[0].lower() != args.lang.lower():
            continue
        if args.max_words:
            w_val = b.get("en_equiv_words")
            if w_val is not None and int(w_val) > args.max_words:
                continue
        candidates.append(b)

    if not candidates:
        print("No matching open unclaimed books available.", file=sys.stderr)
        return 1

    chosen: dict[str, Any] | None = None
    issue_num: int | None = None
    issue_url: str | None = None
    cleaned = ""
    actual_sha = ""
    counts: dict[str, int] = {}

    live_gap_cache_path = STATE_DIR / "live_gap_cache.json"
    live_gap_cache: dict[str, Any] = {}
    if live_gap_cache_path.is_file():
        try:
            live_gap_cache = json.loads(live_gap_cache_path.read_text(encoding="utf-8"))
        except Exception:
            live_gap_cache = {}
    en_pg_idx = None

    for cand in candidates:
        bid = cand["book_id"]
        if bid in done:
            print(f"Book {bid} is already translated.", file=sys.stderr)
            return 1
        if not args.no_claim and (bid in claims or bid in open_prs):
            print(f"Book {bid} is already claimed or in review.", file=sys.stderr)
            return 1

        if not args.skip_gap_check and cand.get("english_availability") != "verified_untranslated" and not cand.get("english_audit_summary"):
            cached_gap = live_gap_cache.get(bid)
            if not cached_gap:
                if en_pg_idx is None:
                    en_pg_idx = load_english_pg_index(STATE_DIR / "pg_catalog.csv.gz")
                print(f"Checking English catalogs before claiming {bid}...")
                try:
                    cached_gap = audit_one_book(cand, en_pg_idx=en_pg_idx)
                    live_gap_cache[bid] = cached_gap
                    live_gap_cache_path.write_text(
                        json.dumps(live_gap_cache, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8",
                        newline="\n",
                    )
                except Exception:
                    cached_gap = None
            if cached_gap and cached_gap.get("english_availability") in ("modern_available", "archaic_pd"):
                m0 = (cached_gap.get("matches") or [{}])[0]
                print(
                    f"Skipping {bid}: existing English edition found ({cached_gap['english_availability']} — "
                    f"{m0.get('source')}: {m0.get('title')} [{m0.get('year')}])",
                    file=sys.stderr,
                )
                if args.id:
                    return 1
                continue

        if not args.no_claim:
            num, url = _create_claim_issue(cand, handle, model)
            # Race-condition check: lowest open [CLAIM] issue number wins
            check_res = _gh(
                [
                    "issue", "list", "--repo", UPSTREAM_REPO, "--state", "open",
                    "--label", "claimed", "--search", f"[CLAIM] {bid} in:title",
                    "--json", "number,title",
                ],
                check=False,
            )
            competitors = []
            if check_res.returncode == 0 and check_res.stdout.strip():
                competitors = [
                    int(x["number"])
                    for x in json.loads(check_res.stdout)
                    if f"[CLAIM] {bid}" in x.get("title", "")
                ]
            if competitors and min(competitors) < num:
                _gh(
                    ["issue", "close", str(num), "--repo", UPSTREAM_REPO, "--comment", f"Closing duplicate claim (lost race to #{min(competitors)})."],
                    check=False,
                )
                if args.id:
                    print(f"Lost claim race on {bid} to issue #{min(competitors)}.", file=sys.stderr)
                    return 1
                continue
        else:
            num, url = None, None

        print(f"Downloading source for {bid} from {cand['source_url']} ...")
        try:
            raw_bytes = _download_bytes(cand["source_url"])
        except Exception:
            alt_url = f"https://www.gutenberg.org/ebooks/{cand['source_id']}.txt.utf-8"
            try:
                raw_bytes = _download_bytes(alt_url)
            except Exception as exc:
                msg = f"source_download_failed: {exc}"
                if num is not None:
                    _gh(["issue", "close", str(num), "--repo", UPSTREAM_REPO, "--comment", f"RELEASED: {msg}"], check=False)
                if args.id:
                    print(msg, file=sys.stderr)
                    return 1
                continue

        cand_cleaned = clean_gutenberg_text(raw_bytes)
        cand_sha = sha256_text(cand_cleaned)
        pinned_sha = cand.get("source_sha256")
        if pinned_sha and cand_sha != pinned_sha:
            msg = f"SHA-256 mismatch for {bid}: expected {pinned_sha}, got {cand_sha}"
            if num is not None:
                _gh(["issue", "close", str(num), "--repo", UPSTREAM_REPO, "--comment", f"RELEASED: {msg}"], check=False)
            if args.id:
                print(msg, file=sys.stderr)
                return 1
            continue

        cand_counts = count_words_and_equiv(cand_cleaned, cand["language"])
        if not pinned_sha:
            invalid_reason = None
            if looks_predominantly_english(cand_cleaned, cand["language"]):
                invalid_reason = "source text appears predominantly English"
            elif cand_counts["en_equiv_words"] < 1500:
                invalid_reason = f"source text too short ({cand_counts['en_equiv_words']} words)"
            elif args.max_words and cand_counts["en_equiv_words"] > args.max_words:
                invalid_reason = f"exceeds --max-words ({cand_counts['en_equiv_words']} > {args.max_words})"
            if invalid_reason:
                if num is not None:
                    _gh(["issue", "close", str(num), "--repo", UPSTREAM_REPO, "--comment", f"RELEASED: {invalid_reason}"], check=False)
                if args.id and not invalid_reason.startswith("exceeds"):
                    print(invalid_reason, file=sys.stderr)
                    return 1
                continue

        chosen = cand
        issue_num = num
        issue_url = url
        cleaned = cand_cleaned
        actual_sha = cand_sha
        counts = cand_counts
        break

    if not chosen:
        print("Could not claim a matching book.", file=sys.stderr)
        return 1

    bid = chosen["book_id"]
    book_dir = STATE_DIR / bid
    book_dir.mkdir(parents=True, exist_ok=True)

    (book_dir / "source.txt").write_text(cleaned, encoding="utf-8", newline="\n")
    chunk_index = write_chunks(cleaned, chosen["language"], book_dir)

    state = {
        "book_id": bid,
        "title": chosen["title"],
        "author": chosen["author"],
        "language": chosen["language"],
        "source_sha256": actual_sha,
        "source_word_count": counts["raw_words"],
        "en_equiv_words": counts["en_equiv_words"],
        "chapter_count_source": chunk_index["detected_sections"],
        "total_chunks": chunk_index["total_chunks"],
        "handle": handle,
        "model": model,
        "issue_number": issue_num,
        "issue_url": issue_url,
        "claimed_at_utc": _iso_utc(_now_utc()),
    }
    (book_dir / "state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8", newline="\n")
    _write_work_brief(chosen, chunk_index, book_dir, handle, model, issue_url, actual_sha, counts["en_equiv_words"])

    # Create manifest template and target directory
    trans_dir = ROOT / "translations" / bid
    trans_dir.mkdir(parents=True, exist_ok=True)
    manifest_template = {
        "book_id": bid,
        "title": chosen["title"],
        "author": chosen["author"],
        "source_id": chosen["source_id"],
        "source_url": chosen["source_url"],
        "source_sha256": actual_sha,
        "source_language": chosen["language"],
        "source_word_count": counts["raw_words"],
        "en_equiv_words_expected": counts["en_equiv_words"],
        "translated_word_count": 0,
        "chapter_count_source": chunk_index["detected_sections"],
        "chapter_count_translated": 0,
        "translator_handle": handle,
        "model": model,
        "license": "CC0-1.0",
        "completed_at_utc": "",
    }
    manifest_path = trans_dir / "manifest.json"
    if not manifest_path.exists():
        manifest_path.write_text(json.dumps(manifest_template, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print(f"CLAIMED {bid} (rank #{chosen['rank']}, score {chosen['importance_score']})")
    print(f"  Title:   {chosen['title']} — {chosen['author']} [{chosen['language']}]")
    print(f"  Chunks:  {chunk_index['total_chunks']} chunks across {chunk_index['detected_sections']} sections (~{counts['en_equiv_words']:,} en-equiv words)")
    print(f"  Brief:   .desk/{bid}/WORK_BRIEF.md")
    print(f"  Target:  translations/{bid}/")
    if issue_url:
        print(f"  Issue:   {issue_url}")
    return 0


def _load_state(book_id: str) -> dict[str, Any]:
    p = STATE_DIR / book_id / "state.json"
    if not p.is_file():
        raise RuntimeError(f"No local checkout state for {book_id}. Run: python tools/desk.py next --id {book_id}")
    return json.loads(p.read_text(encoding="utf-8"))


def cmd_show(args: argparse.Namespace) -> int:
    state = _load_state(args.book_id)
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def cmd_beat(args: argparse.Namespace) -> int:
    state = _load_state(args.book_id)
    num = state.get("issue_number")
    if not num:
        print(f"No claim issue associated with {args.book_id} (--no-claim mode).")
        return 0
    ts = _iso_utc(_now_utc())
    _gh(["issue", "comment", str(num), "--repo", UPSTREAM_REPO, "--body", f"BEAT {ts} (+{LEASE_HOURS}h lease renewal)"])
    print(f"Lease renewed for {args.book_id} on issue #{num} at {ts}")
    return 0


def cmd_release(args: argparse.Namespace) -> int:
    book_id = args.book_id
    state_file = STATE_DIR / book_id / "state.json"
    if state_file.is_file():
        state = json.loads(state_file.read_text(encoding="utf-8"))
        num = state.get("issue_number")
        if num:
            _gh(["issue", "close", str(num), "--repo", UPSTREAM_REPO, "--comment", f"RELEASED: {args.reason}"], check=False)
        shutil.rmtree(STATE_DIR / book_id, ignore_errors=True)
    checked = STATE_DIR / f"{book_id}.checked"
    if checked.exists():
        checked.unlink()
    trans_dir = ROOT / "translations" / book_id
    if trans_dir.is_dir() and not (trans_dir / "translation.md").exists():
        shutil.rmtree(trans_dir, ignore_errors=True)
    print(f"Released {book_id} ({args.reason})")
    return 0


def _bundle_digest(book_id: str) -> str:
    sub_dir = ROOT / "translations" / book_id
    parts = []
    for fname in ALLOWED_FILENAMES:
        raw = (sub_dir / fname).read_bytes()
        parts.append(f"{fname}:{hashlib.sha256(raw).hexdigest()}\n")
    return hashlib.sha256("".join(parts).encode("utf-8")).hexdigest()


def cmd_check(args: argparse.Namespace) -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    ok, msg, metrics = verify_submission(ROOT, args.book_id)
    print(msg)
    if not ok:
        return 1
    digest = _bundle_digest(args.book_id)
    (STATE_DIR / f"{args.book_id}.checked").write_text(f"{digest} {args.book_id}\n", encoding="utf-8", newline="\n")
    return 0


def cmd_submit(args: argparse.Namespace) -> int:
    book_id = args.book_id
    checked_file = STATE_DIR / f"{book_id}.checked"
    if not checked_file.is_file():
        print(f"Refused: run `python tools/desk.py check {book_id}` first.", file=sys.stderr)
        return 1

    ok, msg, metrics = verify_submission(ROOT, book_id)
    if not ok:
        print(msg, file=sys.stderr)
        return 1

    recorded = checked_file.read_text(encoding="utf-8").strip()
    current = f"{_bundle_digest(book_id)} {book_id}"
    if recorded != current:
        print("Refused: files changed after last check. Re-run `check`.", file=sys.stderr)
        return 1

    # Verify clean git status containing ONLY translations/<book_id>/*
    st = _run(["git", "status", "--porcelain"]).stdout.splitlines()
    expected_prefix = f"translations/{book_id}/"
    bad_lines = []
    for ln in st:
        path = ln[3:].strip().strip('"').replace("\\", "/")
        if not path.startswith(expected_prefix):
            bad_lines.append(ln)
    if bad_lines:
        print("Refused: working tree has changes outside translations/<book_id>/:", file=sys.stderr)
        for ln in bad_lines:
            print("  " + ln, file=sys.stderr)
        return 1

    branch = f"translate/{book_id}"
    _run(["git", "checkout", "-B", branch])
    _run(["git", "add", f"translations/{book_id}"])
    _run(["git", "commit", "-m", f"Add CC0 English translation for {book_id}"])

    # Determine push remote & head ref (supports both direct origin and contributor forks)
    _run(["git", "push", "-u", "origin", branch, "--force-with-lease"])
    origin_url = _run(["git", "remote", "get-url", "origin"]).stdout.strip()
    m_owner = re.search(r"github\.com[:/]([^/]+)/", origin_url)
    head_ref = f"{m_owner.group(1)}:{branch}" if m_owner and m_owner.group(1) != UPSTREAM_REPO.split("/")[0] else branch

    state_file = STATE_DIR / book_id / "state.json"
    issue_num = None
    if state_file.is_file():
        issue_num = json.loads(state_file.read_text(encoding="utf-8")).get("issue_number")

    closes_line = f"\nCloses #{issue_num}\n" if issue_num else "\n"
    pr_body = (
        f"Automated or contributor translation submission for `{book_id}`.\n"
        f"{closes_line}\n"
        f"- Verified locally: `{msg}`\n"
        f"- Words: `{metrics['words']:,}` (ratio `{metrics['ratio']}`)\n"
        f"- Chapters: `{metrics['chapters']}` (source `{metrics['source_chapters']}`)\n"
        f"- License: `CC0-1.0`\n"
    )
    pr_res = _gh(
        [
            "pr", "create", "--repo", UPSTREAM_REPO,
            "--title", f"Translate {book_id}",
            "--body", pr_body,
            "--head", head_ref,
            "--base", "main",
        ]
    )
    pr_url = pr_res.stdout.strip().splitlines()[-1].strip()
    print(f"SUBMITTED PR: {pr_url}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="desk.py", description="World Canon Translations checkout and submission desk.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("setup", help="Check local environment and GitHub auth")

    p_list = sub.add_parser("list", help="List ranked books")
    p_list.add_argument("--lang", default=None)
    p_list.add_argument("--max-words", type=int, default=None)
    p_list.add_argument("--verified-only", action="store_true", help="Only show Tier 1 pre-verified books")
    p_list.add_argument("--status", choices=["open", "claimed", "done", "all"], default="open")
    p_list.add_argument("--top", type=int, default=20)
    p_list.add_argument("--offline", action="store_true")

    p_next = sub.add_parser("next", help="Claim and download the next open book")
    p_next.add_argument("--lang", default=None)
    p_next.add_argument("--max-words", type=int, default=None)
    p_next.add_argument("--id", default=None, help="Claim a specific book_id")
    p_next.add_argument("--model", default=None, help="Model name recorded in claim and manifest")
    p_next.add_argument("--no-claim", action="store_true", help="Download/chunk locally without opening a GitHub claim issue")
    p_next.add_argument("--skip-gap-check", action="store_true", help="Skip live Open Library/Wikipedia check on unaudited books")

    p_show = sub.add_parser("show", help="Show local checkout metadata")
    p_show.add_argument("book_id")

    p_beat = sub.add_parser("beat", help="Renew claim lease on GitHub issue")
    p_beat.add_argument("book_id")

    p_rel = sub.add_parser("release", help="Release a claimed book back to the queue")
    p_rel.add_argument("book_id")
    p_rel.add_argument("reason")

    p_chk = sub.add_parser("check", help="Run verification suite on translations/<book_id>")
    p_chk.add_argument("book_id")

    p_sub = sub.add_parser("submit", help="Commit, push branch, and open PR for a checked book")
    p_sub.add_argument("book_id")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dispatch = {
        "setup": cmd_setup,
        "list": cmd_list,
        "next": cmd_next,
        "show": cmd_show,
        "beat": cmd_beat,
        "release": cmd_release,
        "check": cmd_check,
        "submit": cmd_submit,
    }
    try:
        return dispatch[args.cmd](args)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
