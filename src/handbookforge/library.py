"""Shared library records: sources, terms and products written once in the hub, cited by key (``HF-DEC-022``).

The hub keeps one record per source (book, article, web page, standard, law, talk...), per term and
per product of the dated market tables, under ``library/`` (``sources.yaml``, ``terms.yaml``,
``products.yaml``). A book opts in with a ``library.yaml`` at its root and then:

- cites a source, a term or a product in prose as a Pandoc span, ``[ISO/IEC 42001]{source=iso-iec-42001}``
  (``term=`` and ``product=`` likewise). The reader sees the words as written in every edition; the
  key ties them to the record;
- lets this module write its references and glossary between markers, from the records::

      <!-- library:references strategy -->
      ...generated...
      <!-- /library -->

``handbookforge library lock`` copies the records the book uses into ``library.lock.json``, so the
build and ``library check`` never read the network and a change in the hub reaches the book only at
its next lock. ``library status`` compares the lock with the hub and lists, per changed record,
what changed and every section that cites it: the review work list of the next edition.

A case site keeps its own source registry; its ``library.yaml`` maps its source ids to hub keys
(``sources: {aig-ai-act: eu-ai-act}``) and ``library check`` verifies that each mapped key exists.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
import subprocess
import textwrap
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

CONFIG = "library.yaml"
LOCK_NAME = "library.lock.json"
LOCK_SCHEMA = "1.0"
DEFAULT_HUB = "https://raw.githubusercontent.com/cesarcastrocuba/handbooks-hub/main/library"
KINDS = ("sources", "terms", "products")
ATTRIBUTE = {"source": "sources", "term": "terms", "product": "products"}
KEY = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SPAN = re.compile(r"\[([^\]\n]+)\]\{(source|term|product)=([a-z0-9][a-z0-9-]*)\}")
PARTS = ("references", "further_reading", "glossary")
REGION = re.compile(r"^<!-- library:(references|further-reading|glossary) ([a-z0-9-]+) -->\n(.*?)^<!-- /library -->$",
                    re.MULTILINE | re.DOTALL)
HEADING = re.compile(r"^(#{1,6}) (.+?)(?:\s+\{[^}]*\})?\s*$")
SOURCE_KINDS = {"book", "article", "report", "web", "standard", "framework", "law", "guideline",
                "specification", "talk", "dataset", "documentation"}
SOURCE_STATUS = {"current", "draft", "withdrawn", "superseded"}
PRODUCT_STATUS = {"active", "archived", "discontinued"}
REQUIRED = {"sources": ("kind", "citation"), "terms": ("term", "definition"), "products": ("name", "url")}
WIDTH = 100


class LibraryError(ValueError):
    """A library file or ``library.yaml`` is malformed."""


@dataclass(frozen=True)
class Place:
    file: str
    line: int
    section: str


def plain(text: str) -> str:
    """Spans written as the reader sees them: ``[ISO/IEC 42001]{source=iso-iec-42001}`` reads ``ISO/IEC 42001``."""
    return SPAN.sub(r"\1", text)


# --- hub records ------------------------------------------------------------------------------


def _read(location: str) -> bytes:
    from .crossbook import _fetch

    return _fetch(location)


def load_hub(location: str) -> dict[str, dict[str, dict[str, Any]]]:
    """The hub's records by kind, read from a directory or a URL base; checked."""
    records: dict[str, dict[str, dict[str, Any]]] = {}
    for kind in KINDS:
        document = yaml.safe_load(_read(f"{location.rstrip('/')}/{kind}.yaml").decode("utf-8")) or {}
        records[kind] = document.get(kind) or {}
    problems = record_problems(records)
    if problems:
        raise LibraryError(f"{location}: " + "; ".join(problems[:10]))
    return records


