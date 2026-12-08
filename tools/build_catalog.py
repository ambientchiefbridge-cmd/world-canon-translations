#!/usr/bin/env python3
"""Build catalog/books.json and render CATALOG.md from curated seeds + Project Gutenberg."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import sys
import time
import urllib.parse
import urllib.request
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
    detect_chapters,
    looks_predominantly_english,
    sha256_text,
)
from render_tables import render_all  # noqa: E402
from scoring import rank_books  # noqa: E402

PG_CATALOG_URL = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv.gz"
USER_AGENT = "world-canon-translations/1.0 (https://github.com/ambientchiefbridge-cmd/world-canon-translations)"

BAD_PATTERNS = (
    "dictionary", "lexicon", "encycloped", "catalog", "catalogue", "grammar",
    "phrasebook", "vocabulary", "bibliograph", "almanac", "periodical", "magazine",
    "journal of ", "index to ", "bible", "new testament", "old testament",
    "catechism", "hymnal", "psalm", "stories from ", "termini medici",
    "selections and adaptations", "being selections", "volume 0", "-- readers",
    "school reader", "primer", "spelling book", "syllabary",
)

EXCLUDED_LANGS = {"", "en", "enm", "ang", "sco"}
_TITLE_STOP = {"the", "and", "of", "to", "in", "a", "an", "de", "la", "le", "les", "des", "der", "die", "das", "und", "el", "los", "las", "del", "il", "lo", "gli", "et", "vol", "tome", "teil", "band", "part", "book"}


def _title_tokens(title: str) -> set[str]:
    return {t for t in re.findall(r"[a-z]{3,}", title.lower()) if t not in _TITLE_STOP}


def _infer_genre(locc: str, subjects: str) -> str:
    locc_u = (locc or "").strip().upper()
    subj_l = (subjects or "").lower()
    if "philosoph" in subj_l or locc_u.startswith(("B", "BC", "BD", "BH", "BJ")):
        return "philosophy"
    if "science" in subj_l or "medicine" in subj_l or "chem" in subj_l or "physic" in subj_l or "math" in subj_l or "botan" in subj_l or locc_u.startswith(("Q", "R", "S", "T")):
        return "science"
    if "folklore" in subj_l or "legend" in subj_l or "myth" in subj_l or "fairy tales" in subj_l or locc_u.startswith("GR"):
        return "folklore_myth"
    if "travel" in subj_l or "description and travel" in subj_l or "voyages" in subj_l or locc_u.startswith("G"):
        return "travel_exploration"
    if "drama" in subj_l or "comedy" in subj_l or "traged" in subj_l or "plays" in subj_l:
        return "drama"
    if "poetry" in subj_l or "poems" in subj_l:
        return "poetry_prose_poem"
    if "letter" in subj_l or "correspondence" in subj_l or "diaries" in subj_l or "memoir" in subj_l or "autobiograph" in subj_l:
        return "memoir_letters"
    if "history" in subj_l or "biography" in subj_l or locc_u.startswith(("C", "D", "E", "F")):
        return "history"
    if "politic" in subj_l or "econom" in subj_l or "social" in subj_l or "law" in subj_l or locc_u.startswith(("H", "J", "K", "L")):
        return "social_thought"
    if "essay" in subj_l or "criticism" in subj_l:
        return "essays_criticism"
    return "literary_fiction"


def _slugify(text: str, max_len: int = 34, fallback: str = "") -> str:
    ascii_ish = text.lower()
    replacements = {
        "á": "a", "à": "a", "â": "a", "ä": "a", "ã": "a", "å": "a",
        "é": "e", "è": "e", "ê": "e", "ë": "e", "ě": "e",
        "í": "i", "ì": "i", "î": "i", "ï": "i",
        "ó": "o", "ò": "o", "ô": "o", "ö": "o", "õ": "o", "ő": "o", "ø": "o",
        "ú": "u", "ù": "u", "û": "u", "ü": "u", "ű": "u",
        "ñ": "n", "ç": "c", "ł": "l", "ś": "s", "ź": "z", "ż": "z", "ć": "c", "ń": "n",
        "ß": "ss", "æ": "ae", "œ": "oe",
        # Greek
        "α": "a", "ά": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "έ": "e",
        "ζ": "z", "η": "i", "ή": "i", "θ": "th", "ι": "i", "ί": "i", "ϊ": "i",
        "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "ό": "o",
        "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "ύ": "y",
        "φ": "f", "χ": "ch", "ψ": "ps", "ω": "o", "ώ": "o",
        # Cyrillic
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
        "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
        "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
        "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
        "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    }
    for k, v in replacements.items():
        ascii_ish = ascii_ish.replace(k, v)
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_ish).strip("-")
    if not slug or slug.isdigit():
        slug = _slugify(fallback, max_len=max_len, fallback="work") if fallback and fallback != "work" else "work"
    return slug[:max_len].strip("-") or "work"


def _fetch_bytes(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _download_pg_catalog(cache_path: Path) -> dict[int, dict[str, str]]:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if not cache_path.is_file():
        print(f"Downloading {PG_CATALOG_URL} ...")
        cache_path.write_bytes(_fetch_bytes(PG_CATALOG_URL, timeout=60))
    by_id: dict[int, dict[str, str]] = {}
    with gzip.open(cache_path, "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("Type") != "Text":
                continue
            try:
                tid = int(row["Text#"])
            except ValueError:
                continue
            by_id[tid] = row
    return by_id


def _clean_author_name(pg_authors: str, lang: str = "") -> str:
    first = pg_authors.split(";")[0].strip()
    # Remove trailing life years like ", 1879-1942" and "[Editor]"
    first = re.sub(r"\[[^\]]+\]", "", first).strip()
    first = re.sub(r",\s*\d{3,4}\??-\d{0,4}\??.*$", "", first).strip()
    first = re.sub(r",\s*active .*?$", "", first).strip()
    first = re.sub(r",\s*jin shi .*?$", "", first).strip()
    if "," in first:
        parts = [p.strip() for p in first.split(",", 1)]
        if lang in ("zh", "ja"):
            return f"{parts[0]} {parts[1]}".strip()
        if parts[1] and len(parts[1]) < 40:
            return f"{parts[1]} {parts[0]}".strip()
    return first or "Unknown"


def _lookup_wikidata_sitelinks(author_names: list[str], cache_path: Path) -> dict[str, int]:
    """Best-effort concurrent Wikidata sitelinks lookup per author with incremental disk cache."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    cached: dict[str, int] = {}
    if cache_path.is_file():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            cached = {}

    missing = [a for a in sorted(set(author_names)) if a and a != "Unknown" and a not in cached]
    if not missing:
        return cached

    print(f"Looking up Wikidata sitelinks for {len(missing)} authors...", flush=True)

    def _one(name: str) -> tuple[str, int]:
        try:
            url = (
                "https://www.wikidata.org/w/api.php?action=wbsearchentities"
                f"&search={urllib.parse.quote(name)}&language=en&format=json&limit=1"
            )
            data = json.loads(_fetch_bytes(url, timeout=6).decode("utf-8"))
            hits = data.get("search") or []
            if hits:
                qid = hits[0]["id"]
                ent_url = f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={qid}&props=sitelinks&format=json"
                ent = json.loads(_fetch_bytes(ent_url, timeout=6).decode("utf-8"))
                sitelinks = ent.get("entities", {}).get(qid, {}).get("sitelinks", {})
                return name, len(sitelinks)
        except Exception:
            pass
        return name, 0

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_one, n) for n in missing]
        for done_cnt, fut in enumerate(as_completed(futs), start=1):
            name, cnt = fut.result()
            cached[name] = cnt
            if done_cnt % 25 == 0 or done_cnt == len(missing):
                print(f"  Wikidata: {done_cnt}/{len(missing)}", flush=True)

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cached, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return cached


