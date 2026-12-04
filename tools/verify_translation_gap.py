#!/usr/bin/env python3
"""Multi-source bibliographic verifier checking whether foreign books already have English translations."""

from __future__ import annotations

import argparse
import csv
import difflib
import gzip
import json
import re
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "world-canon-translations/1.0 (https://github.com/ambientchiefbridge-cmd/world-canon-translations)"

FOREIGN_PUBLISHERS = (
    "rowohlt", "espasa", "gallimard", "otava", "wsoy", "sks", "suomalaisen kirjallisuuden",
    "reclam", "insel", "suhrkamp", "mondadori", "einaudi", "cátedra", "catedra",
    "alianza", "athenaeum", "helikon", "flammarion", "hachette", "garnier", "fayard",
    "calmann", "livraria", "porto editora", "companhia", "zanichelli", "laterza",
    "bompiani", "rizzoli", "feltrinelli", "fischer", "beck", "dtv", "ullstein",
    "gyldendal", "bonnier", "norstedt", "querido", "meulenhoff", "bertrand", "planeta",
    "destin", "szépirodalmi", "szepirodalmi", "magvető", "magveto", "európa", "europa",
    "editorial", "ediciones", "éditions", "editions", "verlag", "uitgeverij", "forlag",
    "förlag", "kustannus", "kiadó", "kiado", "casa editrice", "imprimerie", "librairie",
    "bouret", "ollendorff",
)

POD_AND_REPRINT_PUBLISHERS = (
    "createspace", "independently published", "wentworth", "palala", "arkose",
    "forgotten books", "bibliobazaar", "bibliolife", "hardpress", "nabu press",
    "kessinger", "books llc", "general books", "alpha editions", "scholar's choice",
    "legare street", "hansebooks", "tredition", "bod - books on demand", "outlook",
    "perfect library", "dodo press", "nuvision", "read books", "aeterna",
)

FOREIGN_EDITION_TAGS = (
    "spanish edition", "french edition", "german edition", "italian edition",
    "portuguese edition", "finnish edition", "hungarian edition", "dutch edition",
    "catalan edition", "polish edition", "swedish edition", "danish edition",
    "latin edition", "greek edition", "russian edition", "chinese edition",
    "japanese edition", "edicion en espanol", "edición en español",
)

TEXTBOOK_MARKERS = (
    "edited with notes", "notes and vocabulary", "for schools", "school edition",
    "college edition", "with vocabulary", "textbook", "graded reader", "abridged for",
    "with introduction and notes", "with grammatical", "school text",
)

_STOP = {
    "the", "and", "of", "to", "in", "a", "an", "de", "la", "le", "les", "des",
    "der", "die", "das", "und", "el", "los", "las", "del", "il", "lo", "gli",
    "et", "vol", "tome", "teil", "band", "part", "book", "tomo", "kotet", "osa",
    "obras", "completas", "sarja", "novel", "roman", "romans", "regeny", "romaan",
}

_WP_POS_RE = re.compile(
    r"(?:translated into english|english translation(?:\s+by|\s+was published|\s+appeared|\s+in\s+\d{4})?|"
    r"published in english(?:\s+as)?|rendered into english|english edition(?:\s+in|\s+appeared)?)",
    re.IGNORECASE,
)
_WP_NEG_RE = re.compile(
    r"(?:never\s+(?:been\s+)?translated into english|not\s+(?:been\s+)?translated into english|"
    r"no\s+english\s+translation|remains\s+untranslated|untranslated into english)",
    re.IGNORECASE,
)


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _norm_tokens(s: str) -> set[str]:
    cleaned = _strip_accents(s).lower()
    return {t for t in re.findall(r"[a-z0-9]{2,}", cleaned) if t not in _STOP and not t.isdigit()}


def _clean_search_title(title: str) -> str:
    t = re.sub(r"\s*\([^)]*\)", "", title).strip()
    t = re.sub(r"\b(?:Obras Completas|Vol\.?|Tomo|Tome|Teil|Band|Sarja|kötet|kotet)\b.*$", "", t, flags=re.IGNORECASE).strip(" ,;:-")
    if ":" in t and len(t.split(":", 1)[0].strip()) >= 5:
        t = t.split(":", 1)[0].strip()
    return t or title


def _author_surname(author: str) -> str:
    parts = [p for p in re.split(r"\s+", _strip_accents(author).strip()) if p]
    if not parts:
        return ""
    # For East Asian names written family-first in catalog (e.g., Wu Jing), use first token; else last token
    return parts[-1].lower()


