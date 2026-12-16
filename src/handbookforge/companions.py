"""Companion case sites: a book links each worked example to the case that develops it (HF-DEC-007).

A case site built with DocForge publishes ``cases-index.json`` (schema ``docforge.cases-index/1``)
with every case, its page and the sections of its source book that it develops. CoreForge's
library's catalog lists the published case sites (``case_sites``, catalog schema 1.4, each with
the book it accompanies), so the library's book registry (``catalog/xref-books.yaml`` in the hub)
only maps its keys to catalog slugs. A catalog written before 1.4 falls back to CoreForge's
repository registry (``companion_of`` on a case site). A book registry may still list them itself,
which wins:

.. code-block:: yaml

    companions:
      SW:
        - title: Software architecture worked cases
          site: https://example.github.io/cases/
          repository: https://github.com/example/cases

``handbookforge xref lock`` reads the latest release's index of each companion of the book being
locked and keeps, in ``xrefs.lock.json``, the cases whose sections the book has. The build then
adds, with no change to the manuscript:

- a "Worked cases" button on the reading site's cover and an item in its header;
- a line at the end of every section a case develops: "Developed as a case: <title>";
- a column with the case's link in each case index table (a table whose first header is "Case"
  and whose rows start with a section number).

``xref check`` fails offline when a locked case names a section the manuscript no longer has, and
``xref check --online`` reports cases that were added, removed or moved since the lock.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any
import urllib.parse

import yaml

from .build_types import BuildError

INDEX_SCHEMA = "docforge.cases-index/1"
INDEX_NAME = "cases-index.json"
LINE_LABEL = "Developed as a case"
LINES_LABEL = "Developed as cases"
COLUMN_LABEL = "Worked case"
SITE_LABEL = "Worked cases"
NUMBER = re.compile(r"^([0-9]+(?:\.[0-9]+)+|[A-Z](?:\.[0-9]+)+)(?=\s|$)")


# --- registry --------------------------------------------------------------------------------


def registry_companions(books: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """Book key -> its case sites, from CoreForge's packaged registry (``companion_of``).

    A key's book is the registered book whose ``catalog`` slug is the key's ``slug``.
    """
    from coreforge.repos import packaged_registry

    registry = packaged_registry()
    result: dict[str, list[dict[str, str]]] = {}
    for key, entry in books.items():
        slug = entry.get("slug") if isinstance(entry, dict) else None
        book = registry.by_catalog(str(slug)) if slug else None
        if book is None:
            continue
        sites = [{"title": repo.title, "site": str(repo.site), "repository": registry.repository(repo.name)}
                 for repo in registry.companions(book.name)]
        if sites:
            result[str(key)] = sites
    return result


def catalog_companions(books: dict[str, Any], catalog: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """Book key -> its published case sites, from the catalog's ``case_sites`` (schema 1.4).

    The catalog is the library's single record of what is published, books and case sites alike.
    """
    keys = {entry.get("slug"): str(key) for key, entry in books.items() if isinstance(entry, dict)}
    result: dict[str, list[dict[str, str]]] = {}
    for site in catalog.get("case_sites") or []:
        key = keys.get(site.get("companion_of"))
        if key is None or site.get("status") != "published":
            continue
        result.setdefault(key, []).append(
            {"title": site["title"], "site": site["site_url"], "repository": site["repository"]})
    return result


def load_companions(document: dict[str, Any], location: str = "registry",
                    catalog: dict[str, Any] | None = None) -> dict[str, list[dict[str, str]]]:
    """Book key -> list of {title, site, repository[, index]}.

    In order: the book registry's own ``companions``; else the catalog's ``case_sites`` when the
    catalog has them (schema 1.4); else CoreForge's registry (:func:`registry_companions`), for a
    catalog written before 1.4.
    """
    if "companions" not in document:
        if catalog is not None and "case_sites" in catalog:
            return catalog_companions(document.get("books") or {}, catalog)
        return registry_companions(document.get("books") or {})
    raw = document.get("companions") or {}
    if not isinstance(raw, dict):
        raise BuildError(f"{location}: 'companions' is a mapping of book keys to lists of sites")
    books = document.get("books") or {}
    result: dict[str, list[dict[str, str]]] = {}
    for key, sites in raw.items():
        if key not in books:
            raise BuildError(f"{location}: companions of {key}, which is not a registered book")
        if not isinstance(sites, list) or not sites:
            raise BuildError(f"{location}: companions of {key} is a non-empty list")
        entries = []
        for site in sites:
            if not isinstance(site, dict) or not {"title", "site", "repository"} <= set(site):
                raise BuildError(f"{location}: each companion of {key} needs title, site and repository")
            for field in ("site", "repository"):
                if not str(site[field]).startswith("https://"):
                    raise BuildError(f"{location}: companion {site['title']!r} {field} must be https")
            entries.append({name: str(value) for name, value in site.items()})
        result[str(key)] = entries
    return result


def index_location(site: dict[str, str]) -> str:
    """Where a companion's index is: its own ``index`` or the latest release's asset."""
    if site.get("index"):
        return site["index"]
    parsed = urllib.parse.urlparse(site["repository"])
    if parsed.scheme != "https" or parsed.netloc != "github.com":
        raise BuildError(f"companion {site['title']!r}: give 'index' for a repository outside github.com")
    return site["repository"].rstrip("/").removesuffix(".git") + "/releases/latest/download/" + INDEX_NAME


def own_key(books: dict[str, dict[str, Any]], book: dict[str, Any]) -> str | None:
    """The registry key of the book being locked, by catalog slug, id or repository."""
    slugs = {str((book.get("catalog") or {}).get("slug") or ""), str(book.get("id") or "")} - {""}
    repository = str((book.get("repository") or {}).get("url") or "").rstrip("/").removesuffix(".git")
    for key, entry in books.items():
        if entry.get("slug") in slugs:
            return key
        if repository and str(entry.get("repository", "")).rstrip("/").removesuffix(".git") == repository:
            return key
    return None


# --- index -----------------------------------------------------------------------------------


def parse_index(data: bytes, location: str) -> dict[str, Any]:
    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BuildError(f"{location}: not a JSON cases index ({exc})") from exc
    if not isinstance(document, dict) or document.get("schema") != INDEX_SCHEMA:
        raise BuildError(f"{location}: expected schema {INDEX_SCHEMA!r}")
    if not isinstance(document.get("cases"), list):
        raise BuildError(f"{location}: a cases index has a 'cases' list")
    return document


def lock_companion(site: dict[str, str], data: bytes, sections: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The lock entry for one companion site and notes on cases the book cannot place."""
    location = index_location(site)
    index = parse_index(data, location)
    cases: list[dict[str, Any]] = []
    notes: list[str] = []
    for case in index["cases"]:
        url = str(case.get("url", ""))
        title = str(case.get("title", ""))
        wanted = [str(s) for s in ((case.get("source") or {}).get("sections") or [])]
        if not url.startswith("https://") or not title:
            notes.append(f"{site['title']}: case {case.get('slug')!r} has no title or https URL")
            continue
        found = [s for s in wanted if s in sections]
        for missing in sorted(set(wanted) - set(found)):
            notes.append(f"{site['title']}: case {title!r} cites section {missing}, which this book does not have")
        if found:
            cases.append({"slug": str(case.get("slug", "")), "title": title, "url": url, "sections": found})
    entry = {
        "title": site["title"],
        "site": site["site"],
        "repository": site["repository"],
        "index": location,
        "index_sha256": hashlib.sha256(data).hexdigest(),
        "release_url": str(index.get("release_url", "")),
        "cases": cases,
    }
    return entry, notes


