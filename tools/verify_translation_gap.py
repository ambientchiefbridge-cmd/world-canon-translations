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
    r"published in english(?:\s+as)?|rendered into english|english edition(?:\s+in|\s+appeared)?|"
    r"in english as\b|\btrans\.\s+[A-Z]|\btranslated by\b)",
    re.IGNORECASE,
)
_WP_NEG_RE = re.compile(
    r"(?:never\s+(?:been\s+)?translated into english|not\s+(?:been\s+)?translated into english|"
    r"no\s+english\s+translation|remains\s+untranslated|untranslated into english)",
    re.IGNORECASE,
)

KNOWN_AUTHOR_ALIASES: dict[str, tuple[str, ...]] = {
    "victor catala": ("Caterina Albert", "Víctor Català"),
    "caterina albert": ("Víctor Català", "Caterina Albert"),
    "multatuli": ("Eduard Douwes Dekker", "Multatuli"),
    "eduard douwes dekker": ("Multatuli", "Eduard Douwes Dekker"),
    "alexandros papadiamantes": ("Alexandros Papadiamantis", "Alexandros Papadiamantes"),
    "alexandros papadiamantis": ("Alexandros Papadiamantes", "Alexandros Papadiamantis"),
    "emmanouel d. rhoides": ("Emmanuel Rhoides", "Emmanouil Roidis"),
    "emmanouel rhoides": ("Emmanuel Rhoides", "Emmanouil Roidis"),
    "d. k. vyzantios": ("Dimitrios Vyzantios", "Byzantios"),
    "dimitrios vyzantios": ("D. K. Vyzantios", "Byzantios"),
    "lodovico antonio muratori": ("Ludovico Antonio Muratori",),
    "ludovico antonio muratori": ("Lodovico Antonio Muratori",),
    "camilo castelo branco": ("Camillo Castello Branco",),
    "camillo castello branco": ("Camilo Castelo Branco",),
    "roustam": ("Roustam Raza",),
    "roustam raza": ("Roustam",),
    "jose martiniano de alencar": ("José de Alencar",),
    "jose de alencar": ("José Martiniano de Alencar",),
    "alcide dessalines d' orbigny": ("Alcide d'Orbigny",),
    "alcide d'orbigny": ("Alcide Dessalines d' Orbigny",),
    "emilia, condesa de pardo bazan": ("Emilia Pardo Bazán",),
    "emilia pardo bazan": ("Emilia, condesa de Pardo Bazán",),
}


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _norm_author_key(author: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", " ", author)
    cleaned = re.sub(r",\s*(?:condesa|conde|marqu[eé]s|bar[oó]n|sir|lord)\s+de\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", _strip_accents(cleaned)).strip().lower()
    return cleaned


def _author_aliases(author: str) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()

    def _add(name: str) -> None:
        s = re.sub(r"\s+", " ", name).strip()
        k = _strip_accents(s).lower()
        if s and k not in seen:
            seen.add(k)
            out.append(s)

    _add(author)
    no_parens = re.sub(r"\s*\([^)]*\)", "", author).strip()
    _add(no_parens)
    no_title = re.sub(r",\s*(?:condesa|conde|marqu[eé]s|bar[oó]n)\s+de\s+", " ", no_parens, flags=re.IGNORECASE).strip()
    _add(no_title)
    for key in (_strip_accents(author).lower(), _norm_author_key(author)):
        for alias in KNOWN_AUTHOR_ALIASES.get(key, ()):
            _add(alias)
    return out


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
    cleaned = re.sub(r"\s*\([^)]*\)", "", author).strip()
    parts = [p for p in re.split(r"\s+", _strip_accents(cleaned).strip()) if p]
    if not parts:
        return ""
    # For East Asian names written family-first in catalog (e.g., Wu Jing), use first token; else last token
    return parts[-1].lower()


def _author_matches(expected_author: str, candidate_authors: list[str] | str) -> bool:
    if isinstance(candidate_authors, str):
        cand_str = _strip_accents(candidate_authors).lower()
    else:
        cand_str = " ".join(_strip_accents(c).lower() for c in candidate_authors)
    cand_tokens = set(re.findall(r"[a-z]{3,}", cand_str))

    for alias in _author_aliases(expected_author):
        exp_norm = _strip_accents(alias).lower()
        exp_tokens = {t for t in re.findall(r"[a-z]{3,}", exp_norm)}
        if not exp_tokens:
            return True
        surname = _strip_accents(_author_surname(alias)).lower()
        if surname and len(surname) >= 3 and surname in cand_tokens:
            return True
        first_tok = next(iter(re.findall(r"[a-z]{3,}", exp_norm)), "")
        if first_tok and first_tok in cand_tokens and len(exp_tokens) == 1:
            return True
        if len(exp_tokens & cand_tokens) >= 2:
            return True
    return False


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


def _matches_openlibrary_doc(
    doc: dict[str, Any],
    clean_t: str,
    orig_toks: set[str],
    extra_aliases: set[str],
) -> bool:
    doc_title = str(doc.get("title") or "")
    doc_toks = _norm_tokens(doc_title)
    doc_norm = _strip_accents(doc_title).lower()
    if doc_norm == _strip_accents(clean_t).lower():
        return True
    if orig_toks and doc_toks and (orig_toks & doc_toks):
        return True
    for alias in extra_aliases:
        al_norm = _strip_accents(_clean_search_title(alias)).lower()
        al_toks = _norm_tokens(alias)
        if al_norm and (doc_norm == al_norm or (al_toks and doc_toks and len(al_toks & doc_toks) >= max(1, min(2, len(al_toks))))):
            return True
    return not orig_toks


def _collect_ol_editions_from_docs(
    docs: list[dict[str, Any]],
    author: str,
    clean_t: str,
    orig_toks: set[str],
    extra_aliases: set[str],
    fetch_json: Callable[[str], Any],
    seen_ed_keys: set[str],
) -> tuple[list[dict[str, Any]], set[str]]:
    matches: list[dict[str, Any]] = []
    aliases: set[str] = set()
    for doc in docs:
        if not _author_matches(author, doc.get("author_name") or []):
            continue
        doc_title = str(doc.get("title") or "")
        if not _matches_openlibrary_doc(doc, clean_t, orig_toks, extra_aliases):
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
            ed_key = str(ed.get("key") or "")
            if ed_key and ed_key in seen_ed_keys:
                continue
            langs = [str(l.get("key", "")) for l in (ed.get("languages") or [])]
            if "/languages/eng" not in langs:
                continue
            if not is_genuine_openlibrary_english_edition(ed, clean_t):
                continue
            if ed_key:
                seen_ed_keys.add(ed_key)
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
                    "edition_key": ed_key or None,
                }
            )
            if _strip_accents(ed_title).lower() != _strip_accents(clean_t).lower():
                aliases.add(ed_title)
    return matches, aliases


