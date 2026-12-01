"""The search command palette on a real Quarto book and the shared assets."""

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

from handbook_toolkit import design  # noqa: E402
from handbook_toolkit.render_resources import RESOURCE_NAMES  # noqa: E402


def _palette_assets(directory: Path) -> None:
    render = support.TOOLS_ROOT / "src/handbook_toolkit/render_data"
    (directory / "tokens.css").write_text(design.book_theme_css(), encoding="utf-8")
    (directory / "handbook.css").write_text(design.book_layout_css(), encoding="utf-8")
    script = (render / "html/search-palette.js").read_text(encoding="utf-8")
    (directory / "palette.html").write_text(
        f'<script id="handbook-search-palette">{script}</script>', encoding="utf-8")


class SearchPaletteAssetTests(unittest.TestCase):
    def test_the_palette_script_ships_in_the_render_resources(self) -> None:
        self.assertIn("html/search-palette.js", RESOURCE_NAMES)


@unittest.skipUnless(shutil.which("quarto"), "Quarto is required for the search index")
class SearchPaletteBookBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        _palette_assets(root)
        (root / "_quarto.yml").write_text(
            """\
project:
  type: book
book:
  title: "Search Fixture"
  author: "Fixture"
  chapters: [index.qmd, ch1.qmd]
  search:
    type: overlay
    limit: 50
    collapse-after: 0
    show-item-context: parent
    keyboard-shortcut: []
format:
  html:
    css: [tokens.css, handbook.css]
    include-after-body: [palette.html]
""",
            encoding="utf-8",
        )
        (root / "index.qmd").write_text(
            "# Search Fixture\n\nWelcome to the fixture handbook. Alpha beta gamma.\n\n"
            "## First Section\n\nAlpha appears in a section about search palettes.\n",
            encoding="utf-8",
        )
        (root / "ch1.qmd").write_text(
            "# Chapter One\n\n## Alpha Topic\n\nAlpha beta gamma discuss the command palette.\n\n"
            "## Beta Topic\n\nBeta is another section with a short excerpt.\n",
            encoding="utf-8",
        )
        subprocess.run(["quarto", "render", ".", "--to", "html"], cwd=root, check=True,
                       capture_output=True, text=True, timeout=300)
        cls.site = root / "_book"

    def test_search_palette_groups_highlights_and_traps_focus(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright is installed by the edition-preview job")
        with support.serve(self.site) as base, sync_playwright() as playwright:
            for engine in ("chromium", "firefox", "webkit"):
                browser = getattr(playwright, engine).launch()
                try:
                    page = browser.new_page(viewport={"width": 1280, "height": 900},
                                            color_scheme="light", reduced_motion="reduce")
                    page.goto(base + "index.html")
                    page.wait_for_timeout(300)
                    page.keyboard.press("Control+k")
                    with self.subTest(engine=engine):
                        self.assertEqual(page.locator(".search-palette:not([hidden])").count(), 1)
                        page.locator(".search-palette-input").fill("alpha")
                        page.wait_for_selector(".search-palette-result")
                        groups = page.locator(".search-palette-group").all_inner_texts()
                        self.assertTrue(any("CHAPTERS AND APPENDICES" in group for group in groups), groups)
                        self.assertTrue(any("SECTIONS" in group for group in groups), groups)
                        self.assertGreater(page.locator(".search-palette-mark").count(), 0)
                        for index in range(page.locator(".search-palette-result").count()):
                            result = page.locator(".search-palette-result").nth(index)
                            self.assertTrue(result.locator(".search-palette-title").inner_text())
                            self.assertTrue(result.locator(".search-palette-where").inner_text())
                            self.assertTrue(result.locator(".search-palette-excerpt").inner_text())
                        page.keyboard.press("Escape")
                        self.assertEqual(page.locator(".search-palette[hidden]").count(), 1)
                        page.keyboard.press("Control+k")
                        page.locator(".search-palette-input").fill("alpha")
                        page.wait_for_selector(".search-palette-result")
                        page.keyboard.press("Enter")
                        page.wait_for_url(re.compile(r".*q=alpha.*"))
                finally:
                    browser.close()

            browser = playwright.chromium.launch()
            try:
                context = browser.new_context(viewport={"width": 390, "height": 844},
                                              color_scheme="dark", reduced_motion="reduce")
                try:
                    page = context.new_page()
                    page.goto(base + "index.html")
                    page.wait_for_timeout(300)
                    page.keyboard.press("/")
                    dialog = page.locator(".search-palette-dialog").bounding_box()
                    self.assertEqual(dialog["x"], 0)
                    self.assertEqual(dialog["width"], 390)
                    self.assertGreaterEqual(dialog["height"], 800)
                    self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)
                    page.locator(".search-palette-input").fill("alpha")
                    page.wait_for_selector(".search-palette-result")
                    self.assertGreater(page.locator(".search-palette-mark").count(), 0)
                finally:
                    context.close()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
