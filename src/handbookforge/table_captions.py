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


def uncaptioned_tables(text: str) -> list[int]:
    """Line numbers (1-based) of the pipe tables outside callouts that have no caption line."""

    lines = text.split("\n")
    found: list[int] = []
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
            if not captioned and not any(divs):
                found.append(i + 1)
            i = end
            continue
        i += 1
    return found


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
