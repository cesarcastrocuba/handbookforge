"""The HandbookForge Examples page lists every library book, grouped by series."""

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
    def test_every_book_by_series_in_position_order(self) -> None:
        sec = {"id": "security", "title": "Security trilogy"}
        arch = {"id": "architecture", "title": "Architecture trilogy"}
        books = [_book("Delta", "https://o.github.io/delta/", {**sec, "position": 2}),
                 _book("Gamma", "https://o.github.io/gamma/", {**sec, "position": 1}),
                 _book("Beta", "https://o.github.io/beta/", {**arch, "position": 2}),
                 _book("Alpha", "https://o.github.io/alpha/", {**arch, "position": 1}),
                 _book("Loose", "https://o.github.io/loose/"),
                 _book("Sample", portal_quarto.SAMPLE_URL)]
        page = portal_quarto._examples_page(books)
        for title in ("Alpha", "Beta", "Gamma", "Delta", "Loose"):
            self.assertIn(f">{title}<", page)
        self.assertNotIn(">Sample<", page)
        order = [page.index(text) for text in
                 ("Architecture trilogy", ">Alpha<", ">Beta<", "Security trilogy", ">Gamma<", ">Delta<",
                  "Other handbooks", ">Loose<")]
        self.assertEqual(order, sorted(order))

    def test_empty_library(self) -> None:
        page = portal_quarto._examples_page([])
        self.assertIn("No handbook is listed in the library yet.", page)


if __name__ == "__main__":
    unittest.main()
