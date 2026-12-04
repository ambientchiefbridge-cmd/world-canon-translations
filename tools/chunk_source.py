#!/usr/bin/env python3
"""Canonical source text cleaning, word counting, and chapter-aware chunking."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

START_MARKERS = (
    re.compile(r"^\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?$", re.IGNORECASE),
    re.compile(r"^\*END\*THE SMALL PRINT!.*?$", re.IGNORECASE),
)

END_MARKERS = (
    re.compile(r"^\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?$", re.IGNORECASE),
    re.compile(r"^End of (?:the )?Project Gutenberg(?:'s)?\b.*?$", re.IGNORECASE),
)

CHAPTER_PATTERNS = [
    re.compile(
        r"^(?:CHAPITRE|LIVRE|PARTIE|SC[ÈE]NE|ACTE|LETTRE|CHAP\.?)\s+"
        r"(?:[IVXLCDM]+|\d+|PREMIER|DEUXI[ÈE]ME|TROISI[ÈE]ME|QUATRI[ÈE]ME|CINQUI[ÈE]ME|UNIQUE)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:KAPITEL|BUCH|TEIL|ABTEILUNG|AUFZUG|SZENE|BRIEF|ERSTES|ZWEITES|DRITTES)\s+"
        r"(?:[IVXLCDM]+|\d+)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:CAP[ÍI]TULO|LIBRO|PARTE|ESCENA|ACTO|CARTA|CAP[ÍI]TOL|LLIBRE)\s+"
        r"(?:[IVXLCDM]+|\d+|PRIMERO|SEGUNDO|TERCERO)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:CAPITOLO|LIBRO|PARTE|SCENA|ATTO|LETTERA)\s+"
        r"(?:[IVXLCDM]+|\d+|PRIMO|SECONDO|TERZO)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:HOOFDSTUK|BOEK|DEEL|AFDELING)\s+(?:[IVXLCDM]+|\d+)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:LUKU|OSA|KIRJA)\s+(?:[IVXLCDM]+|\d+)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:[IVXLCDM]+\.\s*FEJEZET|FEJEZET\s+(?:[IVXLCDM]+|\d+)|ELS[ŐO]\s+FEJEZET)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:ROZDZIA[ŁL]|KSI[ĘE]GA|CZ[ĘE][ŚS][ĆC]|AKT|SCENA)\s+(?:[IVXLCDM]+|\d+)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:KAPITEL|DEL|BOK|AFDELING|KAPITLET)\s+(?:[IVXLCDM]+|\d+)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:CAPUT|LIBER|PARS|EPISTULA|EPISTOLA)\s+(?:[IVXLCDM]+|\d+)\b.*$",
        re.IGNORECASE,
    ),
    re.compile(r"^(?:ГЛАВА|ЧАСТЬ|КНИГА)\s+(?:[IVXLCDM]+|\d+)\b.*$", re.IGNORECASE),
    re.compile(r"^(?:ΚΕΦΑΛΑΙΟ|ΒΙΒΛΙΟ|ΜΕΡΟΣ)\s+(?:[IVXLCDM]+|\d+)\b.*$", re.IGNORECASE),
    re.compile(r"^第[一二三四五六七八九十百千零〇\d]+[回章卷篇部節節]$"),
    re.compile(r"^第[一二三四五六七八九十百千零〇\d]+[回章卷篇部]\s+.+$"),
    re.compile(r"^[IVXLCDM]{1,7}\.?$"),
    re.compile(r"^[IVXLCDM]{1,7}\.\s+[A-ZÀ-ÖØ-Þ].{2,80}$"),
]

_CJK_HAN_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_JA_CHAR_RE = re.compile(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff]")
_WORD_RE = re.compile(r"\S+")
_EN_PROSE_STOPWORDS = {
    "the", "and", "of", "to", "in", "is", "that", "it", "was", "for", "with",
    "his", "her", "they", "which", "from", "this", "have", "were", "their", "but",
}


def looks_predominantly_english(text: str, lang: str) -> bool:
    """Detect non-English catalog rows whose actual text is predominantly English."""
    primary = (lang or "").split(";")[0].strip().lower()
    if primary == "en":
        return False
    for sample in (text[:25000], text[-25000:]):
        tokens = [t.lower() for t in re.findall(r"[A-Za-z]+", sample)]
        if len(tokens) >= 120:
            hits = sum(1 for t in tokens if t in _EN_PROSE_STOPWORDS)
            if (hits / len(tokens)) > 0.16:
                return True
    return False


def decode_source_bytes(raw_bytes: bytes) -> str:
    """Decode raw Gutenberg bytes as UTF-8 (with BOM handling) or Latin-1 fallback."""
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("latin-1")


def clean_gutenberg_text(raw_bytes: bytes) -> str:
    """Strip Project Gutenberg boilerplate and normalize line endings to LF."""
    text = decode_source_bytes(raw_bytes)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    start_idx = 0
    for idx, line in enumerate(lines[:600]):
        stripped = line.strip()
        if any(pat.match(stripped) for pat in START_MARKERS):
            start_idx = idx + 1
            break

    end_idx = len(lines)
    search_floor = max(start_idx, len(lines) - 800)
    for idx in range(len(lines) - 1, search_floor - 1, -1):
        stripped = lines[idx].strip()
        if any(pat.match(stripped) for pat in END_MARKERS):
            end_idx = idx
            break

    body_lines = [ln.rstrip() for ln in lines[start_idx:end_idx]]
    cleaned = "\n".join(body_lines)
    cleaned = re.sub(r"\n{4,}", "\n\n\n", cleaned).strip("\n")
    return cleaned + "\n" if cleaned else "\n"


def sha256_text(text: str) -> str:
    """Return lowercase hex SHA-256 of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def count_words_and_equiv(text: str, lang: str) -> dict[str, int]:
    """Count whitespace words, CJK characters, and estimated English-equivalent words."""
    primary_lang = (lang or "en").split(";")[0].strip().lower()
    raw_words = len(_WORD_RE.findall(text))
    han_chars = len(_CJK_HAN_RE.findall(text))
    ja_chars = len(_JA_CHAR_RE.findall(text))

    if primary_lang.startswith("zh") and han_chars > 200:
        en_equiv = max(1, int(round(han_chars * 0.65)))
    elif primary_lang.startswith("ja") and ja_chars > 200:
        en_equiv = max(1, int(round(ja_chars * 0.45)))
    else:
        en_equiv = raw_words

    return {
        "raw_words": raw_words,
        "cjk_chars": han_chars if primary_lang.startswith("zh") else ja_chars,
        "en_equiv_words": en_equiv,
    }


