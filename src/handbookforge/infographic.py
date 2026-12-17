"""A chapter at a glance: the infographic figures made from a book's study data (``HF-DEC-010``).

Every product that shows a chapter's infographic (the book site's study page, DocForge's
``infographic`` type) reads the same figures from ``study.json``, so there is one way to make them.
Each figure is a DiagramForge ``infographic`` diagram (``DG-DEC-006``) without links: each item
keeps ``where`` (the section it comes from, or none for the chapter), and the product turns it
into a link to its own copy of the book. Nothing is written by hand or by a model.

- ``steps``: the chapter's numbered sections in reading order (up to eight), on one row; each
  step's note is the first sentence of its section.
- ``cycle``: the Key Takeaway split at its semicolons, when it has three to eight clauses.
- ``compare``: one per Decision & Trade-off callout with two to four options: when to choose each
  option, and its consequences as the note.

Pyramids, timelines and key figures need facts the study data does not hold as structure (levels,
dates, figures): an author adds those by hand, quoting the book.
"""

from __future__ import annotations

import re
from typing import Any

MAX_STEPS = 8
CYCLE_RANGE = (3, 8)
COMPARE_RANGE = (2, 4)
NOTE_LIMIT = 600

_WORDS = {
    "en": {
        "steps": "Chapter {number} in {count} steps",
        "steps_alt": "The numbered sections of chapter {number} in reading order.",
        "cycle": "Key takeaway",
        "cycle_alt": "The key takeaway of chapter {number}, clause by clause, each leading to the next.",
        "compare_alt": "The options of a decision in chapter {number}, side by side.",
        "when": "Choose when",
    },
    "es": {
        "steps": "El capítulo {number} en {count} pasos",
        "steps_alt": "Las secciones numeradas del capítulo {number} en orden de lectura.",
        "cycle": "Idea clave",
        "cycle_alt": "La idea clave del capítulo {number}, frase a frase, cada una llevando a la siguiente.",
        "compare_alt": "Las opciones de una decisión del capítulo {number}, lado a lado.",
        "when": "Elige cuando",
    },
}


def _words(language: str) -> dict[str, str]:
    return _WORDS["es"] if str(language or "").lower().startswith("es") else _WORDS["en"]


def _note(text: str) -> str:
    text = " ".join(str(text or "").split())
    if len(text) > NOTE_LIMIT:
        text = text[: NOTE_LIMIT - 1].rsplit(" ", 1)[0] + "…"
    return text


def takeaway_clauses(text: str) -> list[str]:
    """The Key Takeaway split at its semicolons, each clause as the book writes it."""

    clauses = []
    for part in (text or "").split(";"):
        clause = re.sub(r"^(and|or|y|e|o)\s+", "", part.strip(), flags=re.IGNORECASE).rstrip(". ")
        if clause:
            clauses.append(clause[0].upper() + clause[1:])
    return clauses


def _where(section: dict[str, Any]) -> dict[str, str]:
    out = {"section": str(section.get("section", "")), "title": str(section.get("title", ""))}
    if section.get("id"):
        out["id"] = str(section["id"])
    return out


def steps(chapter: dict[str, Any], language: str) -> dict[str, Any] | None:
    sections = [s for s in chapter.get("sections", []) if s.get("level") == 2 and s.get("id")][:MAX_STEPS]
    if len(sections) < 2:
        return None
    words = _words(language)
    items = []
    for section in sections:
        item: dict[str, Any] = {"label": section.get("title", ""), "text": str(section.get("section", "")),
                                "where": _where(section)}
        if section.get("summary"):
            item["note"] = _note(section["summary"])
        items.append(item)
    number = chapter.get("number")
    return {
        "id": f"fig-steps-{number}",
        "type": "steps",
        "orientation": "landscape",  # one row: the band across the top of a poster
        "title": words["steps"].format(number=number, count=len(items)),
        "alt": words["steps_alt"].format(number=number),
        "items": items,
    }


def cycle(chapter: dict[str, Any], language: str) -> dict[str, Any] | None:
    clauses = takeaway_clauses(chapter.get("key_takeaway", ""))
    if not CYCLE_RANGE[0] <= len(clauses) <= CYCLE_RANGE[1]:
        return None
    words = _words(language)
    number = chapter.get("number")
    return {
        "id": f"fig-cycle-{number}",
        "type": "cycle",
        "title": words["cycle"],
        "alt": words["cycle_alt"].format(number=number),
        "items": [{"label": clause} for clause in clauses],
    }


def compare(chapter: dict[str, Any], decision: dict[str, Any], index: int, language: str) -> dict[str, Any] | None:
    options = decision.get("options", [])
    if not COMPARE_RANGE[0] <= len(options) <= COMPARE_RANGE[1]:
        return None
    words = _words(language)
    where = decision.get("where")
    items = []
    for option in options:
        item: dict[str, Any] = {"label": option.get("option", "")}
        if option.get("choose_when"):
            item["text"] = f"{words['when']}: {option['choose_when']}"
        if option.get("consequences"):
            item["note"] = _note(option["consequences"])
        if where:
            item["where"] = dict(where)
        items.append(item)
    number = chapter.get("number")
    return {
        "id": f"fig-compare-{number}-{index}",
        "type": "compare",
        "title": decision.get("question", ""),
        "alt": words["compare_alt"].format(number=number),
        "items": items,
    }


def chapter_infographic(chapter: dict[str, Any], language: str) -> list[dict[str, Any]]:
    """The chapter's figures: steps, cycle, then one compare per decision, in that order."""

    figures = [steps(chapter, language), cycle(chapter, language)]
    decisions = [d for d in chapter.get("decisions", []) if d.get("options")]
    figures += [compare(chapter, d, i, language) for i, d in enumerate(decisions, start=1)]
    return [figure for figure in figures if figure]


def add_infographics(data: dict[str, Any]) -> dict[str, Any]:
    """Give each chapter of the study data its ``infographic`` figures."""

    language = str(data.get("language", "en"))
    for chapter in data.get("chapters", []):
        chapter["infographic"] = chapter_infographic(chapter, language)
    return data


def with_links(figure: dict[str, Any], link: Any) -> dict[str, Any]:
    """The figure as a DiagramForge infographic: each item's ``where`` becomes ``link(where)``.

    ``link`` takes the item's ``where`` (or None for the chapter itself) and returns a URL or None.
    """

    items = []
    for item in figure.get("items", []):
        out = {key: value for key, value in item.items() if key != "where"}
        href = link(item.get("where"))
        if href:
            out["link"] = href
        items.append(out)
    return {**figure, "items": items}
