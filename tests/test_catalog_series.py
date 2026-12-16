"""Series in the catalog and the library (catalog schema 1.3)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402
from handbookforge import portal_markup  # noqa: E402
from handbookforge.catalog import validate_catalog  # noqa: E402
from handbookforge.validation import load_schema  # noqa: E402

FIXTURE = support.REPO_ROOT / "tests/fixtures/catalog.json"
TRILOGY = {"enterprise-architecture-handbook": 1, "solutions-architecture-handbook": 2,
           "software-architecture-handbook": 3}


def trilogy() -> dict:
    document = json.loads(FIXTURE.read_text(encoding="utf-8"))
    document["schema_version"] = "1.3"
    for book in document["books"]:
        if book["slug"] in TRILOGY:
            book["series"] = {"id": "architecture", "title": "Architecture trilogy",
                              "position": TRILOGY[book["slug"]]}
    return document


class SeriesValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.schema = load_schema(support.SCHEMAS / "catalog.schema.json")

    def tearDown(self) -> None:
        self._temp.cleanup()

    def check(self, document: dict):
        path = support.write_json(Path(self._temp.name) / "catalog.json", document)
        return validate_catalog(path, self.schema)

    def messages(self, document: dict) -> list[str]:
        return [issue.message for issue in self.check(document).issues]

    def test_a_trilogy_is_valid(self) -> None:
        result = self.check(trilogy())
        self.assertTrue(result.ok, [str(issue) for issue in result.issues])

    def test_series_need_schema_1_3(self) -> None:
        document = trilogy()
        document["schema_version"] = "1.2"
        self.assertIn("series require catalog schema_version 1.3 or later", self.messages(document))

    def test_one_title_and_unique_positions(self) -> None:
        document = trilogy()
        books = [b for b in document["books"] if "series" in b]
        books[1]["series"]["title"] = "Another title"
        books[2]["series"]["position"] = books[0]["series"]["position"]
        messages = " ".join(self.messages(document))
        self.assertIn("is titled 'Architecture trilogy' elsewhere", messages)
        self.assertIn("position 1 of 'architecture'", messages)

    def test_schema_rejects_a_malformed_series(self) -> None:
        document = trilogy()
        document["books"][0]["series"] = {"id": "Architecture", "title": "", "position": 0}
        self.assertFalse(self.check(document).ok)

    def test_1_3_still_requires_authors(self) -> None:
        document = trilogy()
        del document["books"][0]["authors"]
        self.assertFalse(self.check(document).ok)


class SeriesPortalTests(unittest.TestCase):
    def test_series_books_are_together_in_position_order(self) -> None:
        books = trilogy()["books"]
        ordered = [book["slug"] for book in portal_markup.series_order(books)]
        self.assertEqual(ordered, ["enterprise-architecture-handbook", "solutions-architecture-handbook",
                                   "software-architecture-handbook", "handbook-authoring-and-publishing"])

    def test_a_card_names_its_series_and_place(self) -> None:
        books = trilogy()["books"]
        sizes = portal_markup.series_sizes_of(books)
        solutions = next(book for book in books if book["slug"] == "solutions-architecture-handbook")
        html = portal_markup.card(solutions, sizes)
        self.assertIn('<p class="series" data-series="architecture"><span class="series-title">Architecture '
                      'trilogy</span><span>Book 2 of 3</span></p>', html)
        self.assertLess(html.index('class="series"'), html.index("<h2>"))

    def test_books_without_a_series_are_unchanged(self) -> None:
        document = json.loads(FIXTURE.read_text(encoding="utf-8"))
        books = document["books"]
        self.assertEqual(portal_markup.series_order(books), books)
        self.assertNotIn('class="series"', portal_markup.card(copy.deepcopy(books[0])))
        page = portal_markup.library_page(books)
        self.assertNotIn('class="series"', page)
        self.assertIn('class="series"', portal_markup.library_page(trilogy()["books"]))


if __name__ == "__main__":
    unittest.main()
