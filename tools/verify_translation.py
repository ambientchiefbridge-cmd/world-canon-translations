#!/usr/bin/env python3
"""Deterministic verifier for submitted public-domain book translations."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chunk_source import clean_gutenberg_text, count_words_and_equiv, detect_chapters, sha256_text  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

MAX_FILE_BYTES = 15 * 1024 * 1024
ALLOWED_FILENAMES = (
    "translation.md",
    "glossary.json",
    "translator_notes.md",
    "manifest.json",
)
REQUIRED_MANIFEST_FIELDS = (
    "book_id",
    "source_sha256",
    "source_language",
    "source_word_count",
    "translated_word_count",
    "chapter_count_source",
    "chapter_count_translated",
    "translator_handle",
    "model",
    "license",
    "completed_at_utc",
)

ENGLISH_STOPWORDS = {
    "the", "and", "of", "to", "in", "a", "is", "that", "it", "was", "for", "on", "with",
    "as", "his", "her", "he", "she", "they", "you", "not", "be", "at", "by", "this",
    "from", "or", "an", "but", "which", "had", "have", "were", "their", "one", "all",
    "would", "there", "been", "if", "more", "when", "who", "into", "could", "no", "so",
}

FOREIGN_STOPWORDS: dict[str, set[str]] = {
    "fr": {"le", "la", "les", "des", "une", "dans", "pour", "avec", "est", "qui", "que", "pas", "nous", "vous", "mais", "sur", "comme", "tout", "elle", "il", "ils", "sont", "cette", "aux"},
    "de": {"der", "die", "das", "und", "ist", "nicht", "ein", "eine", "einen", "dem", "den", "des", "mit", "auf", "für", "sich", "von", "zu", "ich", "wir", "sie", "auch", "wie", "aber", "als"},
    "es": {"el", "la", "los", "las", "de", "del", "que", "en", "por", "para", "con", "una", "como", "pero", "más", "sus", "este", "esta", "sin", "sobre", "entre", "todo", "cuando", "era"},
    "it": {"il", "lo", "la", "gli", "che", "di", "del", "della", "non", "una", "per", "con", "sono", "come", "più", "ma", "nel", "nella", "alla", "questo", "questa", "anche", "suo", "sua"},
    "pt": {"os", "as", "dos", "das", "que", "não", "uma", "para", "com", "por", "como", "mais", "mas", "seu", "sua", "entre", "sobre", "quando", "muito", "sem", "também", "era", "ele", "ela"},
    "nl": {"het", "een", "van", "en", "dat", "op", "met", "voor", "zijn", "niet", "aan", "ook", "als", "maar", "hij", "zij", "uit", "door", "over", "naar", "bij", "nog", "werd", "heeft"},
    "fi": {"ja", "on", "ei", "että", "oli", "se", "kuin", "kun", "mutta", "hän", "ovat", "niin", "sen", "ole", "jos", "vaan", "vielä", "sitten", "tämä", "mikä", "joka", "kanssa", "myös", "siitä"},
    "hu": {"és", "az", "egy", "nem", "hogy", "meg", "volt", "van", "mint", "még", "már", "csak", "vagy", "pedig", "ezt", "azt", "aki", "ami", "fel", "be", "ki", "után", "alatt", "el"},
    "sv": {"och", "att", "det", "som", "en", "på", "är", "för", "med", "inte", "av", "till", "den", "har", "om", "men", "var", "jag", "han", "hon", "från", "ett", "eller", "så"},
    "da": {"og", "at", "det", "som", "en", "på", "er", "for", "med", "ikke", "af", "til", "den", "har", "om", "men", "var", "jeg", "han", "hun", "fra", "et", "eller", "så"},
    "pl": {"i", "w", "nie", "na", "się", "z", "do", "że", "to", "jest", "jak", "od", "ale", "po", "za", "co", "przez", "dla", "tym", "już", "tylko", "może", "był", "była"},
    "ca": {"el", "la", "els", "les", "amb", "per", "que", "amb", "com", "més", "però", "amb", "del", "dels", "una", "un", "aquest", "aquesta", "entre", "sense", "també", "molt", "era"},
    "la": {"et", "in", "est", "non", "ad", "cum", "per", "sed", "quod", "qui", "quae", "ut", "ex", "de", "ab", "aut", "si", "nec", "neque", "enim", "atque", "ita", "hoc", "esse"},
}

NON_LATIN_SCRIPT_PATTERNS = {
    "zh": re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]"),
    "ja": re.compile(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff]"),
    "ru": re.compile(r"[\u0400-\u04ff]"),
    "el": re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]"),
}

AI_PREAMBLE_PATTERNS = (
    re.compile(r"^\s*(?:here is|here's|below is)\s+(?:the|a|an)\s+(?:english\s+)?translation\b", re.IGNORECASE),
    re.compile(r"^\s*(?:certainly|sure|of course)[!,.\s]+(?:here is|i have translated)\b", re.IGNORECASE),
    re.compile(r"^\s*as an ai\b", re.IGNORECASE),
    re.compile(r"^\s*i have completed the translation\b", re.IGNORECASE),
    re.compile(r"^\s*let me know if you(?:'d| would) like\b", re.IGNORECASE),
)

TRUNCATION_PATTERNS = (
    re.compile(r"\[(?:truncated|omitted|skipped|continued|to be continued|rest of (?:the )?(?:chapter|book|text)[^\]]*|todo|tbd)\]", re.IGNORECASE),
    re.compile(r"\.\.\.\s*\[(?:omitted|truncated|skipped|remaining text)[^\]]*\]", re.IGNORECASE),
    re.compile(r"^\[Note to (?:the )?reader:.*(?:abridged|summarized|omitted).*\]$", re.IGNORECASE),
)


def _read_utf8_lf(path: Path, label: str, errors: list[str]) -> str | None:
    if not path.is_file():
        errors.append(f"missing required file: {label}")
        return None
    raw = path.read_bytes()
    if len(raw) == 0:
        errors.append(f"empty file: {label}")
        return None
    if len(raw) > MAX_FILE_BYTES:
        errors.append(f"file exceeds {MAX_FILE_BYTES} bytes: {label}")
        return None
    if b"\r" in raw:
        errors.append(f"CR/CRLF line endings forbidden (must be LF): {label}")
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        errors.append(f"invalid UTF-8 encoding: {label}")
        return None


def _count_english_words(text: str) -> int:
    return len(re.findall(r"\b\w+\b", text))


def _count_headings(text: str) -> int:
    return sum(1 for ln in text.split("\n") if re.match(r"^#{1,4}\s+\S", ln))


def _check_source_leaks(text: str, lang: str) -> list[str]:
    primary = (lang or "").split(";")[0].strip().lower()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    long_paras = [p for p in paragraphs if not p.startswith("#") and len(re.findall(r"\S+", p)) >= 25]
    if not long_paras:
        return []

    leaked = 0
    if primary in NON_LATIN_SCRIPT_PATTERNS:
        pat = NON_LATIN_SCRIPT_PATTERNS[primary]
        for p in long_paras:
            alpha_chars = len(re.findall(r"[^\W\d_\s]", p))
            if alpha_chars == 0:
                continue
            src_chars = len(pat.findall(p))
            if (src_chars / alpha_chars) > 0.25:
                leaked += 1
        if (leaked / len(long_paras)) > 0.02 and leaked >= 2:
            return [f"source-script leak detected in {leaked}/{len(long_paras)} paragraphs ({primary})"]
        return []

    foreign_sw = FOREIGN_STOPWORDS.get(primary)
    if not foreign_sw:
        return []

    for p in long_paras:
        tokens = [t.lower() for t in re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿĀ-ž]+", p)]
        if len(tokens) < 25:
            continue
        en_hits = sum(1 for t in tokens if t in ENGLISH_STOPWORDS)
        src_hits = sum(1 for t in tokens if t in foreign_sw)
        if src_hits >= 5 and src_hits > en_hits * 1.6:
            leaked += 1

    if (leaked / len(long_paras)) > 0.03 and leaked >= 2:
        return [f"untranslated {primary} paragraphs detected ({leaked}/{len(long_paras)} paragraphs)"]
    return []


def _check_ai_artifacts(text: str) -> list[str]:
    errs: list[str] = []
    lines = text.split("\n")
    edge_lines = [ln for ln in lines[:12] + lines[-12:] if ln.strip()]
    for ln in edge_lines:
        if any(p.match(ln) for p in AI_PREAMBLE_PATTERNS):
            errs.append(f"AI preamble/postscript detected: {ln.strip()[:80]}")
            break

    for idx, ln in enumerate(lines, start=1):
        if any(p.search(ln) for p in TRUNCATION_PATTERNS):
            errs.append(f"truncation/placeholder marker at line {idx}: {ln.strip()[:80]}")
            break

    paragraphs = [re.sub(r"\s+", " ", p.strip().lower()) for p in re.split(r"\n\s*\n", text) if p.strip()]
    long_norms = [p for p in paragraphs if len(p.split()) >= 40]
    counts = Counter(long_norms)
    for para_text, count in counts.items():
        if count >= 3:
            errs.append(f"stuck-loop repetition: 40+ word paragraph repeated {count} times ({para_text[:60]}...)")
            break
    return errs


def _fetch_source_bytes(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "world-canon-translations/1.0 (https://github.com/ambientchiefbridge-cmd/world-canon-translations)"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def _resolve_source_metrics(
    entry: dict[str, object],
    repo_root: Path,
    fetcher: Callable[[str], bytes] | None = None,
) -> dict[str, object]:
    """Return pinned source metrics directly for Tier 1, or compute live for Tier 2 backlog."""
    if entry.get("source_sha256") and entry.get("en_equiv_words"):
        return {
            "source_sha256": str(entry["source_sha256"]),
            "en_equiv_words": int(entry["en_equiv_words"]),
            "chapter_count": int(entry.get("chapter_count") or 1),
        }

    book_id = str(entry["book_id"])
    local_source = repo_root / ".desk" / book_id / "source.txt"
    if local_source.is_file():
        cleaned = local_source.read_text(encoding="utf-8")
    else:
        fetch_fn = fetcher or _fetch_source_bytes
        source_url = str(entry["source_url"])
        try:
            raw = fetch_fn(source_url)
        except Exception:
            tid = entry.get("source_id")
            if tid and fetcher is None:
                raw = fetch_fn(f"https://www.gutenberg.org/ebooks/{tid}.txt.utf-8")
            else:
                raise
        cleaned = clean_gutenberg_text(raw)

    lang = str(entry.get("language", ""))
    counts = count_words_and_equiv(cleaned, lang)
    chunks = detect_chapters(cleaned, lang)
    sections = len({int(c["section_index"]) for c in chunks})
    return {
        "source_sha256": sha256_text(cleaned),
        "en_equiv_words": counts["en_equiv_words"],
        "chapter_count": sections,
    }


def verify_submission(
    repo_root: Path,
    book_id: str,
    changed_files: list[str] | None = None,
    require_complete_bundle: bool = True,
    source_fetcher: Callable[[str], bytes] | None = None,
) -> tuple[bool, str, dict[str, object]]:
    """Validate a translation submission against catalog/books.json and quality rules."""
    errors: list[str] = []
    prefix = f"translations/{book_id}/"
    allowed_rel = {f"{prefix}{name}" for name in ALLOWED_FILENAMES}

    if changed_files is not None:
        normalized = [p.replace("\\", "/").lstrip("./") for p in changed_files if p.strip()]
        if not normalized:
            errors.append("no changed files provided")
        bad = [p for p in normalized if p not in allowed_rel]
        if bad:
            errors.append(f"disallowed file paths in PR: {', '.join(bad[:5])}")
        if require_complete_bundle:
            missing_from_pr = sorted(allowed_rel - set(normalized))
            if missing_from_pr:
                errors.append(f"PR missing required bundle files: {', '.join(missing_from_pr)}")

    catalog_path = repo_root / "catalog" / "books.json"
    if not catalog_path.is_file():
        return False, f"REJECTED ({book_id}): missing catalog/books.json", {}

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    books_by_id = {b["book_id"]: b for b in catalog.get("books", [])}
    entry = books_by_id.get(book_id)
    if not entry:
        errors.append(f"unknown book_id in catalog/books.json: {book_id}")
        return False, f"REJECTED ({book_id}): " + "; ".join(errors), {}

    sub_dir = repo_root / "translations" / book_id
    if sub_dir.is_dir():
        extra_files = [
            p.name for p in sub_dir.iterdir()
            if p.name not in ALLOWED_FILENAMES and not p.name.startswith(".")
        ]
        if extra_files:
            errors.append(f"unexpected files in translations/{book_id}/: {', '.join(sorted(extra_files))}")

    texts: dict[str, str] = {}
    for fname in ALLOWED_FILENAMES:
        content = _read_utf8_lf(sub_dir / fname, f"{prefix}{fname}", errors)
        if content is not None:
            texts[fname] = content

    if len(texts) < len(ALLOWED_FILENAMES):
        return False, f"REJECTED ({book_id}): " + "; ".join(errors), {}

    try:
        src_metrics = _resolve_source_metrics(entry, repo_root, fetcher=source_fetcher)
    except Exception as exc:
        return False, f"REJECTED ({book_id}): failed to fetch source text for verification ({exc})", {}

    # Manifest checks
    try:
        manifest = json.loads(texts["manifest.json"])
    except json.JSONDecodeError as exc:
        errors.append(f"invalid manifest.json: {exc}")
        manifest = {}

    if isinstance(manifest, dict):
        for field in REQUIRED_MANIFEST_FIELDS:
            if field not in manifest or manifest[field] in (None, ""):
                errors.append(f"manifest.json missing field: {field}")
        if manifest.get("book_id") != book_id:
            errors.append(f"manifest.json book_id mismatch ({manifest.get('book_id')} != {book_id})")
        if manifest.get("source_sha256") != src_metrics["source_sha256"]:
            errors.append("manifest.json source_sha256 does not match pinned catalog source_sha256")
        if manifest.get("license") != "CC0-1.0":
            errors.append("manifest.json license must be CC0-1.0")
    else:
        errors.append("manifest.json must be a JSON object")

    # Translation completeness & length ratio checks
    trans_text = texts["translation.md"]
    trans_words = _count_english_words(trans_text)
    expected_words = max(1, int(src_metrics["en_equiv_words"] or 1))
    ratio = trans_words / expected_words
    primary_lang = str(entry.get("language", "")).split(";")[0].strip().lower()
    min_ratio, max_ratio = (0.65, 1.65) if primary_lang in ("zh", "ja", "la", "el") else (0.72, 1.55)
    if ratio < min_ratio or ratio > max_ratio:
        errors.append(
            f"word count ratio {ratio:.2f} outside [{min_ratio:.2f}, {max_ratio:.2f}] "
            f"(got {trans_words} words vs expected ~{expected_words})"
        )

    src_chapters = int(src_metrics["chapter_count"] or 1)
    trans_headings = _count_headings(trans_text)
    if src_chapters >= 3:
        min_headings = max(1, int(0.80 * src_chapters))
        if trans_headings < min_headings:
            errors.append(
                f"chapter heading count {trans_headings} below 80% of source chapters ({src_chapters}, min {min_headings})"
            )
    elif trans_headings < 1:
        errors.append("translation.md must contain at least one Markdown heading (# ...)")

    errors.extend(_check_source_leaks(trans_text, str(entry.get("language", ""))))
    errors.extend(_check_ai_artifacts(trans_text))

    # Glossary checks
    try:
        glossary = json.loads(texts["glossary.json"])
        entries = glossary.get("entries") if isinstance(glossary, dict) else None
        if not isinstance(entries, list):
            errors.append("glossary.json must contain an 'entries' list")
        else:
            min_glossary = 5 if expected_words >= 3000 else 2
            if len(entries) < min_glossary:
                errors.append(f"glossary.json has {len(entries)} entries (minimum {min_glossary})")
            for idx, row in enumerate(entries):
                if not isinstance(row, dict) or not all(row.get(k) for k in ("source", "translation", "notes")):
                    errors.append(f"glossary.json entry #{idx + 1} must include non-empty source, translation, and notes")
                    break
    except json.JSONDecodeError as exc:
        errors.append(f"invalid glossary.json: {exc}")

    # Translator notes checks
    notes_words = _count_english_words(texts["translator_notes.md"])
    if notes_words < 80:
        errors.append(f"translator_notes.md too short ({notes_words} words, minimum 80)")

    digest = hashlib.sha256(
        "".join(f"{name}:{hashlib.sha256(texts[name].encode('utf-8')).hexdigest()}\n" for name in ALLOWED_FILENAMES).encode("utf-8")
    ).hexdigest()

    metrics = {
        "book_id": book_id,
        "words": trans_words,
        "expected_words": expected_words,
        "ratio": round(ratio, 3),
        "chapters": trans_headings,
        "source_chapters": src_chapters,
        "bundle_sha256": digest,
    }
    if errors:
        return False, f"REJECTED ({book_id}): " + "; ".join(errors), metrics
    return (
        True,
        f"ACCEPTED ({book_id}): words={trans_words} ratio={ratio:.2f} chapters={trans_headings} sha256={digest[:16]}",
        metrics,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a translation submission.")
    parser.add_argument("book_id", help="Catalog book_id (e.g., pg-17489-les-miserables-tome-i)")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--changed-files", nargs="*", default=None, help="Changed file paths from git diff")
    args = parser.parse_args(argv)

    ok, msg, _ = verify_submission(args.repo_root, args.book_id, changed_files=args.changed_files)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