def companions_of(lock: dict[str, Any] | None) -> list[dict[str, Any]]:
    return list((lock or {}).get("companions") or [])


def cases_by_section(lock: dict[str, Any] | None) -> dict[str, list[dict[str, str]]]:
    """Section number -> the cases that develop it, in lock order."""
    found: dict[str, list[dict[str, str]]] = {}
    for site in companions_of(lock):
        for case in site.get("cases", []):
            for section in case.get("sections", []):
                found.setdefault(section, []).append({"title": case["title"], "url": case["url"]})
    return found


def check_sections(lock: dict[str, Any] | None, sections: dict[str, Any]) -> list[str]:
    """Locked cases whose section the manuscript no longer has."""
    return [
        f"case {case['title']!r} ({site['title']}) develops section {section}, which the manuscript "
        "no longer has; move the case's source.section or run `handbookforge xref lock`"
        for site in companions_of(lock)
        for case in site.get("cases", [])
        for section in case.get("sections", [])
        if section not in sections
    ]


def drift(locked: dict[str, Any], current: dict[str, Any]) -> list[str]:
    """Differences between a locked companion and the one its latest index gives now."""
    before = {case["slug"]: case for case in locked.get("cases", [])}
    after = {case["slug"]: case for case in current.get("cases", [])}
    notes = [f"{locked['title']}: new case {after[s]['title']!r} ({', '.join(after[s]['sections'])})"
             for s in sorted(set(after) - set(before))]
    notes += [f"{locked['title']}: case {before[s]['title']!r} is gone" for s in sorted(set(before) - set(after))]
    for slug in sorted(set(before) & set(after)):
        old, new = before[slug], after[slug]
        if old["sections"] != new["sections"]:
            notes.append(f"{locked['title']}: case {new['title']!r} moved from {', '.join(old['sections'])} "
                         f"to {', '.join(new['sections'])}")
        elif old["url"] != new["url"] or old["title"] != new["title"]:
            notes.append(f"{locked['title']}: case {old['title']!r} is now {new['title']!r} at {new['url']}")
    return notes


# --- build -----------------------------------------------------------------------------------

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
ATTRIBUTES = re.compile(r"\s*\{[^{}]*\}\s*$")
TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
SEPARATOR = re.compile(r"^\s*\|(\s*:?-{3,}:?\s*\|)+\s*$")


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("|", "\\|")


def _section_number(level: int, title: str) -> str | None:
    if level < 2:
        return None
    match = NUMBER.match(ATTRIBUTES.sub("", title).strip())
    return match[1] if match else None