def record_problems(records: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Keys, required fields and closed vocabularies of every record."""
    problems: list[str] = []
    for kind in KINDS:
        for key, record in (records.get(kind) or {}).items():
            where = f"{kind}.{key}"
            if not KEY.match(str(key)):
                problems.append(f"{where}: a key is lowercase letters, digits and hyphens")
            if not isinstance(record, Mapping):
                problems.append(f"{where}: not a mapping")
                continue
            problems += [f"{where}: missing {field}" for field in REQUIRED[kind] if not record.get(field)]
            if kind == "sources":
                if record.get("kind") not in SOURCE_KINDS:
                    problems.append(f"{where}: kind must be one of {', '.join(sorted(SOURCE_KINDS))}")
                if record.get("status", "current") not in SOURCE_STATUS:
                    problems.append(f"{where}: status must be one of {', '.join(sorted(SOURCE_STATUS))}")
                if record.get("status") == "superseded" and record.get("superseded_by") not in records["sources"]:
                    problems.append(f"{where}: superseded_by must name another source")
            if kind == "products" and record.get("status", "active") not in PRODUCT_STATUS:
                problems.append(f"{where}: status must be one of {', '.join(sorted(PRODUCT_STATUS))}")
            if kind == "terms" and record.get("source"):
                source = str(record["source"])
                if not source.startswith("book:") and source not in (records.get("sources") or {}):
                    problems.append(f"{where}: source {source} is neither book:KEY:N.M nor a source key")
            for field in ("reviewed", "accessed"):
                if field in record and not isinstance(record[field], _dt.date):
                    problems.append(f"{where}: {field} must be a date (YYYY-MM-DD)")
    return problems


# --- the book's side ----------------------------------------------------------------------------


def load_config(root: Path) -> dict[str, Any] | None:
    path = root / CONFIG
    if not path.is_file():
        return None
    config = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(config, dict):
        raise LibraryError(f"{CONFIG}: not a mapping")
    for part in PARTS:
        block = config.get(part)
        if block is not None and not (isinstance(block, dict) and isinstance(block.get("groups"), dict)):
            raise LibraryError(f"{CONFIG}: {part} needs groups")
    return config


def _documents(root: Path) -> list[Path]:
    manuscript = root / "manuscript"
    return sorted(manuscript.rglob("*.qmd")) if manuscript.is_dir() else []


def places(root: Path) -> dict[tuple[str, str], list[Place]]:
    """Every span in the manuscript, by (kind, key), with the section it stands in."""
    found: dict[tuple[str, str], list[Place]] = {}
    for path in _documents(root):
        section = ""
        fenced = False
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
            if fenced:
                continue
            heading = HEADING.match(line)
            if heading:
                section = plain(heading[2])[:80]
            for match in SPAN.finditer(line):
                place = Place(path.relative_to(root).as_posix(), number, section)
                found.setdefault((ATTRIBUTE[match[2]], match[3]), []).append(place)
    return found


def _item(item: Any) -> tuple[str, str]:
    """A list entry: ``key`` or ``{key: note}`` (a note such as ``Article 3.`` follows the citation)."""
    if isinstance(item, Mapping):
        ((key, note),) = item.items()
        return str(key), str(note or "")
    return str(item), ""


def _list_keys(config: Mapping[str, Any], part: str) -> set[str]:
    return {_item(item)[0] for items in ((config.get(part) or {}).get("groups") or {}).values() for item in items or []}


def _regions(root: Path) -> dict[tuple[str, str], Place]:
    """Where each marked region stands: (part, group) -> place of its opening marker."""
    found: dict[tuple[str, str], Place] = {}
    for path in _documents(root):
        section = ""
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            heading = HEADING.match(line)
            if heading:
                section = plain(heading[2])[:80]
            marker = re.match(r"^<!-- library:(references|further-reading|glossary) ([a-z0-9-]+) -->$", line)
            if marker:
                found[(marker[1].replace("-", "_"), marker[2])] = Place(path.relative_to(root).as_posix(), number, section)
    return found


def _case_citations(root: Path, ids: list[str]) -> list[str]:
    """Where a case site's Markdown cites its own source ids (``[@id]``), with the heading above."""
    if not ids:
        return []
    pattern = re.compile(r"\[@(" + "|".join(map(re.escape, ids)) + r")\b")
    found: list[str] = []
    for path in sorted(root.rglob("*.md")):
        if ".git" in path.parts:
            continue
        section = ""
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            heading = HEADING.match(line)
            if heading:
                section = heading[2][:80]
            if pattern.search(line):
                found.append(f"{path.relative_to(root).as_posix()}:{number} ({section})")
    return found


def _group_keys(config: Mapping[str, Any]) -> dict[str, set[str]]:
    used: dict[str, set[str]] = {kind: set() for kind in KINDS}
    used["sources"] |= _list_keys(config, "references") | _list_keys(config, "further_reading")
    for group in ((config.get("glossary") or {}).get("groups") or {}).values():
        used["terms"].update((group or {}).get("terms") or {})
    for key in (config.get("sources") or {}).values():
        used["sources"].add(key)
    return used


def used_keys(root: Path, config: Mapping[str, Any]) -> dict[str, set[str]]:
    used = _group_keys(config)
    for kind, key in places(root):
        used[kind].add(key)
    return used


def _commit(location: str) -> str | None:
    path = Path(location)
    if not path.exists():
        return None
    try:
        return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], check=True,
                              capture_output=True, text=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def write_lock(root: Path, hub: str | None = None) -> tuple[dict[str, Any], list[str]]:
    """Copy the records the book uses into ``library.lock.json``; return it and the missing keys."""
    config = load_config(root)
    if config is None:
        raise LibraryError(f"no {CONFIG}")
    location = hub or str(config.get("hub") or DEFAULT_HUB)
    records = load_hub(location)
    used = used_keys(root, config)
    # A local checkout is recorded as the configured hub at the checkout's commit.
    lock: dict[str, Any] = {"schema_version": LOCK_SCHEMA,
                            "hub": location if "://" in location else str(config.get("hub") or DEFAULT_HUB),
                            "commit": _commit(location)}
    problems: list[str] = []
    for kind in KINDS:
        lock[kind] = {}
        for key in sorted(used[kind]):
            if key in records[kind]:
                lock[kind][key] = records[kind][key]
            else:
                problems.append(f"{kind}.{key}: not in the hub")
    # A source that a term names travels with the term.
    for term in lock["terms"].values():
        source = str(term.get("source") or "")
        if source and not source.startswith("book:") and source in records["sources"]:
            lock["sources"].setdefault(source, records["sources"][source])
    if not problems:
        (root / LOCK_NAME).write_text(json.dumps(lock, indent=2, sort_keys=True, default=str, ensure_ascii=False) + "\n",
                                      encoding="utf-8")
    return lock, problems


