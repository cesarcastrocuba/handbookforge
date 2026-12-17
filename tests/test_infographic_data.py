"""Infographic figures in the study data (HF-DEC-010, DiagramForge DG-DEC-006)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.infographic import chapter_infographic, takeaway_clauses, with_links  # noqa: E402

CHAPTER = {
    "number": 6,
    "title": "Identity",
    "id": "sec-identity",
    "sections": [
        {"section": "6.1", "title": "Fabric", "id": "sec-fabric", "level": 2, "summary": "A fabric is a set."},
        {"section": "6.1.1", "title": "Sources", "level": 3},
        {"section": "6.2", "title": "Assurance", "id": "sec-assurance", "level": 2},
    ],
    "key_takeaway": "Design identity as a fabric; set assurance by risk; and defend identity systems.",
    "decisions": [
        {"question": "Choose the topology.", "where": {"section": "6.1", "title": "Fabric", "id": "sec-fabric"},
         "options": [{"option": "One provider", "choose_when": "Mostly cloud", "consequences": "One policy point"},
                     {"option": "Broker", "choose_when": "Acquisitions", "consequences": "More to run"}]},
        {"question": "Only one option.", "options": [{"option": "Alone"}]},
    ],
}


class InfographicDataTest(unittest.TestCase):
    def test_steps_cycle_and_one_compare_per_decision(self) -> None:
        figures = chapter_infographic(CHAPTER, "en")
        self.assertEqual([f["type"] for f in figures], ["steps", "cycle", "compare"])
        steps, cycle, compare = figures
        self.assertEqual(steps["title"], "Chapter 6 in 2 steps")
        self.assertEqual(steps["items"][0], {"label": "Fabric", "text": "6.1", "note": "A fabric is a set.",
                                             "where": {"section": "6.1", "title": "Fabric", "id": "sec-fabric"}})
        self.assertEqual([i["label"] for i in cycle["items"]],
                         ["Design identity as a fabric", "Set assurance by risk", "Defend identity systems"])
        self.assertEqual(compare["items"][0]["text"], "Choose when: Mostly cloud")
        self.assertEqual(compare["items"][0]["note"], "One policy point")

    def test_spanish_titles(self) -> None:
        self.assertEqual(chapter_infographic(CHAPTER, "es")[0]["title"], "El capítulo 6 en 2 pasos")

    def test_takeaway_clauses_keep_the_book_words(self) -> None:
        self.assertEqual(takeaway_clauses("a; and b; or c."), ["A", "B", "C"])

    def test_with_links_turns_where_into_links(self) -> None:
        figure = chapter_infographic(CHAPTER, "en")[0]
        linked = with_links(figure, lambda where: f"page.html#{where['id']}" if where else "page.html")
        self.assertEqual(linked["items"][0]["link"], "page.html#sec-fabric")
        self.assertNotIn("where", linked["items"][0])
        cycle = with_links(chapter_infographic(CHAPTER, "en")[1], lambda where: "page.html" if where is None else None)
        self.assertEqual(cycle["items"][0]["link"], "page.html")


if __name__ == "__main__":
    unittest.main()