def _author_matches(expected_author: str, candidate_authors: list[str] | str) -> bool:
    exp_norm = _strip_accents(expected_author).lower()
    exp_tokens = {t for t in re.findall(r"[a-z]{3,}", exp_norm)}
    if not exp_tokens:
        return True
    if isinstance(candidate_authors, str):
        cand_str = _strip_accents(candidate_authors).lower()
    else:
        cand_str = " ".join(_strip_accents(c).lower() for c in candidate_authors)
    cand_tokens = set(re.findall(r"[a-z]{3,}", cand_str))
    surname = _strip_accents(_author_surname(expected_author)).lower()
    if surname and len(surname) >= 3 and surname in cand_tokens:
        return True
    first_tok = next(iter(re.findall(r"[a-z]{3,}", exp_norm)), "")
    if first_tok and first_tok in cand_tokens:
        return True
    return len(exp_tokens & cand_tokens) >= 2


def _extract_year(date_str: Any) -> int | None:
    if isinstance(date_str, int):
        return date_str if 1450 <= date_str <= 2030 else None
    if not date_str:
        return None
    m = re.findall(r"\b(1[4-9]\d{2}|20[0-2]\d)\b", str(date_str))
    if not m:
        return None
    years = [int(y) for y in m]
    return max(years)


def _fetch_json(url: str, timeout: int = 12, retries: int = 2) -> Any:
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"HTTP fetch failed for {url}: {last_exc}")


def is_genuine_openlibrary_english_edition(
    edition: dict[str, Any],
    original_title: str,
) -> bool:
    """Filter out mislabeled foreign editions, POD reprints, and school readers tagged /languages/eng."""
    langs = [str(l.get("key", "")) for l in (edition.get("languages") or [])]
    if langs and "/languages/eng" not in langs:
        return False

    ed_title = str(edition.get("title") or "").strip()
    subtitle = str(edition.get("subtitle") or "").strip()
    by_stmt = str(edition.get("by_statement") or "").strip()
    notes = str(edition.get("notes", {}).get("value") if isinstance(edition.get("notes"), dict) else (edition.get("notes") or "")).strip()
    pubs = [str(p).lower() for p in (edition.get("publishers") or [])]
    meta_blob = f"{ed_title} {subtitle} {by_stmt} {notes}".lower()

    if any(marker in meta_blob for marker in TEXTBOOK_MARKERS):
        return False
    if any(tag in meta_blob for tag in FOREIGN_EDITION_TAGS):
        return False

    contrib_text = " ".join(str(c) for c in (edition.get("contributions") or [])).lower()
    has_trans_cue = (
        "translat" in meta_blob
        or "translat" in contrib_text
        or "english version" in meta_blob
        or "translated" in meta_blob
        or bool(edition.get("translators"))
    )

    if any(fp in p for p in pubs for fp in FOREIGN_PUBLISHERS) and not has_trans_cue:
        return False
    if any(pod in p for p in pubs for pod in POD_AND_REPRINT_PUBLISHERS) and not has_trans_cue:
        return False

    orig_toks = _norm_tokens(original_title)
    ed_toks = _norm_tokens(ed_title)
    clean_orig = _strip_accents(_clean_search_title(original_title)).lower()
    clean_ed = _strip_accents(ed_title).lower()
    char_ratio = difflib.SequenceMatcher(None, clean_orig, clean_ed).ratio() if (clean_orig and clean_ed) else 0.0
    tok_overlap = (len(orig_toks & ed_toks) / max(1, len(orig_toks))) if (orig_toks and ed_toks) else 0.0

    if tok_overlap >= 0.65 or char_ratio >= 0.68:
        # Same or OCR-garbled foreign title without explicit translator/English cue is almost always a mislabeled original
        if not has_trans_cue and "english" not in meta_blob:
            return False
    return True


