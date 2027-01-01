"""Study data of a book: what flashcards, quizzes, reports, infographics and posters are made from (``HF-DEC-010``).

Every standard chapter carries the same callouts: "When to Use This Chapter", "Key Takeaway",
"Common Pitfall", "Decision & Trade-off" and a "Review Checklist", and every book has a glossary
table (``| Term | Meaning | Defined in |``). ``handbookforge study`` reads them, with each
chapter's numbered sections, into one JSON file per edition (``handbookforge.study/1``). The study
products (DocForge's flashcards, quiz and learning reports; the book site's interactive pages) are
built from that file, so they quote the edition word for word, cite its sections and need no AI.

Nothing is written into the manuscript: the file is a build output, made from an approved commit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

import yaml

from .crossbook import plain_references
from .manuscript import Callout, scan

SCHEMA = "handbookforge.study/1"
WHEN = "When to Use This Chapter"
TAKEAWAY = "Key Takeaway"
PITFALL = "Common Pitfall"
DECISION = "Decision & Trade-off"
CHECKLIST = "Review Checklist"

H1 = re.compile(r"^#\s+(?:Chapter\s+)?(?P<number>\d+)[.:—\s]+(?P<title>.+?)\s*$")
SECTION = re.compile(r"^(?P<marks>#{2,4})\s+(?P<number>\d+\.\d+(?:\.\d+)?)\s+(?P<title>.+?)\s*$")
ANCHOR = re.compile(r"\{[^}]*#(?P<id>[A-Za-z][\w:.-]*)[^}]*\}\s*$")
ATTRS = re.compile(r"\s*\{[^}]*\}\s*$")
BULLET = re.compile(r"^\s*(?:[-*+]\s+(?:\[[ xX]\]\s+)?|[☐☑✓]\s+)(?P<text>.*)$")
SENTENCE_END = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][”\"’]))\s+(?=[A-Z“\"‘])")
GLOSSARY_HEAD = re.compile(r"^\|\s*Term\s*\|\s*Meaning\s*\|\s*Defined in\s*\|\s*$")
SECTION_REF = re.compile(r"\b(?P<chapter>\d+)(?:\.\d+){0,3}\b")


class StudyError(ValueError):
    """The book cannot be read into study data."""


@dataclass(frozen=True)
class _Section:
    number: str
    title: str
    anchor: str | None
    line: int


def _inline(text: str) -> str:
    """Markdown inline marks removed: links keep their text, emphasis and code lose the marks;
    a keyed reference to another book reads as the reader sees it (``Section 5.2``)."""

    text = plain_references(text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[\^[^\]]+\]", "", text)
    text = re.sub(r"\[@[^\]]+\]", "", text)
    # An underscore inside a word (``prompt_v2_final.txt``) is not emphasis, as in Pandoc, so text
    # cleaned twice (a card's quote, checked against the chapter) keeps it.
    text = re.sub(r"(\*\*|\*|`)(?=\S)(.+?)(?<=\S)\1|(?<!\w)(__|_)(?=\S)(.+?)(?<=\S)\3(?!\w)",
                  lambda m: m.group(2) if m.group(1) else m.group(4), text)
    return re.sub(r"\s+", " ", text).strip()


def _paragraph(lines: Sequence[str]) -> str:
    return _inline(" ".join(line.strip() for line in lines if line.strip()))


def _items(body: str) -> list[str]:
    """The items of a Markdown list, continuation lines joined."""

    items: list[list[str]] = []
    for line in body.splitlines():
        bullet = BULLET.match(line)
        if bullet:
            items.append([bullet.group("text")])
        elif line.strip() and items and line.startswith((" ", "\t")):
            items[-1].append(line)
    return [_paragraph(item) for item in items if _paragraph(item)]


def first_sentence(text: str) -> tuple[str, str]:
    """The first sentence and the rest of a paragraph."""

    parts = SENTENCE_END.split(text, maxsplit=1)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def _cells(row: str) -> list[str]:
    inner = row.strip()
    inner = inner[1:] if inner.startswith("|") else inner
    inner = inner[:-1] if inner.endswith("|") and not inner.endswith(r"\|") else inner
    return [_inline(cell.replace(r"\|", "|")) for cell in re.split(r"(?<!\\)\|", inner)]


def _decision(body: str) -> dict[str, Any]:
    lines = body.splitlines()
    prose = [line for line in lines if line.strip() and not line.lstrip().startswith("|")]
    rows = [line for line in lines if line.lstrip().startswith("|")]
    options: list[dict[str, str]] = []
    if len(rows) >= 2:
        head = [cell.casefold() for cell in _cells(rows[0])]
        for row in rows[2:]:
            values = _cells(row)
            if not values or not values[0]:
                continue
            option = {"option": values[0]}
            for name, value in zip(head[1:], values[1:], strict=False):
                key = "choose_when" if "choose" in name or "when" in name else (
                    "consequences" if "consequence" in name else re.sub(r"\W+", "_", name).strip("_")
                )
                if value:
                    option[key] = value
            options.append(option)
    return {"question": _paragraph(prose), "options": options}


def _sections(lines: Sequence[str], fences: frozenset[int], callout_lines: set[int]) -> list[_Section]:
    found = []
    for number, line in enumerate(lines, start=1):
        if number in fences or number in callout_lines:
            continue
        match = SECTION.match(line)
        if not match:
            continue
        anchor = ANCHOR.search(match.group("title"))
        title = _inline(ATTRS.sub("", match.group("title")))
        found.append(_Section(match.group("number"), title, anchor.group("id") if anchor else None, number))
    return found


SUMMARY_LIMIT = 400
_NOT_PROSE = re.compile(r"^\s*(?:#|\||!\[|:::|<|>|[-*+]\s|\d+[.)]\s|\{|\$\$)")


def _summary(lines: Sequence[str], start: int, fences: frozenset[int], callout_lines: set[int]) -> str:
    """The first sentence of the first prose paragraph under the heading on line ``start``."""

    paragraph: list[str] = []
    for number in range(start + 1, len(lines) + 1):
        line = lines[number - 1]
        if number in fences or number in callout_lines:
            if paragraph:
                break
            continue
        if not line.strip():
            if paragraph:
                break
            continue
        if line.lstrip().startswith("#") and not paragraph:
            return ""  # a subsection starts before any prose
        if _NOT_PROSE.match(line):
            if paragraph:
                break
            continue
        paragraph.append(line)
    sentence = first_sentence(_paragraph(paragraph))[0] if paragraph else ""
    if len(sentence) > SUMMARY_LIMIT:
        sentence = sentence[: SUMMARY_LIMIT - 1].rsplit(" ", 1)[0] + "…"
    return sentence


TEXT_WORDS = 220


def _marked(text: str) -> str:
    """Inline Markdown reduced to the marks a preview keeps: **bold** and *italic*; links keep their text."""

    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[\^[^\]]+\]", "", text)
    text = re.sub(r"\s?\[-?@[^\]]+\]", "", text)
    text = re.sub(r"\{[^}]*\}", "", plain_references(text))
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"__(?=\S)(.+?)(?<=\S)__", r"**\1**", text)
    text = re.sub(r"(?<![\w*])_(?=\S)(.+?)(?<=\S)_(?!\w)", r"*\1*", text)
    return re.sub(r"\s+", " ", text).strip()


def _section_text(lines: Sequence[str], start: int, fences: frozenset[int], callout_lines: set[int]) -> list[str]:
    """The opening prose paragraphs under the heading on line ``start``, as the book writes them.

    Paragraphs stop at the next heading; lists, tables, figures and callouts are skipped. Whole
    paragraphs are kept until about ``TEXT_WORDS`` words, so a preview quotes and never cuts.
    """

    paragraphs: list[str] = []
    current: list[str] = []
    words = 0

    def close() -> bool:
        nonlocal current, words
        if current:
            text = _marked(" ".join(line.strip() for line in current))
            current = []
            if text:
                paragraphs.append(text)
                words += len(text.split())
        return words >= TEXT_WORDS

    for number in range(start + 1, len(lines) + 1):
        line = lines[number - 1]
        if number in fences or number in callout_lines or not line.strip() or _NOT_PROSE.match(line):
            if line.lstrip().startswith("#") and number not in fences and number not in callout_lines:
                break
            if close():
                return paragraphs
            continue
        current.append(line)
    close()
    return paragraphs


def _where(line: int, sections: Sequence[_Section]) -> dict[str, str] | None:
    """The section a line belongs to: the closest numbered heading above it."""

    above = [section for section in sections if section.line < line]
    if not above:
        return None
    section = above[-1]
    out = {"section": section.number, "title": section.title}
    # A subsection without its own anchor is linked through the closest anchored section above.
    anchor = next((s.anchor for s in reversed(above) if s.anchor), None)
    if anchor:
        out["id"] = anchor
    return out


def read_chapter(path: Path, relative: str) -> dict[str, Any] | None:
    """One chapter's study data, or None when the file has no numbered chapter heading."""

    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    manuscript = scan(text, allow_custom_containers=True)
    callout_lines = {n for c in manuscript.callouts for n in range(c.line, c.end_line + 1)}
    heading = next(
        (
            (number, match)
            for number, line in enumerate(lines, start=1)
            if number not in manuscript.fence_lines and (match := H1.match(line))
        ),
        None,
    )
    if heading is None:
        return None
    line_number, match = heading
    anchor = ANCHOR.search(match.group("title"))
    sections = _sections(lines, manuscript.fence_lines, callout_lines)
    chapter: dict[str, Any] = {
        "number": int(match.group("number")),
        "title": _inline(ATTRS.sub("", match.group("title"))),
        "file": relative,
        "sections": [
            {
                "section": s.number,
                "title": s.title,
                **({"id": s.anchor} if s.anchor else {}),
                "level": len(s.number.split(".")),
                **({"summary": summary} if (summary := _summary(lines, s.line, manuscript.fence_lines, callout_lines)) else {}),
                **({"text": text} if (text := _section_text(lines, s.line, manuscript.fence_lines, callout_lines)) else {}),
            }
            for s in sections
        ],
        "when_to_use": [],
        "key_takeaway": "",
        "pitfalls": [],
        "decisions": [],
        "review_checklist": [],
    }
    if anchor:
        chapter["id"] = anchor.group("id")
    for callout in manuscript.callouts:
        _add_callout(chapter, callout, sections)
    return chapter


