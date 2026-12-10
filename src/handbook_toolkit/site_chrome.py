"""Shared reading-site chrome written into the built HTML (change 0130).

The phone bars, the book sidebar enhancements and the portal guide sidebar used to be built by
``reading-nav.js`` after the page had painted. Every page was therefore seen twice: first as Quarto
left it, then enhanced. A page transition made both states visible (design audit findings A1, A3
and A5). This module writes the same markup at build time. CSS decides which chrome a width shows,
and the script only keeps state: read marks, the drawer, the scroll-hidden bottom bar and the
section spy.

The transforms work on Quarto's own generated markup, whose shape is pinned with the Quarto
version. Each one is idempotent and leaves a page it does not recognise unchanged.
"""
from __future__ import annotations

from html import escape, unescape
import re
from pathlib import Path
from typing import Iterable, Sequence

MARKS = ("note", "tip", "warning", "important", "review")
CHROME_MARKER = 'id="handbook-phone-bar"'
EXPECT_PHONE_NAV = ('<link rel="expect" href="#handbook-phone-nav" blocking="render" '
                    'media="(prefers-reduced-motion: no-preference)">')
HUB_URL = "https://cesarcastrocuba.github.io/handbooks-hub/"

_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


def plain_text(markup: str) -> str:
    """Visible text of a fragment: tags removed, entities decoded, white space collapsed."""
    return _SPACE.sub(" ", unescape(_TAG.sub("", markup))).strip()


def _attr(value: str) -> str:
    return escape(value, quote=True)


def _balanced(html: str, start: int, tag: str) -> int:
    """Index just after the element that opens at *start*, counting nested *tag* elements."""
    pattern = re.compile(rf"<(/?){tag}\b[^>]*>", re.IGNORECASE)
    depth = 0
    for match in pattern.finditer(html, start):
        depth += -1 if match.group(1) else 1
        if depth == 0:
            return match.end()
    return -1


# ---------------------------------------------------------------- shared phone markup


def menu_button(kind: str) -> str:
    """The phone menu. A book reuses Quarto's sidebar collapse; a portal page opens the drawer."""
    icon = '<i class="bi bi-layout-text-sidebar-reverse" aria-hidden="true"></i>'
    if kind == "book":
        return ('<button type="button" class="quarto-btn-toggle handbook-phone-menu" '
                'data-bs-toggle="collapse" data-bs-target=".quarto-sidebar-collapse-item" '
                'aria-controls="quarto-sidebar" aria-expanded="false" '
                'aria-label="Open navigation">' + icon + '</button>')
    return ('<button type="button" class="quarto-btn-toggle handbook-phone-menu handbook-guide-menu" '
            'data-handbook-drawer aria-controls="handbook-guide-sidebar" aria-expanded="false" '
            'aria-label="Open navigation">' + icon + '</button>')


SEARCH_BUTTON = ('<button type="button" class="quarto-search-button handbook-phone-search" '
                 'data-handbook-search aria-label="Search">'
                 '<i class="bi bi-search" aria-hidden="true"></i></button>')
THEME_BUTTON = ('<button type="button" role="switch" aria-checked="false" '
                'class="quarto-color-scheme-toggle handbook-phone-theme" '
                'onclick="window.quartoToggleColorScheme(); return false;" '
                'title="Toggle dark mode" aria-label="Toggle dark mode"><i class="bi" aria-hidden="true"></i></button>')


def phone_bar(title: str, home: str | None, kind: str) -> str:
    """Top bar: menu, page title, theme and search.

    The order matches the desktop navbar, where search is the last tool; the most used action
    sits at the right edge, within thumb reach (change 0136).

    The title links to the site's first page when the site has one (the navbar brand's target); a
    build without a cover, such as a single-chapter pilot, gets plain text, never a dead link.
    """
    if home:
        heading = f'<a class="handbook-phone-title" href="{_attr(home)}" title="{_attr(title)}">{escape(title)}</a>'
    else:
        heading = f'<span class="handbook-phone-title" title="{_attr(title)}">{escape(title)}</span>'
    return ('<header id="handbook-phone-bar" class="handbook-phone-bar">'
            + menu_button(kind)
            + heading
            + THEME_BUTTON + SEARCH_BUTTON + '</header>'
            '<div id="handbook-phone-progress" class="handbook-phone-progress" aria-hidden="true"></div>')


