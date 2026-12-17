"""Search metadata for the Quarto portal that Quarto cannot derive on its own.

Quarto writes the canonical link, ``meta name="description"``, the Open Graph title, description,
site name and image, and the Twitter Card tags from the page front matter and the site config. It
does not write ``og:url``, ``og:type`` or Schema.org JSON-LD, and its sitemap lastmod is the render
time rather than a page's last commit. This module completes those three pieces deterministically
from the built site and the repository history. It never invents catalog facts.

The generic pieces (JSON-LD scripts, ``og:url``/``og:type``, ``robots.txt``, sitemap stamping)
come from CoreForge (``coreforge.site``, ``CF-DEC-005``); this module only says which sources
date each portal page and which schema.org data the library adds.
"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
from typing import Any, Iterable

from coreforge import site as web

_HANDBOOK_SUFFIX = " – Handbook Hub"
_SITE_SUFFIXES = (_HANDBOOK_SUFFIX, " – HandbookForge")
_PAGE_SOURCES = {
    "index.html": (
        "src/handbookforge/render_data/portal/index.qmd",
        "src/handbookforge/render_data/portal/library.html",
        "src/handbookforge/portal_markup.py",
        "catalog/catalog.json",
    ),
    "design.html": (
        "src/handbookforge/render_data/portal/design.qmd",
        "src/handbookforge/portal_design.py",
    ),
}


def _sources(page: str) -> tuple[str, ...]:
    return _PAGE_SOURCES.get(
        page,
        (f"src/handbookforge/render_data/portal/{Path(page).stem}.qmd",),
    )


def _git_date(repo: Path, paths: Iterable[str]) -> str | None:
    """The latest commit date (YYYY-MM-DD) among the page's source paths, if git can answer."""
    dates = []
    for path in paths:
        try:
            result = subprocess.run(
                ["git", "-C", str(repo), "log", "-1", "--format=%cs", "--", path],
                capture_output=True, text=True, timeout=15, check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        value = result.stdout.strip()
        if result.returncode == 0 and value:
            dates.append(value)
    return max(dates) if dates else None


def repository_root(catalog: Path | None) -> Path | None:
    """The repository that owns this catalog, when the catalog lives in a git checkout."""
    if catalog is None:
        return None
    try:
        result = subprocess.run(
            ["git", "-C", str(Path(catalog).resolve().parent), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=15, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None


def _page_title(markup: str) -> str:
    match = re.search(r"<title>(.*?)</title>", markup, re.S)
    title = match.group(1).strip() if match else "Handbook Hub"
    for suffix in _SITE_SUFFIXES:
        if title.endswith(suffix):
            return title[: -len(suffix)]
    return title


def _library_ld(books: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "Handbook library",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": position,
                "name": book["title"],
                "url": book["reading_url"],
                "description": book["summary"],
            }
            for position, book in enumerate(books, start=1)
        ],
    }


def apply_page_metadata(
    site: Path,
    *,
    books: list[dict[str, Any]],
    site_url: str,
    site_description: str,
    name: str = "Handbook Hub",
    library: bool = True,
) -> None:
    """Add og:url/og:type and the JSON-LD that Quarto does not emit, on every page.

    Pages without a canonical link and redirect pages (``http-equiv="refresh"``) are left alone.
    The home page gets ``WebSite`` (and the library ``ItemList``); every other page a breadcrumb.
    """
    for page in sorted(site.glob("*.html")):
        markup = page.read_text(encoding="utf-8")
        url = web.canonical_url(markup)
        if url is None or web.is_redirect(markup):
            continue
        if page.name == "index.html":
            json_ld = [web.website_ld(name, site_url, site_description)]
            if library:
                json_ld.append(_library_ld(books))
        else:
            json_ld = [web.breadcrumb_ld([(name, site_url), (_page_title(markup), url)])]
        page.write_text(web.add_head_metadata(markup, canonical=url, json_ld=json_ld), encoding="utf-8")


def write_robots(site: Path, *, site_url: str) -> None:
    (site / "robots.txt").write_text(web.robots_txt(site_url), encoding="utf-8")


def add_sitemap_lastmod(
    site: Path,
    *,
    site_url: str,
    repo: Path | None,
) -> None:
    """Ensure every built page but ``404.html`` is listed and give each URL its source's commit date."""
    if not (site / "sitemap.xml").exists():
        return
    lastmod = None if repo is None else (lambda page: _git_date(repo, _sources(page)))
    web.stamp_sitemap(site, site_url=site_url, lastmod=lastmod, exclude=["404.html"])
