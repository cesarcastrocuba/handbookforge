"""Study pages on the book site and study-index.json (HF-DEC-010)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.study_site import (  # noqa: E402
    StudySiteError,
    chapter_manifests,
    read_products,
    study_index,
    study_index_problems,
    write_study_site,
)

WHERE = {"section": "1.1", "title": "Alpha", "id": "sec-alpha"}
DATA = {
    "schema": "handbookforge.study/1",
    "book": {"id": "sample", "title": "Sample Handbook", "edition": "1.2.0"},
    "language": "en",
    "chapters": [
        {"number": 1, "title": "Basics", "id": "sec-basics", "file": "manuscript/chapters/ch01-basics.qmd",
         "sections": [{"section": "1.1", "title": "Alpha", "id": "sec-alpha", "level": 2}],
         "cards": [{"kind": "terms", "front": "Alpha", "back": "The first thing.", "where": WHERE}],
         "questions": [{"kind": "pitfalls", "context": "1.1 Alpha", "question": "Which practice?",
                        "options": ["Run tests", "Skip tests"], "answer": 0, "explanation": "Run them.",
                        "where": WHERE}]},
        {"number": 2, "title": "Empty", "id": "sec-empty", "file": "manuscript/chapters/ch02-empty.qmd",
         "sections": [], "cards": [], "questions": []},
    ],
}
PRODUCTS = """products:
  - kind: deck
    title: Basics deck
    url: https://example.org/deck/
    chapters: [1]
    anchors: [sec-alpha]
    edition: "1.2.0"
"""


class StudySiteTest(unittest.TestCase):
    def test_manifests_link_back_to_the_section(self) -> None:
        manifests = chapter_manifests(DATA, DATA["chapters"][0])
        card = manifests["cards"]["items"][0]
        self.assertEqual(card["link"], "../chapters/ch01-basics.html#sec-alpha")
        self.assertEqual(card["cite"], "1.1")
        question = manifests["quiz"]["items"][0]
        self.assertEqual((question["context"], question["explanation"]), ("1.1 Alpha", "Run them."))
        self.assertEqual(chapter_manifests(DATA, DATA["chapters"][1]), {})

    def test_index_lists_every_product_and_checks_anchors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "study.yaml").write_text(PRODUCTS, encoding="utf-8")
            products = read_products(Path(tmp))
        index = study_index(DATA, products)
        self.assertEqual([p["kind"] for p in index["products"]], ["cards", "quiz", "deck"])
        self.assertEqual(index["products"][0]["anchors"], ["sec-basics", "sec-alpha"])
        self.assertEqual(study_index_problems(index, DATA), [])
        stale = dict(products[0], anchors=["sec-gone"], edition="1.0.0")
        problems = study_index_problems(study_index(DATA, [stale]), DATA)
        self.assertEqual(len(problems), 2)

    def test_products_need_a_known_kind_and_https(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "study.yaml").write_text("products:\n  - kind: video\n    title: X\n    url: https://e.org\n",
                                               encoding="utf-8")
            with self.assertRaises(StudySiteError):
                read_products(Path(tmp))
            Path(tmp, "study.yaml").write_text("products:\n  - kind: deck\n    title: X\n    url: http://e.org\n",
                                               encoding="utf-8")
            with self.assertRaises(StudySiteError):
                read_products(Path(tmp))

    def test_write_study_site_adds_pages_header_link_and_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "chapters").mkdir()
            (out / "chapters/ch01-basics.html").write_text(
                '<p class="handbook-chapter-meta"><span>1 min read</span></p>', encoding="utf-8")
            write_study_site(out, DATA, [])
            page = (out / "study/ch01-basics.html").read_text(encoding="utf-8")
            self.assertIn('<h2 id="cards">Flashcards</h2>', page)
            self.assertIn('<h2 id="quiz">Quiz</h2>', page)
            self.assertTrue((out / "study/assets/viewer.js").is_file())
            self.assertFalse((out / "study/ch02-empty.html").exists())
            chapter = (out / "chapters/ch01-basics.html").read_text(encoding="utf-8")
            self.assertIn('href="../study/ch01-basics.html"', chapter)
            index = json.loads((out / "study-index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["schema"], "handbookforge.study-index/1")
            self.assertEqual(index["edition"], "1.2.0")


if __name__ == "__main__":
    unittest.main()
