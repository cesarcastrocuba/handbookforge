"""Prepare cover, navigation and edition metadata for the native Quarto reading site."""
from __future__ import annotations

import re
from html import escape, unescape
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

import yaml

from .build_types import BuildError
from .build_identity import validation_version
from .print_layout import (
    DOCUMENT_CONTROL,
    document_control_table,
    has_document_control_table,
    license_label,
    validate_document_control_version,
)
from . import design, stars
from designforge.sitechrome import PLATFORM_LINK
from designforge.sitechrome import mark_table_scrollers, mark_table_scrollers_html  # noqa: F401  (re-exported)
from .render_resources import RENDER_DIRECTORY

PARTS = (("front", "Front matter"), ("chapters", "Chapters"),
         ("back", "Back matter"), ("appendices", "Appendices"), ("references", "References"))
EDITION_LABELS = {"pdf": "PDF", "html": "HTML", "docx": "Word", "epub": "EPUB", "markdown": "Markdown", "source": "Source"}


def _https(value: Any, field: str) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise BuildError(f"{field} must be an HTTPS URL")
    try:
        parts = urlsplit(value)
        _ = parts.port
    except ValueError as exc:
        raise BuildError(f"{field} must be a valid HTTPS URL") from exc
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or any(c.isspace() for c in value):
        raise BuildError(f"{field} must be an HTTPS URL without credentials")
    return value


def site_url(book: dict[str, Any], metadata: dict[str, Any], config: dict[str, Any]) -> str | None:
    """Prefer explicit publication URL; GitHub books use the pipeline's Pages convention."""
    explicit = metadata.get("site_url") or config.get("book", {}).get("site-url")
    if explicit:
        return _https(explicit, "site_url")
    repo = urlsplit(book.get("repository", {}).get("url") or "")
    parts = repo.path.strip("/").removesuffix(".git").split("/")
    if repo.hostname == "github.com" and len(parts) == 2 and all(parts) and not {"OWNER", "REPOSITORY"}.intersection(parts):
        owner, name = parts
        return f"https://{owner}.github.io/" + ("" if name.lower() == f"{owner.lower()}.github.io" else name + "/")
    return None


def _literal(value: Any) -> str:
    """Metadata is text; it cannot introduce Markdown, raw HTML or shortcodes."""
    text = str(value).replace("\n", " ").replace("\r", " ")
    punctuation = "[]{}*_`\\~#!|"
    return "".join(f"&#{ord(character)};" if character in punctuation else escape(character, quote=True)
                   for character in text)


def release_links(metadata: dict[str, Any], preview: bool) -> tuple[str | None, dict[str, str]]:
    """Only explicit, known publication URLs are offered; preview never implies a release."""
    if preview:
        return None, {}
    release = _https(metadata.get("release_url"), "release_url")
    urls = metadata.get("edition_urls") or {}
    if not isinstance(urls, dict):
        raise BuildError("edition_urls must map edition names to known HTTPS asset URLs")
    checked = {}
    for role, url in urls.items():
        if role not in EDITION_LABELS:
            raise BuildError(f"unknown edition_urls role: {role}")
        value = _https(url, "edition_urls." + role)
        if value:
            checked[role] = value
    return release, checked


def _same_statement(first: str, second: str) -> bool:
    """Two metadata texts say the same thing when they differ only in case or a final full stop."""
    return first.strip().rstrip(".").casefold() == second.strip().rstrip(".").casefold()


def _navigation_entries(title: str, files: list[str]) -> list[Any]:
    """A part groups several pages; a single page stands on its own, not in a one-item group."""
    if len(files) > 1:
        return [{"part": title, "chapters": files}]
    return list(files)


def cover_status(version: str, preview: bool) -> str:
    """The cover states what kind of build made the edition, never a book-owned workflow note.

    ``publishing/metadata.yaml`` keeps a ``status`` such as "Prepared — not released" until the Owner
    tags the edition. A release build runs before the tag exists, so printing that field put "not
    released" on every published cover. A non-preview build is the release build: a stable version
    is a released edition and a hyphenated version (``X.Y.Z-rc.N`` or any other prerelease suffix)
    is a pre-release edition, the same words ``print_layout.edition_fields`` puts in the PDF and Word.
    """
    if preview:
        return "Preview — not a released edition"
    return "Pre-release edition" if "-" in version else "Released edition"