def check_openlibrary(
    title: str,
    author: str,
    fetch_json: Callable[[str], Any] = _fetch_json,
    extra_aliases: set[str] | None = None,
) -> tuple[list[dict[str, Any]], set[str], bool]:
    """Return (english_editions, discovered_aliases, ok)."""
    clean_t = _clean_search_title(title)
    orig_toks = _norm_tokens(clean_t)
    alias_set = set(extra_aliases or set())
    seen_ed_keys: set[str] = set()
    matches: list[dict[str, Any]] = []
    discovered_aliases: set[str] = set()
    ok = False

    author_queries = _author_aliases(author)[:2]
    for auth_q in author_queries:
        q = urllib.parse.urlencode({"title": clean_t, "author": auth_q, "limit": 8})
        try:
            data = fetch_json(f"https://openlibrary.org/search.json?{q}")
            ok = True
        except Exception:
            continue
        m, al = _collect_ol_editions_from_docs(
            data.get("docs") or [],
            author,
            clean_t,
            orig_toks,
            alias_set,
            fetch_json,
            seen_ed_keys,
        )
        matches.extend(m)
        discovered_aliases.update(al)
        if matches:
            break

    # Author-level English query when English title aliases are known or title search found nothing
    if alias_set or not matches:
        for auth_q in author_queries[:1]:
            q = urllib.parse.urlencode({"author": auth_q, "language": "eng", "limit": 40})
            try:
                data = fetch_json(f"https://openlibrary.org/search.json?{q}")
                ok = True
            except Exception:
                continue
            m, al = _collect_ol_editions_from_docs(
                data.get("docs") or [],
                author,
                clean_t,
                orig_toks,
                alias_set,
                fetch_json,
                seen_ed_keys,
            )
            matches.extend(m)
            discovered_aliases.update(al)

    if not ok:
        return [], set(), False
    return matches, discovered_aliases, True


