"""Flashcards and quiz questions made from a book's study data (``HF-DEC-010``).

Every product that lets a reader practise a book (the book site's study pages, DocForge's
``flashcards`` and ``quiz`` types) reads the same cards and questions from ``study.json``, so
there is one way to make them. Nothing is written by hand or by a model: each card and question
quotes the book and keeps the section it comes from (``where``: number, title and anchor).

Cards, per chapter:

- ``terms``: the glossary term; on the back, its meaning.
- ``pitfalls``: a Common Pitfall's name; on the back, its remedy (the callout's last sentence).
- ``decisions``: a Decision & Trade-off question; on the back, its options and when to choose each.

Questions, per chapter, kinds taken in turn:

- ``terms``: a meaning with the term blanked out; which term is it? Wrong options are other terms
  of the chapter, or the glossary's neighbours.
- ``pitfalls``: which practice avoids a pitfall? Wrong options are the chapter's other remedies.
- ``decisions``: which option fits one "choose when" situation? The options are the callout's own.

Each question has ``context`` (the section it comes from, shown before answering) and
``explanation`` (the book's own words, shown after: the full meaning, the whole pitfall or each
option's consequences, one option per line). Options are shuffled by a generator fixed by ``seed`` and the item, so the
same edition and seed always give the same questions.
"""

from __future__ import annotations

import hashlib
import random
import re
from typing import Any

KINDS = ("terms", "pitfalls", "decisions")
CHOICES = 4
_SENTENCES = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“(])")

_WORDS = {
    "en": {
        "when": "when",
        "term": "Which term is this? {meaning}",
        "pitfall": "Which practice avoids this pitfall: {name}?",
        "decision": "{question} Which option fits when: {when}?",
    },
    "es": {
        "when": "cuando",
        "term": "¿Qué término es este? {meaning}",
        "pitfall": "¿Qué práctica evita este error: {name}?",
        "decision": "{question} ¿Qué opción encaja cuando: {when}?",
    },
}


def _words(language: str) -> dict[str, str]:
    return _WORDS["es"] if str(language or "").lower().startswith("es") else _WORDS["en"]


def rng(seed: int, *parts: Any) -> random.Random:
    """A random generator fixed by the seed and the item, so a build is repeatable."""

    digest = hashlib.sha256(":".join([str(seed), *map(str, parts)]).encode("utf-8")).hexdigest()
    return random.Random(int(digest[:16], 16))


def last_sentence(text: str) -> str:
    """The last sentence of a paragraph: in a pitfall callout, the remedy."""

    parts = [part.strip() for part in _SENTENCES.split((text or "").strip()) if part.strip()]
    return parts[-1] if parts else (text or "").strip()


def masked_meaning(term: str, meaning: str) -> str:
    """A glossary meaning that does not give the term away.

    An acronym's meaning often opens with its expansion ("Authenticator assurance level: ..."),
    which is dropped; the term itself (and its parenthesised short form) is blanked out.
    """

    short = re.sub(r"\s*\(.*?\)\s*", " ", term).strip()
    names = {term, short, *re.findall(r"\(([^)]+)\)", term)}
    if ":" in meaning:
        head, rest = meaning.split(":", 1)
        if len(head.split()) <= 8 and rest.strip():
            meaning = rest.strip()
            meaning = meaning[0].upper() + meaning[1:]
    for name in sorted((n for n in names if n), key=len, reverse=True):
        meaning = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", "____", meaning, flags=re.IGNORECASE)
    return meaning


def term_where(chapter: dict[str, Any], term: dict[str, Any]) -> dict[str, str] | None:
    """The chapter section a glossary term points to: its number, title and nearest anchor."""

    prefix = f"{chapter.get('number')}."
    wanted = [str(s) for s in term.get("sections", []) if str(s).startswith(prefix)]
    if not wanted:
        return None
    out: dict[str, str] = {"section": wanted[0]}
    anchor = None
    for section in chapter.get("sections", []):
        if section.get("id"):
            anchor = section["id"]
        if section.get("section") == wanted[0]:
            out["title"] = section.get("title", "")
            break
    if anchor:
        out["id"] = anchor
    return out


def context(where: dict[str, Any] | None, chapter: dict[str, Any]) -> str:
    """The section an item comes from, as a reader sees it: ``6.2.2 Authentication Assurance``."""

    if where and where.get("section"):
        return f"{where['section']} {where.get('title', '')}".strip()
    return f"{chapter.get('number')} {chapter.get('title', '')}".strip()


def options_text(decision: dict[str, Any], language: str) -> str:
    when = _words(language)["when"]
    parts = []
    for option in decision.get("options", []):
        choose = option.get("choose_when")
        parts.append(f"{option['option']}: {when} {choose}" if choose else option["option"])
    return "; ".join(parts)


def consequences(decision: dict[str, Any]) -> str:
    parts = [
        f"{option['option']}: {option['consequences']}"
        for option in decision.get("options", [])
        if option.get("option") and option.get("consequences")
    ]
    return "\n".join(parts)