def first_reading_page(workspace: Path, groups: dict[str, list[str]]) -> str:
    """The page "Start reading" opens: the first front-matter page that is not Document Control.

    Document Control (and a title page that carries it) is an administrative record, so the
    reader starts on the next front-matter page, usually the Introduction. A book whose front
    matter is only that record, or has none, starts on its first chapter.
    """
    for entry in groups.get("front", []):
        path = workspace / entry
        if path.is_file() and not DOCUMENT_CONTROL.search(path.read_text(encoding="utf-8")):
            return entry
    return groups["chapters"][0]


def _write_cover(workspace: Path, book: dict[str, Any], metadata: dict[str, Any],
                 first_page: str, author: str, version: str, date: str,
                 status: str, license_text: str, downloads: dict[str, str],
                 companions: list[tuple[str, str]] | None = None) -> None:
    subtitle = str(metadata.get("subtitle") or "")
    summary = str(book["catalog"]["summary"])
    front = {"title": "# " + book["title"] + " {.unnumbered}", "subtitle": subtitle,
             "author": author, "date": date, "numbered": False, "number-sections": False}
    lines = ["---", yaml.safe_dump(front, sort_keys=True).strip(), "---", "", "::: {.handbook-cover}"]
    if not _same_statement(summary, subtitle):
        lines += [_literal(summary), ""]
    lines += [f"**Edition {_literal(version)}** · {_literal(date)} · {_literal(status)}", "",
             _literal(license_text), "", "::: {.cover-actions}",
             f'<a class="btn btn-primary" href="{escape(quote(first_page.removesuffix(".qmd") + ".html", safe="/"), quote=True)}">Start reading</a>']
    for role, url in downloads.items():
        lines.append(f'<a class="btn btn-outline-primary" href="{escape(url, quote=True)}">{EDITION_LABELS[role]}</a>')
    for label, url in companions or []:
        lines.append(f'<a class="btn btn-outline-primary" href="{escape(url, quote=True)}">{escape(label)}</a>')
    lines += [":::", ":::", ""]
    (workspace / "index.qmd").write_text("\n".join(lines), encoding="utf-8")


def restore_first_source(workspace: Path, entries: list[str], groups: dict[str, list[str]]) -> str | None:
    """Free ``index.qmd`` for the cover when the book's own first page is the root index.

    A first page anywhere else is already staged in place. A root ``index.qmd`` is kept under a
    web-only name, and that name is returned so links to it can follow.
    """
    if (workspace / entries[0]).resolve() != (workspace / "index.qmd").resolve():
        return None
    alias = "handbook-source-index.qmd"
    if (workspace / alias).exists():
        raise BuildError(f"generated source alias would replace source file: {alias}")
    original = entries[0]
    entries[0] = alias
    for files in groups.values():
        files[:] = [alias if entry == original else entry for entry in files]
    (workspace / alias).write_text((workspace / "index.qmd").read_text(), encoding="utf-8")
    return alias


def prepare_reading_site(workspace: Path, config: dict[str, Any], book: dict[str, Any],
                         metadata: dict[str, Any], groups: dict[str, list[str]],
                         lists: list[str], fields: list[tuple[str, str]],
                         author: str, version: str, date: str, preview: bool) -> dict[str, Any]:
    """Switch only HTML staging to cover + original pages grouped as native parts."""
    front = list(groups["front"])
    has_control = any(any(line.lower().startswith("# document control")
                          for line in (workspace / entry).read_text().splitlines()) for entry in front)
    if not has_control:
        name = "document-control.qmd"
        if (workspace / name).exists():
            raise BuildError(f"generated control page would replace source file: {name}")
        (workspace / name).write_text("# Document Control {.unnumbered}\n\n" + document_control_table(fields), encoding="utf-8")
        front.insert(0, name)
    else:
        for entry in front:
            content = (workspace / entry).read_text(encoding="utf-8")
            if has_document_control_table(content):
                validate_document_control_version(content, validation_version(version, preview))
                break
    # The native lists follow Document Control, ahead of other front matter.
    front[1:1] = lists
    chapters: list[Any] = ["index.qmd"]
    for group, title in PARTS:
        if group == "appendices":
            # The appendices are a reading-site part, so References and the Index stay
            # at the top level after it. Print editions keep a flat chapter list.
            appendices = groups.get("appendices", [])
            if appendices:
                chapters.append({"part": "Appendices", "chapters": list(appendices)})
        else:
            chapters.extend(_navigation_entries(title, front if group == "front" else groups[group]))
    license_text = license_label(book["license"]["content"])
    status = cover_status(version, preview)
    release, downloads = release_links(metadata, preview)
    from .companions import site_links
    from .crossbook import read_lock
    case_sites = site_links(read_lock(workspace))
    _write_cover(workspace, book, metadata, first_reading_page(workspace, groups), author, version, date,
                 status, license_text, downloads, case_sites)
    bc = config["book"]
    bc["chapters"] = chapters
    bc.pop("appendices", None)
    bc["description"] = str(book["catalog"]["summary"])
    config["format"]["html"]["description-meta"] = bc["description"]
    bc["open-graph"] = True
    bc["twitter-card"] = {"card-style": "summary"}
    canonical = site_url(book, metadata, config)
    if canonical:
        bc["site-url"] = canonical
        config["format"]["html"]["canonical-url"] = True
    favicon = workspace / RENDER_DIRECTORY / "html" / "favicon.svg"
    favicon.write_text(design.favicon_svg(), encoding="utf-8")
    bc["favicon"] = favicon.relative_to(workspace).as_posix()
    footer = f"{_literal(book['title'])} · {_literal(version)} · {_literal(date)} · {_literal(license_text)}"
    if release:
        footer += f' · <a href="{escape(release, quote=True)}">Release</a>'
    bc["page-footer"] = {"center": footer}
    _add_platform_link(bc)
    _add_case_sites(bc, case_sites)
    _add_star_link(bc)
    return config


