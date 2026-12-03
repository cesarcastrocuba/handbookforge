"""The reading chrome written into the built HTML (change 0130)."""
from __future__ import annotations

from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401

from handbook_toolkit import site_chrome  # noqa: E402

BOOK_PAGE = """<!DOCTYPE html>
<html><head><title>Two – Probe Book</title></head>
<body class="nav-sidebar floating nav-fixed">
<a id="quarto-skip-link" class="visually-hidden-focusable" href="#quarto-document-content">Skip</a>
<header id="quarto-header" class="headroom fixed-top"><nav class="navbar">
<a class="navbar-brand" href="../index.html"><span class="navbar-title">Probe Book</span></a>
<ul class="navbar-nav navbar-nav-scroll ms-auto">
<li class="nav-item"><a class="nav-link" href="https://example.org/hub/"><span class="menu-text">Handbook Hub</span></a></li>
<li class="nav-item"><a class="nav-link" href="https://github.com/x/y" aria-label="Source on GitHub"><span class="menu-text"><span class="source-link">Source</span></span></a></li>
</ul>
<div class="quarto-navbar-tools">
    <a href="https://github.com/x/y" title="Source Code" class="quarto-navigation-tool px-1" aria-label="Source Code"><i class="bi bi-github"></i></a>
</div>
</nav></header>
<div id="quarto-content" class="quarto-container page-columns">
<nav id="quarto-sidebar" class="sidebar collapse collapse-horizontal quarto-sidebar-collapse-item sidebar-navigation floating overflow-auto">
<div class="sidebar-menu-container">
<ul class="list-unstyled mt-1">
<li class="sidebar-item">
<div class="sidebar-item-container">
<a href="../index.html" class="sidebar-item-text sidebar-link"><span class="menu-text">Probe Book</span></a>
</div>
</li>
<li class="sidebar-item sidebar-item-section">
<div class="sidebar-item-container">
<button type="button" class="sidebar-item-text sidebar-item-toggle sidebar-link text-start" data-bs-toggle="collapse" data-bs-target="#s1" aria-controls="s1" aria-expanded="true">
<span class="menu-text" id="s1-label">Chapters</span><i class="bi bi-chevron-right" aria-hidden="true"></i></button>
</div>
<ul class="collapse list-unstyled sidebar-section depth1 show">
<li class="sidebar-item"><div class="sidebar-item-container">
<a href="./one.html" class="sidebar-item-text sidebar-link"><span class="menu-text"><span class="chapter-number">1</span>  One</span></a>
</div></li>
<li class="sidebar-item"><div class="sidebar-item-container">
<a href="./two.html" class="sidebar-item-text sidebar-link active"><span class="menu-text"><span class="chapter-number">2</span>  Two</span></a>
</div></li>
</ul></li>
</ul></div></nav>
<main class="content" id="quarto-document-content">
<h1 class="title"><span class="chapter-number">2</span>  Two</h1>
<nav class="page-navigation">
<div class="nav-page nav-page-previous"><a href="./one.html" class="pagination-link"><span class="nav-page-text"><span class="chapter-number">1</span>  One</span></a></div>
<div class="nav-page nav-page-next"><a href="./three.html" class="pagination-link"><span class="nav-page-text">Three &amp; Four</span></a></div>
</nav>
</main></div>
<script id="handbook-reading-nav"></script>
</body></html>
"""

GUIDE_PAGE = """<!DOCTYPE html>
<html><head><title>Agents – Handbook Hub</title></head>
<body class="portal-guide">
<header id="quarto-header" class="headroom fixed-top"></header>
<div id="quarto-content" class="page-columns page-full">
<main class="content" id="quarto-document-content">
<h1 class="title">Work with AI agents</h1>
<section id="tools" class="level2"><h2>Six tools</h2><p>Text.</p></section>
<h2>Write it down</h2>
<h2 class="faq-anchor" id="q1">A question?</h2>
<div class="callout callout-note"><h2>Inside a callout</h2></div>
<h2>Write it down</h2>
</main></div>
</body></html>
"""

