"""Search metadata for the Quarto portal that Quarto cannot derive on its own.

Quarto writes the canonical link, ``meta name="description"``, the Open Graph title, description,
site name and image, and the Twitter Card tags from the page front matter and the site config. It
does not write ``og:url``, ``og:type`` or Schema.org JSON-LD, and its sitemap lastmod is the render
time rather than a page's last commit. This module completes those three pieces deterministically
from the built site and the repository history. It never invents catalog facts.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
from typing import Any, Iterable
from xml.etree import ElementTree

SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
_HANDBOOK_SUFFIX = " – Handbook Hub"
_SITE_SUFFIXES = (_HANDBOOK_SUFFIX, " – HandbookForge")
_PAGE_SOURCES = {
    "index.html": (
        "src/handbook_toolkit/render_data/portal/index.qmd",
        "src/handbook_toolkit/render_data/portal/library.html",
        "src/handbook_toolkit/portal_markup.py",
        "catalog/catalog.json",
    ),
    "design.html": (
        "src/handbook_toolkit/render_data/portal/design.qmd",
        "src/handbook_toolkit/portal_design.py",
    ),
}


def _sources(page: str) -> tuple[str, ...]:
    return _PAGE_SOURCES.get(
        page,
        (f"src/handbook_toolkit/render_data/portal/{Path(page).stem}.qmd",),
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


def _json_script(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{text}</script>'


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


def _breadcrumb_ld(title: str, url: str, site_url: str, name: str = "Handbook Hub") -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": name, "item": site_url},
            {"@type": "ListItem", "position": 2, "name": title, "item": url},
        ],
    }


def _add_open_graph(markup: str, canonical: str) -> str:
    tags = (f'<meta property="og:url" content="{canonical}">'
            f'<meta property="og:type" content="website">')
    if 'property="og:url"' not in markup:
        markup = re.sub(
            r'(<meta property="og:title"[^>]*>)',
            lambda match: match.group(1) + tags,
            markup,
            count=1,
        )
    return markup


def _add_json_ld(markup: str, payload: dict[str, Any]) -> str:
    if 'application/ld+json' in markup:
        return markup
    return markup.replace("</head>", _json_script(payload) + "\n</head>", 1)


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

    Redirect pages (``http-equiv="refresh"``) are left alone.
    """
    for page in sorted(site.glob("*.html")):
        markup = page.read_text(encoding="utf-8")
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', markup)
        if canonical is None or 'http-equiv="refresh"' in markup:
            continue
        url = canonical.group(1)
        markup = _add_open_graph(markup, url)
        if page.name == "index.html":
            payload = {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": name,
                "url": site_url,
                "description": site_description,
            }
            markup = _add_json_ld(markup, payload)
            # A page can carry one JSON-LD block; the library is a second, explicit one.
            if library:
                library = _json_script(_library_ld(books))
                markup = markup.replace("</head>", library + "\n</head>", 1)
        else:
            markup = _add_json_ld(
                markup, _breadcrumb_ld(_page_title(markup), url, site_url, name)
            )
        page.write_text(markup, encoding="utf-8")


def write_robots(site: Path, *, site_url: str) -> None:
    (site / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {site_url}sitemap.xml\n", encoding="utf-8"
    )


def add_sitemap_lastmod(
    site: Path,
    *,
    site_url: str,
    repo: Path | None,
) -> None:
    """Ensure every built page is listed and give each URL its source's commit date."""
    path = site / "sitemap.xml"
    if not path.exists():
        return
    tree = ElementTree.parse(path)
    root = tree.getroot()
    namespace = f"{{{SITEMAP_NAMESPACE}}}"
    # The canonical URL of the home page is the directory, not index.html.
    for loc in root.iter(f"{namespace}loc"):
        if loc.text == f"{site_url}index.html":
            loc.text = site_url
    listed = {loc.text for loc in root.iter(f"{namespace}loc")}

    def local(loc: str) -> str:
        name = loc[len(site_url):] if loc.startswith(site_url) else ""
        return name or "index.html"

    pages = sorted(page for page in site.glob("*.html")
                   if 'http-equiv="refresh"' not in page.read_text(encoding="utf-8"))
    for page in pages:
        url = site_url + ("" if page.name == "index.html" else page.name)
        if url not in listed:
            url_node = ElementTree.SubElement(root, f"{namespace}url")
            ElementTree.SubElement(url_node, f"{namespace}loc").text = url

    if repo is not None:
        for url_node in root.findall(f"{namespace}url"):
            loc = url_node.findtext(f"{namespace}loc") or ""
            date = _git_date(repo, _sources(local(loc)))
            for old in url_node.findall(f"{namespace}lastmod"):
                url_node.remove(old)
            if date:
                ElementTree.SubElement(url_node, f"{namespace}lastmod").text = date

    ElementTree.register_namespace("", SITEMAP_NAMESPACE)
    tree.write(path, encoding="utf-8", xml_declaration=True)