def _add_callout(chapter: dict[str, Any], callout: Callout, sections: Sequence[_Section]) -> None:
    title = callout.title.strip()
    where = _where(callout.line, sections)
    cite = {"where": where} if where else {}
    if title == WHEN:
        chapter["when_to_use"].extend(_items(callout.body))
    elif title == TAKEAWAY:
        chapter["key_takeaway"] = _paragraph(callout.body.splitlines())
    elif title == PITFALL:
        text = _paragraph(callout.body.splitlines())
        name, fix = first_sentence(text)
        chapter["pitfalls"].append({"name": name.rstrip("."), "text": text, "fix": fix, **cite})
    elif title == DECISION:
        chapter["decisions"].append({**_decision(callout.body), **cite})
    elif CHECKLIST in title:
        chapter["review_checklist"].extend(_items(callout.body))


def read_glossary(paths: Sequence[Path]) -> list[dict[str, Any]]:
    """The rows of the first ``| Term | Meaning | Defined in |`` table among ``paths``."""

    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if not GLOSSARY_HEAD.match(line.strip()):
                continue
            terms = []
            for row in lines[index + 2 :]:
                if not row.lstrip().startswith("|"):
                    break
                values = _cells(row)
                if len(values) < 3 or not values[0]:
                    continue
                sections = [s.strip() for s in re.split(r"[,;]", values[2]) if s.strip()]
                chapters = sorted({int(m.group("chapter")) for s in sections if (m := SECTION_REF.match(s))})
                terms.append({"term": values[0], "meaning": values[1], "sections": sections, "chapters": chapters})
            return terms
    return []


