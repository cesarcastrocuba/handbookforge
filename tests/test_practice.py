"""Cards and quiz questions from the study data, one way for every study product (HF-DEC-010)."""

from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.practice import (  # noqa: E402
    add_practice,
    chapter_cards,
    chapter_questions,
    masked_meaning,
    term_where,
)

CHAPTER = {
    "number": 1,
    "title": "Basics",
    "sections": [
        {"section": "1.1", "title": "Alpha", "id": "sec-alpha", "level": 2},
        {"section": "1.1.1", "title": "First", "level": 3},
        {"section": "1.2", "title": "Beta", "id": "sec-beta", "level": 2},
    ],
    "terms": [
        {"term": "Alpha", "meaning": "The first thing.", "sections": ["1.1.1"]},
        {"term": "Beta", "meaning": "The second thing.", "sections": ["1.2"]},
        {"term": "Gamma", "meaning": "The third thing.", "sections": ["1.2"]},
        {"term": "Delta", "meaning": "The fourth thing.", "sections": ["2.1"]},
    ],
    "pitfalls": [
        {"name": "Skipping tests", "text": "Skipping tests. Teams skip tests. Run them in CI.",
         "fix": "Teams skip tests. Run them in CI.", "where": {"section": "1.1", "title": "Alpha", "id": "sec-alpha"}},
        {"name": "Big releases", "text": "Big releases. Releases grow. Ship small changes.",
         "fix": "Releases grow. Ship small changes.", "where": {"section": "1.2", "title": "Beta", "id": "sec-beta"}},
    ],
    "decisions": [
        {"question": "Choose a store.",
         "options": [{"option": "Files", "choose_when": "Few writers", "consequences": "Simple; no queries"},
                     {"option": "Database", "choose_when": "Many writers", "consequences": "Queries; one more system"}],
         "where": {"section": "1.2", "title": "Beta", "id": "sec-beta"}},
    ],
}


class PracticeTest(unittest.TestCase):
    def test_term_where_finds_the_title_and_the_nearest_anchor(self) -> None:
        self.assertEqual(term_where(CHAPTER, CHAPTER["terms"][0]), {"section": "1.1.1", "title": "First", "id": "sec-alpha"})
        self.assertIsNone(term_where(CHAPTER, CHAPTER["terms"][3]))

    def test_cards_quote_the_book(self) -> None:
        cards = chapter_cards(CHAPTER, "en")
        self.assertEqual([c["kind"] for c in cards], ["terms"] * 4 + ["pitfalls"] * 2 + ["decisions"])
        self.assertEqual(cards[4]["back"], "Run them in CI.")
        self.assertEqual(cards[-1]["back"], "Files: when Few writers; Database: when Many writers")
        self.assertEqual(cards[0]["where"]["id"], "sec-alpha")

    def test_questions_alternate_kinds_and_explain_the_answer(self) -> None:
        questions = chapter_questions(CHAPTER, [], "en", seed=1)
        self.assertEqual([q["kind"] for q in questions[:3]], ["terms", "pitfalls", "decisions"])
        decision = questions[2]
        self.assertEqual(decision["context"], "1.2 Beta")
        self.assertEqual(decision["explanation"], "Files: Simple; no queries\nDatabase: Queries; one more system")
        pitfall = questions[1]
        self.assertIn(pitfall["options"][pitfall["answer"]], {"Run them in CI.", "Ship small changes."})
        for question in questions:
            self.assertGreaterEqual(len(question["options"]), 2)
            self.assertLess(question["answer"], len(question["options"]))

    def test_same_seed_same_questions(self) -> None:
        self.assertEqual(chapter_questions(CHAPTER, [], "en", 3), chapter_questions(CHAPTER, [], "en", 3))

    def test_spanish_books_get_spanish_prompts(self) -> None:
        self.assertTrue(chapter_questions(CHAPTER, [], "es", 1)[0]["question"].startswith("¿Qué término es este?"))

    def test_masked_meaning_hides_the_term(self) -> None:
        self.assertEqual(masked_meaning("Identity provider (IdP)", "Identity provider: the service an IdP runs."),
                         "The service an ____ runs.")

    def test_add_practice_records_the_seed(self) -> None:
        data = add_practice({"language": "en", "glossary": [], "chapters": [copy.deepcopy(CHAPTER)]}, seed=7)
        self.assertEqual(data["seed"], 7)
        self.assertTrue(data["chapters"][0]["cards"] and data["chapters"][0]["questions"])


if __name__ == "__main__":
    unittest.main()
