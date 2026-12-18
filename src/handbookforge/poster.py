"""A chapter on one page: the poster data of a book's study data (``HF-DEC-014``).

Every product that shows a chapter as a poster (the book site's study page, DocForge's
``infographic`` type) reads the same data from ``study.json`` and draws it with DesignForge's
poster component (``designforge.poster/1``, ``DF-DEC-010``). Five models:

- ``road`` (the default): the chapter's numbered sections in reading order (up to eight), each
  with the first sentence of its section and the question of its Decision & Trade-off callout.
- ``cycle``: the Key Takeaway split at its semicolons (three to eight clauses); when the chapter
  has as many decisions as clauses, each clause carries its decision.
- ``compare``: a Decision & Trade-off table (two to four options) side by side, each column
  labelled with the table's own headings; the chapter's other decisions below.
- ``timeline`` and ``levels``: facts the callouts do not hold as structure (moments, levels). The
  book writes them once in ``study.yaml`` under ``posters``; every sentence (``text``) must appear
  word for word in the cited section and every number in a heading or figure must appear there
  too, so a poster quotes the book and invents nothing.

Items keep ``where`` (the section they come from); ``poster_manifest`` turns it into a link to the
product's own copy of the book. Nothing is written by a model.
"""

from __future__ import annotations

from collections.abc import Callable
import copy
from pathlib import Path
import re
from typing import Any

import yaml

MODELS = ("road", "cycle", "compare", "timeline", "levels")
AUTHORED = ("timeline", "levels")
DEFAULT = "road"
MAX_STOPS = 8
CYCLE_RANGE = (3, 8)
COMPARE_RANGE = (2, 4)
TEXT_LIMIT = 220
SCHEMA = "designforge.poster/1"

_WORDS = {
    "en": {
        "eyebrow": "Chapter {number}",
        "road": "{title} at a glance",
        "road_sub": "One stop per section: what it teaches and the decision it frames",
        "cycle": "{title} in one turn",
        "cycle_sub": "The key takeaway, clause by clause",
        "compare_sub": "Decision {section} side by side; the chapter's other decisions below",
        "center": "Key takeaway",
        "decision": "Decision",
        "hint": "Every element links to its section in the book",
        "source": "{book} · edition {edition} · chapter {number}",
        "source_plain": "{book} · chapter {number}",
    },
    "es": {
        "eyebrow": "Capítulo {number}",
        "road": "{title} de un vistazo",
        "road_sub": "Una parada por sección: lo que enseña y la decisión que plantea",
        "cycle": "{title} en una vuelta",
        "cycle_sub": "La idea clave, frase a frase",
        "compare_sub": "La decisión {section} lado a lado; las demás decisiones del capítulo debajo",
        "center": "Idea clave",
        "decision": "Decisión",
        "hint": "Cada elemento enlaza con su sección en el libro",
        "source": "{book} · edición {edition} · capítulo {number}",
        "source_plain": "{book} · capítulo {number}",
    },
}
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


class PosterError(ValueError):
    """A poster the book writes in ``study.yaml`` is not valid or does not quote its section."""


def _words(language: str) -> dict[str, str]:
    return _WORDS["es"] if str(language or "").lower().startswith("es") else _WORDS["en"]


def _clip(text: str) -> str:
    text = " ".join(str(text or "").split())
    if len(text) > TEXT_LIMIT:
        text = text[: TEXT_LIMIT - 1].rsplit(" ", 1)[0] + "…"
    return text


def _plain(text: str) -> str:
    text = re.sub(r"(\*\*|__|\*|_|`)(?=\S)(.+?)(?<=\S)\1", r"\2", str(text))
    return re.sub(r"\s+", " ", text).strip()


def _where(section: dict[str, Any]) -> dict[str, str]:
    out = {"section": str(section.get("section", "")), "title": str(section.get("title", ""))}
    if section.get("id"):
        out["id"] = str(section["id"])
    return out


def _in(number: str, parent: str) -> bool:
    return number == parent or number.startswith(parent + ".")


def _decisions(chapter: dict[str, Any]) -> list[dict[str, Any]]:
    return [d for d in chapter.get("decisions", []) if d.get("question")]


def _detail(decision: dict[str, Any], words: dict[str, str]) -> dict[str, Any]:
    where = decision.get("where") or {}
    label = f"{words['decision']} {where['section']}" if where.get("section") else words["decision"]
    out: dict[str, Any] = {"label": label, "text": decision["question"]}
    if where:
        out["where"] = dict(where)
    return out