def _reading_order(root: Path) -> tuple[Path, dict[str, Any]]:
    descriptor_path = root / "book.yaml"
    if not descriptor_path.is_file():
        raise StudyError(f"{descriptor_path}: no book descriptor")
    descriptor = yaml.safe_load(descriptor_path.read_text(encoding="utf-8")) or {}
    manuscript = descriptor.get("manuscript") or {}
    order_path = root / str(manuscript.get("reading_order", "manuscript/book.yml"))
    if not order_path.is_file():
        raise StudyError(f"{order_path}: no reading order")
    order = yaml.safe_load(order_path.read_text(encoding="utf-8")) or {}
    return root / str(manuscript.get("root", "manuscript")), {"descriptor": descriptor, "order": order}


def study_data(root: Path, *, edition: str | None = None, seed: int = 1) -> dict[str, Any]:
    """The study data of the book at ``root``, with each chapter's cards, questions and infographic.

    A reference to another book reads with that book's name, from the book's lock (0.54.1).
    """
    from .crossbook import BOOK_TITLES, titles_of

    token = BOOK_TITLES.set(titles_of(root))
    try:
        return _study_data(root, edition=edition, seed=seed)
    finally:
        BOOK_TITLES.reset(token)


def _study_data(root: Path, *, edition: str | None, seed: int) -> dict[str, Any]:
    from .infographic import add_infographics
    from .poster import PosterError, add_posters, read_authored
    from .practice import add_practice

    manuscript_root, read = _reading_order(root)
    descriptor, order = read["descriptor"], read["order"]
    chapters = []
    sources: dict[int, Path] = {}
    for relative in order.get("chapters") or []:
        path = manuscript_root / str(relative)
        if not path.is_file():
            raise StudyError(f"{path}: listed in the reading order but missing")
        chapter = read_chapter(path, f"{manuscript_root.name}/{relative}")
        if chapter is not None:
            chapters.append(chapter)
            sources[chapter["number"]] = path
    glossary_files = [manuscript_root / str(r) for r in (order.get("appendices") or []) + (order.get("back") or [])]
    terms = read_glossary([path for path in glossary_files if path.is_file()])
    for chapter in chapters:
        chapter["terms"] = [
            {key: term[key] for key in ("term", "meaning", "sections")}
            for term in terms
            if chapter["number"] in term["chapters"]
        ]
    book: dict[str, Any] = {"id": descriptor.get("id", ""), "title": descriptor.get("title", "")}
    slug = (descriptor.get("catalog") or {}).get("slug")
    if slug:
        book["slug"] = slug
    if edition:
        book["edition"] = edition
    repository = (descriptor.get("repository") or {}).get("url")
    if repository:
        book["repository"] = repository
    data = {
        "schema": SCHEMA,
        "book": book,
        "language": descriptor.get("language", "en"),
        "chapters": chapters,
        "glossary": [{key: term[key] for key in ("term", "meaning", "sections")} for term in terms],
    }
    data = add_infographics(add_practice(data, seed=seed))
    try:
        authored = read_authored(root, data, sources)
    except PosterError as error:
        raise StudyError(str(error)) from error
    return add_posters(data, authored)