def _compute_text_quality(text: str, en_equiv: int) -> float:
    if not text or en_equiv < 500:
        return 20.0
    score = 96.0
    repl_count = text.count("\ufffd")
    if repl_count > 0:
        score -= min(45.0, repl_count * 1.5)
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if lines:
        short_weird = sum(1 for ln in lines if len(ln.strip()) <= 2)
        if (short_weird / len(lines)) > 0.15:
            score -= 18.0
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paras) < 10:
        score -= 15.0
    return round(max(10.0, min(100.0, score)), 2)


def _build_english_index(pg_rows: dict[int, dict[str, str]]) -> tuple[set[str], dict[str, list[set[str]]], dict[str, int]]:
    """Build English author/title lookup and per-author total work counts across PG."""
    en_surnames: set[str] = set()
    en_titles_by_surname: dict[str, list[set[str]]] = {}
    author_work_counts: dict[str, int] = {}

    for r in pg_rows.values():
        authors = r.get("Authors", "").strip()
        if not authors:
            continue
        primary_sn = authors.split(";")[0].split(",")[0].strip().lower()
        if primary_sn:
            author_work_counts[primary_sn] = author_work_counts.get(primary_sn, 0) + 1
        if r["Language"].split(";")[0].strip().lower() == "en":
            toks = _title_tokens(r["Title"])
            for a in authors.split(";"):
                sn = a.split(",")[0].strip().lower()
                if len(sn) > 2:
                    en_surnames.add(sn)
                    if toks:
                        en_titles_by_surname.setdefault(sn, []).append(toks)
    return en_surnames, en_titles_by_surname, author_work_counts


