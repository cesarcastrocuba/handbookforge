"""Generated appendices: catalogs of the callouts and patterns a book discusses (``HF-DEC-008``).

A handbook often closes with catalogs that repeat what the chapters already say: every "Common
Pitfall" callout as an anti-pattern catalog, every "Decision & Trade-off" callout as a decision
catalog, and a pattern index that points to the section discussing each pattern. Written by hand,
they drift from the chapters. ``handbookforge catalogs`` writes them from the chapters instead, and
``handbookforge catalogs --check`` (also a step of ``handbookforge check``) fails when a committed
appendix is out of date or a pattern's section no longer discusses it.

A book opts in with a ``catalogs.yaml`` at its root::

    chapters: manuscript/chapters/ch*.qmd      # default
    appendices:
      - output: manuscript/appendices/appendix-i-anti-pattern-catalog.qmd
        heading: "Appendix I — Anti-Pattern Catalog"
        prefix: I                               # section numbers I.1, I.2...
        intro: "This catalog lists..."
        callout: Common Pitfall                 # the callout title
        entry: first-sentence                   # or: decision (question + options compared)
        columns: [Anti-pattern, Section]
        caption: "Anti-patterns from Chapter {number}"
      - output: manuscript/appendices/appendix-h-pattern-catalog.qmd
        heading: "Appendix H — Pattern Catalog"
        prefix: H
        intro: "This catalog locates..."
        patterns: publishing/pattern-catalog.yaml   # {category: [{name, problem, section, match?}]}
        columns: [Pattern, Problem it addresses, Section]
        caption: "Patterns for {group}"

A chapter is found by its H1 (``# Chapter 3: Title`` or ``# 3. Title``) and its sections by their
numbered H2 (``## 3.4 ...``); a callout is ``::: {.callout-... title="..."}``. A book without
``catalogs.yaml`` has nothing to generate.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any

import yaml

CONFIG = "catalogs.yaml"
DEFAULT_CHAPTERS = "manuscript/chapters/ch*.qmd"
H1 = re.compile(r"^# (?:Chapter )?(\d+)[.:—\s]+(.+)$")
H2 = re.compile(r"^## (\d+\.\d+) ")
SECTION = re.compile(r"^(#{2,4}) (\d+\.\d+(?:\.\d+)?) ")
SENTENCE_END = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][”\"’]))\s+(?=[A-Z“\"‘])")
ENTRIES = ("first-sentence", "decision", "name-rest")


class CatalogError(ValueError):
    """``catalogs.yaml`` or a pattern source is malformed."""


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str
    callouts: tuple[tuple[str, str | None, tuple[str, ...]], ...]


def _callout_pattern(titles: Sequence[str]) -> re.Pattern[str]:
    names = "|".join(re.escape(title) for title in titles)
    return re.compile(rf'^::: \{{\.callout-\w+ [^}}]*title="({names})"')


def read_chapter(path: Path, titles: Sequence[str]) -> Chapter | None:
    """The chapter number, title and callouts (title, section, body lines) of one file."""

    callout = _callout_pattern(titles)
    number: int | None = None
    title = ""
    section: str | None = None
    found: list[tuple[str, str | None, tuple[str, ...]]] = []
    current: tuple[str, str | None, list[str]] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if current is not None:
            if line.strip() == ":::":
                found.append((current[0], current[1], tuple(current[2])))
                current = None
            else:
                current[2].append(line)
        elif number is None and (match := H1.match(line)):
            number, title = int(match[1]), re.sub(r"\s*\{[^}]*\}\s*$", "", match[2]).strip()
        elif match := H2.match(line):
            section = match[1]
        elif match := callout.match(line):
            current = (match[1], section, [])
    return None if number is None else Chapter(number, title, tuple(found))


def cell(text: str) -> str:
    return text.strip().replace("|", r"\|")


def first_sentence(lines: Sequence[str]) -> str:
    return SENTENCE_END.split(" ".join(x.strip() for x in lines if x.strip()), maxsplit=1)[0]


def name_rest(lines: Sequence[str]) -> tuple[str, str]:
    """The name (first sentence, without its full stop) and the second sentence of a callout."""

    parts = SENTENCE_END.split(" ".join(x.strip() for x in lines if x.strip()), maxsplit=2)
    name = parts[0].rstrip(".")
    return name, parts[1] if len(parts) > 1 else ""


def decision(lines: Sequence[str]) -> tuple[str, str]:
    """The question and the option names (first column of the table) of a decision callout."""

    prose = [x.strip() for x in lines if x.strip() and not x.startswith("|")]
    rows = [x for x in lines if x.startswith("|")][2:]
    return " ".join(prose), "; ".join(row.strip("|").split("|")[0].strip() for row in rows)


def _header(spec: Mapping[str, Any]) -> list[str]:
    out = [f"# {spec['heading']}", ""]
    if spec.get("intro"):
        out += [str(spec["intro"]).strip(), ""]
    return out


def _table_head(columns: Sequence[str]) -> list[str]:
    return ["| " + " | ".join(columns) + " |", "| " + " | ".join(":---" for _ in columns) + " |"]


def _callout_row(entry: str, body: Sequence[str], section: str | None) -> str:
    if entry == "decision":
        question, options = decision(body)
        return f"| {cell(question)} | {cell(options)} | {section} |"
    if entry == "name-rest":
        name, rest = name_rest(body)
        return f"| {cell(name)} | {cell(rest)} | {section} |"
    return f"| {cell(first_sentence(body))} | {section} |"


def _callout_sections(chapters: Sequence[Chapter], spec: Mapping[str, Any], start: int) -> tuple[list[str], int]:
    """One section per chapter, or per part with ``group: part``, each with a table of callouts."""

    kind, entry = spec["callout"], spec.get("entry", "first-sentence")
    columns = spec.get("columns") or (["Entry", "Section"] if entry == "first-sentence" else ["Decision", "Options compared", "Section"])
    if spec.get("group") == "part":
        by_number = {chapter.number: chapter for chapter in chapters}
        groups = []
        for part in spec["parts"]:
            first, last = (int(n) for n in part["chapters"])
            members = [by_number[n] for n in range(first, last + 1) if n in by_number]
            title = str(spec.get("title", "{part}")).format(part=part["title"])
            caption = str(spec["caption"]).format(first=first, last=last, part=part["title"])
            groups.append((title, caption, members))
    else:
        groups = [(f"Chapter {c.number}: {c.title}", str(spec["caption"]).format(number=c.number, title=c.title), [c])
                  for c in chapters]
    out: list[str] = []
    index = start
    for title, caption, members in groups:
        out += [f"## {spec['prefix']}.{index} {title}", ""] + _table_head(columns)
        out += [_callout_row(entry, body, section) for chapter in members
                for found, section, body in chapter.callouts if found == kind]
        out += ["", ": " + caption, ""]
        index += 1
    return out, index


def render_callouts(chapters: Sequence[Chapter], spec: Mapping[str, Any]) -> str:
    """One section per chapter with a table of its callouts of the configured title."""

    out = _header(spec) + _callout_sections(chapters, spec, 1)[0]
    return "\n".join(out).rstrip("\n") + "\n"


def section_bodies(paths: Sequence[Path]) -> dict[str, str]:
    """Every numbered section (H2 to H4) with its text, subsections included."""

    bodies: dict[str, str] = {}
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        marks = [(i, len(m[1]), m[2]) for i, line in enumerate(lines) if (m := SECTION.match(line))]
        for position, (start, level, number) in enumerate(marks):
            end = next((i for i, other, _ in marks[position + 1 :] if other <= level), len(lines))
            bodies[number] = "\n".join(lines[start:end])
    return bodies


def load_patterns(path: Path) -> dict[str, list[dict[str, Any]]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(isinstance(v, list) for v in data.values()):
        raise CatalogError(f"{path}: expected categories mapping to lists of patterns")
    return data


def pattern_errors(catalog: Mapping[str, Sequence[Mapping[str, Any]]], bodies: Mapping[str, str]) -> list[str]:
    """Patterns whose sections are missing or no longer discuss them (``section`` may list several,
    ``6.1.2, 6.3``: each must exist and one must name the pattern)."""

    errors = []
    for entries in catalog.values():
        for entry in entries:
            sections = [s.strip() for s in str(entry["section"]).split(",") if s.strip()]
            term = str(entry.get("match", entry["name"]))
            missing = [s for s in sections if s not in bodies]
            if missing:
                errors.append(f'{entry["name"]}: section {", ".join(missing)} does not exist')
            elif not any(term.casefold() in bodies[s].casefold() for s in sections):
                errors.append(f'{entry["name"]}: "{term}" not found in section {", ".join(sections)}')
    return errors


def _group(category: str) -> str:
    return " ".join(w if w.isupper() else w.lower() for w in category.split())


def _pattern_sections(catalog: Mapping[str, Sequence[Mapping[str, Any]]], spec: Mapping[str, Any],
                      start: int) -> tuple[list[str], int]:
    columns = spec.get("columns") or ["Pattern", "Problem it addresses", "Section"]
    out: list[str] = []
    index = start
    for category, entries in catalog.items():
        out += [f"## {spec['prefix']}.{index} {category}", ""] + _table_head(columns)
        for e in entries:
            middle = [cell(str(e["problem"]))] + ([cell(str(e["solution"]))] if len(columns) == 4 else [])
            out.append(f'| {cell(str(e["name"]))} | {" | ".join(middle)} | {e["section"]} |')
        out += ["", ": " + str(spec["caption"]).format(group=_group(category), category=category), ""]
        index += 1
    return out, index


def render_patterns(catalog: Mapping[str, Sequence[Mapping[str, Any]]], spec: Mapping[str, Any]) -> str:
    out = _header(spec) + _pattern_sections(catalog, spec, 1)[0]
    return "\n".join(out).rstrip("\n") + "\n"


def load_config(root: Path) -> dict[str, Any] | None:
    path = root / CONFIG
    if not path.is_file():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    appendices = data.get("appendices")
    if not isinstance(appendices, list) or not appendices:
        raise CatalogError(f"{CONFIG}: 'appendices' must be a non-empty list")
    for spec in appendices:
        blocks = spec.get("blocks")
        missing = [key for key in ("output", "heading", "prefix") if key not in spec]
        if blocks is None:
            missing += ["caption"] if "caption" not in spec else []
            blocks = [spec]
        elif "callout" in spec or "patterns" in spec:
            missing.append("blocks or one callout or patterns, not both")
        for block in blocks:
            if ("callout" in block) == ("patterns" in block):
                missing.append("exactly one of callout or patterns")
            if "caption" not in block:
                missing.append("caption")
            if block.get("entry", "first-sentence") not in ENTRIES:
                missing.append(f"entry in {ENTRIES}")
            if block.get("group", "chapter") not in {"chapter", "part"} or (block.get("group") == "part"
                                                                          and not block.get("parts")):
                missing.append("group chapter, or part with parts")
        if missing:
            raise CatalogError(f"{CONFIG}: appendix {spec.get('output', '?')} needs {', '.join(missing)}")
    return data


def generate(root: Path) -> tuple[dict[Path, str], list[str]]:
    """The text of every configured appendix, and pattern errors (an empty dict without config)."""

    config = load_config(root)
    if config is None:
        return {}, []
    paths = sorted(root.glob(config.get("chapters", DEFAULT_CHAPTERS)))
    appendices = config["appendices"]
    titles = [block["callout"] for spec in appendices for block in spec.get("blocks", [spec]) if "callout" in block]
    chapters = [chapter for path in paths if (chapter := read_chapter(path, titles)) is not None]
    texts: dict[Path, str] = {}
    errors: list[str] = []
    bodies: dict[str, str] | None = None
    for spec in appendices:
        target = root / spec["output"]
        out = _header(spec)
        index = 1
        for block in spec.get("blocks", [spec]):
            block = {"prefix": spec["prefix"], **block}
            if "callout" in block:
                lines, index = _callout_sections(chapters, block, index)
            else:
                catalog = load_patterns(root / block["patterns"])
                bodies = bodies if bodies is not None else section_bodies(paths)
                errors += pattern_errors(catalog, bodies)
                lines, index = _pattern_sections(catalog, block, index)
            out += lines
        if spec.get("outro"):
            out += [str(spec["outro"]).strip().replace("{next}", f"{spec['prefix']}.{index}"), ""]
        texts[target] = "\n".join(out).rstrip("\n") + "\n"
    return texts, errors


def catalog_problems(root: Path, *, write: bool = False) -> list[tuple[str, str]]:
    """``(location, message)`` for every stale appendix or pattern error; writes when asked."""

    texts, errors = generate(root)
    problems = [(CONFIG, error) for error in errors]
    for path, text in texts.items():
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        if current == text:
            continue
        if write and not errors:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        else:
            problems.append((path.relative_to(root).as_posix(), "out of date; run `handbookforge catalogs`"))
    return problems