GROUPS = [("Get started", [("how-it-works", "How it works"), ("agents", "Work with AI agents")]),
          ("Reference", [("faq", "Questions and answers")])]
ORDER = [slug_title for _, items in GROUPS for slug_title in items]
SITE = [("Library", "index.html#library"), ("Handbook Hub on GitHub", "https://github.com/x/hub")]


class SharedMarkupTests(unittest.TestCase):
    def test_book_menu_drives_the_quarto_sidebar_and_portal_menu_the_drawer(self):
        book = site_chrome.menu_button("book")
        portal = site_chrome.menu_button("portal")
        self.assertIn('data-bs-target=".quarto-sidebar-collapse-item"', book)
        self.assertNotIn("data-handbook-drawer", book)
        self.assertIn("data-handbook-drawer", portal)
        self.assertIn('aria-controls="handbook-guide-sidebar"', portal)
        for markup in (book, portal):
            self.assertIn('aria-label="Open navigation"', markup)
            self.assertNotIn(" btn ", markup)

    def test_phone_bar_has_menu_title_theme_and_search_in_the_desktop_order(self):
        bar = site_chrome.phone_bar('A <b> "title"', "index.html", "book")
        order = [bar.find(token) for token in
                 ("handbook-phone-menu", "handbook-phone-title", "quarto-color-scheme-toggle", "data-handbook-search")]
        self.assertEqual(order, sorted(order))
        self.assertIn("A &lt;b&gt; &quot;title&quot;", bar)
        self.assertIn('id="handbook-phone-progress"', bar)

    def test_phone_nav_is_empty_without_neighbours_and_escapes_titles(self):
        self.assertEqual(site_chrome.phone_nav(None, None), "")
        nav = site_chrome.phone_nav(None, ("b.html", "B & C"))
        self.assertNotIn("handbook-phone-back", nav)
        self.assertIn("Next: B &amp; C", nav)
        self.assertIn('aria-label="Next: B &amp; C"', nav)

    def test_site_links_are_omitted_when_there_are_none(self):
        self.assertEqual(site_chrome.site_links([]), "")
        links = site_chrome.site_links(SITE)
        self.assertIn('<a href="index.html#library"><i class="bi bi-collection" aria-hidden="true"></i>'
                      '<span>Library</span></a>', links)
        # The GitHub link gets the GitHub mark even though its text also names the hub.
        self.assertIn('<i class="bi bi-github" aria-hidden="true"></i><span>Handbook Hub on GitHub</span>', links)
        self.assertEqual(site_chrome.site_links([("Elsewhere", "x.html")]).count("<i "), 0)