def phone_nav(previous: tuple[str, str] | None, following: tuple[str, str] | None) -> str:
    """Bottom bar with Back and ``Next: <title>``; empty when the page has neither."""
    if not previous and not following:
        return ""
    parts = ['<nav id="handbook-phone-nav" class="handbook-phone-nav" aria-label="Pages">']
    if previous:
        href, title = previous
        parts.append(f'<a class="handbook-phone-back" href="{_attr(href)}" '
                     f'aria-label="{_attr("Back: " + title)}">Back</a>')
    if following:
        href, title = following
        parts.append(f'<a class="handbook-phone-next" href="{_attr(href)}" '
                     f'aria-label="{_attr("Next: " + title)}"><span>Next: {escape(title)}</span></a>')
    parts.append('</nav>')
    return "".join(parts)


SITE_LINK_ICONS = (("github", "bi-github"), ("hub", "bi-house"), ("source", "bi-github"), ("download", "bi-download"),
                   ("guide", "bi-book"), ("design", "bi-palette"), ("library", "bi-collection"))


def _site_icon(text: str) -> str:
    """A small line icon for a known navbar or drawer link (change 0136); others stay text only."""
    words = re.findall(r"[a-z]+", text.lower())
    for key, icon in SITE_LINK_ICONS:
        if any(word.startswith(key) for word in words):
            return f'<i class="bi {icon}" aria-hidden="true"></i>'
    return ""


_NAV_LINK = re.compile(r'(<a class="nav-link[^"]*"[^>]*>)(\s*)(<span class="menu-text">)(.*?)(</span>)', re.S)
_SOURCE_TOOL = re.compile(r'\s*<a href="[^"]*" title="Source Code" class="quarto-navigation-tool[^"]*" '
                          r'aria-label="Source Code"><i class="bi bi-github"></i></a>')


def navbar_icons(html: str) -> str:
    """The desktop navbar links take the drawer's icons, and one repository link remains.

    Each text link gets the same small line icon as in the phone drawer (change 0136). When the
    navbar has the ``.source-link`` repository link, Quarto's separate GitHub icon, which opens
    the same repository, is removed.
    """
    start = html.find('<ul class="navbar-nav')
    if start < 0:
        return html
    end = _balanced(html, start, "ul")
    if end < 0:
        return html

    def decorate(match: re.Match[str]) -> str:
        if '<i class="bi' in match.group(1) + match.group(2):
            return match.group(0)
        return match.group(1) + match.group(2) + _site_icon(plain_text(match.group(4))) + match.group(3) + match.group(4) + match.group(5)

    nav = _NAV_LINK.sub(decorate, html[start:end])
    html = html[:start] + nav + html[end:]
    if 'class="source-link"' in nav:
        html = _SOURCE_TOOL.sub("", html, count=1)
    return html


def site_links(links: Sequence[tuple[str, str]], label: str = "Site") -> str:
    """Links that live in the desktop navbar, repeated at the top of the phone drawer."""
    if not links:
        return ""
    items = "".join(f'<li><a href="{_attr(href)}">{_site_icon(text)}<span>{escape(text)}</span></a></li>'
                    for text, href in links)
    return (f'<div class="handbook-site-links"><p class="handbook-site-links-label">{escape(label)}</p>'
            f'<ul>{items}</ul></div>')


def _insert_after_body(html: str, markup: str) -> str:
    match = re.search(r"<body\b[^>]*>", html)
    if not match:
        return html
    return html[:match.end()] + "\n" + markup + html[match.end():]


def _insert_top_bar(html: str, markup: str) -> str:
    """Place the phone top bar after Quarto's header, so the skip link and the desktop controls
    keep their place first in the document; a page without that header gets it after ``<body>``."""
    start = html.find('<header id="quarto-header"')
    end = _balanced(html, start, "header") if start >= 0 else -1
    if end < 0:
        return _insert_after_body(html, markup)
    return html[:end] + "\n" + markup + html[end:]


def _insert_before_body_end(html: str, markup: str) -> str:
    index = html.rfind("</body>")
    if index < 0 or not markup:
        return html
    return html[:index] + markup + "\n" + html[index:]


