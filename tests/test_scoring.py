import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from scoring import WEIGHTS, rank_books, score_book


class TestScoring(unittest.TestCase):
    def test_weights_sum_to_one(self):
        self.assertTrue(math.isclose(sum(WEIGHTS.values()), 1.0, rel_tol=1e-9))

    def test_untranslated_hungarian_beats_modern_french(self):
        hu_book = {
            "book_id": "pg-1-hu",
            "language": "hu",
            "english_availability": "none_known",
            "genre": "philosophy",
            "canonical_tier": 3,
            "author_sitelinks": 40,
            "en_equiv_words": 28000,
            "text_quality_score": 96.0,
        }
        fr_book = {
            "book_id": "pg-2-fr",
            "language": "fr",
            "english_availability": "modern_available",
            "genre": "genre_fiction",
            "canonical_tier": 1,
            "author_sitelinks": 40,
            "en_equiv_words": 28000,
            "text_quality_score": 96.0,
        }
        ranked = rank_books([fr_book, hu_book])
        self.assertEqual(ranked[0]["book_id"], "pg-1-hu")
        self.assertEqual(ranked[0]["rank"], 1)
        self.assertEqual(ranked[1]["rank"], 2)
        self.assertGreater(ranked[0]["importance_score"], ranked[1]["importance_score"])

    def test_score_bounds(self):
        s = score_book(
            {
                "book_id": "x",
                "language": "fi",
                "english_availability": "none_known",
                "genre": "science",
                "canonical_tier": 3,
                "author_sitelinks": 100,
                "work_sitelinks": 50,
                "en_equiv_words": 30000,
                "text_quality_score": 100.0,
            }
        )
        self.assertGreaterEqual(s["importance_score"], 0.0)
        self.assertLessEqual(s["importance_score"], 100.0)

    def test_tier2_unmeasured_entry_and_rare_language(self):
        s = score_book(
            {
                "book_id": "pg-999-tl",
                "language": "tl",
                "english_availability": "none_known",
                "genre": "literary_fiction",
                "canonical_tier": 1,
                "author_pg_works": 8,
                "en_equiv_words": None,
                "text_quality_score": None,
            }
        )
        self.assertEqual(s["score_breakdown"]["language_diversity"], 95.0)
        self.assertEqual(s["score_breakdown"]["tractability"], 82.0)
        self.assertEqual(s["score_breakdown"]["text_quality"], 82.0)
        self.assertGreater(s["importance_score"], 70.0)

        s_ver = score_book({"book_id": "a", "language": "fi", "english_availability": "verified_untranslated", "genre": "literary_fiction", "en_equiv_words": 20000})
        s_unver = score_book({"book_id": "b", "language": "fi", "english_availability": "none_known", "genre": "literary_fiction", "en_equiv_words": 20000})
        s_scarce = score_book({"book_id": "c", "language": "fi", "english_availability": "scarce_or_partial", "genre": "literary_fiction", "en_equiv_words": 20000})
        s_arch = score_book({"book_id": "d", "language": "fi", "english_availability": "archaic_pd", "genre": "literary_fiction", "en_equiv_words": 20000})
        s_mod = score_book({"book_id": "e", "language": "fi", "english_availability": "modern_available", "genre": "literary_fiction", "en_equiv_words": 20000})
        self.assertGreater(s_ver["importance_score"], s_unver["importance_score"])
        self.assertGreater(s_unver["importance_score"], s_scarce["importance_score"])
        self.assertGreater(s_scarce["importance_score"], s_arch["importance_score"])
        self.assertGreater(s_arch["importance_score"], s_mod["importance_score"])

    def test_territorial_copyright_penalty(self):
        base = {
            "book_id": "pg-1-ca",
            "language": "ca",
            "english_availability": "verified_untranslated",
            "genre": "literary_fiction",
            "canonical_tier": 3,
            "author_sitelinks": 20,
            "en_equiv_words": 20000,
            "text_quality_score": 96.0,
        }
        s_clean = score_book(base)
        s_risk = score_book({**base, "territorial_copyright_risk": True})
        self.assertAlmostEqual(s_clean["importance_score"] - s_risk["importance_score"], 25.0, places=2)
        s_floor = score_book({"book_id": "x", "language": "fr", "english_availability": "modern_available", "en_equiv_words": 1000, "text_quality_score": 0.0, "territorial_copyright_risk": True})
        self.assertGreaterEqual(s_floor["importance_score"], 0.0)


if __name__ == "__main__":
    unittest.main()
