import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from verify_translation import verify_submission


class TestVerifyTranslation(unittest.TestCase):
    def _make_repo(self, tmp: Path, lang: str = "fr", chapters: int = 3, expected_words: int = 400) -> Path:
        (tmp / "catalog").mkdir(parents=True)
        book_id = "pg-999-test-book"
        catalog = {
            "books": [
                {
                    "book_id": book_id,
                    "source_sha256": "a" * 64,
                    "language": lang,
                    "en_equiv_words": expected_words,
                    "chapter_count": chapters,
                }
            ]
        }
        (tmp / "catalog" / "books.json").write_text(json.dumps(catalog), encoding="utf-8", newline="\n")
        return tmp

    def _write_valid_bundle(self, repo: Path, book_id: str = "pg-999-test-book", trans_text: str | None = None) -> list[str]:
        sub = repo / "translations" / book_id
        sub.mkdir(parents=True, exist_ok=True)
        if trans_text is None:
            para = (
                "The old clerk walked across the stone courtyard in silence while the autumn wind "
                "rattled the shutters of the shuttered abbey and the bells struck six across the valley."
            )
            trans_text = (
                "# Chapter I\n\n" + "\n\n".join([para] * 5) + "\n\n"
                "# Chapter II\n\n" + "\n\n".join([para] * 5) + "\n\n"
                "# Chapter III\n\n" + "\n\n".join([para] * 4) + "\n"
            )
        (sub / "translation.md").write_text(trans_text, encoding="utf-8", newline="\n")

        glossary = {
            "entries": [
                {"source": f"term{i}", "translation": f"eng{i}", "notes": "kept historical sense"}
                for i in range(6)
            ]
        }
        (sub / "glossary.json").write_text(json.dumps(glossary), encoding="utf-8", newline="\n")

        notes = "Voice Contract: " + ("The narrator uses crisp historical English prose with measured cadence. " * 12) + "\n"
        (sub / "translator_notes.md").write_text(notes, encoding="utf-8", newline="\n")

        manifest = {
            "book_id": book_id,
            "source_sha256": "a" * 64,
            "source_language": "fr",
            "source_word_count": 400,
            "translated_word_count": 420,
            "chapter_count_source": 3,
            "chapter_count_translated": 3,
            "translator_handle": "tester",
            "model": "test-model",
            "license": "CC0-1.0",
            "completed_at_utc": "2026-12-04T00:00:00Z",
        }
        (sub / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8", newline="\n")
        return [
            f"translations/{book_id}/translation.md",
            f"translations/{book_id}/glossary.json",
            f"translations/{book_id}/translator_notes.md",
            f"translations/{book_id}/manifest.json",
        ]

    def test_valid_submission_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            repo = self._make_repo(Path(td))
            files = self._write_valid_bundle(repo)
            ok, msg, _ = verify_submission(repo, "pg-999-test-book", changed_files=files)
            self.assertTrue(ok, msg)
            self.assertTrue(msg.startswith("ACCEPTED"))

    def test_rejects_crlf(self):
        with tempfile.TemporaryDirectory() as td:
            repo = self._make_repo(Path(td))
            files = self._write_valid_bundle(repo)
            p = repo / "translations" / "pg-999-test-book" / "translation.md"
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
            ok, msg, _ = verify_submission(repo, "pg-999-test-book", changed_files=files)
            self.assertFalse(ok)
            self.assertIn("LF", msg)

    def test_rejects_ai_chatter_and_truncation(self):
        with tempfile.TemporaryDirectory() as td:
            repo = self._make_repo(Path(td))
            bad_text = (
                "Here is the English translation of the book:\n\n"
                "# Chapter I\n\n" + ("The clerk walked across the courtyard. " * 60) + "\n\n"
                "[truncated]\n\n"
                "# Chapter II\n\n" + ("The bells rang across the valley. " * 60) + "\n\n"
                "# Chapter III\n\n" + ("Night fell over the stone walls. " * 60) + "\n"
            )
            files = self._write_valid_bundle(repo, trans_text=bad_text)
            ok, msg, _ = verify_submission(repo, "pg-999-test-book", changed_files=files)
            self.assertFalse(ok)
            self.assertIn("AI preamble", msg)
            self.assertIn("truncation", msg)

    def test_rejects_source_language_leak(self):
        with tempfile.TemporaryDirectory() as td:
            repo = self._make_repo(Path(td), lang="fr", expected_words=200)
            fr_para = (
                "Dans la maison pour les amis avec une belle table sur le jardin mais nous sommes "
                "dans une grande ville pour le voyage avec les enfants qui sont dans cette rue."
            )
            bad_text = (
                "# Chapter I\n\n" + fr_para + "\n\n"
                "# Chapter II\n\n" + fr_para + "\n\n"
                "# Chapter III\n\n" + ("The wind blew across the valley all morning while the bells rang. " * 8) + "\n"
            )
            files = self._write_valid_bundle(repo, trans_text=bad_text)
            ok, msg, _ = verify_submission(repo, "pg-999-test-book", changed_files=files)
            self.assertFalse(ok)
            self.assertIn("untranslated fr", msg)

    def test_rejects_stuck_loop(self):
        with tempfile.TemporaryDirectory() as td:
            repo = self._make_repo(Path(td), expected_words=250)
            loop_para = " ".join(f"word{i}" for i in range(45))
            bad_text = (
                "# Chapter I\n\n" + loop_para + "\n\n" + loop_para + "\n\n" + loop_para + "\n\n"
                "# Chapter II\n\n" + ("The bells rang across the silent stone courtyard. " * 12) + "\n\n"
                "# Chapter III\n\n" + ("Autumn mist settled over the quiet abbey roof. " * 12) + "\n"
            )
            files = self._write_valid_bundle(repo, trans_text=bad_text)
            ok, msg, _ = verify_submission(repo, "pg-999-test-book", changed_files=files)
            self.assertFalse(ok)
            self.assertIn("stuck-loop", msg)

    def test_rejects_extra_changed_file(self):
        with tempfile.TemporaryDirectory() as td:
            repo = self._make_repo(Path(td))
            files = self._write_valid_bundle(repo) + ["README.md"]
            ok, msg, _ = verify_submission(repo, "pg-999-test-book", changed_files=files)
            self.assertFalse(ok)
            self.assertIn("disallowed file paths", msg)

    def test_tier2_lazy_source_verification(self):
        from chunk_source import clean_gutenberg_text, sha256_text
        src_body = "CHAPITRE I\n\n" + ("Bonjour le monde. " * 140).strip() + "\n"
        raw_pg = (
            "*** START OF THE PROJECT GUTENBERG EBOOK TEST ***\r\n"
            + src_body.replace("\n", "\r\n")
            + "*** END OF THE PROJECT GUTENBERG EBOOK TEST ***\r\n"
        ).encode("utf-8")
        expected_sha = sha256_text(clean_gutenberg_text(raw_pg))

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "catalog").mkdir(parents=True)
            book_id = "pg-888-tier2"
            catalog = {
                "books": [
                    {
                        "book_id": book_id,
                        "source_id": 888,
                        "source_url": "https://example.invalid/pg888.txt",
                        "source_sha256": None,
                        "language": "fr",
                        "en_equiv_words": None,
                        "chapter_count": None,
                    }
                ]
            }
            (repo / "catalog" / "books.json").write_text(json.dumps(catalog), encoding="utf-8", newline="\n")
            para = (
                "The old clerk walked across the stone courtyard in silence while the autumn wind "
                "rattled the shutters of the shuttered abbey and the bells struck six across the valley."
            )
            trans_text = "# Chapter I\n\n" + "\n\n".join([para] * 14) + "\n"
            files = self._write_valid_bundle(repo, book_id=book_id, trans_text=trans_text)
            manifest_path = repo / "translations" / book_id / "manifest.json"
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            m["source_sha256"] = expected_sha
            manifest_path.write_text(json.dumps(m), encoding="utf-8", newline="\n")

            ok, msg, _ = verify_submission(repo, book_id, changed_files=files, source_fetcher=lambda _u: raw_pg)
            self.assertTrue(ok, msg)

            # Tampered sha256 fails even on Tier 2
            m["source_sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(m), encoding="utf-8", newline="\n")
            ok_bad, msg_bad, _ = verify_submission(repo, book_id, changed_files=files, source_fetcher=lambda _u: raw_pg)
            self.assertFalse(ok_bad)
            self.assertIn("source_sha256", msg_bad)


if __name__ == "__main__":
    unittest.main()
