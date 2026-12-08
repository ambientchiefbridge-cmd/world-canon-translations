#!/usr/bin/env python3
"""Deterministic 6-factor book importance scoring and ranking."""

from __future__ import annotations

import math
from typing import Any

WEIGHTS = {
    "translation_gap": 0.30,
    "cultural_significance": 0.25,
    "intellectual_value": 0.15,
    "language_diversity": 0.10,
    "text_quality": 0.10,
    "tractability": 0.10,
}

GAP_SCORES = {
    "verified_untranslated": 100.0,
    "none_known": 82.0,
    "scarce_or_partial": 62.0,
    "archaic_pd": 38.0,
    "modern_available": 10.0,
}

GENRE_SCORES = {
    "philosophy": 95.0,
    "history": 92.0,
    "science": 92.0,
    "social_thought": 90.0,
    "foundational_literature": 92.0,
    "literary_fiction": 85.0,
    "drama": 84.0,
    "memoir_letters": 82.0,
    "essays_criticism": 78.0,
    "folklore_myth": 76.0,
    "travel_exploration": 74.0,
    "poetry_prose_poem": 72.0,
    "genre_fiction": 58.0,
}

LANGUAGE_DIVERSITY_SCORES = {
    "hu": 96.0,
    "fi": 95.0,
    "ca": 95.0,
    "tl": 95.0,
    "fy": 95.0,
    "af": 94.0,
    "cy": 94.0,
    "cs": 94.0,
    "bg": 94.0,
    "is": 94.0,
    "ro": 94.0,
    "eo": 92.0,
    "pl": 92.0,
    "no": 90.0,
    "nl": 90.0,
    "pt": 88.0,
    "da": 88.0,
    "sv": 86.0,
    "el": 85.0,
    "la": 84.0,
    "zh": 84.0,
    "ja": 84.0,
    "ru": 78.0,
    "it": 72.0,
    "es": 68.0,
    "de": 56.0,
    "fr": 46.0,
}


def compute_translation_gap_score(english_availability: str) -> float:
    return GAP_SCORES.get(english_availability, 50.0)


def compute_cultural_significance_score(book: dict[str, Any]) -> float:
    work_links = max(0, int(book.get("work_sitelinks", 0) or 0))
    author_links = max(0, int(book.get("author_sitelinks", 0) or 0))
    canonical_tier = max(0, min(3, int(book.get("canonical_tier", 0) or 0)))
    author_pg_works = max(0, int(book.get("author_pg_works", 0) or 0))
    bookshelves = book.get("bookshelves") or []
    subjects = book.get("subjects") or []

    # Log-scaled Wikidata Wikipedia edition coverage (0..75 pts)
    link_signal = work_links * 1.4 + author_links * 0.65
    if link_signal > 0:
        wiki_pts = min(75.0, 22.0 * math.log1p(link_signal))
    else:
        wiki_pts = 28.0 + min(15.0, 4.5 * math.log1p(author_pg_works))

    # Canonical tier bonus (0..21 pts) + Gutenberg subject/bookshelf breadth (0..10 pts)
    tier_pts = canonical_tier * 7.0
    breadth_pts = min(10.0, len(bookshelves) * 2.5 + min(3, len(subjects)) * 1.2)
    return round(min(100.0, wiki_pts + tier_pts + breadth_pts), 2)


def compute_intellectual_value_score(genre: str) -> float:
    return GENRE_SCORES.get(genre, 70.0)


def compute_language_diversity_score(language: str) -> float:
    primary = (language or "").split(";")[0].strip().lower()
    return LANGUAGE_DIVERSITY_SCORES.get(primary, 92.0)


def compute_text_quality_score(book: dict[str, Any]) -> float:
    if "text_quality_score" in book and book["text_quality_score"] is not None:
        return round(max(0.0, min(100.0, float(book["text_quality_score"]))), 2)
    return 82.0


def compute_tractability_score(en_equiv_words: int | None) -> float:
    if en_equiv_words is None:
        return 82.0
    w = max(0, int(en_equiv_words or 0))
    if 8000 <= w <= 65000:
        return 100.0
    if 4000 <= w < 8000 or 65000 < w <= 110000:
        return 82.0
    if 110000 < w <= 180000:
        return 62.0
    if w > 180000:
        return 45.0
    return 55.0


def score_book(book: dict[str, Any]) -> dict[str, Any]:
    """Compute the weighted 0-100 importance score and factor breakdown for one book."""
    raw_words = book.get("en_equiv_words")
    en_words = int(raw_words) if raw_words is not None else None
    breakdown = {
        "translation_gap": compute_translation_gap_score(str(book.get("english_availability", "archaic_pd"))),
        "cultural_significance": compute_cultural_significance_score(book),
        "intellectual_value": compute_intellectual_value_score(str(book.get("genre", "literary_fiction"))),
        "language_diversity": compute_language_diversity_score(str(book.get("language", ""))),
        "text_quality": compute_text_quality_score(book),
        "tractability": compute_tractability_score(en_words),
    }
    total = sum(WEIGHTS[k] * breakdown[k] for k in WEIGHTS)
    if book.get("territorial_copyright_risk"):
        total = max(0.0, total - 25.0)
    return {
        "importance_score": round(total, 2),
        "score_breakdown": breakdown,
    }


def rank_books(books: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Score, sort deterministically, and assign 1-based rank to all books."""
    enriched: list[dict[str, Any]] = []
    for raw in books:
        item = dict(raw)
        scored = score_book(item)
        item["importance_score"] = scored["importance_score"]
        item["score_breakdown"] = scored["score_breakdown"]
        enriched.append(item)

    enriched.sort(
        key=lambda b: (
            -float(b["importance_score"]),
            -float(b["score_breakdown"]["translation_gap"]),
            -float(b["score_breakdown"]["cultural_significance"]),
            str(b.get("book_id", "")),
        )
    )
    for idx, item in enumerate(enriched, start=1):
        item["rank"] = idx
    return enriched