def case_line(cases: list[dict[str, str]]) -> str:
    links = "; ".join(f"[{_escape(case['title'])}]({case['url']})" for case in cases)
    label = LINE_LABEL if len(cases) == 1 else LINES_LABEL
    return f"*{label}:* {links}."


def _cells(row: str) -> list[str]:
    inner = row.strip()[1:-1]
    cells, current, escaped = [], "", False
    for char in inner:
        if char == "|" and not escaped:
            cells.append(current)
            current = ""
            continue
        escaped = char == "\\" and not escaped
        current += char
    cells.append(current)
    return [cell.strip() for cell in cells]


def link_sections(text: str, by_section: dict[str, list[dict[str, str]]], visible: list[int]) -> tuple[str, int]:
    """Add the case line at the end of each section a case develops; return the text and count."""
    lines = text.split("\n")
    headings: list[tuple[int, int, str | None]] = []
    for index in visible:
        match = HEADING.match(lines[index])
        if match:
            level = len(match[1])
            headings.append((index, level, _section_number(level, match[2])))
    inserts: list[tuple[int, str]] = []
    for position, (index, level, number) in enumerate(headings):
        if number is None or number not in by_section:
            continue
        end = len(lines)
        for later, later_level, _ in headings[position + 1:]:
            if later_level <= level:
                end = later
                break
        inserts.append((end, case_line(by_section[number])))
    for end, line in sorted(inserts, key=lambda item: item[0], reverse=True):
        while end > 0 and not lines[end - 1].strip():
            end -= 1
        lines[end:end] = ["", line]
    return "\n".join(lines), len(inserts)


def link_tables(text: str, by_section: dict[str, list[dict[str, str]]], visible: list[int]) -> tuple[str, int]:
    """Add a "Worked case" column to case index tables; return the text and the rows linked."""
    lines = text.split("\n")
    shown = set(visible)
    linked = 0
    index = 0
    while index < len(lines) - 1:
        header, rule = lines[index], lines[index + 1]
        if not (index in shown and TABLE_ROW.match(header) and SEPARATOR.match(rule)
                and _cells(header)[0].strip("*_ ").lower() == "case"):
            index += 1
            continue
        rows = []
        cursor = index + 2
        while cursor < len(lines) and TABLE_ROW.match(lines[cursor]):
            rows.append(cursor)
            cursor += 1
        numbers = [NUMBER.match(_cells(lines[row])[0]) for row in rows]
        matched = [m[1] for m in numbers if m and m[1] in by_section]
        if not rows or not all(numbers) or not matched:
            index = cursor
            continue
        lines[index] = header.rstrip() + f" {COLUMN_LABEL} |"
        lines[index + 1] = rule.rstrip() + " :--- |"
        for row, number in zip(rows, numbers):
            cases = by_section.get(number[1]) if number else None
            cell = "; ".join(f"[{_escape(c['title'])}]({c['url']})" for c in cases) if cases else "—"
            lines[row] = lines[row].rstrip() + f" {cell} |"
            linked += bool(cases)
        index = cursor
    return "\n".join(lines), linked


def stage_case_links(workspace: Path, entries: list[str], lock: dict[str, Any] | None) -> int:
    """Build step: case lines and table links in the staged entries; return how many were added."""
    from .crossbook import _visible_lines

    by_section = cases_by_section(lock)
    if not by_section:
        return 0
    count = 0
    for entry in entries:
        path = workspace / entry
        text = path.read_text(encoding="utf-8")
        visible = [index for index, _ in _visible_lines(text)]
        text, tables = link_tables(text, by_section, visible)
        visible = [index for index, _ in _visible_lines(text)]
        text, sections = link_sections(text, by_section, visible)
        if tables or sections:
            path.write_text(text, encoding="utf-8")
            count += tables + sections
    return count


def site_links(lock: dict[str, Any] | None) -> list[tuple[str, str]]:
    """``(label, url)`` for the cover and the header: one per companion site."""
    sites = companions_of(lock)
    if len(sites) == 1:
        return [(SITE_LABEL, sites[0]["site"])]
    return [(site["title"], site["site"]) for site in sites]


def attach_companions(books: list[dict[str, Any]], registry: Path, catalog: dict[str, Any] | None = None) -> None:
    """Give each catalog book its companion case sites (portal cards): see :func:`load_companions`."""
    document = registry_document(registry.read_bytes(), str(registry))
    slugs = {key: entry.get("slug") for key, entry in (document.get("books") or {}).items()}
    by_slug = {slugs.get(key): sites for key, sites in load_companions(document, str(registry), catalog).items()}
    for book in books:
        sites = by_slug.get(book.get("slug"))
        if sites:
            book["companions"] = [{"title": site["title"], "site": site["site"]} for site in sites]


def registry_document(data: bytes, location: str) -> dict[str, Any]:
    document = yaml.safe_load(data.decode("utf-8"))
    if not isinstance(document, dict):
        raise BuildError(f"{location}: a registry is a YAML mapping")
    return document