def _stops(chapter: dict[str, Any]) -> list[dict[str, Any]]:
    return [s for s in chapter.get("sections", []) if s.get("level") == 2 and s.get("id")][:MAX_STOPS]


_LEAD = re.compile(r"^\*\*[^*]{1,60}?[.:]\*\*\s*")


def _opening(section: dict[str, Any]) -> str:
    """The first sentence of the section's opening paragraph, without a bold lead such as
    "**Context and constraints.**"; the summary when the section has no text."""

    from .study import first_sentence

    text = (section.get("text") or [""])[0]
    if text:
        sentence = first_sentence(_plain(_LEAD.sub("", text)))[0]
        if sentence:
            return sentence
    return str(section.get("summary") or "")


def road(chapter: dict[str, Any], language: str) -> dict[str, Any] | None:
    stops = _stops(chapter)
    if len(stops) < 2:
        return None
    words = _words(language)
    decisions = _decisions(chapter)
    items = []
    for section in stops:
        item: dict[str, Any] = {"label": section.get("title", ""), "tag": str(section.get("section", "")),
                                "where": _where(section)}
        opening = _opening(section)
        if opening:
            item["text"] = _clip(opening)
        decision = next((d for d in decisions
                         if _in(str((d.get("where") or {}).get("section", "")), str(section.get("section")))), None)
        if decision:
            item["detail"] = _detail(decision, words)
        items.append(item)
    return {"model": "road", "title": words["road"].format(title=chapter.get("title", "")),
            "subtitle": words["road_sub"], "items": items}


def cycle(chapter: dict[str, Any], language: str) -> dict[str, Any] | None:
    from .infographic import takeaway_clauses

    clauses = takeaway_clauses(chapter.get("key_takeaway", ""))
    if not CYCLE_RANGE[0] <= len(clauses) <= CYCLE_RANGE[1]:
        return None
    words = _words(language)
    decisions = _decisions(chapter)
    paired = len(decisions) == len(clauses)
    items = []
    for index, clause in enumerate(clauses):
        item: dict[str, Any] = {"label": clause}
        if paired:
            decision = decisions[index]
            item["detail"] = _detail(decision, words)
            where = decision.get("where") or {}
            parent = next((s for s in _stops(chapter) if _in(str(where.get("section", "")), str(s.get("section")))), None)
            if parent:
                item["tag"] = f"{parent['section']} {parent.get('title', '')}".strip()
                item["where"] = _where(parent)
        items.append(item)
    return {"model": "cycle", "title": words["cycle"].format(title=chapter.get("title", "")),
            "subtitle": words["cycle_sub"],
            "center": {"label": words["center"], "text": str(chapter.get("title", ""))}, "items": items}


def _heading(key: str) -> str:
    return key.replace("_", " ").capitalize()


def compare(chapter: dict[str, Any], language: str, pick: int | None = None) -> dict[str, Any] | None:
    words = _words(language)
    decisions = [d for d in _decisions(chapter) if COMPARE_RANGE[0] <= len(d.get("options", [])) <= COMPARE_RANGE[1]]
    if not decisions:
        return None
    chosen = decisions[0] if pick is None else next(
        (d for d in decisions if (d.get("where") or {}).get("section") == pick), decisions[0])
    where = chosen.get("where")
    items = []
    for option in chosen["options"]:
        rest = [(key, value) for key, value in option.items() if key != "option" and value]
        item: dict[str, Any] = {"label": option["option"]}
        if rest:
            key, value = rest[0]
            item["text"] = value
            item["tag"] = _heading(key)
        if len(rest) > 1:
            key, value = rest[1]
            item["detail"] = {"label": _heading(key), "text": value}
        if where:
            item["where"] = dict(where)
        items.append(item)
    others = []
    for decision in _decisions(chapter):
        if decision is chosen:
            continue
        entry: dict[str, Any] = {"label": decision["question"],
                                 "options": [o["option"] for o in decision.get("options", []) if o.get("option")]}
        if decision.get("where"):
            entry["tag"] = f"{words['decision']} {decision['where']['section']}"
            entry["where"] = dict(decision["where"])
        others.append(entry)
    out: dict[str, Any] = {"model": "compare", "title": chosen["question"].rstrip("."), "items": items}
    if where:
        out["subtitle"] = words["compare_sub"].format(section=where["section"])
    if others:
        out["others"] = others
    return out


