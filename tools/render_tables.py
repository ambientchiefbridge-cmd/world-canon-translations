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


def _esc_md(val: Any) -> str:
    s = str(val or "").replace("\n", " ").replace("|", "\\|").strip()
    return s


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


def render_catalog_md(
    books: list[dict[str, Any]],
    completed: dict[str, dict[str, Any]],
    claimed: dict[str, str],
    open_prs: dict[str, str],
) -> str:
    lang_counts: dict[str, int] = defaultdict(int)
    done_count = 0
    claimed_count = 0
    for b in books:
        lang_counts[str(b.get("language", "?")).split(";")[0]] += 1
        bid = b["book_id"]
        if bid in completed:
            done_count += 1
        elif bid in claimed or bid in open_prs:
            claimed_count += 1
    open_count = len(books) - done_count - claimed_count

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lang_summary = ", ".join(f"`{k}` ({v})" for k, v in sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0])))

    lines = [
        "# World Canon Translation Catalog",
        "",
        f"Updated: {now_utc} | Total works: **{len(books)}** | Open: **{open_count}** | Claimed/In Review: **{claimed_count}** | Completed: **{done_count}**",
        "",
        f"Languages ({len(lang_counts)}): {lang_summary}",
        "",
        "Scores combine six weighted factors (`0-100`): Translation Gap (`30%`), Cultural Significance (`25%`), Intellectual Value (`15%`), Language Diversity (`10%`), Text Quality (`10%`), and Tractability (`10%`). See [docs/RANKING_METHODOLOGY.md](docs/RANKING_METHODOLOGY.md).",
        "",
        "| Rank | Score | Status | Book ID | Title | Author | Lang | Est. Words | Gap | Source | Translation |",
        "|---:|---:|---|---|---|---|---|---:|---|---|---|",
    ]

    gap_labels = {
        "none_known": "Untranslated",
        "scarce_or_partial": "Scarce/Partial",
        "archaic_pd": "Archaic PD",
        "modern_available": "Modern exists",
    }

    for b in books:
        bid = b["book_id"]
        if bid in completed:
            status = "DONE"
            trans_cell = f"[translation.md](translations/{bid}/translation.md)"
        elif bid in open_prs:
            status = f"[IN REVIEW]({open_prs[bid]})"
            trans_cell = "-"
        elif bid in claimed:
            status = f"[CLAIMED]({claimed[bid]})"
            trans_cell = "-"
        else:
            status = "OPEN"
            trans_cell = "-"

        src_cell = f"[PG #{b['source_id']}]({b['source_page_url']})" if b.get("source_page_url") else str(b.get("source_id", ""))
        gap_str = gap_labels.get(str(b.get("english_availability", "")), str(b.get("english_availability", "")))
        title_short = _esc_md(b.get("title", ""))[:75]
        author_short = _esc_md(b.get("author", ""))[:40]
        lines.append(
            f"| {b['rank']} | {b['importance_score']:.2f} | {status} | `{bid}` | {title_short} | {author_short} | `{b['language']}` | {b['en_equiv_words']:,} | {gap_str} | {src_cell} | {trans_cell} |"
        )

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
