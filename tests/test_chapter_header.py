"""The built chapter header: counts, rail extraction, track and phone layout."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402

from handbook_toolkit import design, site_chrome  # noqa: E402
from handbook_toolkit.reading_site import (  # noqa: E402
    add_chapter_headers,
    chapter_header_html,
)
from handbook_toolkit.render_resources import RESOURCE_NAMES  # noqa: E402


def fixture_html(*, callout: bool = True, words: int = 470) -> str:
    parts = []
    for index in (1, 2, 3):
        title = "Worked Example" if index == 3 else "Section " + str(index)
        parts.append(
            '<section id="s' + str(index) + '" class="level2"><h2 class="anchored">'
            '<span class="header-section-number">2.' + str(index) + '</span> ' + title
            + '</h2><p>' + ("word " * (words // 3)) + '</p></section>'
        )
    sections = "\n".join(parts)
    rail = ""
    if callout:
        rail = (
            '<div class="callout callout-note no-icon"><div class="callout-header">'
            '<div class="callout-title-container"><span class="screen-reader-only">Note</span>'
            "When to Use This Chapter</div></div><div class=\"callout-body-container callout-body\">"
            "<ul><li>A choice is costly to reverse</li><li>You must compare options</li></ul>"
            "</div></div>"
        )
    return ('<html><body><main id="quarto-document-content">'
            '<header id="title-block-header" class="quarto-title-block"><div class="quarto-title">'
            '<h1 class="title">2&nbsp; Chapter One</h1></div></header>'
            + rail + sections + "</main>"
            '<script id="handbook-chapter-track">void 0;</script></body></html>')


class ChapterHeaderUnitTests(unittest.TestCase):
    def test_counts_breadcrumb_rail_and_track(self) -> None:
        html = fixture_html()
        out = chapter_header_html(html, kind="chapter", number=2, total=5)
        self.assertIn("Chapter 2 of 5", out)
        self.assertIn("2 min read", out)
        self.assertIn("3 sections", out)
        self.assertIn("1 worked example", out)
        self.assertIn("In this chapter", out)
        self.assertEqual(out.count('class="handbook-track-item'), 3)
        self.assertIn('href="#s1"', out)
        self.assertIn('href="#s3"', out)
        self.assertIn("handbook-chapter-rail", out)
        self.assertIn('<p class="handbook-chapter-rail-title">Use this chapter when</p>', out)
        self.assertIn('<p class="handbook-chapter-meta">', out)
        self.assertLess(out.index('class="handbook-chapter-meta"'), out.index('class="handbook-chapter-card"'))
        self.assertLess(out.index('class="handbook-chapter-track"'), out.index('class="handbook-chapter-rail"'))
        self.assertIn("A choice is costly to reverse", out)
        self.assertNotIn("When to Use This Chapter", out)
        self.assertEqual(out.count("A choice is costly to reverse"), 1)

    def test_no_callout_means_no_rail_and_no_worked_chip(self) -> None:
        out = chapter_header_html(fixture_html(callout=False).replace("Worked Example", "Section 3"),
                                  kind="chapter", number=1, total=2)
        self.assertNotIn("handbook-chapter-rail", out)
        self.assertNotIn("worked example", out)
        self.assertIn("3 sections", out)

    def test_appendix_breadcrumb_and_letter(self) -> None:
        out = chapter_header_html(fixture_html(), kind="appendix", number=2, total=3)
        self.assertIn("Appendices", out)
        self.assertIn("Appendix B", out)
        self.assertNotIn("Chapter 2", out)

    def test_add_chapter_headers_skips_front_matter(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("chapter.html", "appendix.html", "front.html"):
                (root / name).write_text(fixture_html(), encoding="utf-8")
            count = add_chapter_headers(root, {
                "chapters": ["chapter.qmd"],
                "appendices": ["appendix.qmd"],
                "front": ["front.qmd"],
            })
            self.assertEqual(count, 2)
            self.assertIn("handbook-chapter-head", (root / "chapter.html").read_text())
            self.assertIn("Appendix A", (root / "appendix.html").read_text())
            self.assertNotIn('class="handbook-chapter-head"', (root / "front.html").read_text())

    def test_a_front_matter_part_listed_under_chapters_keeps_no_header(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("front.html", "chapter.html"):
                (root / name).write_text(fixture_html(), encoding="utf-8")
            count = add_chapter_headers(root, {
                "chapters": ["front.qmd", "chapter.qmd"],
                "appendices": [],
                "front": ["front.qmd"],
            })
            self.assertEqual(count, 1)
            self.assertNotIn('class="handbook-chapter-head"', (root / "front.html").read_text())
            chapter = (root / "chapter.html").read_text()
            self.assertIn("Chapter 1 of 1", chapter)
            self.assertIn('aria-current="step"', chapter)

    def test_a_second_pass_keeps_one_header(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            page = root / "ch1.html"
            page.write_text(fixture_html(), encoding="utf-8")
            groups = {"chapters": ["ch1.qmd"], "appendices": []}
            self.assertEqual(add_chapter_headers(root, groups), 1)
            self.assertEqual(add_chapter_headers(root, groups), 0)
            self.assertEqual(page.read_text(encoding="utf-8").count('class="handbook-chapter-head"'), 1)

    def test_the_script_ships_in_the_render_resources(self) -> None:
        self.assertIn("html/chapter-header.js", RESOURCE_NAMES)


@unittest.skipUnless(shutil.which("quarto"), "Quarto is required for the reading page")
class ChapterHeaderBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        render = support.TOOLS_ROOT / "src/handbook_toolkit/render_data"
        (root / "tokens.css").write_text(design.book_theme_css(), encoding="utf-8")
        (root / "handbook.css").write_text(design.book_layout_css(), encoding="utf-8")
        (root / "reading.css").write_text(design.reading_css(), encoding="utf-8")
        header_script = (render / "html/chapter-header.js").read_text(encoding="utf-8")
        nav_script = (render / "html/reading-nav.js").read_text(encoding="utf-8")
        (root / "header.html").write_text(
            f'<script id="handbook-chapter-track">{header_script}</script>'
            f'<script id="handbook-reading-nav">{nav_script}</script>', encoding="utf-8")
        (root / "ch1.qmd").write_text(
            """\
