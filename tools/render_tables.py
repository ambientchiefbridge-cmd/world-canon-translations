#!/usr/bin/env python3
"""Render CATALOG.md and LEADERBOARD.md from catalog/books.json and completed translations."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

MAX_OPEN_ROWS_IN_MD = 250


def _esc_md(val: Any) -> str:
    return str(val or "").replace("\n", " ").replace("|", "\\|").strip()


def _fetch_live_claims(repo_slug: str | None) -> tuple[dict[str, str], dict[str, str]]:
    """Return (claimed_by_book, pr_by_book) via gh if available; empty dicts otherwise."""
    if not repo_slug:
        return {}, {}
    claimed: dict[str, str] = {}
    prs: dict[str, str] = {}
    try:
        out = subprocess.check_output(
            ["gh", "issue", "list", "--repo", repo_slug, "--state", "open", "--label", "claimed", "--limit", "200", "--json", "number,title,url"],
            text=True,
            encoding="utf-8",
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        for iss in json.loads(out):
            m = re.search(r"\[CLAIM\]\s+([a-z0-9-]+)", iss.get("title", ""))
            if m:
                claimed[m.group(1)] = iss.get("url", "")
    except Exception:
        pass
    try:
        out = subprocess.check_output(
            ["gh", "pr", "list", "--repo", repo_slug, "--state", "open", "--limit", "200", "--json", "number,url,files"],
            text=True,
            encoding="utf-8",
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        for pr in json.loads(out):
            for f in pr.get("files") or []:
                m = re.match(r"^translations/([a-z0-9-]+)/", f.get("path", ""))
                if m:
                    prs[m.group(1)] = pr.get("url", "")
    except Exception:
        pass
    return claimed, prs


def load_completed_manifests(repo_root: Path) -> dict[str, dict[str, Any]]:
    completed: dict[str, dict[str, Any]] = {}
    trans_dir = repo_root / "translations"
    if not trans_dir.is_dir():
        return completed
    for manifest_path in sorted(trans_dir.glob("*/manifest.json")):
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            book_id = manifest_path.parent.name
            if (manifest_path.parent / "translation.md").is_file():
                completed[book_id] = data
        except Exception:
            continue
    return completed


def _fmt_row(b: dict[str, Any], status: str, trans_cell: str) -> str:
    gap_labels = {
        "verified_untranslated": "Verified Untranslated",
        "none_known": "Unverified",
        "scarce_or_partial": "Scarce/Partial",
        "archaic_pd": "Archaic PD",
        "modern_available": "Modern exists",
    }
    bid = b["book_id"]
    src_cell = f"[PG #{b['source_id']}]({b['source_page_url']})" if b.get("source_page_url") else str(b.get("source_id", ""))
    gap_str = gap_labels.get(str(b.get("english_availability", "")), str(b.get("english_availability", "")))
    if b.get("territorial_copyright_risk"):
        gap_str = f"{gap_str} (US-only PD)"
    title_short = _esc_md(b.get("title", ""))[:72]
    author_short = _esc_md(b.get("author", ""))[:36]
    words_val = b.get("en_equiv_words")
    words_str = f"{int(words_val):,}" if words_val is not None else "tbd"
    return f"| {b['rank']} | {b['importance_score']:.2f} | {status} | `{bid}` | {title_short} | {author_short} | `{b['language']}` | {words_str} | {gap_str} | {src_cell} | {trans_cell} |"


def render_catalog_md(
    books: list[dict[str, Any]],
    completed: dict[str, dict[str, Any]],
    claimed: dict[str, str],
    open_prs: dict[str, str],
) -> str:
    lang_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "untranslated": 0, "scarce": 0, "done": 0})
    tier1_count = 0
    audited_count = 0
    verified_untrans_count = 0
    downgraded_count = 0
    done_rows: list[tuple[dict[str, Any], str, str]] = []
    active_rows: list[tuple[dict[str, Any], str, str]] = []
    open_rows: list[tuple[dict[str, Any], str, str]] = []

    for b in books:
        lang = str(b.get("language", "?")).split(";")[0]
        lang_stats[lang]["total"] += 1
        avail = str(b.get("english_availability", ""))
        if avail in ("verified_untranslated", "none_known"):
            lang_stats[lang]["untranslated"] += 1
        elif avail == "scarce_or_partial":
            lang_stats[lang]["scarce"] += 1
        if b.get("english_audit_summary"):
            audited_count += 1
            if avail == "verified_untranslated":
                verified_untrans_count += 1
            elif avail in ("modern_available", "archaic_pd", "scarce_or_partial"):
                downgraded_count += 1
        if b.get("source_sha256"):
            tier1_count += 1

        bid = b["book_id"]
        if bid in completed:
            lang_stats[lang]["done"] += 1
            done_rows.append((b, "DONE", f"[translation.md](translations/{bid}/translation.md)"))
        elif bid in open_prs:
            active_rows.append((b, f"[IN REVIEW]({open_prs[bid]})", "-"))
        elif bid in claimed:
            active_rows.append((b, f"[CLAIMED]({claimed[bid]})", "-"))
        else:
            open_rows.append((b, "OPEN", "-"))

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# World Canon Translation Catalog",
        "",
        f"Updated: {now_utc} | Total works: **{len(books):,}** ({tier1_count:,} pre-verified Tier-1, {len(books) - tier1_count:,} lazy-verified backlog) | Audited vs English catalogs: **{audited_count:,}** (**{verified_untrans_count:,}** verified untranslated, **{downgraded_count:,}** with English editions found) | Languages: **{len(lang_stats)}** | Open: **{len(open_rows):,}** | Claimed/In Review: **{len(active_rows)}** | Completed: **{len(done_rows)}**",
        "",
        "Scores combine six weighted factors (`0-100`): Translation Gap (`30%`), Cultural Significance (`25%`), Intellectual Value (`15%`), Language Diversity (`10%`), Text Quality (`10%`), and Tractability (`10%`). See [docs/RANKING_METHODOLOGY.md](docs/RANKING_METHODOLOGY.md).",
        "",
        "The complete ranked index lives in [catalog/books.json](catalog/books.json). Browse any language or length filter locally with:",
        "",
        "```bash",
        "python tools/desk.py list --top 50",
        "python tools/desk.py list --lang hu --top 50",
        "python tools/desk.py list --verified-only --top 50",
        "```",
        "",
        "## Language Breakdown",
        "",
        "| Language | Total Works | Open Untranslated / Unverified | Scarce/Partial | Completed |",
        "|---|---:|---:|---:|---:|",
    ]

    for lang, st in sorted(lang_stats.items(), key=lambda kv: (-kv[1]["total"], kv[0])):
        lines.append(f"| `{lang}` | {st['total']:,} | {st['untranslated']:,} | {st['scarce']:,} | {st['done']:,} |")

    if done_rows or active_rows:
        lines.extend(
            [
                "",
                "## Completed & Active Works",
                "",
                "| Rank | Score | Status | Book ID | Title | Author | Lang | Est. Words | Gap | Source | Translation |",
                "|---:|---:|---|---|---|---|---|---:|---|---|---|",
            ]
        )
        for b, st, tc in active_rows + done_rows:
            lines.append(_fmt_row(b, st, tc))

    shown_open = open_rows[:MAX_OPEN_ROWS_IN_MD]
    lines.extend(
        [
            "",
            f"## Top {len(shown_open)} Ranked Open Works (of {len(open_rows):,} open)",
            "",
            "| Rank | Score | Status | Book ID | Title | Author | Lang | Est. Words | Gap | Source | Translation |",
            "|---:|---:|---|---|---|---|---|---:|---|---|---|",
        ]
    )
    for b, st, tc in shown_open:
        lines.append(_fmt_row(b, st, tc))

    lines.append("")
    return "\n".join(lines)


def render_leaderboard_md(completed: dict[str, dict[str, Any]]) -> str:
    by_handle: dict[str, dict[str, int]] = defaultdict(lambda: {"books": 0, "words": 0})
    by_model: dict[str, dict[str, int]] = defaultdict(lambda: {"books": 0, "words": 0})

    rows = []
    for bid, m in sorted(completed.items()):
        handle = str(m.get("translator_handle") or "unknown")
        model = str(m.get("model") or "unknown")
        words = int(m.get("translated_word_count") or 0)
        by_handle[handle]["books"] += 1
        by_handle[handle]["words"] += words
        by_model[model]["books"] += 1
        by_model[model]["words"] += words
        rows.append((str(m.get("completed_at_utc") or ""), bid, handle, model, words))

    lines = [
        "# Translation Leaderboard",
        "",
        f"Total completed books: **{len(completed)}** | Total English words published (CC0-1.0): **{sum(r[4] for r in rows):,}**",
        "",
        "## Contributors",
        "",
        "| Handle | Books | Words Translated |",
        "|---|---:|---:|",
    ]
    if by_handle:
        for handle, stats in sorted(by_handle.items(), key=lambda kv: (-kv[1]["books"], -kv[1]["words"], kv[0])):
            lines.append(f"| `{_esc_md(handle)}` | {stats['books']} | {stats['words']:,} |")
    else:
        lines.append("| _No translations merged yet_ | 0 | 0 |")

    lines.extend(["", "## Models", "", "| Model | Books | Words Translated |", "|---|---:|---:|"])
    if by_model:
        for model, stats in sorted(by_model.items(), key=lambda kv: (-kv[1]["books"], -kv[1]["words"], kv[0])):
            lines.append(f"| `{_esc_md(model)}` | {stats['books']} | {stats['words']:,} |")
    else:
        lines.append("| _None yet_ | 0 | 0 |")

    lines.extend(["", "## Completed Works", "", "| Completed (UTC) | Book ID | Contributor | Model | Words | Edition |", "|---|---|---|---|---:|---|"])
    if rows:
        for ts, bid, handle, model, words in sorted(rows, reverse=True):
            lines.append(f"| {_esc_md(ts)} | `{bid}` | `{_esc_md(handle)}` | `{_esc_md(model)}` | {words:,} | [Read](translations/{bid}/translation.md) |")
    else:
        lines.append("| - | - | - | - | 0 | - |")

    lines.append("")
    return "\n".join(lines)


def render_all(repo_root: Path, repo_slug: str | None = None, live_github: bool = False) -> None:
    catalog_path = repo_root / "catalog" / "books.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    books = catalog.get("books", [])
    completed = load_completed_manifests(repo_root)
    claimed, open_prs = _fetch_live_claims(repo_slug) if live_github else ({}, {})

    (repo_root / "CATALOG.md").write_text(
        render_catalog_md(books, completed, claimed, open_prs),
        encoding="utf-8",
        newline="\n",
    )
    (repo_root / "LEADERBOARD.md").write_text(
        render_leaderboard_md(completed),
        encoding="utf-8",
        newline="\n",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render CATALOG.md and LEADERBOARD.md.")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--repo", default="ambientchiefbridge-cmd/world-canon-translations")
    parser.add_argument("--live", action="store_true", help="Query GitHub for open claims and PRs")
    args = parser.parse_args(argv)
    render_all(args.repo_root, repo_slug=args.repo, live_github=args.live)
    print("Rendered CATALOG.md and LEADERBOARD.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
