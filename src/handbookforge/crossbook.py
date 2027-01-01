"""Keyed references between books: ``{SA:5.1}`` in prose becomes a link to another book's section.

A book writes ``{KEY:N.M}`` (a numbered section), ``{KEY:N}`` (a chapter), ``{KEY:A}`` or
``{KEY:A.1}`` (an appendix and its sections) or ``{KEY:#id}`` (a heading's explicit id). Inside a
Markdown link target, ``[text]({KEY:N.M})``, only the URL is substituted.

The keys come from the library's book registry (``catalog/xref-books.yaml`` in the hub): a key
names either a catalog slug, whose latest approved release is used, or a draft repository and ref.
``handbookforge xref lock`` reads the registry, derives each referenced book's section index from
that book's own source (the release's ``book-source.zip``, so a published book never needs a
change) and writes ``xrefs.lock.json`` with only the targets the book uses. The build and
``validate-book --full`` read the lock and never the network, so builds stay reproducible;
``xref check --online`` reports targets that moved since the lock was written.
"""

from __future__ import annotations

from contextvars import ContextVar
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
from typing import Any
import urllib.parse
import urllib.request
import zipfile

import yaml

from .build_staging import _reading_groups
from .build_types import BuildError
from .validation import CheckResult, Issue

LOCK_NAME = "xrefs.lock.json"
LOCK_SCHEMA = "1.1"
# 1.1 adds "companions", the case sites that develop the book's sections (HF-DEC-007).
LOCK_SCHEMAS = {"1.0", "1.1"}
INDEX_SCHEMA = "1.0"
DEFAULT_REGISTRY = (
    "https://raw.githubusercontent.com/cesarcastrocuba/handbooks-hub/main/catalog/xref-books.yaml"
)
DEFAULT_CATALOG = (
    "https://raw.githubusercontent.com/cesarcastrocuba/handbooks-hub/main/catalog/catalog.json"
)
USER_AGENT = "handbookforge-xref"
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024

