"""The book's web home page: the shared hero and the parts as cards (owner decision 2026-12-15)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from handbookforge import reading_site

HOME = """<html><head><title>Book</title></head><body><header id="quarto-header"></header>
<div id="quarto-content"><main id="quarto-document-content">
<header id="title-block-header" class="quarto-title-block default"><div class="quarto-title">
<h1 class="title">The Book</h1><p class="subtitle lead">What it is for</p></div>
<div class="quarto-title-meta"><div><div class="quarto-title-meta-heading">Author</div>
<div class="quarto-title-meta-contents"><p>A. Author</p></div></div></div></header>
<div class="handbook-cover">
<p><strong>Edition 1.2.0</strong> · December 2026 · Released edition</p>
<p>CC BY-SA 4.0</p>
<div class="cover-actions">
<p><a class="btn btn-primary" href="manuscript/front/intro.html">Start reading</a>
<a class="btn btn-outline-primary" href="https://e.org/book.pdf">PDF</a></p>
</div>
</div>
</main></div></body></html>"""


def page(title: str) -> str:
    return f'<html><body><h1 class="title"><span class="chapter-number">1</span> {title}</h1></body></html>'


class BookHomeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        (self.out / "index.html").write_text(HOME, encoding="utf-8")
        for name, title in (("front/intro", "Introduction"), ("chapters/ch01", "First"), ("chapters/ch02", "Second")):
            path = self.out / "manuscript" / f"{name}.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(page(title), encoding="utf-8")
        self.groups = {"front": ["manuscript/front/intro.qmd"],
                       "chapters": ["manuscript/chapters/ch01.qmd", "manuscript/chapters/ch02.qmd"],
                       "appendices": []}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_cover_moves_into_the_hero_and_parts_become_cards(self) -> None:
        self.assertTrue(reading_site.apply_book_home(self.out, self.groups, library="https://e.org/hub/"))
        html = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("handbook-cover", html)
        self.assertNotIn("title-block-header", html)
        band = html[html.index('<section class="site-hero site-hero-home">'):html.index('<div id="quarto-content"')]
        self.assertIn('<a href="https://e.org/hub/">Library</a><span aria-current="page">The Book</span>', band)
        self.assertIn('<p class="site-hero-lead">What it is for</p>', band)
        for fact in ("<dt>Author</dt><dd>A. Author</dd>", "<dt>Edition</dt><dd>1.2.0</dd>",
                     "<dt>Status</dt><dd>Released edition</dd>", "<dt>Licence</dt><dd>CC BY-SA 4.0</dd>"):
            self.assertIn(fact, band)
        self.assertIn('<a class="site-btn" href="manuscript/front/intro.html">Start reading</a>', band)
        self.assertIn('<a class="site-btn site-btn-ghost" href="https://e.org/book.pdf">PDF</a>', band)
        self.assertIn('<span class="site-card-who">2 chapters</span><h3>Chapters</h3><p>First to Second</p>', html)
        self.assertIn('href="manuscript/front/intro.html"><span class="site-card-who">1 page</span>', html)
        self.assertNotIn("Appendices", html)
        self.assertIn('<style id="site-components">', html)
        self.assertFalse(reading_site.apply_book_home(self.out, self.groups))  # once only

    def test_chapters_are_not_touched(self) -> None:
        chapter = self.out / "manuscript" / "chapters" / "ch01.html"
        before = chapter.read_text(encoding="utf-8")
        reading_site.apply_book_home(self.out, self.groups)
        self.assertEqual(chapter.read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
