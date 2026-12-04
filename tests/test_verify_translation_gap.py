import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from verify_translation_gap import (
    audit_one_book,
    classify_audit_matches,
    is_genuine_openlibrary_english_edition,
)


class TestVerifyTranslationGap(unittest.TestCase):
    def test_openlibrary_edition_filtering(self):
        # Genuine 2021 English translation -> keep
        ed_real = {
            "title": "Two Women and a Poisoning",
            "publish_date": "2021",
            "publishers": ["Text Publishing Company"],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertTrue(is_genuine_openlibrary_english_edition(ed_real, "Die beiden Freundinnen und ihr Giftmord"))

        # Mislabeled Spanish edition tagged /languages/eng -> filter out
        ed_mislabeled = {
            "title": "Zalacain El Aventurero",
            "publish_date": "1986",
            "publishers": ["Espasa Calpe Mexicana, S.A."],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertFalse(is_genuine_openlibrary_english_edition(ed_mislabeled, "Zalacaín el Aventurero"))

        # Classroom Spanish reader tagged /languages/eng -> filter out
        ed_textbook = {
            "title": "Zalacaín el Aventurero, edited with notes and vocabulary",
            "publish_date": "1926",
            "publishers": ["Heath"],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertFalse(is_genuine_openlibrary_english_edition(ed_textbook, "Zalacaín el Aventurero"))

        # POD CreateSpace reprint tagged /languages/eng -> filter out
        ed_pod = {
            "title": "Suomalaisia Kirjailijoita",
            "publish_date": "2016",
            "publishers": ["CreateSpace Independent Publishing Platform"],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertFalse(is_genuine_openlibrary_english_edition(ed_pod, "Suomalaisia kirjailijoita"))

        # "(Portuguese Edition)" mistagged /languages/eng -> filter out
        ed_pt = {
            "title": "A Queda d'um Anjo Romance (Perfect Library) (Portuguese Edition)",
            "publish_date": "2015",
            "publishers": ["Perfect Library"],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertFalse(is_genuine_openlibrary_english_edition(ed_pt, "A Queda d'um Anjo"))

        # German-titled mistagged edition from POD German publisher -> filter out
        ed_tredition = {
            "title": "Graue Haus",
            "publish_date": "2013",
            "publishers": ["tredition Verlag"],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertFalse(is_genuine_openlibrary_english_edition(ed_tredition, "Det graa Hus"))

        # Author listed in contributions without translator cue on foreign publisher -> filter out
        ed_bouret = {
            "title": "Peregrinaciones",
            "publish_date": "1909",
            "publishers": ["V  de C. Bouret"],
            "contributions": ["Sierra, Justo, 1848-1912"],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertFalse(is_genuine_openlibrary_english_edition(ed_bouret, "Peregrinaciones Obras Completas Vol. XII"))

        # OCR-garbled foreign title from CreateSpace POD -> filter out
        ed_ocr_pod = {
            "title": "Haablose Slogter",
            "publish_date": "2016",
            "publishers": ["CreateSpace Independent Publishing Platform"],
            "languages": [{"key": "/languages/eng"}],
        }
        self.assertFalse(is_genuine_openlibrary_english_edition(ed_ocr_pod, "Haabløse Slægter"))

    def test_wikipedia_positive_vs_negative_and_precedence(self):
        def fake_fetch(url: str):
            if "openlibrary.org/search.json" in url:
                return {"docs": []}
            if "wikidata.org" in url:
                return {"search": []}
            if "en.wikipedia.org" in url and "list=search" in url:
                return {"query": {"search": [{"title": "Kauppa-Lopo"}]}}
            if "en.wikipedia.org" in url and "prop=extracts" in url:
                return {
                    "query": {
                        "pages": {
                            "1": {"extract": "Kauppa-Lopo is an 1889 novella by Minna Canth. It has never been translated into English."}
                        }
                    }
                }
            if "en.wikisource.org" in url:
                return {"query": {"search": []}}
            return {}

        res = audit_one_book({"book_id": "pg-10480", "title": "Kauppa-Lopo", "author": "Minna Canth", "language": "fi"}, fetch_json=fake_fetch)
        self.assertEqual(res["english_availability"], "verified_untranslated")
        self.assertEqual(res["matches"], [])

        def fake_fetch_translated(url: str):
            if "en.wikipedia.org" in url and "prop=extracts" in url:
                return {
                    "query": {
                        "pages": {
                            "1": {"extract": "Kauppa-Lopo is a novella by Minna Canth. It was translated into English in 1998."}
                        }
                    }
                }
            return fake_fetch(url)

        res2 = audit_one_book({"book_id": "pg-10480", "title": "Kauppa-Lopo", "author": "Minna Canth", "language": "fi"}, fetch_json=fake_fetch_translated)
        self.assertEqual(res2["english_availability"], "modern_available")
        self.assertEqual(len(res2["matches"]), 1)

    def test_classification_precedence(self):
        self.assertEqual(classify_audit_matches([], ol_ok=True, wp_or_ws_ok=True), "verified_untranslated")
        self.assertEqual(classify_audit_matches([], ol_ok=False, wp_or_ws_ok=True, fallback_status="none_known"), "none_known")
        self.assertEqual(
            classify_audit_matches([{"source": "openlibrary", "year": 1910}], ol_ok=True, wp_or_ws_ok=True),
            "archaic_pd",
        )
        self.assertEqual(
            classify_audit_matches(
                [{"source": "openlibrary", "year": 1910}, {"source": "openlibrary", "year": 2020}],
                ol_ok=True,
                wp_or_ws_ok=True,
            ),
            "modern_available",
        )


if __name__ == "__main__":
    unittest.main()