def check_openlibrary(
    title: str,
    author: str,
    fetch_json: Callable[[str], Any] = _fetch_json,
) -> tuple[list[dict[str, Any]], set[str], bool]:
    """Return (english_editions, discovered_aliases, ok)."""
    clean_t = _clean_search_title(title)
    q = urllib.parse.urlencode({"title": clean_t, "author": author, "limit": 8})
    try:
        data = fetch_json(f"https://openlibrary.org/search.json?{q}")
    except Exception:
        return [], set(), False

    orig_toks = _norm_tokens(clean_t)
    matches: list[dict[str, Any]] = []
    aliases: set[str] = set()
    docs = data.get("docs") or []

    for doc in docs:
        if not _author_matches(author, doc.get("author_name") or []):
            continue
        doc_title = str(doc.get("title") or "")
        doc_toks = _norm_tokens(doc_title)
        if orig_toks and doc_toks:
            shared = len(orig_toks & doc_toks)
            if shared == 0 and _strip_accents(doc_title).lower() != _strip_accents(clean_t).lower():
                continue
        if "eng" not in (doc.get("language") or []):
            continue
        work_key = doc.get("key")
        if not work_key:
            continue
        try:
            eds = fetch_json(f"https://openlibrary.org{work_key}/editions.json?limit=50")
        except Exception:
            continue
        for ed in eds.get("entries") or []:
            langs = [str(l.get("key", "")) for l in (ed.get("languages") or [])]
            if "/languages/eng" not in langs:
                continue
            if not is_genuine_openlibrary_english_edition(ed, clean_t):
                continue
            ed_title = str(ed.get("title") or doc_title).strip()
            yr = _extract_year(ed.get("publish_date"))
            pubs = ed.get("publishers") or []
            matches.append(
                {
                    "source": "openlibrary",
                    "title": ed_title,
                    "year": yr,
                    "publisher": pubs[0] if pubs else None,
                    "work_key": work_key,
                    "edition_key": ed.get("key"),
                }
            )
            if _strip_accents(ed_title).lower() != _strip_accents(clean_t).lower():
                aliases.add(ed_title)
    return matches, aliases, True


def check_wikipedia_and_wikidata(
    title: str,
    author: str,
    fetch_json: Callable[[str], Any] = _fetch_json,
) -> tuple[list[dict[str, Any]], set[str], bool]:
    """Check English Wikipedia article text and Wikidata English label."""
    clean_t = _clean_search_title(title)
    surname = _author_surname(author)
    aliases: set[str] = set()
    matches: list[dict[str, Any]] = []
    ok = False

    # Wikidata English label alias
    try:
        wd_q = urllib.parse.urlencode({"action": "wbsearchentities", "search": clean_t, "language": "en", "format": "json", "limit": 3})
        wd = fetch_json(f"https://www.wikidata.org/w/api.php?{wd_q}")
        for item in wd.get("search") or []:
            desc = str(item.get("description") or "").lower()
            lbl = str(item.get("label") or "").strip()
            if lbl and (not surname or surname in _strip_accents(desc) or any(w in desc for w in ("novel", "story", "play", "book", "poem", "treatise", "essay", "work"))):
                if _strip_accents(lbl).lower() != _strip_accents(clean_t).lower():
                    aliases.add(lbl)
    except Exception:
        pass

    # English Wikipedia search + extract inspection
    try:
        wp_q = urllib.parse.urlencode(
            {"action": "query", "list": "search", "srsearch": f'"{clean_t}" {surname}'.strip(), "format": "json", "srlimit": 3}
        )
        wp = fetch_json(f"https://en.wikipedia.org/w/api.php?{wp_q}")
        ok = True
        hits = wp.get("query", {}).get("search") or []
        orig_toks = _norm_tokens(clean_t)
        for h in hits[:2]:
            page_title = str(h.get("title") or "")
            page_toks = _norm_tokens(page_title)
            if not (orig_toks & page_toks) and surname not in _strip_accents(page_title).lower():
                continue
            ext_q = urllib.parse.urlencode(
                {
                    "action": "query",
                    "prop": "extracts",
                    "titles": page_title,
                    "explaintext": "1",
                    "exchars": "5000",
                    "format": "json",
                }
            )
            ext_data = fetch_json(f"https://en.wikipedia.org/w/api.php?{ext_q}")
            pages = ext_data.get("query", {}).get("pages") or {}
            extract = " ".join(str(p.get("extract") or "") for p in pages.values())
            if not extract:
                continue
            # Check paragraph/sentence level to avoid matching unrelated works by the same author
            for sent in re.split(r"(?<=[.!?])\s+", extract):
                s_norm = _strip_accents(sent).lower()
                if len(orig_toks) >= 1 and not any(tok in s_norm for tok in orig_toks) and page_toks != orig_toks:
                    continue
                if _WP_NEG_RE.search(sent):
                    continue
                if _WP_POS_RE.search(sent):
                    yr = _extract_year(sent)
                    matches.append(
                        {
                            "source": "en.wikipedia",
                            "title": page_title,
                            "year": yr,
                            "evidence": sent.strip()[:180],
                        }
                    )
                    break
    except Exception:
        pass

    return matches, aliases, ok


