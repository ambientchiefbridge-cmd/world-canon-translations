import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from chunk_source import clean_gutenberg_text, count_words_and_equiv, detect_chapters, sha256_text


class TestChunkSource(unittest.TestCase):
    def test_clean_strips_gutenberg_boilerplate_and_normalizes_lf(self):
        raw = (
            b"\xef\xbb\xbfThe Project Gutenberg eBook of Foo\r\n"
            b"*** START OF THE PROJECT GUTENBERG EBOOK FOO ***\r\n\r\n"
            b"Chapitre I\r\n\r\nBonjour le monde.   \r\n\r\n"
            b"*** END OF THE PROJECT GUTENBERG EBOOK FOO ***\r\n"
            b"Boilerplate tail\r\n"
        )
        cleaned = clean_gutenberg_text(raw)
        self.assertNotIn("\r", cleaned)
        self.assertNotIn("START OF THE PROJECT", cleaned)
        self.assertNotIn("Boilerplate tail", cleaned)
        self.assertEqual(cleaned, "Chapitre I\n\nBonjour le monde.\n")
        self.assertEqual(len(sha256_text(cleaned)), 64)

    def test_detect_chapters_multilingual(self):
        text = (
            "CHAPITRE I\n\n" + ("Un mot. " * 150) + "\n\n"
            "CHAPITRE II\n\n" + ("Deux mots. " * 150) + "\n"
        )
        chunks = detect_chapters(text, "fr")
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["heading"], "CHAPITRE I")
        self.assertEqual(chunks[1]["heading"], "CHAPITRE II")

    def test_subdivide_long_chapter_and_cjk_count(self):
        para = "第一回\n\n" + ("\n\n".join(["漢字測試文句內容。" * 400 for _ in range(12)]))
        counts = count_words_and_equiv(para, "zh")
        self.assertGreater(counts["cjk_chars"], 10000)
        self.assertGreater(counts["en_equiv_words"], 5000)
        chunks = detect_chapters(para, "zh")
        self.assertGreaterEqual(len(chunks), 2)


if __name__ == "__main__":
    unittest.main()