def lookup_author_death_year(
    author: str,
    fetch_json: Callable[[str], Any] = _fetch_json,
) -> int | None:
    """Best-effort Wikidata P570 (date of death) lookup for author copyright checks."""
    for qname in _author_aliases(author)[:2]:
        try:
            wd_q = urllib.parse.urlencode(
                {"action": "wbsearchentities", "search": qname, "language": "en", "format": "json", "limit": 2}
            )
            wd = fetch_json(f"https://www.wikidata.org/w/api.php?{wd_q}")
            for item in wd.get("search") or []:
                qid = item.get("id")
                if not qid:
                    continue
                ent = fetch_json(
                    f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={qid}&props=claims&format=json"
                )
                claims = ent.get("entities", {}).get(qid, {}).get("claims", {})
                p31 = [c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id") for c in claims.get("P31", [])]
                if "Q5" in p31 or not p31:
                    p570 = claims.get("P570", [])
                    if p570:
                        t = str(p570[0].get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("time", ""))
                        m = re.search(r"(\d{4})", t)
                        if m:
                            return int(m.group(1))
        except Exception:
            continue
    return None


def is_territorial_copyright_risk(
    death_year: int | None,
    language: str = "",
    current_year: int | None = None,
) -> bool:
    """Return True if author death year indicates ongoing EU/source-country copyright (life+70, or Spain 80y pre-1988)."""
    if death_year is None:
        return False
    yr_now = current_year if current_year is not None else time.gmtime().tm_year
    lang_code = (language or "").split(";")[0].strip().lower()
    if lang_code in ("es", "ca", "gl", "eu") and death_year <= 1987:
        return (yr_now - death_year) <= 80
    return (yr_now - death_year) <= 70


def _scan_wikipedia_extract(
    extract: str,
    page_title: str,
    orig_toks: set[str],
    page_toks: set[str],
    is_author_page: bool = False,
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    in_trans_sec = False
    for line in extract.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("=="):
            low_h = s.lower()
            in_trans_sec = any(k in low_h for k in ("english", "translation", "works", "bibliography", "selected"))
            continue
        for sent in re.split(r"(?<=[.!?])\s+", s):
            s_norm = _strip_accents(sent).lower()
            if len(orig_toks) >= 1 and not any(tok in s_norm for tok in orig_toks) and page_toks != orig_toks:
                continue
            if _WP_NEG_RE.search(sent):
                continue
            has_cue = bool(_WP_POS_RE.search(sent))
            if is_author_page and in_trans_sec and not has_cue:
                has_cue = bool(re.search(r"\b(?:isbn|press|penguin|nyrb|dedalus|norvik|knopf|harper|oxford|cambridge)\b", s_norm))
            if has_cue:
                hits.append(
                    {
                        "source": "en.wikipedia",
                        "title": page_title,
                        "year": _extract_year(sent),
                        "evidence": sent.strip()[:180],
                    }
                )
                return hits
    return hits


def check_wikipedia_and_wikidata(
    title: str,
    author: str,
    fetch_json: Callable[[str], Any] = _fetch_json,
) -> tuple[list[dict[str, Any]], set[str], bool]:
    """Check full English Wikipedia article text (work + author pages) and Wikidata English labels."""
    clean_t = _clean_search_title(title)
    surnames = {_author_surname(a) for a in _author_aliases(author) if _author_surname(a)}
    primary_surname = _author_surname(author)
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
            if lbl and (not primary_surname or any(sn in _strip_accents(desc) for sn in surnames) or any(w in desc for w in ("novel", "story", "play", "book", "poem", "treatise", "essay", "work"))):
                if _strip_accents(lbl).lower() != _strip_accents(clean_t).lower():
                    aliases.add(lbl)
    except Exception:
        pass

    orig_toks = _norm_tokens(clean_t)
    seen_pages: set[str] = set()

    # English Wikipedia work search + full extract inspection (no exchars truncation)
    try:
        wp_q = urllib.parse.urlencode(
            {"action": "query", "list": "search", "srsearch": f'"{clean_t}" {primary_surname}'.strip(), "format": "json", "srlimit": 3}
        )
        wp = fetch_json(f"https://en.wikipedia.org/w/api.php?{wp_q}")
        ok = True
        hits = wp.get("query", {}).get("search") or []
        for h in hits[:2]:
            page_title = str(h.get("title") or "")
            if not page_title or page_title in seen_pages:
                continue
            page_toks = _norm_tokens(page_title)
            page_norm = _strip_accents(page_title).lower()
            if not (orig_toks & page_toks) and not any(sn in page_norm for sn in surnames):
                continue
            seen_pages.add(page_title)
            ext_q = urllib.parse.urlencode(
                {
                    "action": "query",
                    "prop": "extracts",
                    "titles": page_title,
                    "explaintext": "1",
                    "format": "json",
                }
            )
            ext_data = fetch_json(f"https://en.wikipedia.org/w/api.php?{ext_q}")
            pages = ext_data.get("query", {}).get("pages") or {}
            extract = " ".join(str(p.get("extract") or "") for p in pages.values())
            if not extract:
                continue
            matches.extend(_scan_wikipedia_extract(extract, page_title, orig_toks, page_toks, is_author_page=False))
            if matches:
                break
    except Exception:
        pass

    # Also check the author's English Wikipedia page directly (for bibliography / English translations sections)
    if not matches and author:
        for auth_title in _author_aliases(author)[:2]:
            if auth_title in seen_pages:
                continue
            try:
                ext_q = urllib.parse.urlencode(
                    {
                        "action": "query",
                        "prop": "extracts",
                        "titles": auth_title,
                        "redirects": "1",
                        "explaintext": "1",
                        "format": "json",
                    }
                )
                ext_data = fetch_json(f"https://en.wikipedia.org/w/api.php?{ext_q}")
                pages = ext_data.get("query", {}).get("pages") or {}
                for pid, page_obj in pages.items():
                    if str(pid) == "-1":
                        continue
                    extract = str(page_obj.get("extract") or "")
                    resolved_title = str(page_obj.get("title") or auth_title)
                    if not extract:
                        continue
                    seen_pages.add(resolved_title)
                    ok = True
                    matches.extend(
                        _scan_wikipedia_extract(
                            extract,
                            resolved_title,
                            orig_toks,
                            _norm_tokens(resolved_title),
                            is_author_page=True,
                        )
                    )
                if matches:
                    break
            except Exception:
                continue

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


def check_internet_archive(
    title: str,
    author: str,
    aliases: set[str],
    fetch_json: Callable[[str], Any] = _fetch_json,
) -> list[dict[str, Any]]:
    """Query Internet Archive for genuine English editions matching title or aliases."""
    clean_t = _clean_search_title(title)
    candidate_titles = [clean_t] + sorted(aliases)[:2]
    author_queries = _author_aliases(author)[:2]
    matches: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for qtitle in candidate_titles:
        qtoks = _norm_tokens(qtitle)
        if not qtoks:
            continue
        for auth_q in author_queries[:1]:
            surname = _author_surname(auth_q)
            if not surname:
                continue
            try:
                query = f'title:("{qtitle}") AND creator:("{surname}") AND mediatype:texts AND (language:eng OR language:English)'
                params = urllib.parse.urlencode(
                    {
                        "q": query,
                        "fl[]": "identifier,title,creator,year,publisher,language",
                        "rows": "5",
                        "output": "json",
                    }
                )
                data = fetch_json(f"https://archive.org/advancedsearch.php?{params}")
                docs = (data.get("response") or {}).get("docs") or []
                for doc in docs:
                    ident = str(doc.get("identifier") or "")
                    if not ident or ident in seen_ids:
                        continue
                    doc_title = str(doc.get("title") or "").strip()
                    creator = doc.get("creator") or ""
                    if not _author_matches(author, creator):
                        continue
                    pub = str(doc.get("publisher") or "").lower()
                    if any(fp in pub for fp in FOREIGN_PUBLISHERS) or any(pod in pub for pod in POD_AND_REPRINT_PUBLISHERS):
                        continue
                    if any(marker in doc_title.lower() for marker in TEXTBOOK_MARKERS):
                        continue
                    doc_toks = _norm_tokens(doc_title)
                    if not (qtoks & doc_toks):
                        continue
                    seen_ids.add(ident)
                    matches.append(
                        {
                            "source": "internet_archive",
                            "identifier": ident,
                            "title": doc_title,
                            "year": _extract_year(doc.get("year")),
                            "url": f"https://archive.org/details/{ident}",
                        }
                    )
            except Exception:
                continue
    return matches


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
                cleaned_a = re.sub(r"\([^)]*\)", "", a.split(",")[0]).strip()
                sn = _strip_accents(cleaned_a).lower()
                if len(sn) >= 3:
                    idx.setdefault(sn, []).append((tid, title, toks))
                for tok in re.findall(r"[a-z]{3,}", sn):
                    idx.setdefault(tok, []).append((tid, title, toks))
    return idx


def check_english_pg(
    title: str,
    author: str,
    aliases: set[str],
    en_pg_idx: dict[str, list[tuple[int, str, set[str]]]],
) -> list[dict[str, Any]]:
    if not en_pg_idx:
        return []
    cands: list[tuple[int, str, set[str]]] = []
    seen_cands: set[int] = set()
    for alias in _author_aliases(author):
        sn = _author_surname(alias)
        for item in en_pg_idx.get(sn, []):
            if item[0] not in seen_cands:
                seen_cands.add(item[0])
                cands.append(item)
    if not cands:
        return []
    candidate_titles = [_clean_search_title(title)] + sorted(aliases)
    matches: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for qtitle in candidate_titles:
        qtoks = _norm_tokens(qtitle)
        if not qtoks:
            continue
        q_norm = _strip_accents(qtitle).lower()
        distinctive_toks = {t for t in qtoks if len(t) >= 6}
        for tid, pg_title, pg_toks in cands:
            if tid in seen_ids:
                continue
            overlap = len(qtoks & pg_toks)
            pg_norm = _strip_accents(pg_title).lower()
            matched = False
            if len(qtoks) == 1:
                only_tok = next(iter(qtoks))
                if (len(only_tok) >= 4 and only_tok in pg_toks and len(pg_toks) <= 4) or pg_norm == q_norm:
                    matched = True
            else:
                if (overlap >= 2 and (overlap / len(qtoks)) >= 0.55) or (
                    distinctive_toks and (distinctive_toks & pg_toks) and len(pg_toks) <= 5
                ):
                    matched = True
            if matched:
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
    lang = str(book.get("language") or "")
    wp_matches, wd_aliases, wp_ok = check_wikipedia_and_wikidata(title, author, fetch_json=fetch_json)
    ol_matches, ol_aliases, ol_ok = check_openlibrary(title, author, fetch_json=fetch_json, extra_aliases=wd_aliases)
    aliases = ol_aliases | wd_aliases
    ws_matches, ws_ok = check_wikisource(title, author, aliases, fetch_json=fetch_json)
    pg_matches = check_english_pg(title, author, aliases, en_pg_idx or {})
    ia_matches = check_internet_archive(title, author, aliases, fetch_json=fetch_json)

    death_year = book.get("author_death_year")
    if death_year is None and author:
        death_year = lookup_author_death_year(author, fetch_json=fetch_json)
    copyright_risk = is_territorial_copyright_risk(death_year, lang)

    all_matches = ol_matches + wp_matches + ws_matches + pg_matches + ia_matches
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
        "language": lang,
        "author_death_year": death_year,
        "territorial_copyright_risk": copyright_risk,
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
        if refresh
        or b["book_id"] not in audit_map
        or (
            not audit_map[b["book_id"]].get("manual_verified")
            and audit_map[b["book_id"]].get("english_availability") == "none_known"
        )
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