def check_wikisource(
    title: str,
    author: str,
    aliases: set[str],
    fetch_json: Callable[[str], Any] = _fetch_json,
) -> tuple[list[dict[str, Any]], bool]:
    clean_t = _clean_search_title(title)
    surname = _author_surname(author)
    queries = [clean_t] + sorted(aliases)[:2]
    matches: list[dict[str, Any]] = []
    ok = False
    for qtitle in queries:
        toks = _norm_tokens(qtitle)
        if not toks:
            continue
        try:
            q = urllib.parse.urlencode(
                {"action": "query", "list": "search", "srsearch": f'"{qtitle}" {surname}'.strip(), "format": "json", "srlimit": 5}
            )
            data = fetch_json(f"https://en.wikisource.org/w/api.php?{q}")
            ok = True
            for h in data.get("query", {}).get("search") or []:
                ws_title = str(h.get("title") or "")
                if ws_title.startswith(("Author:", "Portal:", "Index:", "Page:")):
                    continue
                ws_toks = _norm_tokens(ws_title)
                if len(toks & ws_toks) >= max(1, min(2, len(toks))):
                    matches.append(
                        {
                            "source": "en.wikisource",
                            "title": ws_title,
                            "year": 1920,
                            "url": "https://en.wikisource.org/wiki/" + urllib.parse.quote(ws_title.replace(" ", "_")),
                        }
                    )
                    break
        except Exception:
            continue
    return matches, ok