def _with_phone_nav(html: str, markup: str) -> str:
    """Append the bottom bar and hold the first render until the parser has reached it.

    The bar closes the body, and a cross-document view transition reveals the new page at its first
    render, often before the parser gets there. The bar then misses the transition snapshot and
    appears only when the transition ends. ``rel="expect"`` with ``blocking="render"`` keeps that
    first render (and the snapshot) waiting for the bar; browsers without it ignore the link, and a
    reader who prefers reduced motion has no transition and no wait.
    """
    if not markup:
        return html
    head = html.find("</head>")
    if head >= 0 and 'rel="expect"' not in html[:head]:
        html = html[:head] + EXPECT_PHONE_NAV + "\n" + html[head:]
    return _insert_before_body_end(html, markup)


# ---------------------------------------------------------------- book pages


def _navbar_links(html: str) -> list[tuple[str, str]]:
    """The navbar's text links (Handbook Hub, Source, Downloads), repeated in the phone drawer."""
    start = html.find('<ul class="navbar-nav')
    if start < 0:
        return []
    end = _balanced(html, start, "ul")
    links = []
    for href, body in re.findall(r'<a class="nav-link[^"]*" href="([^"]+)"[^>]*>(.*?)</a>', html[start:end], re.S):
        # The drawer shows the visible label: hidden names and the star count stay in the navbar.
        body = re.sub(r'<span class="(?:visually-hidden|star-count)"[^>]*>.*?</span>', "", body, flags=re.S)
        text = plain_text(body)
        if text:
            links.append((text, unescape(href)))
    return links


def _page_title(html: str) -> str:
    match = re.search(r'<h1 class="title"[^>]*>(.*?)</h1>', html, re.S)
    if match:
        title = plain_text(match.group(1))
        if title:
            return title
    match = re.search(r"<title>(.*?)</title>", html, re.S)
    return plain_text(match.group(1)).split(" – ")[0] if match else ""


def _pager(html: str) -> tuple[tuple[str, str] | None, tuple[str, str] | None]:
    def link(kind: str):
        match = re.search(rf'<div class="nav-page nav-page-{kind}">\s*<a href="([^"]+)"[^>]*>(.*?)</a>',
                          html, re.S)
        if not match:
            return None
        body = re.sub(r'<span class="chapter-number">.*?</span>', "", match.group(2), flags=re.S)
        return unescape(match.group(1)), plain_text(body)
    return link("previous"), link("next")


def _section_kind(label: str) -> str:
    if re.search(r"appendi", label, re.I):
        return "appendices"
    if re.search(r"front matter|start here|before", label, re.I):
        return "front"
    return "chapters"


def _is_local(href: str) -> bool:
    return not re.match(r"^[a-z][a-z0-9+.-]*:|^//|^#", href, re.I)


def _collapse_section(section: str) -> str:
    """Close one top-level section: its toggle reports collapsed and its list loses ``show``."""
    section = re.sub(r'(<button type="button" class="sidebar-item-text sidebar-item-toggle[^>]*?aria-expanded=")true(")',
                     r"\1false\2", section, count=1)
    return re.sub(r'(<ul id="quarto-sidebar-section-\d+"[^>]*class="collapse[^"]*?) show(")', r"\1\2",
                  section, count=1)