def _add_case_sites(bc: dict[str, Any], sites: list[tuple[str, str]]) -> None:
    """Put each companion case site in the book's header, before the repository link (HF-DEC-007)."""
    if not sites:
        return
    navbar = bc.setdefault("navbar", {})
    right = navbar.setdefault("right", [])
    if not isinstance(right, list):
        return
    known = {str(item.get("href", "")).rstrip("/") for item in right if isinstance(item, dict)}
    for label, url in sites:
        if url.rstrip("/") not in known:
            right.append({"text": label, "href": url})


def _add_platform_link(bc: dict[str, Any]) -> None:
    """Put the Forge Platform link in the book's header (PLAT-DEC-006).

    It goes right after the "Handbook Hub" item (first when there is none), so books get the
    link at their next build without editing their ``_quarto.yml``. A book that already lists
    the platform keeps its own item.
    """

    title, url = PLATFORM_LINK
    navbar = bc.setdefault("navbar", {})
    right = navbar.setdefault("right", [])
    if not isinstance(right, list):
        return
    if any(isinstance(item, dict) and str(item.get("href", "")).rstrip("/") == url.rstrip("/")
           for item in right):
        return
    position = 0
    for index, item in enumerate(right):
        if isinstance(item, dict) and str(item.get("text", "")).strip().lower() == "handbook hub":
            position = index + 1
            break
    right.insert(position, {"text": title, "href": url})


def _add_star_link(bc: dict[str, Any]) -> None:
    """Make the navbar's repository link carry the star count (issue 141, change 0136).

    The book's own "Source" link becomes that link; a book without one gets it. The separate
    star link and Quarto's GitHub icon both opened the same repository, so neither is shown.
    """

    url = bc.get("repo-url")
    repository = stars.github_repository(url)
    if not repository:
        return
    count = stars.star_count(repository)
    navbar = bc.setdefault("navbar", {})
    right = navbar.setdefault("right", [])
    if not isinstance(right, list):
        return
    base = f"https://github.com/{repository}".lower()
    for index, item in enumerate(right):
        if (isinstance(item, dict) and str(item.get("text", "")).strip().lower() == "source"
                and str(item.get("href", "")).lower().startswith(base)):
            right[index] = stars.source_item(item["href"], repository, count, str(item["text"]).strip())
            return
    right.append(stars.source_item(f"https://github.com/{repository}", repository, count))


_CALLOUT_START = re.compile(r'<div\b[^>]*\bclass="[^"]*\bcallout\b[^"]*"[^>]*>', re.I)
_DIV_TOKEN = re.compile(r'<div\b|</div\s*>', re.I)
_TITLE_BLOCK = re.compile(r'<header\b[^>]*\bid="title-block-header"[^>]*>.*?</header>', re.S | re.I)
_QUARTO_CRUMBS = re.compile(r'<nav\b[^>]*\bclass="[^"]*quarto-page-breadcrumbs[^"]*"[^>]*>.*?</nav>', re.S | re.I)
_H2_SECTION = re.compile(
    r'<section\b(?P<sattrs>[^>]*)>\s*<h2\b(?P<hattrs>[^>]*)>(?P<inner>.*?)</h2>', re.S | re.I)
