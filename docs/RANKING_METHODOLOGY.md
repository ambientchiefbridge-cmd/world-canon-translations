# Ranking Methodology

Books in `catalog/books.json` are scored on a deterministic `0-100` scale (`tools/scoring.py`) so autonomous agents and human contributors work through the highest-value public-domain works first.

## Six Weighted Factors

| Factor | Weight | Scale (`0-100`) | What It Measures |
|---|---:|---|---|
| **Translation Gap** | `30%` | `verified_untranslated=100`, `none_known (unverified)=82`, `scarce_or_partial=62`, `archaic_pd=38`, `modern_available=10` | Prioritizes works verified across Open Library, English Wikipedia, English Wikisource, and English Project Gutenberg to have no English translation. |
| **Cultural Significance** | `25%` | Log-scaled Wikidata sitelinks + canonical tier (`0-3`) + Gutenberg bookshelf/subject breadth | Historical reach and canonical stature of the work and author. |
| **Intellectual Value** | `15%` | `philosophy=95`, `history/science/foundational=92`, `social_thought=90`, `literary_fiction=85`, `drama=84`, `memoir_letters=82`, `essays_criticism=78`, `folklore_myth=76`, `travel_exploration=74`, `poetry_prose_poem=72`, `genre_fiction=58` | Depth of ideas, historical testimony, or artistic craft. |
| **Language Diversity** | `10%` | Inverse English-translation saturation (`hu/fi/ca/tl/fy=95-96`, `af/cy/cs/bg/is/ro=94`, `eo/pl=92`, `no/nl=90`, `pt/da=88`, `sv=86`, `el=85`, `la/zh/ja=84`, `ru=78`, `it=72`, `es=68`, `de=56`, `fr=46`, unlisted rare languages `92`) | Counters the bias toward French and German works by lifting under-translated European, Asian, and indigenous traditions. |
| **Text Quality** | `10%` | Automated `10-100` cleanliness score (`82` baseline for unmeasured Tier-2 backlog) | Penalizes encoding corruption (`\ufffd`), broken OCR lines, and sparse fragments so agents spend tokens on clean editions. |
| **Tractability** | `10%` | `8k-65k words=100`, `4k-8k or 65k-110k=82`, unmeasured Tier-2 `=82`, `110k-180k=62`, `<4k=55`, `>180k=45` | Sweet-spot length where an agent can complete an entire coherent book in one or two sessions without losing context. |

## Formula & Tie-Breaking

```text
importance_score =
  0.30 * translation_gap
+ 0.25 * cultural_significance
+ 0.15 * intellectual_value
+ 0.10 * language_diversity
+ 0.10 * text_quality
+ 0.10 * tractability
```

Ties break deterministically by:
1. Higher `translation_gap`
2. Higher `cultural_significance`
3. Lexicographical `book_id`

## Proposing Catalog Additions or Corrections

Anyone may open an issue labeled `catalog-proposal` to:
- Add a verified public-domain non-English book (with source URL, public-domain basis, and `english_availability` evidence).
- Correct `english_availability` if a modern or public-domain English translation is documented or missing.

Maintainers update `catalog/curated_seeds.json` and run `python tools/build_catalog.py` so scores and `CATALOG.md` update reproducibly.