def _decorate_section(section: str, index: int, expand: bool = True) -> str:
    """Mark, count and hidden label on one top-level sidebar section.

    Only the section that holds the current page stays open (change 0136); a reader opens any
    other one with its toggle, and a page outside every section (the cover) opens the first section.
    """
    if not expand:
        section = _collapse_section(section)
    label_match = re.search(r'<span class="menu-text" id="[^"]*">(.*?)</span>', section, re.S)
    if not label_match:
        return section
    label = plain_text(label_match.group(1))
    kind = _section_kind(label)
    hrefs = [href for href in re.findall(r'<a href="([^"]+)" class="sidebar-item-text sidebar-link', section)
             if _is_local(href)]
    paths = list(dict.fromkeys(hrefs))
    if kind == "appendices":
        letters = [letter for letter in re.findall(r'<span class="chapter-number">([A-Z])</span>', section)]
        if not letters:
            letters = [match for match in re.findall(r'>\s*Appendix ([A-Z])\b', section)]
        first = letters[0] if letters else "A"
        last = letters[-1] if letters else chr(ord("A") + max(0, len(paths) - 1))
        count = first if first == last else f"{first}–{last}"
        hidden, data = f"Appendices {first} to {last}", ""
    elif kind == "front":
        count, hidden, data = str(len(paths)), f"{len(paths)} pages", ""
    else:
        count, hidden = f"0/{len(paths)}", f"0 of {len(paths)} read"
        data = ' data-handbook-read-count'
    mark = (f'<span class="handbook-nav-mark" style="--handbook-nav-mark: var(--callout-'
            f'{MARKS[index % len(MARKS)]}-accent)" aria-hidden="true"></span>')
    section = section.replace(label_match.group(0), mark + label_match.group(0), 1)
    chevron = section.find('<i class="bi bi-chevron-right"')
    count_markup = f'<span class="handbook-nav-count"{data} aria-hidden="true">{escape(count)}</span>'
    if chevron >= 0:
        section = section[:chevron] + count_markup + section[chevron:]
    close = section.find("</button>")
    if close >= 0:
        section = (section[:close] + f'<span class="visually-hidden handbook-nav-count-label">{escape(hidden)}</span>'
                   + section[close:])
    return section


def enhance_book_sidebar(sidebar: str, site: Sequence[tuple[str, str]]) -> str:
    """Write sidebar option A (marks, counts, read dots, progress, phone site links) into the markup."""
    if "handbook-nav" in sidebar.split(">", 1)[0]:
        return sidebar
    sidebar = sidebar.replace('<nav id="quarto-sidebar" class="sidebar', '<nav id="quarto-sidebar" class="handbook-nav sidebar', 1)
    # The first entry repeats the book title, which the navbar title and the phone title already
    # link to (finding E2).
    first = re.search(r'(<ul class="list-unstyled mt-1">\s*)(<li class="sidebar-item">\s*<div class="sidebar-item-container">\s*'
                      r'<a href="(?:\./|(?:\.\./)*)index\.html" class="sidebar-item-text sidebar-link[^"]*">.*?</li>)', sidebar, re.S)
    if first:
        sidebar = sidebar[:first.start(2)] + sidebar[first.end(2):]
    sidebar = re.sub(r'<span class="chapter-number">(\d)</span>', r'<span class="chapter-number">0\1</span>', sidebar)
    sidebar = sidebar.replace('class="sidebar-item-text sidebar-link active">',
                              'class="sidebar-item-text sidebar-link active" aria-current="page">')

    def dot(match: re.Match[str]) -> str:
        href, body = match.group(1), match.group(0)
        if not _is_local(href):
            return body
        return body[:-4] + '<span class="handbook-nav-dot" aria-hidden="true"></span></a>'

    sidebar = re.sub(r'<a href="([^"]+)" class="sidebar-item-text sidebar-link[^"]*"[^>]*>.*?</a>', dot, sidebar, flags=re.S)

    # Top-level sections are the direct children of the first list.
    spans, position = [], 0
    for match in re.finditer(r'<li class="sidebar-item sidebar-item-section">', sidebar):
        if match.start() < position:
            continue
        end = _balanced(sidebar, match.start(), "li")
        if end < 0:
            break
        spans.append((match.start(), end))
        position = end
    current = [i for i, (a, b) in enumerate(spans) if 'sidebar-link active' in sidebar[a:b]]
    if not current:
        # The cover belongs to no section; it opens the first one, where its Next link leads
        # (front matter in a book that has one). Change 0139 replaced 0136's "open the chapters".
        current = [0] if spans else []
    pieces, position = [], 0
    for index, (a, b) in enumerate(spans):
        pieces.append(sidebar[position:a])
        pieces.append(_decorate_section(sidebar[a:b], index, expand=not current or index in current))
        position = b
    pieces.append(sidebar[position:])
    sidebar = "".join(pieces)

    paths = {href for href in re.findall(r'<a href="([^"]+)" class="sidebar-item-text sidebar-link', sidebar) if _is_local(href)}
    progress = ('<div class="handbook-nav-progress"><span>Progress</span>'
                '<span class="handbook-nav-bar"><i></i></span>'
                f'<span class="handbook-nav-progress-count" aria-hidden="true">0 / {len(paths)}</span>'
                f'<span class="visually-hidden handbook-nav-progress-label">0 of {len(paths)} pages read</span></div>')
    close = sidebar.rfind("</nav>")
    sidebar = sidebar[:close] + progress + "\n" + sidebar[close:]
    opening = sidebar.find(">") + 1
    return sidebar[:opening] + site_links(site, "Handbook") + sidebar[opening:]