_SECTION_NUMBER = re.compile(
    r'<span\b[^>]*\bclass="header-section-number"[^>]*>(.*?)</span>', re.S | re.I)


def _plain_html(value: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())


def _balanced_div(html: str, start: int) -> int | None:
    depth = 0
    for match in _DIV_TOKEN.finditer(html, start):
        if match.group(0)[1] != "/":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return match.end()
    return None


def _when_to_use(html: str) -> tuple[str, list[str]]:
    """Remove the chapter's existing 'When to Use This Chapter' callout and return its items."""
    for match in _CALLOUT_START.finditer(html):
        end = _balanced_div(html, match.start())
        if end is None:
            continue
        block = html[match.start():end]
        if "when to use this chapter" not in _plain_html(block).lower():
            continue
        items = [_plain_html(item) for item in re.findall(r"<li\b[^>]*>(.*?)</li>", block, re.S | re.I)]
        items = [item for item in items if item]
        if items:
            return html[:match.start()] + html[end:], items
    return html, []


def _section_items(html: str) -> list[dict[str, str]]:
    sections = []
    for match in _H2_SECTION.finditer(html):
        attrs = match.group("sattrs") + " " + match.group("hattrs")
        anchor = re.search(r'\bid="([^"]+)"', attrs)
        if anchor is None:
            continue
        inner = match.group("inner")
        number_match = _SECTION_NUMBER.search(inner)
        number = _plain_html(number_match.group(1)) if number_match else ""
        title = _plain_html(_SECTION_NUMBER.sub("", inner))
        if not title:
            continue
        sections.append({"id": anchor.group(1), "number": number, "title": title})
    return sections


def _word_count(html: str) -> int:
    main = re.search(r"<main\b.*?</main>", html, re.S | re.I)
    body = main.group(0) if main else html
    body = re.sub(r"<(script|style)\b.*?</\1>", " ", body, flags=re.S | re.I)
    text = unescape(re.sub(r"<[^>]+>", " ", body))
    return len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", text, re.UNICODE))


def _meta_item(kind: str, text: str) -> str:
    icons = {
        "time": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        "sections": '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
        "worked": '<path d="M4 19V5a2 2 0 0 1 2-2h12v18H6a2 2 0 0 1-2-2z"/><path d="M8 7h6"/>',
    }
    return (f'<span class="handbook-meta-item handbook-meta-item--{kind}">'
            f'<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">{icons[kind]}</svg>'
            f'{escape(text)}</span>')


