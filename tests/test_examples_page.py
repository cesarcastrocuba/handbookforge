"""The HandbookForge Examples page shows one card per library series."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401
from handbookforge import portal_quarto  # noqa: E402


def _book(title: str, url: str, series: dict | None = None) -> dict:
    book = {"title": title, "summary": f"About {title}.", "reading_url": url,
            "latest_release": {"published_at": "2026-12-01",
                               "url": f"https://github.com/o/{title.lower()}/releases/tag/v1.0.0"}}
    if series:
        book["series"] = series
    return book


class ExamplesPageTests(unittest.TestCase):
    def test_one_card_per_series_in_position_order(self) -> None:
        sec = {"id": "security", "title": "Security trilogy"}
        arch = {"id": "architecture", "title": "Architecture trilogy"}
        books = [_book("Delta", "https://o.github.io/delta/", {**sec, "position": 2}),
                 _book("Gamma", "https://o.github.io/gamma/", {**sec, "position": 1}),
                 _book("Beta", "https://o.github.io/beta/", {**arch, "position": 2}),
                 _book("Alpha", "https://o.github.io/alpha/", {**arch, "position": 1}),
                 _book("Loose", "https://o.github.io/loose/"),
                 _book("Sample", portal_quarto.SAMPLE_URL)]
        for book in books[:2]:
            book["categories"] = ["security"]
        page = portal_quarto._examples_page(books)
        self.assertEqual(page.count('class="example-book example-series"'), 3)
        self.assertIn("2 handbooks: Alpha · Beta", page)
        self.assertIn("2 handbooks: Gamma · Delta", page)
        self.assertIn("1 handbook: Loose", page)
        self.assertNotIn("Sample", page.split("The library")[-1].split("The template")[0])
        self.assertIn(portal_quarto.SITE_URL + "?topic=security#library", page)
        order = [page.index(text) for text in ("Architecture trilogy", "Security trilogy", "Other handbooks")]
        self.assertEqual(order, sorted(order))

    def test_empty_library(self) -> None:
        page = portal_quarto._examples_page([])
        self.assertIn("No handbook is listed in the library yet.", page)


if __name__ == "__main__":
    unittest.main()