_FIGURE_IMG = re.compile(r"<img\b(?![^>]*\balt=)[^>]*>", re.I)
_CAPTION_LABEL = re.compile(r"^(Figure|Fig\.)\s+[A-Z0-9][\w.-]*\s*[:.—-]\s*", re.I)


def figure_alts(html: str) -> str:
    """Give an image inside a captioned figure its caption as text alternative (change 0136).

    A figure image without ``alt`` is announced by file name. The caption is the author's own
    description of the figure, so it is the honest fallback; ``check_figure_alts`` still reports
    the figure so the book can write a proper alternative.
    """
    out, position = [], 0
    for match in re.finditer(r"<figure\b", html):
        if match.start() < position:
            continue
        end = _balanced(html, match.start(), "figure")
        if end < 0:
            break
        block = html[match.start():end]
        caption = re.search(r"<figcaption\b[^>]*>(.*?)</figcaption>", block, re.S)
        if caption and _FIGURE_IMG.search(block):
            text = _CAPTION_LABEL.sub("", plain_text(caption.group(1)))
            block = _FIGURE_IMG.sub(lambda img: img.group(0)[:4] + f' alt="{_attr(text)}"' + img.group(0)[4:], block)
        out.append(html[position:match.start()])
        out.append(block)
        position = end
    out.append(html[position:])
    return "".join(out)


OFFLINE_RUNTIME = "quarto-offline.js"
_QUARTO_MODULE = re.compile(r'<script src="([^"]*)site_libs/quarto-html/quarto\.js" type="module"></script>')


def _offline_loader(html: str) -> str:
    """After Quarto's module script, load its classic bundle when the page is opened from disk.

    Browsers refuse ES modules from ``file://``, so a downloaded HTML edition lost Quarto's page
    runtime (table of contents, tabs, tooltips). The classic bundle is the same code without
    ``import``; on a web server the module runs and the loader does nothing (change 0136).
    """
    match = _QUARTO_MODULE.search(html)
    if not match or OFFLINE_RUNTIME in html:
        return html
    src = f"{match.group(1)}site_libs/quarto-html/{OFFLINE_RUNTIME}"
    loader = ('<script id="handbook-offline-runtime">if(location.protocol==="file:")document.write('
              f"'<script src=\"{_attr(src)}\" defer><\\/script>')</script>")
    return html[:match.end()] + loader + html[match.end():]


def offline_runtime(quarto_html: Path) -> str | None:
    """Bundle ``quarto.js`` and the modules it imports into one classic script.

    Returns ``None`` when the runtime has a shape this bundler does not know, so a Quarto upgrade
    fails the offline check instead of shipping a broken bundle.
    """
    main = (quarto_html / "quarto.js").read_text(encoding="utf-8")
    imports = re.findall(r'^import \* as (\w+) from "\./([\w/.-]+)";\s*$', main, re.M)
    if not imports or re.search(r"^\s*(import|export)\b", re.sub(
            r'^import \* as \w+ from "[^"]+";\s*$', "", main, flags=re.M), re.M):
        return None
    parts = ['/* Generated by handbook-toolkit from Quarto\'s quarto.js for file:// reading. */',
             "(function () {", "'use strict';"]
    for name, relative in imports:
        module = (quarto_html / relative).read_text(encoding="utf-8")
        if re.search(r"^\s*import\b", module, re.M):
            return None
        names = re.findall(r"^export (?:async )?(?:function\*?|const|let|class)\s+(\w+)", module, re.M)
        body = re.sub(r"^export (?=(?:async )?(?:function|const|let|class)\b)", "", module, flags=re.M)
        if re.search(r"^\s*export\b", body, re.M):
            return None
        parts.append(f"const {name} = (function () {{\n{body}\nreturn {{ {', '.join(names)} }};\n}})();")
    parts.append(re.sub(r'^import \* as \w+ from "[^"]+";\s*$', "", main, flags=re.M))
    parts.append("})();")
    return "\n".join(parts) + "\n"