def chapter_header_html(html: str, *, kind: str, number: int, total: int) -> str:
    """Add the built chapter header to one rendered chapter or appendix page."""
    if kind not in {"chapter", "appendix"}:
        return html
    words = _word_count(html)
    sections = _section_items(html)
    worked = sum(1 for section in sections if "worked example" in section["title"].lower())
    html, rail_items = _when_to_use(html)
    html = _QUARTO_CRUMBS.sub('', html)
    title = _TITLE_BLOCK.search(html)
    if title is None:
        return html

    if kind == "chapter":
        crumb = ('<div class="handbook-chapter-crumb"><span>Chapters</span>'
                 f'<span aria-hidden="true">/</span><b>Chapter {number} of {total}</b></div>')
    else:
        letter = chr(ord("A") + number - 1) if number <= 26 else str(number)
        crumb = ('<div class="handbook-chapter-crumb"><span>Appendices</span>'
                 f'<span aria-hidden="true">/</span><b>Appendix {letter}</b></div>')

    minutes = max(1, round(words / 230))
    # One grey metadata line with accent icons, not three coloured boxes (audit finding C3).
    meta = [_meta_item("time", f"{minutes} min read"),
            _meta_item("sections", f"{len(sections)} {'section' if len(sections) == 1 else 'sections'}")]
    if worked:
        meta.append(_meta_item("worked", f"{worked} worked {'example' if worked == 1 else 'examples'}"))
    meta_html = '<p class="handbook-chapter-meta">' + "".join(meta) + "</p>"

    track = dots_nav = ""
    if sections:
        first = sections[0]["number"] or "1"
        last = sections[-1]["number"] or str(len(sections))
        items = []
        for index, section in enumerate(sections):
            classes = "handbook-track-item"
            current = ""
            if index == 0:
                classes += " is-current"
                current = ' aria-current="step"'
            items.append(
                f'<li class="{classes}"><a href="#{escape(section["id"], quote=True)}"{current}>'
                f'<i>{escape(section["number"] or str(index + 1))}</i>'
                f'<span>{escape(section["title"])}</span>'
                '</a></li>')
        track = ('<div class="handbook-chapter-track"><div class="handbook-chapter-track-head">'
                 '<span>In this chapter</span>'
                 '<span class="handbook-chapter-position"><span data-current>'
                 f'{escape(first)}</span> of <span>{escape(last)}</span></span></div>'
                 '<div class="handbook-track-viewport">'
                 f'<ol class="handbook-track">{"".join(items)}</ol></div></div>')
        # The phone keeps the same sections as a row of numbered dots fixed under the top bar
        # once the card has scrolled away (change 0142). It is hidden until the chapter script
        # shows it, so a page without JavaScript keeps only the card.
        dots = []
        for index, section in enumerate(sections):
            number = section["number"] or str(index + 1)
            current = ' aria-current="step"' if index == 0 else ""
            dots.append(f'<li><a href="#{escape(section["id"], quote=True)}"{current} '
                        f'aria-label="{escape(number + " " + section["title"], quote=True)}">'
                        f'{escape(number)}</a></li>')
        dots_nav = ('<nav class="handbook-section-dots" aria-label="Sections in this chapter">'
                  f'<ol>{"".join(dots)}</ol><span class="handbook-section-dots-title" aria-hidden="true">'
                  f'{escape(sections[0]["title"])}</span></nav>')

    # The box and the text are each one named element: the search highlight adds <mark> and
    # <span> runs inside the text, which a bare "li span" rule turned into boxes (change 0145).
    rail = ""
    if rail_items:
        rail = ('<div class="handbook-chapter-rail" role="complementary" aria-label="Use this chapter when">'
                '<p class="handbook-chapter-rail-title">Use this chapter when</p><ul>'
                + "".join(f'<li><span class="handbook-chapter-rail-box" aria-hidden="true"></span>'
                          f'<span class="handbook-chapter-rail-text">{escape(item)}</span></li>'
                          for item in rail_items)
                + '</ul></div>')

    # One column (crumb, title, metadata), then one card with the sections beside the rail
    # (audit finding C2): the text column is too narrow for a horizontal track and a side rail.
    card = f'<div class="handbook-chapter-card">{track}{rail}</div>{dots_nav}' if track or rail else ""
    replacement = (f'<div class="handbook-chapter-head"><div class="handbook-chapter-intro">'
                   f'{crumb}{title.group(0)}{meta_html}</div>{card}</div>')
    return html[:title.start()] + replacement + html[title.end():]


def add_chapter_headers(directory: Path, groups: dict[str, list[str]]) -> int:
    """Add the built header to every chapter and appendix, never to front matter.

    The reading order's ``front`` group is the book's Front matter part; those pages stay as the
    author wrote them even if a book repeats them elsewhere in the navigation.
    """
    updated = 0
    front = set(groups.get("front", []))
    chapters = [entry for entry in groups.get("chapters", []) if entry not in front]
    appendices = [entry for entry in groups.get("appendices", []) if entry not in front]
    for kind, entries in (("chapter", chapters), ("appendix", appendices)):
        for index, entry in enumerate(entries, start=1):
            if not entry.endswith(".qmd") or entry in front:
                continue
            path = directory / (entry[:-4] + ".html")
            if not path.is_file():
                continue
            html = path.read_text(encoding="utf-8")
            if 'class="handbook-chapter-head"' in html:
                continue
            changed = chapter_header_html(html, kind=kind, number=index, total=len(entries))
            if changed != html:
                path.write_text(changed, encoding="utf-8")
                updated += 1
    return updated


# --- Web home page: the shared hero and the parts of the book (owner decision 2026-12-15) -------