class BookChromeTests(unittest.TestCase):
    def setUp(self):
        self.html = site_chrome.apply_book_chrome(BOOK_PAGE)

    def test_bars_are_written_after_the_header_and_at_the_end_of_the_body(self):
        html = self.html
        self.assertLess(html.find('id="quarto-skip-link"'), html.find('id="quarto-header"'))
        self.assertLess(html.find("</header>"), html.find('id="handbook-phone-bar"'))
        self.assertLess(html.find('id="handbook-phone-bar"'), html.find('id="quarto-content"'))
        self.assertLess(html.find('id="handbook-reading-nav"'), html.find('id="handbook-phone-nav"'))
        self.assertLess(html.find('id="handbook-phone-nav"'), html.find("</body>"))
        self.assertIn('class="handbook-phone-title" href="../index.html" title="2 Two">2 Two</a>', html)
        self.assertIn('aria-label="Back: One">Back</a>', html)
        self.assertIn("<span>Next: Three &amp; Four</span>", html)

    def test_the_first_render_waits_for_the_bottom_bar_unless_motion_is_reduced(self):
        head = self.html[:self.html.find("</head>")]
        self.assertEqual(head.count('rel="expect"'), 1)
        self.assertIn('href="#handbook-phone-nav" blocking="render" '
                      'media="(prefers-reduced-motion: no-preference)"', head)

    def test_sidebar_drops_the_cover_entry_and_marks_counts_and_progress(self):
        sidebar = self.html[self.html.find('<nav id="quarto-sidebar"'):self.html.find("<main")]
        self.assertIn('class="handbook-nav sidebar', sidebar)
        self.assertNotIn('href="../index.html"', sidebar)
        self.assertEqual(re.findall(r'<span class="chapter-number">(\d+)</span>', sidebar), ["01", "02"])
        self.assertIn('sidebar-link active" aria-current="page">', sidebar)
        self.assertEqual(sidebar.count('class="handbook-nav-dot"'), 2)
        self.assertIn('class="handbook-nav-count" data-handbook-read-count aria-hidden="true">0/2</span>', sidebar)
        self.assertIn("0 of 2 read", sidebar)
        self.assertIn('class="handbook-nav-progress-count" aria-hidden="true">0 / 2</span>', sidebar)
        # The navbar links reach the phone drawer with their icons (change 0136).
        self.assertIn('<a href="https://example.org/hub/"><i class="bi bi-house" aria-hidden="true"></i>'
                      '<span>Handbook Hub</span></a>', sidebar)
        self.assertIn('<a href="https://github.com/x/y"><i class="bi bi-github" aria-hidden="true"></i>'
                      '<span>Source</span></a>', sidebar)

    def test_the_desktop_navbar_gets_icons_and_one_repository_link(self):
        header = self.html[self.html.find('<header id="quarto-header"'):self.html.find('</header>')]
        self.assertIn('<i class="bi bi-house" aria-hidden="true"></i><span class="menu-text">Handbook Hub', header)
        self.assertIn('<i class="bi bi-github" aria-hidden="true"></i><span class="menu-text"><span class="source-link">', header)
        # Quarto's own GitHub icon opened the same repository as Source.
        self.assertNotIn('title="Source Code"', header)
        self.assertEqual(site_chrome.navbar_icons(self.html), self.html)

    def test_the_home_keeps_one_level_one_heading(self):
        page = ('<header id="title-block-header" class="quarto-title-block"><h1 class="title">T</h1></header>'
                '<header id="title-block-header">\n</header><section class="home-hero"><h1>T</h1></section>')
        self.assertEqual(site_chrome.home_title(page), '<section class="home-hero"><h1>T</h1></section>')
        guide = '<header id="title-block-header"><h1>Guide</h1></header>'
        self.assertEqual(site_chrome.home_title(guide), guide)

    def test_site_icons_match_whole_words(self):
        self.assertIn("bi-github", site_chrome._site_icon("Source ★ 12"))
        self.assertIn("bi-download", site_chrome._site_icon("Downloads"))
        self.assertEqual(site_chrome._site_icon("Get started"), "")

    def test_a_site_without_a_brand_link_gets_a_plain_title(self):
        """A single-chapter pilot has no cover: the title must not link to a missing index.html."""
        page = re.sub(r'<a class="navbar-brand"[^>]*>.*?</a>', "", BOOK_PAGE, flags=re.S)
        html = site_chrome.apply_book_chrome(page)
        self.assertIn('<span class="handbook-phone-title" title="2 Two">2 Two</span>', html)
        self.assertNotIn('class="handbook-phone-title" href=', html)

    def test_the_transform_is_idempotent_and_skips_pages_without_a_sidebar(self):
        self.assertEqual(site_chrome.apply_book_chrome(self.html), self.html)
        plain = "<html><head></head><body><p>No sidebar</p></body></html>"
        self.assertEqual(site_chrome.apply_book_chrome(plain), plain)

    def test_apply_book_site_rewrites_only_book_pages(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "two.html").write_text(BOOK_PAGE, encoding="utf-8")
            (root / "plain.html").write_text("<html><body></body></html>", encoding="utf-8")
            self.assertEqual(site_chrome.apply_book_site(root), 1)
            self.assertEqual(site_chrome.apply_book_site(root), 0)
            self.assertIn('id="handbook-phone-bar"', (root / "two.html").read_text(encoding="utf-8"))