def search_index_script(search_json: str) -> str:
    """``search.json`` as a classic script, which a page opened from disk may load (change 0136)."""
    return "window.handbookSearchIndex = " + search_json.strip() + ";\n"


def apply_book_chrome(html: str) -> str:
    """Write the phone bars and the enhanced sidebar into one rendered book page."""
    if CHROME_MARKER in html or 'id="quarto-sidebar"' not in html:
        return html
    html = navbar_icons(_offline_loader(figure_alts(html)))
    start = html.find('<nav id="quarto-sidebar"')
    end = _balanced(html, start, "nav")
    if end < 0:
        return html
    links = _navbar_links(html)
    html = html[:start] + enhance_book_sidebar(html[start:end], links) + html[end:]
    brand = re.search(r'<a class="navbar-brand" href="([^"]+)"', html)
    home = unescape(brand.group(1)) if brand else None
    previous, following = _pager(html)
    html = _insert_top_bar(html, phone_bar(_page_title(html), home, "book"))
    return _with_phone_nav(html, phone_nav(previous, following))


def apply_book_site(directory: Path) -> int:
    """Apply the book chrome to every rendered page that has Quarto's book sidebar."""
    updated = 0
    root = Path(directory)
    runtime_dir = root / "site_libs" / "quarto-html"
    if (runtime_dir / "quarto.js").is_file() and not (runtime_dir / OFFLINE_RUNTIME).exists():
        bundle = offline_runtime(runtime_dir)
        if bundle is not None:
            (runtime_dir / OFFLINE_RUNTIME).write_text(bundle, encoding="utf-8")
    if (root / "search.json").is_file():
        (root / "search-index.js").write_text(
            search_index_script((root / "search.json").read_text(encoding="utf-8")), encoding="utf-8")
    for path in sorted(root.rglob("*.html")):
        html = path.read_text(encoding="utf-8")
        changed = apply_book_chrome(html)
        if changed != html:
            path.write_text(changed, encoding="utf-8")
            updated += 1
    return updated


# ---------------------------------------------------------------- portal pages


def _slug(text: str) -> str:
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", text.lower()))


def guide_sections(html: str) -> tuple[str, list[tuple[str, str]]]:
    """Level-2 headings of a guide page as (id, text), giving an id to a heading that has none.

    FAQ question headings (``.faq-anchor``) and headings inside a callout are skipped, so the FAQ
    lists its topics, not every question.
    """
    start = html.find('id="quarto-document-content"')
    if start < 0:
        return html, []
    used = set(re.findall(r'\bid="([^"]+)"', html))
    sections: list[tuple[str, str]] = []
    out, position = [], 0
    callout_ranges = []
    for match in re.finditer(r'<div class="callout\b', html):
        end = _balanced(html, match.start(), "div")
        if end > 0:
            callout_ranges.append((match.start(), end))
    for match in re.finditer(r"<h2\b([^>]*)>(.*?)</h2>", html[start:], re.S):
        attrs, body = match.group(1), match.group(2)
        absolute = start + match.start()
        if "faq-anchor" in attrs or any(a <= absolute < b for a, b in callout_ranges):
            continue
        text = plain_text(body)
        if not text:
            continue
        identifier = None
        own = re.search(r'\bid="([^"]+)"', attrs)
        # Quarto puts the id on the section that the heading opens; the spy then follows the section.
        section_open = html.rfind("<section ", start, absolute)
        parent = (re.match(r'<section id="([^"]+)"[^>]*>\s*$', html[section_open:absolute])
                  if section_open >= 0 else None)
        if parent:
            identifier = parent.group(1)
        elif own:
            identifier = own.group(1)
        else:
            base = _slug(text) or f"section-{len(sections) + 1}"
            identifier, suffix = base, 2
            while identifier in used:
                identifier, suffix = f"{base}-{suffix}", suffix + 1
            used.add(identifier)
            out.append(html[position:absolute])
            out.append(f'<h2 id="{_attr(identifier)}"{attrs}>{body}</h2>')
            position = start + match.end()
        sections.append((identifier, text))
    out.append(html[position:])
    return "".join(out), sections