def read_lock(root: Path) -> dict[str, Any] | None:
    path = root / LOCK_NAME
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _wrap(citation: str) -> str:
    return "\n".join(textwrap.wrap(f"- {' '.join(citation.split())}", width=WIDTH, subsequent_indent="  ",
                                   break_long_words=False, break_on_hyphens=False))


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def render_region(part: str, group: str, config: Mapping[str, Any], lock: Mapping[str, Any]) -> str:
    """The generated body of one marked region, ending in a blank line.

    The blank line keeps the closing marker a block of its own: directly after a list item or a
    table caption, Pandoc would read the comment as part of it.
    """
    return _render(part, group, config, lock) + "\n"


def _render(part: str, group: str, config: Mapping[str, Any], lock: Mapping[str, Any]) -> str:
    groups = (config.get(part) or {}).get("groups") or {}
    if group not in groups:
        raise LibraryError(f"{CONFIG}: {part} has no group {group}")
    if part in {"references", "further_reading"}:
        lines = []
        for item in groups[group] or []:
            key, note = _item(item)
            lines.append(_wrap(f"{lock['sources'][key]['citation']} {note}".strip()) + "\n")
        return "".join(lines)
    spec = groups[group] or {}
    book = str(config.get("book") or "")
    header = [str(column) for column in spec.get("columns") or ("Term", "Meaning", "See")]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(":---" for _ in header) + " |"]
    for key, see in (spec.get("terms") or {}).items():
        term = lock["terms"][key]
        definition = (term.get("book_definitions") or {}).get(book) or term["definition"]
        lines.append(f"| {_cell(term['term'])} | {_cell(definition)} | {_cell(see or '')} |")
    # The caption belongs inside the region: a marker between a table and its caption detaches it.
    if spec.get("caption"):
        lines += ["", f": {spec['caption']}"]
    return "\n".join(lines) + "\n"