def chapter_cards(chapter: dict[str, Any], language: str) -> list[dict[str, Any]]:
    """The cards of one chapter: terms, then pitfalls, then decisions, in book order."""

    cards: list[dict[str, Any]] = []

    def add(kind: str, front: str, back: str, where: dict[str, Any] | None) -> None:
        if front and back:
            card: dict[str, Any] = {"kind": kind, "front": front, "back": back}
            if where:
                card["where"] = where
            cards.append(card)

    for term in chapter.get("terms", []):
        add("terms", term["term"], term["meaning"], term_where(chapter, term))
    for pitfall in chapter.get("pitfalls", []):
        add("pitfalls", pitfall["name"], last_sentence(pitfall.get("fix") or pitfall["text"]), pitfall.get("where"))
    for decision in chapter.get("decisions", []):
        if decision.get("question") and decision.get("options"):
            add("decisions", decision["question"], options_text(decision, language), decision.get("where"))
    return cards


def _others(pool: list[str], right: str, count: int, generator: random.Random) -> list[str]:
    others = [item for item in dict.fromkeys(pool) if item and item != right]
    generator.shuffle(others)
    return others[:count]


def _question(
    kind: str,
    prompt: str,
    right: str,
    wrong: list[str],
    explanation: str,
    where: dict[str, Any] | None,
    chapter: dict[str, Any],
    generator: random.Random,
) -> dict[str, Any] | None:
    if not wrong:
        return None
    options = [right, *wrong]
    generator.shuffle(options)
    item: dict[str, Any] = {
        "kind": kind,
        "context": context(where, chapter),
        "question": prompt,
        "options": options,
        "answer": options.index(right),
        "explanation": explanation,
    }
    if where:
        item["where"] = where
    return item


def chapter_questions(
    chapter: dict[str, Any], glossary: list[str], language: str, seed: int = 1
) -> list[dict[str, Any]]:
    """Every question of one chapter, kinds taken in turn (term, pitfall, decision, term...)."""

    words = _words(language)
    number = chapter.get("number")
    by_kind: dict[str, list[dict[str, Any]]] = {kind: [] for kind in KINDS}

    terms = chapter.get("terms", [])
    names = [term["term"] for term in terms]
    for term in terms:
        generator = rng(seed, number, "terms", term["term"])
        wrong = _others(names, term["term"], CHOICES - 1, generator)
        if len(wrong) < CHOICES - 1 and term["term"] in glossary:
            at = glossary.index(term["term"])
            nearby = [n for n in glossary[max(0, at - 6) : at] + glossary[at + 1 : at + 7] if n not in wrong]
            wrong += _others(nearby, term["term"], CHOICES - 1 - len(wrong), generator)
        prompt = words["term"].format(meaning=masked_meaning(term["term"], term["meaning"]))
        found = _question("terms", prompt, term["term"], wrong, f"{term['term']}: {term['meaning']}",
                          term_where(chapter, term), chapter, generator)
        if found:
            by_kind["terms"].append(found)

    pitfalls = chapter.get("pitfalls", [])
    remedies = [last_sentence(p.get("fix") or p["text"]) for p in pitfalls]
    for pitfall, remedy in zip(pitfalls, remedies, strict=True):
        generator = rng(seed, number, "pitfalls", pitfall["name"])
        wrong = _others(remedies, remedy, CHOICES - 1, generator)
        prompt = words["pitfall"].format(name=pitfall["name"])
        found = _question("pitfalls", prompt, remedy, wrong, pitfall["text"], pitfall.get("where"), chapter, generator)
        if found:
            by_kind["pitfalls"].append(found)

    for decision in chapter.get("decisions", []):
        options = [o for o in decision.get("options", []) if o.get("option") and o.get("choose_when")]
        if len(options) < 2:
            continue
        generator = rng(seed, number, "decisions", decision.get("question", ""))
        chosen = generator.choice(options)
        names = [o["option"] for o in decision["options"] if o.get("option")]
        wrong = [name for name in names if name != chosen["option"]][: CHOICES - 1]
        prompt = words["decision"].format(question=decision["question"], when=chosen["choose_when"])
        found = _question("decisions", prompt, chosen["option"], wrong,
                          consequences(decision) or options_text(decision, language),
                          decision.get("where"), chapter, generator)
        if found:
            by_kind["decisions"].append(found)

    mixed: list[dict[str, Any]] = []
    while any(by_kind.values()):
        for kind in KINDS:
            if by_kind[kind]:
                mixed.append(by_kind[kind].pop(0))
    return mixed


def add_practice(data: dict[str, Any], *, seed: int = 1) -> dict[str, Any]:
    """Give each chapter of the study data its ``cards`` and ``questions``; record the seed."""

    language = str(data.get("language", "en"))
    glossary = [term["term"] for term in data.get("glossary", [])]
    for chapter in data.get("chapters", []):
        chapter["cards"] = chapter_cards(chapter, language)
        chapter["questions"] = chapter_questions(chapter, glossary, language, seed)
    data["seed"] = seed
    return data