def guide_sidebar(groups: Iterable[tuple[str, Sequence[tuple[str, str]]]], current: str | None,
                  sections: Sequence[tuple[str, str]], site: Sequence[tuple[str, str]],
                  *, drawer_only: bool, brand: str = "Handbook Hub", base: str = "") -> str:
    """The guide rail; on a site home it is only the phone drawer.

    *base* prefixes every guide link, so the library can list guides that live on another site.
    """
    classes = "handbook-guide-sidebar handbook-nav" + (" handbook-guide-drawer-only" if drawer_only else "")
    parts = [f'<nav id="handbook-guide-sidebar" class="{classes}" aria-label="Guides">',
             site_links(site, brand), '<p class="handbook-guide-heading">Guides</p>']
    for index, (label, items) in enumerate(groups):
        parts.append('<section class="handbook-guide-group"><p class="handbook-guide-title">'
                     f'<span class="handbook-nav-mark" style="--handbook-nav-mark: var(--callout-{MARKS[index % len(MARKS)]}-accent)" aria-hidden="true"></span>'
                     f'<span>{escape(label)}</span><span class="handbook-nav-count" aria-hidden="true">{len(items)}</span>'
                     f'<span class="visually-hidden">{len(items)} pages</span></p><ul class="handbook-guide-items">')
        for slug, title in items:
            if slug == current:
                parts.append(f'<li class="handbook-guide-current"><a class="sidebar-link active" aria-current="page" '
                             f'href="{_attr(base + slug)}.html">{escape(title)}</a>')
                if sections:
                    parts.append('<ul class="handbook-guide-sections">' + "".join(
                        f'<li><a href="#{_attr(identifier)}">{escape(text)}</a></li>' for identifier, text in sections)
                        + '</ul>')
                parts.append('</li>')
            else:
                parts.append(f'<li><a class="sidebar-link" href="{_attr(base + slug)}.html">{escape(title)}</a></li>')
        parts.append('</ul></section>')
    parts.append('</nav><div class="handbook-guide-backdrop" hidden></div>')
    return "".join(parts)


_TITLE_BLOCK = re.compile(r'\s*<header id="title-block-header"[^>]*>.*?</header>', re.S)


def home_title(html: str) -> str:
    """The library home's hero carries the page's one h1; Quarto's title block is removed (0136).

    ``title-block-style: none`` still leaves Quarto's banner title in website pages, which would
    give the home two level-1 headings.
    """
    if 'class="home-hero"' not in html:
        return html
    return _TITLE_BLOCK.sub("", html)


def apply_portal_chrome(html: str, *, current: str | None, groups, order: Sequence[tuple[str, str]],
                        site: Sequence[tuple[str, str]], brand: str = "Handbook Hub",
                        base: str = "") -> str:
    """Phone bars and the guide rail (or the home drawer) for one rendered portal page."""
    if CHROME_MARKER in html:
        return html
    html = navbar_icons(home_title(html))
    content = re.search(r'<div id="quarto-content" class="([^"]*)">', html)
    if not content:
        return html
    sections: list[tuple[str, str]] = []
    if current:
        html, sections = guide_sections(html)
        content = re.search(r'<div id="quarto-content" class="([^"]*)">', html)
    rail = guide_sidebar(groups, current, sections, site, drawer_only=current is None,
                         brand=brand, base=base)
    opening = content.group(0)
    classes = content.group(1) + (" handbook-guide-layout" if current else "")
    html = html.replace(opening, f'<div id="quarto-content" class="{classes}">' + rail, 1)
    title = brand if current is None else (_page_title(html) or brand)
    previous = following = None
    slugs = [slug for slug, _ in order]
    if current in slugs:
        index = slugs.index(current)
        if index > 0:
            previous = (order[index - 1][0] + ".html", order[index - 1][1])
        if index < len(order) - 1:
            following = (order[index + 1][0] + ".html", order[index + 1][1])
    html = _insert_top_bar(html, phone_bar(title, "index.html", "portal"))
    return _with_phone_nav(html, phone_nav(previous, following))
