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
<li class="nav-item"><a class="nav-link" href="https://github.com/x/y"><span class="star-link">Star</span></a></li>
</ul></nav></header>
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

    def test_phone_bar_has_menu_title_search_and_theme_in_that_order(self):
        bar = site_chrome.phone_bar('A <b> "title"', "index.html", "book")
        order = [bar.find(token) for token in
                 ("handbook-phone-menu", "handbook-phone-title", "data-handbook-search", "quarto-color-scheme-toggle")]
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
        self.assertIn('<a href="index.html#library">Library</a>', site_chrome.site_links(SITE))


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
        # The navbar text links, not the star, reach the phone drawer.
        self.assertIn('<a href="https://example.org/hub/">Handbook Hub</a>', sidebar)
        self.assertNotIn("github.com/x/y", sidebar)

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