# Chapter One

::: {.callout-note appearance="simple" icon=false title="When to Use This Chapter"}
- A choice is costly to reverse
- You must compare options
:::

## First Topic

Alpha text.

## Second Topic

Beta text.

<div style="height: 1200px"></div>

## Third Topic

Gamma text.

## Worked Example

A worked example.
""",
            encoding="utf-8",
        )
        (root / "index.qmd").write_text("# Front Page\n\nFront matter.\n", encoding="utf-8")
        (root / "_quarto.yml").write_text(
            """\
project:
  type: book
book:
  title: "Header Fixture"
  chapters: [index.qmd, ch1.qmd]
format:
  html:
    css: [tokens.css, handbook.css, reading.css]
    include-after-body: [header.html]
""",
            encoding="utf-8",
        )
        subprocess.run(["quarto", "render", ".", "--to", "html"], cwd=root, check=True,
                       capture_output=True, text=True, timeout=300)
        cls.site = root / "_book"
        chapter = cls.site / "ch1.html"
        chapter.write_text(chapter_header_html(chapter.read_text(encoding="utf-8"),
                                               kind="chapter", number=2, total=2),
                           encoding="utf-8")
        site_chrome.apply_book_site(cls.site)

    def test_header_track_and_rail(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright is installed by the edition-preview job")
        with support.serve(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 900},
                                        color_scheme="light", reduced_motion="reduce")
                page.goto(base + "ch1.html")
                with self.subTest(width=1280):
                    self.assertEqual(page.locator(".handbook-chapter-head").count(), 1)
                    self.assertIn("Chapter 2 of 2", page.locator(".handbook-chapter-crumb").inner_text())
                    self.assertEqual(page.locator(".handbook-track-item").count(), 4)
                    self.assertEqual(page.locator(".handbook-meta-item--worked").count(), 1)
                    self.assertEqual(page.locator(".handbook-chapter-rail li").count(), 2)
                    self.assertEqual(page.locator("#quarto-document-content .callout").count(), 0)
                    # C2: one column, then a card with the sections beside the rail.
                    card = page.locator(".handbook-chapter-card")
                    self.assertEqual(card.evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"), 2)
                    self.assertEqual(card.evaluate("e=>[...e.children].map(c=>c.className)"),
                                     ["handbook-chapter-track", "handbook-chapter-rail"])
                    # C3: the metadata is one line of text, not boxed chips.
                    self.assertEqual(page.locator(".handbook-chapter-meta").evaluate(
                        "e=>[...e.children].map(c=>getComputedStyle(c).borderTopWidth)"), ["0px"] * 3)
                    # C1: the rail title is a label, never larger than the body text.
                    rail_title = page.locator(".handbook-chapter-rail-title")
                    self.assertEqual(rail_title.evaluate("e => e.tagName"), "P")
                    body = page.evaluate("parseFloat(getComputedStyle(document.body).fontSize)")
                    self.assertLessEqual(rail_title.evaluate("e => parseFloat(getComputedStyle(e).fontSize)"), body)
                    # C2: the track fits its box and no label is cut.
                    self.assertLessEqual(page.locator(".handbook-track-viewport").evaluate(
                        "e => e.scrollWidth - e.clientWidth"), 1)
                    self.assertEqual(page.locator(".handbook-track-item span").evaluate_all(
                        "nodes => nodes.filter(n => n.scrollHeight > n.clientHeight + 1).length"), 0)
                    # C4: no monospace in the header.
                    self.assertEqual(page.evaluate("""() => {
                        const first = (v) => v.split(',')[0].trim().replace(/["']/g, '');
                        const mono = first(getComputedStyle(document.documentElement).getPropertyValue('--font-mono'));
                        return [...document.querySelectorAll('.handbook-chapter-head *')]
                          .filter(e => first(getComputedStyle(e).fontFamily) === mono)
                          .map(e => e.className || e.tagName);
                    }"""), [])
                    page.locator('.handbook-track-item a[href$="#second-topic"]').click()
                    self.assertEqual(page.evaluate("location.hash"), "#second-topic")
                    page.evaluate("document.getElementById('second-topic').scrollIntoView()")
                    page.wait_for_timeout(150)
                    self.assertTrue(page.locator(".handbook-track-item.is-current a")
                                    .get_attribute("href").endswith("#second-topic"))
                    self.assertEqual(page.locator('.handbook-track-item.is-current a')
                                     .get_attribute("aria-current"), "step")
                    self.assertEqual(page.locator(".handbook-track-item a[aria-current]").count(), 1)
                    self.assertEqual(
                        page.locator(".handbook-chapter-head").evaluate(
                            "e=>e.closest('#quarto-document-content') !== null"), True)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 1280)
                page.set_viewport_size({"width": 390, "height": 844})
                page.reload()
                with self.subTest(width=390):
                    card = page.locator(".handbook-chapter-card")
                    self.assertEqual(card.evaluate("e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"), 1)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
                    self.assertEqual(page.locator(".handbook-chapter-rail").count(), 1)
                    self.assertTrue(page.locator(".handbook-phone-bar").is_visible())
                    self.assertTrue(page.locator(".handbook-phone-nav").is_visible())
                page.set_viewport_size({"width": 320, "height": 720})
                page.reload()
                with self.subTest(width=320):
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
                    self.assertTrue(page.locator(".handbook-phone-bar").is_visible())
                    self.assertTrue(page.locator(".handbook-phone-nav").is_visible())
                # A rail without a track keeps no orphan separator, wide or stacked.
                for width in (1280, 390):
                    page.set_viewport_size({"width": width, "height": 900})
                    page.reload()
                    page.evaluate("document.querySelector('.handbook-chapter-track').remove()")
                    with self.subTest(rail_only=width):
                        self.assertEqual(page.locator(".handbook-chapter-rail").evaluate(
                            "e => { const s = getComputedStyle(e); return [s.borderLeftWidth, s.borderTopWidth, s.paddingLeft, s.paddingTop]; }"),
                            ["0px"] * 4)
            finally:
                browser.close()

    def test_search_highlight_keeps_the_rail_text_whole(self) -> None:
        # Change 0145: a search result opened on a phone marked a word in "Use this chapter
        # when"; the run that keeps marked words whole was a bare span, which the rail styled
        # as its square box, so the item shrank to one word per line over the next item.
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright is installed by the edition-preview job")
        palette = (support.SRC / "handbook_toolkit/render_data/html/search-palette.js").read_text(encoding="utf-8")
        with support.serve(self.site) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
                page.goto(base + "ch1.html")
                page.add_script_tag(content=palette)
                # Quarto's highlighter splits the text node and wraps the match in <mark>.
                page.evaluate("""() => document.querySelectorAll('.handbook-chapter-rail li').forEach((item) => {
                    const walker = document.createTreeWalker(item, NodeFilter.SHOW_TEXT);
                    const node = walker.nextNode();
                    const at = node.textContent.indexOf(' ') + 1;
                    const rest = node.splitText(at); rest.splitText(3);
                    const mark = document.createElement('mark'); rest.replaceWith(mark); mark.append(rest);
                })""")
                page.wait_for_timeout(300)
                self.assertEqual(page.locator(".handbook-chapter-rail mark").count(), 2)
                rows = page.locator(".handbook-chapter-rail li").evaluate_all("""items => items.map((li) => {
                    const box = li.firstElementChild.getBoundingClientRect();
                    const text = li.lastElementChild.getBoundingClientRect();
                    return {children: li.children.length, box: Math.round(box.width),
                            share: text.width / li.getBoundingClientRect().width};
                })""")
                for row in rows:
                    self.assertEqual(row["children"], 2, row)
                    self.assertGreater(row["share"], 0.7, row)
                    self.assertLess(row["box"], 30, row)
                # Nothing inside the text is styled as the box.
                self.assertEqual(page.locator(".handbook-chapter-rail li > :last-child *").evaluate_all(
                    "nodes => nodes.filter(n => parseFloat(getComputedStyle(n).borderTopWidth) > 0).length"), 0)
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
