"""The HandbookForge Examples page shows a few library books, not the whole library (0.26.0)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401
from handbookforge import portal_quarto  # noqa: E402


def _book(title: str, published: str, url: str) -> dict:
    return {"title": title, "summary": f"About {title}.", "reading_url": url,
            "latest_release": {"published_at": published,
                               "url": f"https://github.com/o/{title.lower()}/releases/tag/v1.0.0"}}


class ExamplesPageTests(unittest.TestCase):
    def test_newest_two_books_and_a_link_to_the_library(self) -> None:
        books = [_book("Alpha", "2026-11-01", "https://o.github.io/alpha/"),
                 _book("Beta", "2026-12-08", "https://o.github.io/beta/"),
                 _book("Gamma", "2026-12-09", "https://o.github.io/gamma/"),
                 _book("Sample", "2026-12-10", portal_quarto.SAMPLE_URL)]
        page = portal_quarto._examples_page(books)
        self.assertIn("Gamma", page)
        self.assertIn("Beta", page)
        self.assertNotIn(">Alpha<", page)
        self.assertNotIn(">Sample<", page)
        self.assertLess(page.index("Gamma"), page.index("Beta"))
        self.assertIn("See all 3 handbooks in the library", page)
        self.assertIn(portal_quarto.SITE_URL + "#library", page)

    def test_empty_library(self) -> None:
        page = portal_quarto._examples_page([])
        self.assertIn("No handbook is listed in the library yet.", page)
        self.assertNotIn("See all", page)


if __name__ == "__main__":
    unittest.main()