class PortalChromeTests(unittest.TestCase):
    def test_guide_sections_reuse_section_ids_add_missing_ones_and_skip_questions(self):
        html, sections = site_chrome.guide_sections(GUIDE_PAGE)
        self.assertEqual(sections, [("tools", "Six tools"), ("write-it-down", "Write it down"),
                                    ("write-it-down-2", "Write it down")])
        self.assertIn('<h2 id="write-it-down">Write it down</h2>', html)
        self.assertIn('<h2 id="write-it-down-2">Write it down</h2>', html)
        self.assertIn("<h2>Six tools</h2>", html)

    def test_a_guide_page_gets_the_rail_with_its_sections_and_the_guide_order(self):
        html = site_chrome.apply_portal_chrome(GUIDE_PAGE, current="agents", groups=GROUPS,
                                               order=ORDER, site=SITE)
        self.assertIn('<div id="quarto-content" class="page-columns page-full handbook-guide-layout">'
                      '<nav id="handbook-guide-sidebar" class="handbook-guide-sidebar handbook-nav"', html)
        self.assertIn('aria-current="page" href="agents.html">Work with AI agents</a>', html)
        self.assertIn('<li><a href="#tools">Six tools</a></li>', html)
        self.assertIn('class="handbook-phone-title" href="index.html" title="Work with AI agents"', html)
        self.assertIn('href="how-it-works.html" aria-label="Back: How it works"', html)
        self.assertIn("Next: Questions and answers", html)
        self.assertIn("data-handbook-drawer", html)
        self.assertEqual(site_chrome.apply_portal_chrome(html, current="agents", groups=GROUPS,
                                                         order=ORDER, site=SITE), html)

    def test_the_home_gets_only_the_drawer_and_no_bottom_bar(self):
        home = GUIDE_PAGE.replace('class="portal-guide"', 'class="portal-home"')
        html = site_chrome.apply_portal_chrome(home, current=None, groups=GROUPS, order=ORDER, site=SITE)
        self.assertIn("handbook-guide-drawer-only", html)
        self.assertNotIn("handbook-guide-layout", html)
        self.assertNotIn("handbook-guide-sections", html)
        self.assertIn('title="Handbook Hub">Handbook Hub</a>', html)
        self.assertNotIn('id="handbook-phone-nav"', html)
        self.assertNotIn('rel="expect"', html)


if __name__ == "__main__":
    unittest.main()


TWO_SECTIONS = """<nav id="quarto-sidebar" class="sidebar collapse">
<div class="sidebar-menu-container"><ul class="list-unstyled mt-1">
<li class="sidebar-item sidebar-item-section">
<div class="sidebar-item-container">
<button type="button" class="sidebar-item-text sidebar-item-toggle sidebar-link text-start" data-bs-toggle="collapse" data-bs-target="#quarto-sidebar-section-1" aria-controls="quarto-sidebar-section-1" aria-expanded="true">
<span class="menu-text" id="f-label">Front matter</span><i class="bi bi-chevron-right" aria-hidden="true"></i></button>
</div>
<ul id="quarto-sidebar-section-1" aria-labelledby="f-label" class="collapse list-unstyled sidebar-section depth1 show">
<li class="sidebar-item"><div class="sidebar-item-container"><a href="./intro.html" class="sidebar-item-text sidebar-link{front}"><span class="menu-text">Intro</span></a></div></li>
</ul></li>
<li class="sidebar-item sidebar-item-section">
<div class="sidebar-item-container">
<button type="button" class="sidebar-item-text sidebar-item-toggle sidebar-link text-start" data-bs-toggle="collapse" data-bs-target="#quarto-sidebar-section-2" aria-controls="quarto-sidebar-section-2" aria-expanded="true">
<span class="menu-text" id="c-label">Chapters</span><i class="bi bi-chevron-right" aria-hidden="true"></i></button>
</div>
<ul id="quarto-sidebar-section-2" aria-labelledby="c-label" class="collapse list-unstyled sidebar-section depth1 show">
<li class="sidebar-item"><div class="sidebar-item-container"><a href="./one.html" class="sidebar-item-text sidebar-link{chapter}"><span class="menu-text">One</span></a></div></li>
</ul></li>
</ul></div></nav>"""