def generate(root: Path, *, write: bool) -> list[tuple[str, str]]:
    """Write (or, with ``write=False``, compare) every marked region; return (location, problem)."""
    config = load_config(root)
    if config is None:
        return []
    lock = read_lock(root)
    if lock is None:
        return [(LOCK_NAME, "missing: run handbookforge library lock")]
    problems: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for path in _documents(root):
        text = path.read_text(encoding="utf-8")
        location = path.relative_to(root).as_posix()

        def fill(match: re.Match[str], location: str = location) -> str:
            part = match[1].replace("-", "_")
            seen.add((part, match[2]))
            try:
                body = render_region(part, match[2], config, lock)
            except KeyError as exc:
                problems.append((location, f"{match[1]} {match[2]}: {exc.args[0]} is not in {LOCK_NAME}"))
                return match[0]
            except LibraryError as exc:
                problems.append((location, str(exc)))
                return match[0]
            if body != match[3]:
                if not write:
                    problems.append((location, f"{match[1]} {match[2]} is out of date: run handbookforge library generate"))
                return f"<!-- library:{match[1]} {match[2]} -->\n{body}<!-- /library -->"
            return match[0]

        updated = REGION.sub(fill, text)
        if write and updated != text:
            path.write_text(updated, encoding="utf-8")
    for part in PARTS:
        problems += [(CONFIG, f"{part} group {group} has no marker in the manuscript")
                     for group in ((config.get(part) or {}).get("groups") or {}) if (part, group) not in seen]
    return problems


def check(root: Path) -> list[tuple[str, str, str]]:
    """Offline check of a book or case site: (severity, location, message)."""
    config = load_config(root)
    if config is None:
        return []
    lock = read_lock(root)
    if lock is None:
        return [("error", LOCK_NAME, "missing: run handbookforge library lock")]
    problems = [("error", location, message) for location, message in generate(root, write=False)]
    used = used_keys(root, config)
    for kind in KINDS:
        problems += [("error", CONFIG, f"{kind}.{key} is used but not in {LOCK_NAME}: run library lock")
                     for key in sorted(used[kind] - set(lock.get(kind) or {}))]
    listed = _list_keys(config, "references")
    problems += [("error", CONFIG, f"further reading source {key} is not in the references")
                 for key in sorted(_list_keys(config, "further_reading") - listed) if config.get("references")]
    for (kind, key), found in sorted(places(root).items()):
        record = (lock.get(kind) or {}).get(key)
        if record is None:
            continue
        if kind == "sources" and config.get("references") and key not in listed:
            problems.append(("warning", f"{found[0].file}:{found[0].line}", f"source {key} is cited but not in the references"))
        if kind == "sources" and record.get("status") in {"withdrawn", "superseded"}:
            problems.append(("warning", f"{found[0].file}:{found[0].line}", f"source {key} is {record['status']}"))
    for path in _documents(root):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in SPAN.finditer(line):
                record = (lock.get(ATTRIBUTE[match[2]]) or {}).get(match[3])
                if record is None:
                    continue
                names = {str(record.get(field)) for field in ("label", "term", "name") if record.get(field)}
                names |= {str(alias) for alias in record.get("aliases") or []}
                if names and match[1].casefold() not in {name.casefold() for name in names}:
                    problems.append(("warning", f"{path.relative_to(root).as_posix()}:{number}",
                                     f"'{match[1]}' is not a name of {match[3]} ({', '.join(sorted(names))})"))
    return problems


# --- review dates -------------------------------------------------------------------------------

# Months after which a record the book uses must be checked again at its origin (owner decision
# 2027-01-01): products change fastest; documentation and web pages next; standards, laws,
# frameworks and the terms defined from them yearly; books and articles only for a new edition.
# A book may change them in library.yaml under ``review``.
REVIEW_MONTHS: dict[str, int] = {
    "products": 3,
    "terms": 12,
    "standard": 12, "law": 12, "framework": 12, "guideline": 12, "specification": 12,
    "documentation": 6, "web": 6, "report": 12, "dataset": 12,
    "book": 24, "article": 24,
}
AS_OF = re.compile(r"\*\*Market examples \(as of ([A-Z][a-z]+) (\d{4})\)\.\*\*"
                   r"|^: Market examples\b.*\(([A-Z][a-z]+) (\d{4})\)\s*$")
MONTHS = ("January February March April May June July August September October November December").split()


def _months_between(earlier: _dt.date, later: _dt.date) -> int:
    return (later.year - earlier.year) * 12 + later.month - earlier.month - (later.day < earlier.day)