def _is_heading_line(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 100:
        return False
    return any(pat.match(s) for pat in CHAPTER_PATTERNS)


def _split_long_text_on_paragraphs(
    text: str, lang: str, max_equiv_words: int = 3800, target_equiv_words: int = 2800
) -> list[str]:
    """Split a block of text on paragraph breaks into chunks under max_equiv_words."""
    if count_words_and_equiv(text, lang)["en_equiv_words"] <= max_equiv_words:
        return [text.strip()] if text.strip() else []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return []

    pieces: list[str] = []
    buf: list[str] = []
    buf_words = 0

    for para in paragraphs:
        p_words = count_words_and_equiv(para, lang)["en_equiv_words"]
        if buf and buf_words + p_words > max_equiv_words:
            pieces.append("\n\n".join(buf))
            buf = [para]
            buf_words = p_words
        elif buf and buf_words >= target_equiv_words:
            pieces.append("\n\n".join(buf))
            buf = [para]
            buf_words = p_words
        else:
            buf.append(para)
            buf_words += p_words

        if p_words > max_equiv_words and len(buf) == 1:
            # Extremely long single paragraph: split by lines as a last resort.
            long_para = buf.pop()
            buf_words = 0
            line_buf: list[str] = []
            line_words = 0
            for ln in long_para.split("\n"):
                lw = count_words_and_equiv(ln, lang)["en_equiv_words"]
                if line_buf and line_words + lw > target_equiv_words:
                    pieces.append("\n".join(line_buf))
                    line_buf = [ln]
                    line_words = lw
                else:
                    line_buf.append(ln)
                    line_words += lw
            if line_buf:
                pieces.append("\n".join(line_buf))

    if buf:
        pieces.append("\n\n".join(buf))
    return pieces


def detect_chapters(text: str, lang: str) -> list[dict[str, object]]:
    """Detect chapter divisions and subdivide overly long sections into LLM-sized chunks."""
    lines = text.split("\n")
    sections: list[tuple[str, list[str]]] = []
    current_title = "Front Matter / Opening"
    current_lines: list[str] = []
    detected_headings = 0

    for idx, line in enumerate(lines):
        prev_blank = idx == 0 or not lines[idx - 1].strip()
        next_blank = idx == len(lines) - 1 or not lines[idx + 1].strip()
        if prev_blank and next_blank and _is_heading_line(line):
            body_text = "\n".join(current_lines).strip()
            if body_text:
                sections.append((current_title, current_lines))
            current_title = line.strip()
            current_lines = [line]
            detected_headings += 1
        else:
            current_lines.append(line)

    tail_text = "\n".join(current_lines).strip()
    if tail_text:
        sections.append((current_title, current_lines))

    # Merge tiny front-matter sections (<120 words) if headings were found immediately after.
    merged: list[tuple[str, str]] = []
    for title, sec_lines in sections:
        sec_text = "\n".join(sec_lines).strip()
        w = count_words_and_equiv(sec_text, lang)["en_equiv_words"]
        if merged and w < 80 and detected_headings >= 2:
            prev_title, prev_text = merged[-1]
            merged[-1] = (prev_title, prev_text + "\n\n" + sec_text)
        else:
            merged.append((title, sec_text))

    chunks: list[dict[str, object]] = []
    chunk_num = 1
    for sec_idx, (title, sec_text) in enumerate(merged, start=1):
        sub_pieces = _split_long_text_on_paragraphs(sec_text, lang)
        total_parts = len(sub_pieces)
        for part_idx, piece in enumerate(sub_pieces, start=1):
            counts = count_words_and_equiv(piece, lang)
            label = title if total_parts == 1 else f"{title} (part {part_idx}/{total_parts})"
            chunks.append(
                {
                    "chunk_id": f"{chunk_num:03d}",
                    "section_index": sec_idx,
                    "part_index": part_idx,
                    "parts_in_section": total_parts,
                    "heading": label,
                    "raw_words": counts["raw_words"],
                    "en_equiv_words": counts["en_equiv_words"],
                    "text": piece + "\n",
                }
            )
            chunk_num += 1

    return chunks


def write_chunks(text: str, lang: str, out_dir: Path) -> dict[str, object]:
    """Write cleaned source chunks and index.json into out_dir/chunks."""
    chunks_dir = out_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    chunks = detect_chapters(text, lang)
    index_entries = []
    for ch in chunks:
        filename = f"{ch['chunk_id']}.txt"
        (chunks_dir / filename).write_text(str(ch["text"]), encoding="utf-8", newline="\n")
        index_entries.append(
            {
                "chunk_id": ch["chunk_id"],
                "file": filename,
                "section_index": ch["section_index"],
                "part_index": ch["part_index"],
                "parts_in_section": ch["parts_in_section"],
                "heading": ch["heading"],
                "raw_words": ch["raw_words"],
                "en_equiv_words": ch["en_equiv_words"],
            }
        )
    section_count = len({int(c["section_index"]) for c in chunks})
    index_payload = {
        "language": lang,
        "source_sha256": sha256_text(text),
        "total_chunks": len(chunks),
        "detected_sections": section_count,
        "chunks": index_entries,
    }
    (chunks_dir / "index.json").write_text(
        json.dumps(index_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return index_payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Clean and chunk a public-domain source text.")
    parser.add_argument("source_file", type=Path, help="Path to raw or cleaned UTF-8 source .txt")
    parser.add_argument("out_dir", type=Path, help="Output directory where chunks/ will be written")
    parser.add_argument("--lang", default="fr", help="ISO language code (default: fr)")
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Run Project Gutenberg header/footer cleaning before chunking",
    )
    args = parser.parse_args(argv)

    raw_bytes = args.source_file.read_bytes()
    text = clean_gutenberg_text(raw_bytes) if args.clean else decode_source_bytes(raw_bytes).replace("\r\n", "\n").replace("\r", "\n")
    if not text.endswith("\n"):
        text += "\n"
    idx = write_chunks(text, args.lang, args.out_dir)
    print(f"Wrote {idx['total_chunks']} chunks ({idx['detected_sections']} sections) to {args.out_dir / 'chunks'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