class AccordionTests(unittest.TestCase):
    """Only the section that holds the current page is open (change 0136)."""

    @staticmethod
    def state(sidebar: str) -> dict[str, bool]:
        lists = re.findall(r'<ul id="quarto-sidebar-section-(\d)"[^>]*class="([^"]*)"', sidebar)
        buttons = re.findall(r'data-bs-target="#quarto-sidebar-section-(\d)"[^>]*aria-expanded="(\w+)"', sidebar)
        opened = {number: " show" in classes for number, classes in lists}
        for number, expanded in buttons:
            assert (expanded == "true") == opened[number], (number, expanded, opened)
        return opened

    def test_current_section_stays_open_and_the_others_close(self):
        chapter = site_chrome.enhance_book_sidebar(TWO_SECTIONS.format(front="", chapter=" active"), [])
        self.assertEqual(self.state(chapter), {"1": False, "2": True})
        front = site_chrome.enhance_book_sidebar(TWO_SECTIONS.format(front=" active", chapter=""), [])
        self.assertEqual(self.state(front), {"1": True, "2": False})

    def test_a_page_outside_every_section_opens_the_first_section(self):
        cover = site_chrome.enhance_book_sidebar(TWO_SECTIONS.format(front="", chapter=""), [])
        self.assertEqual(self.state(cover), {"1": True, "2": False})


class FigureAltTests(unittest.TestCase):
    def test_caption_becomes_the_alternative_only_when_alt_is_missing(self):
        html = ('<figure class="quarto-float-fig"><div><img src="a.svg"></div>'
                '<figcaption>Figure 7.1: Context &amp; <em>scope</em></figcaption></figure>'
                '<figure><img src="b.svg" alt="Own text"><figcaption>Figure 7.2: Other</figcaption></figure>'
                '<p><img src="c.svg"></p>')
        out = site_chrome.figure_alts(html)
        self.assertIn('<img alt="Context &amp; scope" src="a.svg">', out)
        self.assertIn('alt="Own text"', out)
        self.assertNotIn('alt="Other"', out)
        self.assertIn('<p><img src="c.svg"></p>', out)
        self.assertEqual(site_chrome.figure_alts(out), out)


class OfflineTests(unittest.TestCase):
    """A downloaded HTML edition opened from disk keeps Quarto's runtime and search (change 0136)."""

    def test_loader_follows_the_module_and_only_acts_on_file_urls(self):
        page = '<head><script src="../../site_libs/quarto-html/quarto.js" type="module"></script></head>'
        out = site_chrome._offline_loader(page)
        self.assertIn('location.protocol==="file:"', out)
        self.assertIn('../../site_libs/quarto-html/quarto-offline.js', out)
        self.assertLess(out.find("quarto.js"), out.find("quarto-offline.js"))
        self.assertEqual(site_chrome._offline_loader(out), out)

    def test_runtime_bundle_inlines_imported_modules_without_module_syntax(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tabsets").mkdir()
            (root / "quarto.js").write_text('import * as tabsets from "./tabsets/tabsets.js";\n'
                                            "tabsets.init();\n", encoding="utf-8")
            (root / "tabsets" / "tabsets.js").write_text(
                "export function init() { window.ran = true; }\nconst inner = 1;\n", encoding="utf-8")
            bundle = site_chrome.offline_runtime(root)
            self.assertIsNotNone(bundle)
            self.assertNotRegex(bundle, r"(?m)^\s*(import|export)\b")
            self.assertIn("return { init };", bundle)
            (root / "quarto.js").write_text('import { init } from "./tabsets/tabsets.js";\n', encoding="utf-8")
            self.assertIsNone(site_chrome.offline_runtime(root))

    def test_site_gets_the_index_script_and_the_runtime(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            runtime = root / "site_libs" / "quarto-html"
            runtime.mkdir(parents=True)
            (runtime / "quarto.js").write_text("window.q = 1;\n", encoding="utf-8")
            (root / "search.json").write_text('[{"title": "A"}]', encoding="utf-8")
            site_chrome.apply_book_site(root)
            self.assertEqual((root / "search-index.js").read_text(encoding="utf-8"),
                             'window.handbookSearchIndex = [{"title": "A"}];\n')