KEY = r"[A-Z][A-Z0-9]{0,7}"
TARGET = r"#[A-Za-z][A-Za-z0-9:_-]*|[0-9]+(?:\.[0-9]+)*|[A-Z](?:\.[0-9]+)*"
REFERENCE = re.compile(r"\{(" + KEY + r"):(" + TARGET + r")\}")
LINK_TARGET = re.compile(r"\]\(\{(" + KEY + r"):(" + TARGET + r")\}\)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE = re.compile(r"(`+)(?:(?!\1).)+?\1")
INLINE_COMMENT = re.compile(r"<!--.*?-->")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
ATTRIBUTES = re.compile(r"\s*\{([^{}]*)\}\s*$")
IDENTIFIER = re.compile(r"(?:^|\s)#([A-Za-z][A-Za-z0-9:_-]*)(?=\s|$)")


# --- scanning a manuscript -------------------------------------------------------------------


def _visible_lines(text: str) -> list[tuple[int, str]]:
    """Lines outside YAML front matter, fenced code and HTML comments."""
    lines = text.split("\n")
    result: list[tuple[int, str]] = []
    start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() in {"---", "..."}:
                start = index + 1
                break
    fence = ""
    comment = False
    for index in range(start, len(lines)):
        line = lines[index]
        if fence:
            if line.strip().startswith(fence):
                fence = ""
            continue
        if match := FENCE.match(line):
            fence = match[1]
            continue
        if comment:
            comment = "-->" not in line
            continue
        if "<!--" in line and "-->" not in line.split("<!--", 1)[1]:
            comment = True
            continue
        result.append((index, line))
    return result


def _without_code(line: str) -> str:
    """Blank inline code and one-line comments, keeping every other offset."""
    line = INLINE_CODE.sub(lambda match: " " * len(match[0]), line)
    return INLINE_COMMENT.sub(lambda match: " " * len(match[0]), line)


def find_references(text: str) -> list[tuple[int, str]]:
    """``(line number, "KEY:target")`` for every keyed reference outside code."""
    found: list[tuple[int, str]] = []
    for index, line in _visible_lines(text):
        for match in REFERENCE.finditer(_without_code(line)):
            found.append((index + 1, f"{match[1]}:{match[2]}"))
    return found


def _book_entries(root: Path) -> tuple[dict[str, Any], dict[str, list[str]], list[str]]:
    book = yaml.safe_load((root / "book.yaml").read_text(encoding="utf-8"))
    if not isinstance(book, dict):
        raise BuildError(f"{root / 'book.yaml'} is not a YAML mapping")
    groups = _reading_groups(book, root)
    entries = [e for g in ("front", "chapters", "back", "appendices", "references") for e in groups[g]]
    return book, groups, entries


def book_references(root: Path) -> dict[str, list[str]]:
    """Every keyed reference of a book: ``{"SA:5.1": ["manuscript/chapters/x.qmd:12", ...]}``."""
    _book, _groups, entries = _book_entries(root)
    used: dict[str, list[str]] = {}
    for entry in entries:
        text = (root / entry).read_text(encoding="utf-8")
        for line, reference in find_references(text):
            used.setdefault(reference, []).append(f"{entry}:{line}")
    return used


# --- the section index of a book -------------------------------------------------------------


def _number(level: int, title: str) -> str | None:
    if level == 1:
        if match := re.match(r"^(\d+)[.]?\s", title):
            return str(int(match[1]))
        if match := re.match(r"^Appendix ([A-Z])\b", title):
            return match[1]
        return None
    if match := re.match(r"^([0-9A-Z]+(?:\.\d+)+)\s", title):
        return match[1]
    return None


def _page(entry: str) -> str:
    path = PurePosixPath(entry)
    return str(path.with_suffix(".html"))


def section_index(root: Path) -> dict[str, Any]:
    """The numbered headings of a book with the page and anchor its reading site gives them.

    Anchors are those the build assigns (``xref_links.stage_cross_references``): an explicit
    ``{#id}`` is kept, otherwise ``sec_N_M``. The book must enable ``cross_reference_links`` or a
    glossary, which is what makes the build write those anchors.
    """
    from .xref_links import stage_cross_references

    book, groups, entries = _book_entries(root)
    publication = book.get("publication", {}) or {}
    manuscript = book.get("manuscript", {}) or {}
    if not publication.get("cross_reference_links") and not manuscript.get("glossary"):
        raise BuildError(
            f"{book.get('id')}: the book enables neither cross_reference_links nor a glossary, "
            "so its reading site has no stable section anchors to link to"
        )
    sections: dict[str, dict[str, str]] = {}
    with tempfile.TemporaryDirectory() as scratch:
        workspace = Path(scratch)
        for entry in entries:
            target = workspace / entry
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / entry, target)
        stage_cross_references(workspace, list(entries), groups=groups, link_prose=False)
        for entry in entries:
            text = (workspace / entry).read_text(encoding="utf-8")
            for _index, line in _visible_lines(text):
                heading = HEADING.match(line)
                if not heading:
                    continue
                level, raw = len(heading[1]), heading[2]
                attributes = ATTRIBUTES.search(raw)
                identity = IDENTIFIER.search(attributes[1]) if attributes else None
                title = ATTRIBUTES.sub("", raw).strip()
                number = _number(level, title)
                if number is None or identity is None:
                    continue
                if number in sections:
                    raise BuildError(
                        f"{book.get('id')}: section {number} appears twice ({sections[number]['page']} "
                        f"and {_page(entry)})"
                    )
                sections[number] = {"page": _page(entry), "id": identity[1], "title": title}
    return {"schema_version": INDEX_SCHEMA, "book": book.get("id"), "title": str(book.get("title") or ""),
            "sections": sections}


def resolve_target(index: dict[str, Any], target: str) -> tuple[str, dict[str, str]] | None:
    """``(number, section)`` for ``N.M`` or ``#id``; ``None`` when the book has no such target."""
    sections: dict[str, dict[str, str]] = index["sections"]
    if target.startswith("#"):
        identity = target[1:]
        for number, section in sections.items():
            if section["id"] == identity:
                return number, section
        return None
    section = sections.get(target)
    return (target, section) if section else None


# --- registry, catalog and sources ------------------------------------------------------------


def _fetch(location: str) -> bytes:
    """Read a URL (https or file) or a local path."""
    parsed = urllib.parse.urlparse(location)
    if parsed.scheme in {"", "file"}:
        path = Path(urllib.parse.unquote(parsed.path) if parsed.scheme else location)
        return path.read_bytes()
    if parsed.scheme != "https":
        raise BuildError(f"refusing to fetch {location}: only https, file or a local path")
    request = urllib.request.Request(location, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - https only
            data = response.read(MAX_ARCHIVE_BYTES + 1)
    except OSError as exc:
        raise BuildError(f"cannot fetch {location}: {exc}") from exc
    if len(data) > MAX_ARCHIVE_BYTES:
        raise BuildError(f"{location} is larger than {MAX_ARCHIVE_BYTES} bytes")
    return data


def load_registry(location: str) -> dict[str, dict[str, Any]]:
    """The hub's book registry: key -> {slug} or {repository, ref, reading_url}."""
    return _registry_books(yaml.safe_load(_fetch(location).decode("utf-8")), location)


def _registry_books(document: Any, location: str) -> dict[str, dict[str, Any]]:
    if not isinstance(document, dict) or not isinstance(document.get("books"), dict):
        raise BuildError(f"{location}: a registry is a mapping with a 'books' mapping")
    books: dict[str, dict[str, Any]] = {}
    for key, entry in document["books"].items():
        if not isinstance(key, str) or not re.fullmatch(KEY, key):
            raise BuildError(f"{location}: invalid book key {key!r} (1-8 capitals and digits)")
        if not isinstance(entry, dict) or not (
            "slug" in entry or {"repository", "ref", "reading_url"} <= set(entry)
        ):
            raise BuildError(
                f"{location}: key {key} needs a catalog 'slug', or 'repository', 'ref' and "
                "'reading_url' for a book not yet in the catalog"
            )
        books[key] = entry
    return books


def _codeload(repository: str, ref: str) -> str:
    parsed = urllib.parse.urlparse(repository)
    if parsed.scheme != "https" or parsed.netloc != "github.com":
        raise BuildError(f"draft repository {repository} must be an https://github.com URL")
    owner_repo = parsed.path.strip("/").removesuffix(".git")
    return f"https://codeload.github.com/{owner_repo}/zip/{urllib.parse.quote(ref, safe='')}"


def describe_book(key: str, entry: dict[str, Any], catalog: dict[str, Any] | None) -> dict[str, str]:
    """Where a key's source and reading site are: the catalog's latest release, or a draft ref."""
    if "slug" in entry:
        if catalog is None:
            raise BuildError(f"key {key} names a catalog slug but no catalog was read")
        for book in catalog.get("books", []):
            if book.get("slug") == entry["slug"]:
                release = book.get("latest_release") or {}
                source = (release.get("assets") or {}).get("source")
                if not source or not book.get("reading_url"):
                    raise BuildError(f"catalog entry {entry['slug']} has no source asset or reading_url")
                return {
                    "slug": entry["slug"],
                    "title": str(book.get("title", "")),
                    "edition": str(release.get("version", "")),
                    "tag": str(release.get("tag", "")),
                    "reading_url": book["reading_url"],
                    "source": source,
                }
        raise BuildError(f"key {key}: slug {entry['slug']} is not in the catalog")
    return {
        "slug": str(entry.get("slug", key.lower())),
        "title": str(entry.get("title", "")),
        "edition": "",
        "tag": str(entry["ref"]),
        "reading_url": str(entry["reading_url"]),
        "source": str(entry.get("source") or _codeload(str(entry["repository"]), str(entry["ref"]))),
    }


def _extract_book(archive_bytes: bytes, destination: Path) -> Path:
    """Unpack only manuscript text from an archive and return the directory holding book.yaml."""
    wanted = {".qmd", ".yml", ".yaml", ".md"}
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        for info in archive.infolist():
            path = PurePosixPath(info.filename)
            if info.is_dir() or path.is_absolute() or ".." in path.parts:
                continue
            if path.suffix not in wanted:
                continue
            target = destination.joinpath(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(info))
    candidates = sorted(destination.rglob("book.yaml"), key=lambda p: len(p.parts))
    if not candidates:
        raise BuildError("the source archive has no book.yaml")
    return candidates[0].parent


def remote_index(book: dict[str, str]) -> tuple[dict[str, Any], str]:
    """The section index of a registered book and the SHA-256 of the archive it came from."""
    data = _fetch(book["source"])
    with tempfile.TemporaryDirectory() as scratch:
        root = _extract_book(data, Path(scratch))
        return section_index(root), hashlib.sha256(data).hexdigest()


# --- the lock --------------------------------------------------------------------------------


def _url(reading_url: str, section: dict[str, str]) -> str:
    return reading_url.rstrip("/") + "/" + section["page"] + "#" + section["id"]


def write_lock(
    root: Path, *, registry: str = DEFAULT_REGISTRY, catalog: str = DEFAULT_CATALOG
) -> tuple[dict[str, Any], list[str]]:
    """Resolve every keyed reference and write ``xrefs.lock.json``; return it and the problems."""
    from . import companions

    used = book_references(root)
    keys = sorted({reference.split(":", 1)[0] for reference in used})
    registry_document = yaml.safe_load(_fetch(registry).decode("utf-8"))
    books_by_key = _registry_books(registry_document, registry)
    needs_catalog = any("slug" in books_by_key.get(key, {}) for key in keys) or "companions" not in registry_document
    catalog_document = json.loads(_fetch(catalog).decode("utf-8")) if needs_catalog else None
    companion_sites = companions.load_companions(registry_document, registry, catalog_document)
    problems: list[str] = []
    lock: dict[str, Any] = {"schema_version": LOCK_SCHEMA, "books": {}, "targets": {}, "companions": []}
    book_document, _groups, _entries = _book_entries(root)
    key_of_book = companions.own_key(books_by_key, book_document)
    if key_of_book and companion_sites.get(key_of_book):
        sections = section_index(root)["sections"]
        for site in companion_sites[key_of_book]:
            entry, notes = companions.lock_companion(site, _fetch(companions.index_location(site)), sections)
            lock["companions"].append(entry)
            problems.extend(notes)
    indexes: dict[str, dict[str, Any]] = {}
    for key in keys:
        if key not in books_by_key:
            problems.append(f"{key}: not in the book registry ({', '.join(used_in(used, key))})")
            continue
        book = describe_book(key, books_by_key[key], catalog_document)
        index, digest = remote_index(book)
        indexes[key] = index
        lock["books"][key] = {
            "slug": book["slug"],
            # The book's name, printed beside a reference to it (0.54.1).
            "title": book["title"] or str(index.get("title") or ""),
            "edition": book["edition"],
            "tag": book["tag"],
            "reading_url": book["reading_url"],
            "source": book["source"],
            "source_sha256": digest,
        }
    for reference in sorted(used):
        key, target = reference.split(":", 1)
        if key not in indexes:
            continue
        resolved = resolve_target(indexes[key], target)
        if resolved is None:
            problems.append(
                f"{reference}: no such section in {lock['books'][key]['slug']} "
                f"{lock['books'][key]['edition'] or lock['books'][key]['tag']} "
                f"({', '.join(used[reference])})"
            )
            continue
        number, section = resolved
        lock["targets"][reference] = {
            "number": number,
            "title": section["title"],
            "url": _url(lock["books"][key]["reading_url"], section),
        }
    if not problems:
        (root / LOCK_NAME).write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return lock, problems


def used_in(used: dict[str, list[str]], key: str) -> list[str]:
    return sorted({place for reference, places in used.items() if reference.startswith(key + ":") for place in places})


def read_lock(root: Path) -> dict[str, Any] | None:
    path = root / LOCK_NAME
    if not path.is_file():
        return None
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema_version") not in LOCK_SCHEMAS:
        raise BuildError(f"{path}: unsupported schema_version {document.get('schema_version')!r}")
    return document


def check_book(root: Path) -> CheckResult:
    """Offline: every keyed reference of the book has a target in ``xrefs.lock.json``."""
    label = str(root / LOCK_NAME)
    try:
        used = book_references(root)
        lock = read_lock(root)
    except (BuildError, OSError, ValueError, yaml.YAMLError) as exc:
        return CheckResult(label, (Issue(label, str(exc)),))
    issues: list[Issue] = []
    if lock and lock.get("companions"):
        from . import companions

        try:
            sections = section_index(root)["sections"]
        except (BuildError, OSError, ValueError, yaml.YAMLError) as exc:
            return CheckResult(label, (Issue(label, str(exc)),))
        issues += [Issue(label, problem) for problem in companions.check_sections(lock, sections)]
    if not used:
        return CheckResult(label, tuple(issues))
    if lock is None:
        return CheckResult(
            label,
            (Issue(label, f"the manuscript has {len(used)} cross-book reference(s) but no lock; "
                          "run `handbookforge xref lock`"),),
        )
    issues += [
        Issue(places[0], f"{{{reference}}} is not in {LOCK_NAME}; run `handbookforge xref lock`")
        for reference, places in sorted(used.items())
        if reference not in lock.get("targets", {})
    ]
    return CheckResult(label, tuple(issues))


def check_drift(root: Path, *, registry: str = DEFAULT_REGISTRY, catalog: str = DEFAULT_CATALOG) -> list[str]:
    """Online: targets whose URL or title changed in the registered book since the lock."""
    lock = read_lock(root)
    if lock is None:
        return []
    from . import companions

    registry_document = yaml.safe_load(_fetch(registry).decode("utf-8"))
    books_by_key = _registry_books(registry_document, registry)
    needs_catalog = any("slug" in books_by_key.get(key, {}) for key in lock["books"])
    catalog_document = json.loads(_fetch(catalog).decode("utf-8")) if needs_catalog else None
    notes: list[str] = []
    book_document, _groups, _entries = _book_entries(root)
    key_of_book = companions.own_key(books_by_key, book_document)
    if catalog_document is None and "companions" not in registry_document:
        catalog_document = json.loads(_fetch(catalog).decode("utf-8"))
    current_sites = companions.load_companions(registry_document, registry, catalog_document).get(key_of_book or "", [])
    locked_sites = {site["site"]: site for site in lock.get("companions") or []}
    if current_sites or locked_sites:
        sections = section_index(root)["sections"]
        for site in current_sites:
            current, _notes = companions.lock_companion(site, _fetch(companions.index_location(site)), sections)
            if site["site"] not in locked_sites:
                notes.append(f"{site['title']}: new companion site; run `handbookforge xref lock`")
                continue
            notes += companions.drift(locked_sites.pop(site["site"]), current)
        notes += [f"{site['title']}: no longer a companion in the registry" for site in locked_sites.values()]
    indexes: dict[str, tuple[dict[str, str], dict[str, Any]]] = {}
    for key, locked in lock["books"].items():
        if key not in books_by_key:
            notes.append(f"{key}: no longer in the book registry")
            continue
        book = describe_book(key, books_by_key[key], catalog_document)
        if book["source"] == locked["source"]:
            continue
        indexes[key] = (book, remote_index(book)[0])
        notes.append(
            f"{key}: locked {locked['edition'] or locked['tag']}, registry now names "
            f"{book['edition'] or book['tag']}"
        )
    for reference, locked in sorted(lock["targets"].items()):
        key, target = reference.split(":", 1)
        if key not in indexes:
            continue
        book, index = indexes[key]
        resolved = resolve_target(index, target)
        if resolved is None:
            notes.append(f"{reference}: gone in {book['edition'] or book['tag']}")
            continue
        number, section = resolved
        if _url(book["reading_url"], section) != locked["url"] or section["title"] != locked["title"]:
            notes.append(f"{reference}: now {number} {section['title']!r}")
    return notes


# --- rendering -------------------------------------------------------------------------------


def _label(number: str) -> str:
    if re.fullmatch(r"\d+", number):
        return f"Chapter {number}"
    if re.fullmatch(r"[A-Z]", number):
        return f"Appendix {number}"
    return f"Section {number}"


# The books' names by key, for text read without the lock at hand (the study data and the cards).
BOOK_TITLES: ContextVar[dict[str, str]] = ContextVar("BOOK_TITLES", default={})
SENTENCE_END = re.compile(r"[.!?:;][*_)\]\"”’]*\s+(?=[A-Z*_\[(\"“{])")


def book_titles(lock: dict[str, Any] | None) -> dict[str, str]:
    """``{key: title}`` of the books a lock names (an earlier lock has no titles)."""
    return {key: str(book.get("title") or "") for key, book in ((lock or {}).get("books") or {}).items()
            if book.get("title")}


def titles_of(root: Path) -> dict[str, str]:
    """The books' names from the lock at ``root`` (none when it has no lock)."""
    try:
        return book_titles(read_lock(root))
    except (BuildError, ValueError):
        return {}


def _named(before: str, key: str, title: str) -> bool:
    """Whether the sentence up to a reference already names the book ``title``, or cites ``key``.

    ``The *Software Architecture Handbook* covers it in {SW:18}`` needs no second name, nor does
    the second of ``{SEC:14.5} and {SEC:16.1}``; a reference on its own gets it.
    """
    start = 0
    for found in SENTENCE_END.finditer(before):
        start = found.end()
    sentence = before[start:]
    sentence = sentence[sentence.rfind("|") + 1:]  # a table cell is a context of its own
    short = re.sub(r"\s+Handbook$", "", title)
    return short.lower() in sentence.lower() or f"{{{key}:" in sentence


def reference_label(number: str, key: str, before: str, titles: dict[str, str]) -> str:
    """``Section 5.2``, followed by the book's name where the sentence does not give it:
    ``Section 5.2 of the *Software Architecture Handbook*`` (0.54.1). Without a title (a lock
    written before 0.54.1) the label is the number alone, as before."""
    label = _label(number)
    title = titles.get(key, "")
    if title and not _named(before, key, title):
        return f"{label} of the *{title}*"
    return label


def plain_references(text: str, titles: dict[str, str] | None = None) -> str:
    """Keyed references written as the reader sees them, without the link: ``{SW:5.2}`` reads
    ``Section 5.2``, with the book's name when the sentence lacks it (``titles`` or
    ``BOOK_TITLES``). A reference to a named anchor, whose number only the lock knows, is dropped.
    A library span keeps only its words."""

    from .library import plain

    titles = BOOK_TITLES.get() if titles is None else titles
    text = plain(text)  # library spans ([ISO/IEC 42001]{source=...}) read as their words (HF-DEC-022)

    def label(m: re.Match[str]) -> str:
        if not re.fullmatch(r"\d+(?:\.\d+)*|[A-Z](?:\.\d+)*", m[2]):
            return ""
        # The paragraph up to the reference: a wrapped sentence may name the book a line earlier.
        start = text.rfind("\n\n", 0, m.start())
        start = 0 if start < 0 else start + 2
        return reference_label(m[2], m[1], text[start:m.start()].replace("\n", " "), titles)

    return REFERENCE.sub(label, text)


# A line that opens its own block: a list item, a heading, a table row, a callout or quote line.
BLOCK_START = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|#{1,6}\s|\||:::|>)")


def _paragraph_before(lines: list[str], index: int) -> str:
    """The lines of the paragraph before line ``index``, joined (a wrapped sentence names the book a
    line earlier); empty at a paragraph's first line."""
    start = index
    while start > 0 and lines[start - 1].strip() and not BLOCK_START.match(lines[start]):
        start -= 1
    return "".join(_without_code(line) + " " for line in lines[start:index])


def render_references(text: str, lock: dict[str, Any] | None, entry: str = "") -> str:
    """Replace keyed references with Markdown links from the lock; code is left as written."""
    targets = (lock or {}).get("targets", {})
    titles = book_titles(lock)
    lines = text.split("\n")

    def target_of(key: str, target: str, line_number: int) -> dict[str, str]:
        reference = f"{key}:{target}"
        if reference not in targets:
            raise BuildError(
                f"{entry}:{line_number}: {{{reference}}} is not in {LOCK_NAME}; run `handbookforge xref lock`"
            )
        return targets[reference]

    for index, line in _visible_lines(text):
        masked = _without_code(line)
        if not REFERENCE.search(masked):
            continue
        pieces: list[str] = []
        cursor = 0
        spans: list[tuple[int, int, str]] = []
        for match in LINK_TARGET.finditer(masked):
            found = target_of(match[1], match[2], index + 1)
            spans.append((match.start(), match.end(), "](" + found["url"] + ")"))
        for match in REFERENCE.finditer(masked):
            if any(start <= match.start() < end for start, end, _ in spans):
                continue
            found = target_of(match[1], match[2], index + 1)
            label = reference_label(found["number"], match[1], _paragraph_before(lines, index) + masked[:match.start()],
                                    titles)
            spans.append((match.start(), match.end(), f"[{label}]({found['url']})"))
        for start, end, replacement in sorted(spans):
            pieces.append(line[cursor:start])
            pieces.append(replacement)
            cursor = end
        pieces.append(line[cursor:])
        lines[index] = "".join(pieces)
    return "\n".join(lines)


def stage_book_references(workspace: Path, entries: list[str]) -> int:
    """Build step: render keyed references in the staged entries; return how many were linked."""
    lock = read_lock(workspace)
    count = 0
    for entry in entries:
        path = workspace / entry
        text = path.read_text(encoding="utf-8")
        found = find_references(text)
        if not found:
            continue
        count += len(found)
        path.write_text(render_references(text, lock, entry), encoding="utf-8")
    return count