def _review_limits(config: Mapping[str, Any]) -> dict[str, int]:
    limits = dict(REVIEW_MONTHS)
    extra = config.get("review") or {}
    if not isinstance(extra, Mapping) or not all(isinstance(v, int) and v > 0 for v in extra.values()):
        raise LibraryError(f"{CONFIG}: review maps a kind to a whole number of months")
    limits.update({str(k): int(v) for k, v in extra.items()})
    return limits


def _as_date(value: Any) -> _dt.date | None:
    if isinstance(value, _dt.date):
        return value
    try:
        return _dt.date.fromisoformat(str(value))
    except ValueError:
        return None


def review_problems(root: Path, today: _dt.date | None = None) -> list[tuple[str, str, str]]:
    """Records the book uses whose review date is missing or older than their limit, and market
    tables whose "as of" month is older than the product limit: (severity, location, message).

    One line per record, at the first place the book cites it, naming every section that does.
    """
    config = load_config(root)
    lock = read_lock(root)
    if config is None or lock is None:
        return []
    today = today or _dt.date.today()
    limits = _review_limits(config)
    where = places(root)
    regions = _regions(root)
    listed: dict[tuple[str, str], list[Place]] = {}
    for part in PARTS:
        for group, items in ((config.get(part) or {}).get("groups") or {}).items():
            place = regions.get((part, group))
            if place is None:
                continue
            kind = "terms" if part == "glossary" else "sources"
            keys = (items or {}).get("terms", {}) if part == "glossary" else [_item(i)[0] for i in items or []]
            for key in keys:
                listed.setdefault((kind, str(key)), []).append(place)
    problems: list[tuple[str, str, str]] = []
    for kind in KINDS:
        for key, record in sorted((lock.get(kind) or {}).items()):
            cited = where.get((kind, key), []) + listed.get((kind, key), [])
            if not cited:
                continue
            limit_key = str(record.get("kind")) if kind == "sources" else kind
            limit = limits.get(limit_key, 12)
            if isinstance(record.get("review_every"), int) and record["review_every"] > 0:
                limit = record["review_every"]
            sections = sorted({f"{p.file.rsplit('/', 1)[-1]} ({p.section})" for p in cited})
            shown = "; ".join(sections[:3]) + (f" and {len(sections) - 3} more" if len(sections) > 3 else "")
            location = f"{cited[0].file}:{cited[0].line}"
            reviewed = _as_date(record.get("reviewed"))
            if reviewed is None:
                problems.append(("warning", location, f"{kind}.{key} has no review date: check it at its origin "
                                 f"and record `reviewed` in the hub (cited in {shown})"))
            elif _months_between(reviewed, today) >= limit:
                problems.append(("warning", location, f"{kind}.{key} was last reviewed {reviewed.isoformat()}, "
                                 f"over {limit} months ago: check it again (cited in {shown})"))
    for path in _documents(root):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = AS_OF.search(line)
            month, year = (match[1] or match[3], match[2] or match[4]) if match else (None, None)
            if month not in MONTHS:
                continue
            as_of = _dt.date(int(year), MONTHS.index(month) + 1, 1)
            if _months_between(as_of, today) >= limits["products"]:
                problems.append(("warning", f"{path.relative_to(root).as_posix()}:{number}",
                                 f"market table as of {month} {year} is over {limits['products']} months old: "
                                 "review its products and update the date"))
    return problems


def status(root: Path, hub: str | None = None) -> list[dict[str, Any]]:
    """What changed in the hub since the lock, with every section that cites each changed record."""
    config = load_config(root)
    lock = read_lock(root)
    if config is None or lock is None:
        raise LibraryError(f"needs {CONFIG} and {LOCK_NAME}")
    records = load_hub(hub or str(config.get("hub") or DEFAULT_HUB))
    where = places(root)
    regions = _regions(root)
    changes: list[dict[str, Any]] = []
    for kind in KINDS:
        for key, old in sorted((lock.get(kind) or {}).items()):
            new = records[kind].get(key)
            if new is None:
                fields = ["removed from the hub"]
            else:
                new = json.loads(json.dumps(new, default=str))
                fields = sorted(field for field in set(old) | set(new) if old.get(field) != new.get(field))
            if not fields:
                continue
            cited = [f"{p.file}:{p.line} ({p.section})" for p in where.get((kind, key), [])]
            for part in PARTS:
                for group, items in ((config.get(part) or {}).get("groups") or {}).items():
                    keys = (items or {}).get("terms", {}) if part == "glossary" else [_item(i)[0] for i in items or []]
                    if key in keys and (part, group) in regions:
                        place = regions[(part, group)]
                        cited.append(f"{place.file}:{place.line} ({place.section})")
            if kind == "sources":
                cited += _case_citations(root, [local for local, mapped in (config.get("sources") or {}).items()
                                                if mapped == key])
            changes.append({"record": f"{kind}.{key}", "changed": fields, "places": cited})
    return changes


