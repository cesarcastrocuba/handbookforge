"""The words and figures a diagram shows come from the text around it.

A figure source (``assets/diagrams/src/<name>.dot`` or ``.yaml``) is placed in a section of a
chapter by its rendered image. Every number in its text, and every standard, law, framework or
product of the shared library it names, must also appear in that section's text, so that a figure
cannot say something the book does not. ``assets/diagrams/facts.yaml`` may widen a figure's scope
to other sections that hold its facts::

    ch18-dc-ransomware:
      sections: ["18.6"]

Numbers written as words in the text (``two``, ``fifty-two``) count. Numeric YAML values that only
draw a chart (bar lengths, timeline positions) are not text and are not checked.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import json
from pathlib import Path
import re
from typing import Any

import yaml

SRC = Path("assets/diagrams/src")
FACTS = Path("assets/diagrams/facts.yaml")
IMAGE = re.compile(r"assets/diagrams/rendered/([\w-]+)\.(?:png|svg)")
HEADING = re.compile(r"^(#{2,6})\s+(\d+(?:\.\d+)*)\b")
SPAN = re.compile(r"\[([^\]\n]+)\]\{[^}]*\}")
LABEL = re.compile(r"\b(?:label|xlabel|taillabel|headlabel|tooltip)\s*=\s*(<(?:[^<>]|<[^<>]*>)*>|\"(?:[^\"\\]|\\.)*\")")
NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?![\w])")
# Keys of YAML figures that place or style a drawing rather than say something.
LAYOUT = frozenset({"type", "id", "style", "look", "width", "height", "direction", "highlight", "shape", "color",
                    "colour", "tone", "icon", "layout", "kind", "at", "row", "col", "x", "y", "after", "class",
                    "across_highlight", "columns", "span", "unit", "titles", "text_scale", "pad"})
ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
        "seventeen eighteen nineteen").split()
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
        "ninety": 90}


def dot_text(source: str) -> str:
    parts = []
    for match in LABEL.finditer(source):
        value = match.group(1)
        value = re.sub(r"<[^>]+>", " ", value) if value.startswith("<") else value[1:-1]
        parts.append(re.sub(r"\\[nlr]", " ", value).replace('\\"', '"'))
    return " ".join(parts)


def yaml_text(data: Any) -> str:
    if isinstance(data, Mapping):
        return " ".join(yaml_text(value) for key, value in data.items() if str(key) not in LAYOUT)
    if isinstance(data, list):
        return " ".join(yaml_text(value) for value in data)
    return data if isinstance(data, str) else ""


def figure_text(path: Path) -> str:
    source = path.read_text(encoding="utf-8")
    return dot_text(source) if path.suffix == ".dot" else yaml_text(yaml.safe_load(source))


def with_numbers(text: str) -> str:
    """The text with every number written in words also given in digits ("fifty-two 52")."""
    text = SPAN.sub(r"\1", text)

    def tens(match: re.Match[str]) -> str:
        value = TENS[match[1].lower()] + (ONES.index(match[2].lower()) if match[2] else 0)
        return f"{match[0]} {value}"

    text = re.sub(r"(?i)\b(" + "|".join(TENS) + r")(?:-(" + "|".join(ONES[1:10]) + r"))?\b", tens, text)
    return re.sub(r"(?i)(?<!-)\b(" + "|".join(ONES) + r")\b", lambda m: f"{m[0]} {ONES.index(m[0].lower())}", text)


def _sections(text: str) -> dict[str, str]:
    """Each numbered section of a chapter (any level) with its whole text, subsections included."""
    lines = text.split("\n")
    heads = [(i, len(m[1]), m[2]) for i, line in enumerate(lines) if (m := HEADING.match(line))]
    found = {}
    for index, (start, level, number) in enumerate(heads):
        end = next((i for i, lv, _ in heads[index + 1:] if lv <= level), len(lines))
        found[number] = "\n".join(lines[start:end])
    return found


def _named(text: str, names: Iterable[str]) -> list[str]:
    return [name for name in names if re.search(r"(?<![\w/])" + re.escape(name) + r"(?![\w])", text)]


def figure_problems(root: Path, chapters: list[str]) -> list[tuple[str, str]]:
    """``(file, message)`` for every figure fact missing from the text that holds the figure."""
    src = root / SRC
    if not src.is_dir():
        return []
    facts_path = root / FACTS
    facts = (yaml.safe_load(facts_path.read_text(encoding="utf-8")) or {}) if facts_path.is_file() else {}
    names: list[str] = []
    lock_path = root / "library.lock.json"
    if lock_path.is_file():
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        names = [str(r["label"]) for r in (lock.get("sources") or {}).values()
                 if r.get("label") and r.get("kind") in {"standard", "law", "framework", "guideline", "specification"}]
        names += [str(r["name"]) for r in (lock.get("products") or {}).values() if r.get("name")]
    names.sort(key=len, reverse=True)
    placed: dict[str, tuple[str, str, dict[str, str]]] = {}
    for entry in chapters:
        text = (root / entry).read_text(encoding="utf-8")
        sections = _sections(text)
        current = ""
        for line in text.split("\n"):
            heading = HEADING.match(line)
            if heading and len(heading[1]) == 2:
                current = heading[2]
            for match in IMAGE.finditer(line):
                placed.setdefault(match[1], (entry, current, sections))
    problems: list[tuple[str, str]] = []
    all_sections = {number: body for _, _, sections in placed.values() for number, body in sections.items()}
    for path in sorted(src.iterdir()):
        if path.suffix not in {".dot", ".yaml"}:
            continue
        where = f"{SRC.as_posix()}/{path.name}"
        if path.stem not in placed:
            continue  # a source no chapter shows (the manifest check reports unused ones)
        entry, section, sections = placed[path.stem]
        extra = [str(s) for s in ((facts.get(path.stem) or {}).get("sections") or [])]
        unknown = [s for s in extra if s not in all_sections]
        if unknown:
            problems.append((FACTS.as_posix(), f"{path.stem}: no section {', '.join(unknown)} in the book"))
        scope = [section, *extra]
        text = with_numbers("\n".join(sections.get(section, "") if s == section else all_sections.get(s, "")
                                      for s in scope))
        shown = figure_text(path)
        for name in _named(shown, names):
            if not _named(text, [name]):
                problems.append((where, f"names {name!r}, which section {', '.join(scope)} does not mention"))
            shown = shown.replace(name, " ")
        missing = sorted({n for n in NUMBER.findall(shown)
                          if not re.search(r"(?<![\w.])" + re.escape(n) + r"(?![\d])", text)}, key=lambda n: (len(n), n))
        if missing:
            problems.append((where, f"shows {', '.join(missing)}, not found in section {', '.join(scope)} "
                             f"({entry.rsplit('/', 1)[-1]}); correct the figure or the text, or list the section that "
                             f"holds it in {FACTS.as_posix()}"))
    return problems