def study_problems(data: dict[str, Any]) -> list[str]:
    """What a study product would miss: a chapter without a standard callout, or no glossary."""

    problems = []
    if not data["chapters"]:
        problems.append("no numbered chapter found in the reading order")
    if not data["glossary"]:
        problems.append("no glossary table (| Term | Meaning | Defined in |) in the appendices or back matter")
    known = {s["section"] for chapter in data["chapters"] for s in chapter["sections"]}
    known |= {str(chapter["number"]) for chapter in data["chapters"]}
    for term in data["glossary"]:
        for section in term["sections"]:
            if SECTION_REF.fullmatch(section) and section not in known:
                problems.append(f'glossary term "{term["term"]}" points to section {section}, which does not exist')
    for chapter in data["chapters"]:
        label = f'chapter {chapter["number"]}'
        if not chapter["when_to_use"]:
            problems.append(f'{label}: no "{WHEN}" list')
        if not chapter["key_takeaway"]:
            problems.append(f'{label}: no "{TAKEAWAY}"')
        if not chapter["review_checklist"]:
            problems.append(f'{label}: no "{CHECKLIST}" list')
    return problems


def write_study(data: dict[str, Any], output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


_CHAPTER_WORD = {"en": "Chapter", "es": "Capítulo"}


def section_previews(data: dict[str, Any], chapter: dict[str, Any], keys: Sequence[str],
                     link: Any) -> dict[str, dict[str, Any]]:
    """The viewer's section previews (``designforge.viewer/1`` ``sections``) for the section numbers
    ``keys``: each section's title, where it sits, its opening paragraphs and subsections, and its
    address from ``link(where)``. Sections without text are left out."""

    language = str(data.get("language", "en"))
    word = _CHAPTER_WORD["es"] if language.lower().startswith("es") else _CHAPTER_WORD["en"]
    sections = {str(s.get("section")): s for s in chapter.get("sections", [])}
    head = f"{word} {chapter.get('number')}: {chapter.get('title', '')}"
    out: dict[str, dict[str, Any]] = {}
    for key in dict.fromkeys(str(k) for k in keys):
        section = sections.get(key)
        if not section or not section.get("text"):
            continue
        parent = sections.get(key.rsplit(".", 1)[0]) if key.count(".") > 1 else None
        trail = f"{head} › {parent['section']} {parent.get('title', '')}" if parent else head
        children = [f"{s['section']} {s.get('title', '')}" for number, s in sections.items()
                    if number.rsplit(".", 1)[0] == key and number != key]
        where = {"section": key, "title": section.get("title", "")}
        if section.get("id"):
            where["id"] = section["id"]
        entry: dict[str, Any] = {"title": section.get("title", ""), "trail": trail,
                                 "text": list(section["text"]), "subsections": children}
        href = link(where)
        if href:
            entry["href"] = href
        out[key] = entry
    return out

