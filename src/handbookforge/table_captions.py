"""Every table of a book's text carries a caption, so it is numbered and listed.

The build numbers a pipe table only when a caption line (``: Caption`` or ``Table: Caption``)
follows it; a table without one is printed without a number and is missing from the list of
tables in PDF and Word. Tables inside callouts (the "Decision & Trade-off" boxes, for example)
are titled by their box and are not numbered, so they are left out of the check.
"""

from __future__ import annotations

from pathlib import Path
import re

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
DIV = re.compile(r"^\s*(:{3,})\s*(\S.*)?$")
SEPARATOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$")
CAPTION = re.compile(r"^(?::|Table:)\s+\S")
HEADING = re.compile(r"^#\s+(.+?)\s*(?:\{[^}]*\})?\s*$")
REFERENCE = re.compile(r"(?<![@\w\"“'‘])Tables? ([0-9]+|[A-Z])\.([0-9]+)\b")
NEAR = 12  # lines: a sentence that introduces a table stands just before it


def _tables(text: str) -> list[tuple[int, bool, bool]]:
    """``(line, captioned, in_callout)`` of every pipe table, line numbers 1-based."""

    lines = text.split("\n")
    found: list[tuple[int, bool, bool]] = []
    fence = ""
    divs: list[bool] = []  # one entry per open fenced div: True when it is a callout
    i = 0
    while i < len(lines):
        line = lines[i]
        marker = FENCE.match(line)
        if marker and not fence:
            fence = marker.group(1)
            i += 1
            continue
        if fence:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence):
                fence = ""
            i += 1
            continue
        div = DIV.match(line)
        if div:
            if div.group(2):
                divs.append("callout" in div.group(2))
            elif divs:
                divs.pop()
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and SEPARATOR.match(lines[i + 1]):
            end = i
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            after = end
            while after < len(lines) and not lines[after].strip():
                after += 1
            captioned = after < len(lines) and CAPTION.match(lines[after]) is not None
            found.append((i + 1, captioned, any(divs)))
            i = end
            continue
        i += 1
    return found


def uncaptioned_tables(text: str) -> list[int]:
    """Line numbers (1-based) of the pipe tables outside callouts that have no caption line."""

    return [line for line, captioned, in_callout in _tables(text) if not captioned and not in_callout]


def _visible(text: str) -> list[tuple[int, str]]:
    """``(line, text)`` outside code fences and HTML comments, inline code blanked."""

    out: list[tuple[int, str]] = []
    fence = ""
    text = re.sub(r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.DOTALL)
    for number, line in enumerate(text.split("\n"), start=1):
        marker = FENCE.match(line)
        if marker and not fence:
            fence = marker.group(1)
            continue
        if fence:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence):
                fence = ""
            continue
        out.append((number, re.sub(r"`[^`]*`", "", line)))
    return out


def _label_of(text: str) -> str | None:
    """The number the build gives the page's tables: ``5`` for "# 5. Title", ``B`` for an appendix."""

    for _line, line in _visible(text):
        heading = HEADING.match(line)
        if heading:
            title = heading.group(1)
            if match := re.match(r"^(\d+)[.]?\s", title):
                return match.group(1)
            if match := re.match(r"^Appendix ([A-Z])\b", title):
                return match.group(1)
            return None
    return None


def table_reference_problems(root: Path, entries: list[str]) -> list[tuple[str, int, str, str]]:
    """``(file, line, severity, message)`` for each "Table N.M" written in the text that the build does not
    number that way: no such table in chapter N, or, in chapter N itself, the table the sentence
    introduces (the next one, a few lines on) carries another number.

    The build numbers a chapter's captioned tables in order, so a caption added before a table
    shifts the numbers after it while the prose keeps the old ones. A number with no such table
    is an error; a sentence before a table that names another one is a warning, since it may
    speak of both. A reference in quotation marks (an example of the style) is not checked.
    """

    pages: dict[str, tuple[str, str, list[tuple[int, int]]]] = {}
    for entry in entries:
        path = root / entry
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        label = _label_of(text)
        numbered = [line for line, captioned, _callout in _tables(text) if captioned]
        pages[entry] = (label or "", text, [(line, index) for index, line in enumerate(numbered, start=1)])
    counts = {label: len(tables) for label, _text, tables in pages.values() if label}
    problems: list[tuple[str, int, str, str]] = []
    for entry, (label, text, tables) in pages.items():
        for number, line in _visible(text):
            own: list[int] = []
            for match in REFERENCE.finditer(line):
                chapter, index = match.group(1), int(match.group(2))
                if chapter not in counts:
                    continue
                if index > counts[chapter]:
                    have = counts[chapter]
                    problems.append((entry, number, "error", f"Table {chapter}.{index}: chapter {chapter} has "
                                     f"{have} numbered table{'s' if have != 1 else ''}"))
                elif chapter == label:
                    own.append(index)
            # The sentence just before a table introduces it: one of its own-chapter references
            # must be that table's number (a sentence may name several tables).
            following = [n for start, n in tables if number < start <= number + NEAR]
            if own and following and following[0] not in own and not any(
                    n in own for start, n in tables if abs(start - number) <= NEAR):
                written = ", ".join(f"Table {label}.{n}" for n in own)
                problems.append((entry, number, "warning", f"{written}: the table that follows is Table {label}.{following[0]}"))
    return problems


def table_problems(root: Path, entries: list[str]) -> list[tuple[str, int, str]]:
    """``(file, line, message)`` for each table of the reading order without a caption."""

    problems: list[tuple[str, int, str]] = []
    for entry in entries:
        path = root / entry
        if not path.is_file():
            continue
        for line in uncaptioned_tables(path.read_text(encoding="utf-8")):
            problems.append((entry, line, "table without a caption line (': Caption' after the table): "
                             "it is printed without a number and left out of the list of tables"))
    return problems