def problems_for_check(root: Path, today: _dt.date | None = None) -> Iterable[tuple[str, str, str]]:
    """``handbookforge check`` step; nothing without ``library.yaml``."""
    try:
        return check(root) + review_problems(root, today)
    except (LibraryError, OSError, KeyError, ValueError) as exc:
        return [("error", CONFIG, str(exc))]


# --- first conversion of a book -----------------------------------------------------------------

_STANDARD = re.compile(r"^((?:ISO/IEC TR|ISO/IEC TS|ISO/IEC|ISO|IEC|IEEE|ETSI EN|ETSI TS|ETSI|EN|CEN/CENELEC|NIST (?:SP|AI|IR))\s+[0-9][0-9A-Za-z.\- ]*?)(?::(\d{4}))?(?=[.,;]| V\d)")
_LAW = re.compile(r"^(Regulation|Directive|Decision) \((EU|EC)\) (?:No )?(\d{4})/(\d+)")
_YEAR = re.compile(r"\b(19\d\d|20\d\d)\b")
_TITLE = re.compile(r"\*([^*]+)\*|\"([^\"]+)\"")
_STOP = {"a", "an", "the", "of", "and", "on", "for", "in", "to", "with", "at", "by", "from", "guide", "series"}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.casefold().replace("ä", "a").replace("ö", "o").replace("ü", "u")
                  .replace("é", "e").replace("ń", "n").replace("ó", "o")).strip("-")


def source_record(citation: str, group: str = "") -> tuple[str, dict[str, Any]]:
    """A key and a first record for a citation as written; kind and label are a first guess."""
    text = " ".join(citation.split())
    standard, law = _STANDARD.match(text), _LAW.match(text)
    title_match = _TITLE.search(text)
    title = next((g for g in title_match.groups() if g), "") if title_match else ""
    years = _YEAR.findall(text)
    record: dict[str, Any] = {"kind": "web", "citation": text}
    if standard:
        code = standard[1].strip()
        record.update(kind="standard", label=f"{code}:{standard[2]}" if standard[2] else code)
        if standard[2]:
            record["edition"] = standard[2]
        key = _slug(code)
    elif law:
        record.update(kind="law", label=f"{law[1]} ({law[2]}) {law[3]}/{law[4]}")
        key = _slug(f"{law[2]}-{law[1]}-{law[3]}-{law[4]}")
    else:
        author = text.split(". ")[0].split(",")[0].replace(" et al", "")
        if len(author.split()) > 3:  # an organization: its initials (National Institute of ... -> nist)
            author = "".join(word[0] for word in re.split(r"[\s-]+", author) if word[:1].isupper())
        author = author.split(" and ")[0]
        words = [w for w in _slug(title).split("-") if w and w not in _STOP][:3]
        key = "-".join(filter(None, [_slug(author), years[-1] if years else "", *words]))
        if "arXiv" in text or re.search(r"\"[^\"]+\"", text):
            record["kind"] = "article"
        elif re.search(r"Press|Media\b|Revolution|Wiley|Springer|Addison|Pearson|Publishing|Books|Manning|Pragmatic|Business,|Crown", text):
            record["kind"] = "book"
        elif re.search(r"NIST (?:SP|AI|IR) ", text):
            record["kind"] = "report"
        elif re.search(r"Framework|Standard|Model\b", title):
            record["kind"] = "framework"
        elif group.startswith("documentation") or "documentation" in text:
            record["kind"] = "documentation"
        elif re.search(r"Guidelines?|Code of Practice|Opinion", title):
            record["kind"] = "guideline"
        elif re.search(r"\bAct\b|\bLaw\b|\bConvention\b", title):
            record["kind"] = "law"
    if years and "year" not in record:
        record["year"] = int(years[-1])
    if title:
        record["title"] = title
    return key or _slug(text)[:40], record