def chapter_posters(chapter: dict[str, Any], language: str, authored: dict[str, Any] | None = None) -> dict[str, Any]:
    """The chapter's posters by model, and the model a product shows by default."""

    authored = authored or {}
    built = {"road": road(chapter, language), "cycle": cycle(chapter, language),
             "compare": compare(chapter, language, authored.get("compare", {}).get("decision"))}
    models = {name: poster for name, poster in built.items() if poster}
    for name in AUTHORED:
        if name in authored:
            models[name] = copy.deepcopy(authored[name]["poster"])
    default = authored.get("default", DEFAULT)
    if default not in models:
        default = next(iter(models), DEFAULT)
    return {"default": default, "models": models} if models else {}


# ---------------------------------------------------------------- authored posters (study.yaml)

_HEADING = re.compile(r"^(?P<marks>#{2,4})\s+(?P<number>\d+(?:\.\d+)+)\s")


def section_text(source: str, number: str) -> str:
    """The plain text of section ``number`` and its subsections, for the word-for-word check."""

    lines = source.splitlines()
    start = level = None
    for index, line in enumerate(lines):
        match = _HEADING.match(line)
        if not match:
            continue
        if start is None and match.group("number") == number:
            start, level = index, len(match.group("marks"))
        elif start is not None and level is not None and len(match.group("marks")) <= level:
            return _normal("\n".join(lines[start:index]))
    return _normal("\n".join(lines[start:])) if start is not None else ""


def _normal(text: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[\^[^\]]+\]|\s?\[-?@[^\]]+\]|\{[^}]*\}", "", text)
    text = re.sub(r"[|>]", " ", text)
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')
    return _plain(text)


def _quote_problems(fields: list[tuple[str, str, bool]], text: str) -> list[str]:
    problems = []
    for where, value, sentence in fields:
        value = _normal(value)
        if not value:
            continue
        if sentence and value.rstrip(".") not in text:
            problems.append(f"{where}: not found word for word in the section: {value!r}")
        for number in _NUMBER.findall(value):
            if not re.search(rf"(?<![\d.,]){re.escape(number)}(?![\d]|[.,]\d)", text):
                problems.append(f"{where}: the number {number} does not appear in the section")
    return problems


def _fields(poster: dict[str, Any]) -> list[tuple[str, str, bool]]:
    out: list[tuple[str, str, bool]] = []
    for i, item in enumerate(poster.get("items") or []):
        for key in ("label", "tag", "short"):
            if item.get(key):
                out.append((f"items/{i}/{key}", str(item[key]), False))
        if item.get("text"):
            out.append((f"items/{i}/text", str(item["text"]), True))
    for i, figure in enumerate(poster.get("figures") or []):
        for key in ("value", "label"):
            if figure.get(key):
                out.append((f"figures/{i}/{key}", str(figure[key]), False))
        if figure.get("text"):
            out.append((f"figures/{i}/text", str(figure["text"]), True))
    callout = poster.get("callout") or {}
    if callout.get("text"):
        out.append(("callout/text", str(callout["text"]), True))
    limit = (poster.get("axis") or {}).get("limit") or {}
    if limit.get("label"):
        out.append(("axis/limit/label", str(limit["label"]), False))
    return out


def _schema_problems(manifest: dict[str, Any]) -> list[str]:
    from designforge import poster

    return poster.manifest_problems(manifest)


_KEYS = {"section", "title", "subtitle", "items", "axis", "figures", "callout"}