def load_english_pg_index(pg_catalog_gz: Path) -> dict[str, list[tuple[int, str, set[str]]]]:
    """Index English PG works by primary author surname -> [(pg_id, title, title_tokens)]."""
    idx: dict[str, list[tuple[int, str, set[str]]]] = {}
    if not pg_catalog_gz.is_file():
        return idx
    with gzip.open(pg_catalog_gz, "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("Type") != "Text":
                continue
            if row.get("Language", "").split(";")[0].strip().lower() != "en":
                continue
            try:
                tid = int(row["Text#"])
            except ValueError:
                continue
            title = re.sub(r"\s+", " ", row.get("Title", "")).strip()
            toks = _norm_tokens(title)
            if not toks:
                continue
            for a in row.get("Authors", "").split(";"):
                sn = _strip_accents(a.split(",")[0].strip()).lower()
                if len(sn) >= 3:
                    idx.setdefault(sn, []).append((tid, title, toks))
    return idx


def check_english_pg(
    title: str,
    author: str,
    aliases: set[str],
    en_pg_idx: dict[str, list[tuple[int, str, set[str]]]],
) -> list[dict[str, Any]]:
    if not en_pg_idx:
        return []
    surname = _author_surname(author)
    cands = en_pg_idx.get(surname, [])
    if not cands:
        return []
    candidate_titles = [_clean_search_title(title)] + sorted(aliases)
    matches: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for qtitle in candidate_titles:
        qtoks = _norm_tokens(qtitle)
        if len(qtoks) < 2:
            continue
        for tid, pg_title, pg_toks in cands:
            if tid in seen_ids:
                continue
            overlap = len(qtoks & pg_toks)
            if overlap >= 2 and (overlap / len(qtoks)) >= 0.55:
                seen_ids.add(tid)
                matches.append(
                    {
                        "source": "gutenberg_en",
                        "pg_id": tid,
                        "title": pg_title,
                        "year": 1925,
                    }
                )
    return matches


def classify_audit_matches(
    matches: list[dict[str, Any]],
    ol_ok: bool,
    wp_or_ws_ok: bool,
    fallback_status: str = "none_known",
) -> str:
    """Classify discovered English matches into modern_available / archaic_pd / scarce_or_partial / verified_untranslated."""
    if not matches:
        if ol_ok and wp_or_ws_ok:
            return "verified_untranslated"
        return fallback_status

    years = [int(m["year"]) for m in matches if m.get("year") is not None]
    if any(y >= 1955 for y in years):
        return "modern_available"
    if any(m.get("source") in ("en.wikisource", "gutenberg_en") for m in matches) or any(y <= 1927 for y in years):
        return "archaic_pd"
    return "scarce_or_partial"


def audit_one_book(
    book: dict[str, Any],
    en_pg_idx: dict[str, list[tuple[int, str, set[str]]]] | None = None,
    fetch_json: Callable[[str], Any] = _fetch_json,
) -> dict[str, Any]:
    title = str(book.get("title") or "")
    author = str(book.get("author") or "")
    ol_matches, ol_aliases, ol_ok = check_openlibrary(title, author, fetch_json=fetch_json)
    wp_matches, wd_aliases, wp_ok = check_wikipedia_and_wikidata(title, author, fetch_json=fetch_json)
    aliases = ol_aliases | wd_aliases
    ws_matches, ws_ok = check_wikisource(title, author, aliases, fetch_json=fetch_json)
    pg_matches = check_english_pg(title, author, aliases, en_pg_idx or {})

    all_matches = ol_matches + wp_matches + ws_matches + pg_matches
    status = classify_audit_matches(
        all_matches,
        ol_ok=ol_ok,
        wp_or_ws_ok=(wp_ok or ws_ok),
        fallback_status=str(book.get("english_availability") or "none_known"),
    )
    return {
        "book_id": book["book_id"],
        "title": title,
        "author": author,
        "language": book.get("language", ""),
        "audited_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "english_availability": status,
        "sources_ok": {"openlibrary": ol_ok, "wikipedia": wp_ok, "wikisource": ws_ok},
        "aliases_checked": sorted(aliases)[:5],
        "matches": all_matches[:10],
    }


def run_batch_audit(top_n: int = 250, workers: int = 4, refresh: bool = False) -> dict[str, Any]:
    books_data = json.loads((ROOT / "catalog" / "books.json").read_text(encoding="utf-8"))
    books = list(books_data.get("books", []))[:top_n]
    audit_path = ROOT / "catalog" / "english_audit.json"
    audit_map: dict[str, dict[str, Any]] = {}
    if audit_path.is_file():
        audit_map = json.loads(audit_path.read_text(encoding="utf-8")).get("audits", {})

    en_pg_idx = load_english_pg_index(ROOT / ".desk" / "pg_catalog.csv.gz")
    todo = [
        b for b in books
        if refresh or b["book_id"] not in audit_map or audit_map[b["book_id"]].get("english_availability") == "none_known"
    ]
    print(f"Auditing {len(todo)} of top {len(books)} books ({len(audit_map)} already cached)...", flush=True)

    lock = threading.Lock()
    downgrades: list[dict[str, Any]] = []

    def _save() -> None:
        payload = {
            "schema_version": 1,
            "updated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "total_audited": len(audit_map),
            "audits": audit_map,
        }
        audit_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = {pool.submit(audit_one_book, b, en_pg_idx): b for b in todo}
        for idx, fut in enumerate(as_completed(futs), start=1):
            b = futs[fut]
            try:
                res = fut.result()
            except Exception as exc:
                print(f"  [{idx}/{len(todo)}] ERR {b['book_id']}: {exc}", flush=True)
                continue
            with lock:
                audit_map[b["book_id"]] = res
                st = res["english_availability"]
                if st in ("modern_available", "archaic_pd", "scarce_or_partial") and res["matches"]:
                    downgrades.append(res)
                    first = res["matches"][0]
                    print(
                        f"  [{idx}/{len(todo)}] FOUND_EN {b['book_id']} -> {st} "
                        f"({first.get('source')}: {first.get('title')} [{first.get('year')}])",
                        flush=True,
                    )
                elif idx % 25 == 0 or idx == len(todo):
                    print(f"  [{idx}/{len(todo)}] progress... ({len(downgrades)} with English hits so far)", flush=True)
                if idx % 25 == 0 or idx == len(todo):
                    _save()

    if not todo:
        _save()
    return {"total_audited": len(audit_map), "new_downgrades": downgrades}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify top catalog books against Open Library, Wikipedia, Wikisource, and English PG.")
    parser.add_argument("--top", type=int, default=250, help="Audit top N ranked books (default: 250)")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent worker threads (default: 4)")
    parser.add_argument("--refresh", action="store_true", help="Re-audit books already in catalog/english_audit.json")
    args = parser.parse_args(argv)
    summary = run_batch_audit(top_n=args.top, workers=args.workers, refresh=args.refresh)
    print(f"Audit complete: {summary['total_audited']} total audited books in catalog/english_audit.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