LIBRARY_URL = "https://cesarcastrocuba.github.io/handbooks-hub/"
_COVER = re.compile(r'<div class="handbook-cover">')
_COVER_LINK = re.compile(r'<a class="btn (btn-primary|btn-outline-primary)" href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_EDITION = re.compile(r"<strong>Edition (.*?)</strong>\s*·\s*(.*?)\s*·\s*(.*?)</p>", re.S)
_PAGE_TITLE = re.compile(r'<h1 class="title">(.*?)</h1>', re.S)
PART_LABELS = (("front", "Front matter"), ("chapters", "Chapters"), ("appendices", "Appendices"))


def _div_end(html: str, start: int) -> int:
    """The index just after the ``</div>`` that closes the ``<div`` at ``start``."""
    depth, position = 0, start
    for match in re.finditer(r"<div\b|</div>", html[start:]):
        depth += 1 if match.group(0) != "</div>" else -1
        position = start + match.end()
        if depth == 0:
            return position
    raise BuildError("the book's cover block is not closed")


def _page_title(output: Path, entry: str) -> tuple[str, str]:
    href = entry.removesuffix(".qmd") + ".html"
    path = output / href
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    match = _PAGE_TITLE.search(text)
    title = " ".join(unescape(re.sub(r"<[^>]+>", " ", match.group(1))).split()) if match else ""
    return href, re.sub(r"^\d+\s+", "", title)


def parts_html(output: Path, groups: dict[str, list[str]]) -> str:
    """One link card per part of the book (front matter, chapters, appendices) under the hero."""
    cards = []
    for key, label in PART_LABELS:
        entries = [entry for entry in groups.get(key, []) if (output / (entry.removesuffix(".qmd") + ".html")).is_file()]
        if not entries:
            continue
        first_href, first = _page_title(output, entries[0])
        _last_href, last = _page_title(output, entries[-1])
        noun = {"front": "page", "chapters": "chapter", "appendices": "appendix"}[key]
        plural = {"page": "pages", "chapter": "chapters", "appendix": "appendices"}[noun]
        count = f"{len(entries)} {noun if len(entries) == 1 else plural}"
        span = f"{escape(first)} to {escape(last)}" if len(entries) > 1 and first and last else escape(first)
        cards.append(
            f'<a class="site-card" href="{escape(quote(first_href, safe="/"), quote=True)}">'
            f'<span class="site-card-who">{escape(count)}</span><h3>{escape(label)}</h3><p>{span}</p>'
            f'<span class="site-card-foot">Open {escape(label.lower())}<span aria-hidden="true">→</span></span></a>')
    return f'<div class="site-cards handbook-parts">{"".join(cards)}</div>\n' if cards else ""


def apply_book_home(output: Path, groups: dict[str, list[str]], *, library: str = LIBRARY_URL) -> bool:
    """Give the book's web home page the shared full-width hero and its parts as cards.

    The cover block's edition line, licence and buttons move into the hero (DesignForge
    ``quarto_hero``); the page body gets one card per part; the page alone carries DesignForge's
    shared components (``DF-DEC-005``). Chapters, the PDF and the Word edition are not touched.
    Returns whether the home page changed.
    """
    from designforge.sitechrome import quarto_hero
    from designforge.sitetheme import components_css

    home = output / "index.html"
    if not home.is_file():
        return False
    html = home.read_text(encoding="utf-8")
    cover = _COVER.search(html)
    if not cover or 'class="site-hero' in html:
        return False
    end = _div_end(html, cover.start())
    block = html[cover.start():end]
    facts: list[tuple[str, str]] = []
    edition = _EDITION.search(block)
    if edition:
        facts += [("Edition", plain(edition.group(1))), ("Status", plain(edition.group(3)))]
    paragraphs = [plain(p) for p in re.findall(r"<p>(.*?)</p>", block, re.S)]
    licence = next((p for p in paragraphs if p.startswith(("CC ", "©", "Copyright", "MIT", "All rights"))), "")
    if licence:
        facts.append(("Licence", licence))
    actions = [(plain(text), unescape(href), kind != "btn-primary") for kind, href, text in _COVER_LINK.findall(block)]
    title = _PAGE_TITLE.search(html)
    crumbs = [("Library", library), (plain(title.group(1)) if title else "Handbook", None)]
    html = html[:cover.start()] + parts_html(output, groups) + html[end:]
    changed = quarto_hero(html, crumbs=crumbs, meta=True, extra_meta=facts, actions=actions, home=True)
    # Only the home page carries the shared components: chapters keep the book's own look.
    changed = changed.replace("</head>", f'<style id="site-components">{components_css()}</style>\n</head>', 1)
    home.write_text(changed, encoding="utf-8")
    return changed != html


def plain(markup: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", markup)).split())