def _discover_all_backlog_candidates(
    pg_rows: dict[int, dict[str, str]],
    existing_ids: set[int],
    en_surnames: set[str],
    en_titles_by_surname: dict[str, list[set[str]]],
) -> list[dict[str, Any]]:
    """Collect all clean, native-author non-English PG works as Tier 2 backlog entries."""
    extras: list[dict[str, Any]] = []
    for tid in sorted(pg_rows):
        if tid in existing_ids:
            continue
        r = pg_rows[tid]
        if ";" in r["Language"]:
            continue
        lang = r["Language"].strip().lower()
        if lang in EXCLUDED_LANGS:
            continue
        authors = r["Authors"].strip()
        if not authors or "[translator]" in authors.lower() or "anonymous" in authors.lower() or "various" in authors.lower():
            continue
        blob = (r["Title"] + " " + r["Subjects"] + " " + authors).lower()
        if any(bad in blob for bad in BAD_PATTERNS):
            continue

        sn = authors.split(";")[0].split(",")[0].strip().lower()
        title_toks = _title_tokens(r["Title"])
        if sn not in en_surnames:
            avail = "none_known"
            note = "Native-language Project Gutenberg work; author has no English PG entry."
        else:
            en_title_sets = en_titles_by_surname.get(sn, [])
            overlap = any(len(title_toks & ets) >= 2 for ets in en_title_sets) if len(title_toks) >= 2 else False
            if overlap:
                avail = "archaic_pd"
                note = "Likely matches an older public-domain English translation in Project Gutenberg."
            else:
                avail = "scarce_or_partial"
                note = "Author appears in English PG catalog; this title has no direct English PG title match."

        extras.append(
            {
                "pg_id": tid,
                "english_availability": avail,
                "genre": _infer_genre(r.get("LoCC", ""), r.get("Subjects", "")),
                "canonical_tier": 1 if (r.get("Bookshelves", "").strip() or len(r.get("Subjects", "")) >= 40) else 0,
                "availability_note": note,
            }
        )
    return extras