def _unique(key: str, record: Mapping[str, Any], existing: Mapping[str, Any]) -> str:
    candidate, number = key, 2
    while candidate in existing and existing[candidate].get("citation", existing[candidate].get("definition")) != \
            record.get("citation", record.get("definition")):
        candidate, number = f"{key}-{number}", number + 1
    return candidate


def import_book(root: Path, hub: Path, book: str, references: str, glossary: str | None) -> dict[str, int]:
    """Move a book's hand-written references and glossary into hub records and marked regions.

    Writes ``library.yaml``, the markers in both files and the hub's ``sources.yaml`` and
    ``terms.yaml`` (records already there with the same citation or definition are reused).
    Kinds and labels are guesses to review; nothing is marked as reviewed.
    """
    hub_records = {kind: (yaml.safe_load((hub / f"{kind}.yaml").read_text(encoding="utf-8")) or {}).get(kind) or {}
                   if (hub / f"{kind}.yaml").is_file() else {} for kind in KINDS}
    config: dict[str, Any] = {"hub": DEFAULT_HUB, "book": book, "references": {"file": references, "groups": {}}}
    counts = {"sources": 0, "terms": 0}
    path = root / references
    out: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    group, index = "", 0
    while index < len(lines):
        line = lines[index]
        heading = re.match(r"^## (.+)$", line)
        if heading:
            group = _slug(heading[1])
        if line.startswith("- ") and group:
            keys: list[str] = []
            while index < len(lines) and (lines[index].startswith("- ") or lines[index].startswith("  ")):
                item = lines[index][2:]
                index += 1
                while index < len(lines) and lines[index].startswith("  ") and not lines[index].startswith("- "):
                    item += " " + lines[index].strip()
                    index += 1
                key, record = source_record(item, group)
                key = _unique(key, record, hub_records["sources"])
                hub_records["sources"].setdefault(key, record)
                keys.append(key)
                counts["sources"] += 1
            config["references"]["groups"][group] = keys
            out += [f"<!-- library:references {group} -->", *["<placeholder>"], "<!-- /library -->"]
            continue
        out.append(line)
        index += 1
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    if glossary:
        config["glossary"] = {"file": glossary, "groups": {}}
        path = root / glossary
        out, lines, index, group = [], path.read_text(encoding="utf-8").splitlines(), 0, ""
        while index < len(lines):
            line = lines[index]
            heading = re.match(r"^## (?:[A-Z]\.\d+ )?(.+)$", line)
            if heading:
                group = _slug(heading[1])
            if line.startswith("| ") and index + 1 < len(lines) and lines[index + 1].startswith("| :--"):
                columns = [cell.strip() for cell in line.strip("|").split("|")]
                index += 2
                terms: dict[str, str] = {}
                while index < len(lines) and lines[index].startswith("| "):
                    cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", lines[index].strip()[1:-1])]
                    term, definition, see = cells[0], cells[1], cells[2] if len(cells) > 2 else ""
                    first = see.split(",")[0].strip()
                    record = {"term": term, "definition": definition.replace("\\|", "|")}
                    if first:
                        record["source"] = f"book:{book}:{first}"
                    key = _unique(_slug(term) + ("-acronym" if group.startswith("acronym") else ""), record,
                                  hub_records["terms"])
                    hub_records["terms"].setdefault(key, record)
                    terms[key] = see
                    counts["terms"] += 1
                    index += 1
                spec: dict[str, Any] = {"columns": columns, "terms": terms}
                if index + 1 < len(lines) and not lines[index].strip() and lines[index + 1].startswith(": "):
                    spec["caption"] = lines[index + 1][2:].strip()
                    index += 2
                config["glossary"]["groups"][group] = spec
                out += [f"<!-- library:glossary {group} -->", "<placeholder>", "<!-- /library -->"]
                continue
            out.append(line)
            index += 1
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
    for kind in ("sources", "terms"):
        document = {"schema_version": "1.0", kind: dict(sorted(hub_records[kind].items()))}
        (hub / f"{kind}.yaml").write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=100),
                                          encoding="utf-8")
    (root / CONFIG).write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False, width=100), encoding="utf-8")
    return counts