def read_authored(root: Path, data: dict[str, Any], sources: dict[int, Path]) -> dict[int, dict[str, Any]]:
    """The ``posters`` of the book's ``study.yaml``, checked against the cited sections' own words.

    ``sources`` maps each chapter number to its manuscript file. Raises ``PosterError`` listing every
    problem; returns, per chapter, ``default``, ``compare`` and each authored model's ``poster``.
    """

    path = root / "study.yaml"
    if not path.is_file():
        return {}
    document = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    posters = document.get("posters") or {}
    if not isinstance(posters, dict):
        raise PosterError(f"{path}: `posters` must map chapter numbers to their posters")
    chapters = {c["number"]: c for c in data.get("chapters", [])}
    problems: list[str] = []
    out: dict[int, dict[str, Any]] = {}
    for key, entry in posters.items():
        label = f"{path.name}: posters/{key}"
        try:
            number = int(key)
        except (TypeError, ValueError):
            problems.append(f"{label}: the key must be a chapter number")
            continue
        if number not in chapters or number not in sources:
            problems.append(f"{label}: chapter {number} is not in the reading order")
            continue
        if not isinstance(entry, dict):
            problems.append(f"{label}: must be a mapping")
            continue
        result: dict[str, Any] = {}
        default = entry.get("default")
        if default is not None:
            if default not in MODELS:
                problems.append(f"{label}/default: {default!r} is not one of {', '.join(MODELS)}")
            else:
                result["default"] = default
        if entry.get("compare") is not None:
            pick = (entry["compare"] or {}).get("decision") if isinstance(entry["compare"], dict) else None
            result["compare"] = {"decision": str(pick)} if pick else {}
        source = sources[number].read_text(encoding="utf-8")
        for model in AUTHORED:
            poster = entry.get(model)
            if poster is None:
                continue
            where = f"{label}/{model}"
            if not isinstance(poster, dict):
                problems.append(f"{where}: must be a mapping")
                continue
            unknown = sorted(set(poster) - _KEYS)
            if unknown:
                problems.append(f"{where}: unknown keys {', '.join(unknown)}")
            section = str(poster.get("section") or "")
            text = section_text(source, section) if section else ""
            if not text:
                problems.append(f"{where}/section: {section or '(missing)'} is not a section of chapter {number}")
                continue
            problems += [f"{where}/{p}" for p in _quote_problems(_fields(poster), text)]
            sections = {s["section"]: s for s in chapters[number].get("sections", [])}
            anchor = sections.get(section) or {}
            built = {k: copy.deepcopy(v) for k, v in poster.items() if k != "section"}
            built["model"] = model
            built.setdefault("title", anchor.get("title", ""))
            here = _where(anchor) if anchor else {"section": section, "title": ""}
            for item in built.get("items") or []:
                item.setdefault("where", dict(here))
            trial = {"schema": SCHEMA, **{k: v for k, v in built.items()}}
            trial["items"] = [{k: v for k, v in item.items() if k != "where"} for item in trial.get("items") or []]
            problems += [f"{where}/{p}" for p in _schema_problems(trial)]
            result[model] = {"poster": built}
        out[number] = result
    if problems:
        raise PosterError("invalid posters in study.yaml:\n" + "\n".join(problems))
    return out


def add_posters(data: dict[str, Any], authored: dict[int, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Give each chapter of the study data its ``posters``."""

    language = str(data.get("language", "en"))
    for chapter in data.get("chapters", []):
        posters = chapter_posters(chapter, language, (authored or {}).get(chapter.get("number")))
        if posters:
            chapter["posters"] = posters
    return data


# ---------------------------------------------------------------- for products


def poster_manifest(data: dict[str, Any], chapter: dict[str, Any], model: str | None,
                    link: Callable[[dict[str, Any] | None], str | None]) -> dict[str, Any] | None:
    """A ``designforge.poster/1`` manifest of the chapter's poster ``model`` (its default when None).

    ``link`` takes a ``where`` (or None for the chapter) and returns the URL of that section in the
    product's copy of the book.
    """

    posters = chapter.get("posters") or {}
    name = model or posters.get("default")
    poster = (posters.get("models") or {}).get(name)
    if not poster:
        return None
    language = str(data.get("language", "en"))
    words = _words(language)
    book = data.get("book") or {}
    manifest = copy.deepcopy(poster)

    def linked(part: dict[str, Any]) -> None:
        where = part.pop("where", None)
        href = link(where)
        if href:
            part["link"] = href

    for item in manifest.get("items") or []:
        linked(item)
        if isinstance(item.get("detail"), dict):
            linked(item["detail"])
    for other in manifest.get("others") or []:
        linked(other)
    number = chapter.get("number")
    source = (words["source"] if book.get("edition") else words["source_plain"]).format(
        book=book.get("title", ""), edition=book.get("edition", ""), number=number)
    head = {"schema": SCHEMA, "model": name, "language": language.split("_")[0],
            "eyebrow": words["eyebrow"].format(number=number), "source": source, "hint": words["hint"]}
    return {**head, **manifest}