def build_catalog(limit_extra: bool = True, skip_wikidata: bool = False) -> dict[str, Any]:
    desk_dir = ROOT / ".desk"
    pg_rows = _download_pg_catalog(desk_dir / "pg_catalog.csv.gz")
    en_surnames, en_titles_by_surname, author_work_counts = _build_english_index(pg_rows)

    seeds_data = json.loads((ROOT / "catalog" / "curated_seeds.json").read_text(encoding="utf-8"))
    seed_list = list(seeds_data["seeds"])
    seed_ids = {int(s["pg_id"]) for s in seed_list}

    # Include any already-cached PG texts in .desk/pg_texts as Tier 1 verified seeds
    txt_cache_dir = desk_dir / "pg_texts"
    txt_cache_dir.mkdir(parents=True, exist_ok=True)
    cached_ids = set()
    for p in txt_cache_dir.glob("pg*.txt"):
        m = re.match(r"pg(\d+)\.txt$", p.name)
        if m:
            cached_ids.add(int(m.group(1)))

    # Filter seeds present in PG catalog
    valid_seeds = [s for s in seed_list if int(s["pg_id"]) in pg_rows]
    backlog_list = (
        _discover_all_backlog_candidates(pg_rows, set(seed_ids), en_surnames, en_titles_by_surname)
        if limit_extra
        else []
    )
    # Promote cached backlog items into verified Tier 1 pass
    tier1_items = list(valid_seeds)
    tier2_items: list[dict[str, Any]] = []
    for item in backlog_list:
        if int(item["pg_id"]) in cached_ids:
            tier1_items.append(item)
        else:
            tier2_items.append(item)

    author_names = [
        _clean_author_name(pg_rows[int(s["pg_id"])]["Authors"], pg_rows[int(s["pg_id"])]["Language"].split(";")[0].strip().lower())
        for s in tier1_items
    ]
    sitelinks_by_author = (
        {} if skip_wikidata else _lookup_wikidata_sitelinks(author_names, desk_dir / "wikidata_cache.json")
    )

    books: list[dict[str, Any]] = []

    # Pre-fetch missing Gutenberg texts concurrently for Tier 1 curated/cached entries only
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def _download_one(tid: int) -> tuple[int, str, bytes | None]:
        txt_file = txt_cache_dir / f"pg{tid}.txt"
        source_url = f"https://www.gutenberg.org/cache/epub/{tid}/pg{tid}.txt"
        if txt_file.is_file():
            return tid, source_url, txt_file.read_bytes()
        try:
            raw = _fetch_bytes(source_url, timeout=15)
            txt_file.write_bytes(raw)
            return tid, source_url, raw
        except Exception:
            alt_url = f"https://www.gutenberg.org/ebooks/{tid}.txt.utf-8"
            try:
                raw = _fetch_bytes(alt_url, timeout=15)
                txt_file.write_bytes(raw)
                return tid, alt_url, raw
            except Exception:
                return tid, source_url, None

    print(f"Fetching/verifying {len(tier1_items)} Tier-1 Gutenberg texts...", flush=True)
    fetched: dict[int, tuple[str, bytes | None]] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_download_one, int(s["pg_id"])) for s in tier1_items]
        for done_cnt, fut in enumerate(as_completed(futs), start=1):
            tid, s_url, raw_data = fut.result()
            fetched[tid] = (s_url, raw_data)
            if done_cnt % 25 == 0 or done_cnt == len(tier1_items):
                print(f"  Gutenberg texts: {done_cnt}/{len(tier1_items)}", flush=True)

    for idx, s in enumerate(tier1_items, start=1):
        tid = int(s["pg_id"])
        row = pg_rows[tid]
        lang = row["Language"].split(";")[0].strip().lower()
        title = re.sub(r"\s+", " ", row["Title"]).strip()
        author = _clean_author_name(row["Authors"], lang)
        primary_sn = row["Authors"].split(";")[0].split(",")[0].strip().lower()
        source_url, raw = fetched.get(tid, (f"https://www.gutenberg.org/cache/epub/{tid}/pg{tid}.txt", None))
        if raw is None:
            print(f"[{idx}/{len(tier1_items)}] SKIP pg-{tid} (download failed)", flush=True)
            continue

        cleaned = clean_gutenberg_text(raw)
        if looks_predominantly_english(cleaned, lang):
            print(f"[{idx}/{len(tier1_items)}] SKIP pg-{tid} ({title[:35]}): predominantly English text", flush=True)
            continue
        counts = count_words_and_equiv(cleaned, lang)
        if counts["en_equiv_words"] < 2500:
            print(f"[{idx}/{len(tier1_items)}] SKIP pg-{tid} ({title[:35]}): too short ({counts['en_equiv_words']} words)")
            continue

        quality = _compute_text_quality(cleaned, counts["en_equiv_words"])
        if quality < 55.0:
            print(f"[{idx}/{len(tier1_items)}] SKIP pg-{tid} ({title[:35]}): low text quality ({quality})")
            continue

        chunks = detect_chapters(cleaned, lang)
        sections = len({int(c["section_index"]) for c in chunks})
        sha = sha256_text(cleaned)
        slug = _slugify(title, fallback=f"{author}-{lang}")
        book_id = f"pg-{tid}-{slug}"
        subjects = [x.strip() for x in row.get("Subjects", "").split(";") if x.strip()]
        bookshelves = [x.strip() for x in row.get("Bookshelves", "").split(";") if x.strip()]

        books.append(
            {
                "book_id": book_id,
                "source": "project_gutenberg",
                "source_id": tid,
                "source_verified": True,
                "source_page_url": f"https://www.gutenberg.org/ebooks/{tid}",
                "source_url": source_url,
                "source_sha256": sha,
                "title": title,
                "author": author,
                "language": lang,
                "issued": row.get("Issued", ""),
                "genre": s["genre"],
                "canonical_tier": int(s.get("canonical_tier", 1)),
                "english_availability": s["english_availability"],
                "availability_note": s.get("availability_note", ""),
                "author_death_year": s.get("author_death_year"),
                "territorial_copyright_risk": bool(s.get("territorial_copyright_risk", False)),
                "raw_word_count": counts["raw_words"],
                "en_equiv_words": counts["en_equiv_words"],
                "chapter_count": sections,
                "chunk_count": len(chunks),
                "text_quality_score": quality,
                "author_sitelinks": int(sitelinks_by_author.get(author, 0)),
                "author_pg_works": int(author_work_counts.get(primary_sn, 1)),
                "work_sitelinks": 0,
                "subjects": subjects[:4],
                "bookshelves": bookshelves[:4],
            }
        )

    print(f"Verified {len(books)} Tier-1 works. Indexing {len(tier2_items)} Tier-2 backlog works...", flush=True)
    for s in tier2_items:
        tid = int(s["pg_id"])
        row = pg_rows[tid]
        lang = row["Language"].split(";")[0].strip().lower()
        title = re.sub(r"\s+", " ", row["Title"]).strip()
        author = _clean_author_name(row["Authors"], lang)
        primary_sn = row["Authors"].split(";")[0].split(",")[0].strip().lower()
        slug = _slugify(title, fallback=f"{author}-{lang}")
        book_id = f"pg-{tid}-{slug}"
        subjects = [x.strip() for x in row.get("Subjects", "").split(";") if x.strip()]
        bookshelves = [x.strip() for x in row.get("Bookshelves", "").split(";") if x.strip()]

        books.append(
            {
                "book_id": book_id,
                "source": "project_gutenberg",
                "source_id": tid,
                "source_verified": False,
                "source_page_url": f"https://www.gutenberg.org/ebooks/{tid}",
                "source_url": f"https://www.gutenberg.org/cache/epub/{tid}/pg{tid}.txt",
                "source_sha256": None,
                "title": title,
                "author": author,
                "language": lang,
                "issued": row.get("Issued", ""),
                "genre": s["genre"],
                "canonical_tier": int(s.get("canonical_tier", 0)),
                "english_availability": s["english_availability"],
                "availability_note": s.get("availability_note", ""),
                "author_death_year": s.get("author_death_year"),
                "territorial_copyright_risk": bool(s.get("territorial_copyright_risk", False)),
                "raw_word_count": None,
                "en_equiv_words": None,
                "chapter_count": None,
                "chunk_count": None,
                "text_quality_score": None,
                "author_sitelinks": int(sitelinks_by_author.get(author, 0)),
                "author_pg_works": int(author_work_counts.get(primary_sn, 1)),
                "work_sitelinks": 0,
                "subjects": subjects[:3],
                "bookshelves": bookshelves[:3],
            }
        )

    audit_path = ROOT / "catalog" / "english_audit.json"
    if audit_path.is_file():
        audits = json.loads(audit_path.read_text(encoding="utf-8")).get("audits", {})
        for b in books:
            a = audits.get(b["book_id"])
            if not a:
                continue
            if a.get("author_death_year") is not None:
                b["author_death_year"] = a["author_death_year"]
            if "territorial_copyright_risk" in a:
                b["territorial_copyright_risk"] = bool(a["territorial_copyright_risk"]) or bool(b.get("territorial_copyright_risk"))
            st = a.get("english_availability")
            matches = a.get("matches") or []
            if st in ("modern_available", "archaic_pd", "scarce_or_partial"):
                b["english_availability"] = st
                if matches:
                    m0 = matches[0]
                    b["availability_note"] = f"Audit found English edition ({m0.get('source')}: {m0.get('title')} [{m0.get('year')}])."
            elif st == "verified_untranslated" and b.get("english_availability") == "none_known":
                b["english_availability"] = "verified_untranslated"
                b["availability_note"] = "Checked Open Library, English Wikipedia, English Wikisource, and English PG: no English translation found."
            summary: dict[str, Any] = {
                "audited_at_utc": a.get("audited_at_utc"),
                "status": st,
                "matches_count": len(matches),
            }
            if matches:
                m0 = matches[0]
                summary["first_match"] = f"{m0.get('source')}: {m0.get('title')} ({m0.get('year')})"
            b["english_audit_summary"] = summary

    ranked = rank_books(books)
    verified_cnt = sum(1 for b in ranked if b.get("source_verified"))
    header = {
        "schema_version": 2,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_books": len(ranked),
        "verified_tier1_books": verified_cnt,
    }
    out_lines = [
        "{",
        f'  "schema_version": {header["schema_version"]},',
        f'  "generated_at_utc": {json.dumps(header["generated_at_utc"])},',
        f'  "total_books": {header["total_books"]},',
        f'  "verified_tier1_books": {header["verified_tier1_books"]},',
        '  "books": [',
    ]
    for i, b in enumerate(ranked):
        comma = "," if i < len(ranked) - 1 else ""
        out_lines.append("    " + json.dumps(b, ensure_ascii=False) + comma)
    out_lines.extend(["  ]", "}", ""])
    (ROOT / "catalog" / "books.json").write_text("\n".join(out_lines), encoding="utf-8", newline="\n")
    render_all(ROOT, live_github=False)
    return {**header, "books": ranked}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build ranked public-domain book catalog.")
    parser.add_argument("--no-extra", action="store_true", help="Only process curated_seeds.json")
    parser.add_argument("--skip-wikidata", action="store_true", help="Skip Wikidata sitelinks API enrichment")
    args = parser.parse_args(argv)
    payload = build_catalog(limit_extra=not args.no_extra, skip_wikidata=args.skip_wikidata)
    print(f"Built catalog/books.json with {payload['total_books']} verified books.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
