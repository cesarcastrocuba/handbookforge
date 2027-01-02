"""Reference cards of the book and of its chapters, drawn by DiagramForge (HF-DEC-017).

A chapter card shows the chapter on one page: its title, the first sentence of its Key Takeaway,
one main block, three panels (the opening paragraph, the Chapter Review takeaways and the "When to
Use This Chapter" items) and the chapter's sections as chips. A book card shows the chapter groups
of the Introduction as phases with their chapters, the Objectives and the "Start with" column of
the readers' table.

Every word is quoted from the manuscript and checked against it; nothing is written by a model.
The main block of a chapter card takes one of five shapes, chosen by fixed rules from what the
chapter holds, so that the same manuscript always gives the same cards:

- ``levels``: a captioned table whose rows are numbered levels (``Level 1``, ``Tier 2``...);
- ``compare``: the chapter's Decision & Trade-off with the most options, side by side;
- ``table``: the captioned table with the most rows that fits a card (2-4 columns, 3-16 rows);
- ``steps``: the chapter's sections as a numbered path, each with its first sentence.

The first shape the chapter can take is used, unless one of the two chapters before it already used
that shape and the chapter can take another: so a run of chapters does not repeat one look. A book
may fix a chapter's shape (and its table, and the icons of its rows) in ``study.yaml`` under
``cards``; it also says which cards the book carries::

    cards:
      book: true            # the book card, in the Introduction after the Objectives
      chapters: [1, 2, 3]   # or "all"
      shapes:
        2: {shape: table, table: "Recurring principle conflicts and their guardrails",
            icons: {"Least privilege versus operability": lock}}

The build inserts each card as an unnumbered picture: the chapter card after the "When to Use This
Chapter" box, the book card after the Objectives. The web page carries the landscape card as inline
SVG (light and dark, so the site's own font and colour scheme apply and every chip is a link), the
PDF the portrait SVG and Word and EPUB a portrait PNG.
"""

from __future__ import annotations

import os
import posixpath
import re
from pathlib import Path
from typing import Any

import yaml

from .build_types import BuildError
from .poster import _heading
from .render_resources import RENDER_DIRECTORY
from .study import WHEN, _cells, _inline, _items, first_sentence

CARDS_DIRECTORY = f"{RENDER_DIRECTORY}/cards"
# In the order of preference: the rarer shapes first, so a chapter that can take one shows it.
SHAPES = ("levels", "timeline", "stats", "cycle", "compare", "table", "steps", "checklist", "case")
CASE_SENTENCE = 80  # a worked example's part shorter than this takes its next sentence too
OPENING = 700  # characters of the opening paragraph the "What it is" panel carries
SUBTITLE = 300  # characters a card header carries
RECENT = 3  # a chapter does not repeat the shape of any of the chapters just before it
SKIP_SECTIONS = ("Chapter Review", "Further Reading")
LEVEL = re.compile(r"^(?:Level|Tier|Stage|Maturity level|AAL|L)\s*\d+\b", re.IGNORECASE)
MOMENT = re.compile(r"^(?:T\s*[+-]|Day|Hour|Week|Month|Year|Quarter|Q[1-4]\b|Phase|Step|Wave|Sprint|Iteration|Release|"
                    r"Minute|\d{4}\b|\d+\s*(?:min|h|d|days|weeks|months)\b)", re.IGNORECASE)
FIGURE = re.compile(r"\d")
FIGURE_LENGTH = 16  # a figure is short: "200 ms", "99.9 %", "14.4x"
# A cross-reference is not a figure: "Chapter 15", "12.2.2", or a column headed "See" or "Section".
REFERENCE = re.compile(r"Chapter|Section|\d+\.\d+\.\d+|^\d+\.\d+(?:[;,]|$)", re.IGNORECASE)
CHECKLIST = re.compile(r'title="(?P<title>[^"]*Review Checklist[^"]*)"')
# A checklist item: "☐ ...", "- [ ] ..." or a plain "- ..." bullet, as the books write them.
BOX = re.compile(r"^\s*(?:[☐□]|[-*]\s+\[ \]|[-*])\s+(?P<text>\S.*)$")
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z“\"])")
CAPTION = re.compile(r"^:\s+(?P<caption>\S.*?)\s*(?:\{[^}]*\})?\s*$")
# "- **Foundations (Chapters 1–8):** text" or "- **Part I (Chapters 1–5)** covers ..."
GROUP = re.compile(r"^- \*\*(?P<label>.+?) \(Chapters (?P<first>\d+)[–-](?P<last>\d+)\)(?::\*\*|\*\*:?) (?P<text>.+)$")
PNG_DPI = 200


class CardError(ValueError):
    """A card cannot be built from the manuscript, or does not quote it."""


# -- reading the manuscript ---------------------------------------------------------------------


ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|<>~$@])")


def _plain(text: str) -> str:
    """Markdown backslash escapes removed (``PAYMENT\\_PENDING`` reads ``PAYMENT_PENDING``)."""

    return ESCAPE.sub(r"\1", text)


def _clean(text: str) -> str:
    """Inline marks removed, escaped characters kept (``end\\_of\\_life`` is not emphasis)."""

    from .crossbook import plain_references

    kept: list[str] = []
    text = plain_references(text)
    marked = ESCAPE.sub(lambda m: kept.append(m.group(1)) or f"\uE000{len(kept) - 1}\uE001", text)
    return re.sub("\uE000(\\d+)\uE001", lambda m: kept[int(m.group(1))], _inline(marked))


def _flat(text: str) -> str:
    """The text with its paragraphs' line breaks joined, so a mark across two lines is removed."""

    return _clean(re.sub(r"(?<!\n)\n(?!\n)", " ", text)).replace("’", "'")


def _introduction(lines: list[str], index: int) -> str:
    """The last sentence of the paragraph just before line ``index``, when it introduces a table."""

    end = index - 1
    while end >= 0 and not lines[end].strip():
        end -= 1
    start = end
    while start > 0 and lines[start - 1].strip() and not lines[start - 1].startswith(("|", "#", ":::", "- ", "* ")):
        start -= 1
    if end < 0 or lines[end].startswith(("|", "#", ":::", "- ", "* ", "**")) or re.match(r"^\d+\.\s", lines[end]):
        return ""
    sentences = SENTENCE.split(_clean(" ".join(lines[start:end + 1])).strip())
    last = sentences[-1].strip() if sentences else ""
    return last if 12 <= len(last) <= 300 and last.endswith((".", ":")) else ""


def _headline(sentence: str) -> str:
    """A sentence short enough for a card header: a long one gives its first clause."""

    for mark in ("; ", ": "):
        if len(sentence) > SUBTITLE:
            sentence = sentence.split(mark)[0]
    return sentence


def _tables(lines: list[str]) -> list[dict[str, Any]]:
    """The pipe tables of a page: caption, columns and rows (inline marks removed).

    A table's caption is its ``: caption`` line; a table without one takes the sentence that
    introduces it ("Each source category shows ..., as the table summarizes."). An option table
    (a Decision & Trade-off) is not one of them: the compare shape draws it.
    """

    found = []
    index = 0
    while index < len(lines):
        if not (lines[index].lstrip().startswith("|") and index + 1 < len(lines)
                and re.match(r"^\s*\|\s*:?-{3}", lines[index + 1])):
            index += 1
            continue
        end = index
        while end < len(lines) and lines[end].lstrip().startswith("|"):
            end += 1
        rows = [[_plain(c) for c in _cells(row)] for row in lines[index:end]]
        after = end
        while after < len(lines) and not lines[after].strip():
            after += 1
        match = CAPTION.match(lines[after]) if after < len(lines) else None
        caption = _inline(match.group("caption")) if match else _introduction(lines, index)
        if len(rows) >= 3 and caption and rows[0][0].strip().lower() != "option":
            found.append({"caption": caption, "columns": rows[0], "rows": rows[2:]})
        index = end
    return found


def _callout(lines: list[str], title: str) -> list[str]:
    for index, line in enumerate(lines):
        if line.startswith(":::") and f'title="{title}"' in line:
            end = next((k for k in range(index + 1, len(lines)) if lines[k].startswith(":::")), len(lines))
            return lines[index + 1:end]
    return []


def _opening(lines: list[str]) -> str:
    """The chapter's first paragraph, under its title (after any YAML front matter)."""

    title = next((k for k, line in enumerate(lines) if line.startswith("# ")), 0)
    paragraph: list[str] = []
    for line in lines[title + 1:]:
        if line.strip():
            if line.startswith((":::", "#", "|", "!")):
                break
            paragraph.append(line.strip())
        elif paragraph:
            break
    text, rest = first_sentence(_inline(" ".join(paragraph)))
    while rest:
        # A long opening is cut after a whole sentence, so the panel stays a short definition.
        following, more = first_sentence(rest)
        if len(text) + len(following) + 1 > OPENING:
            break
        text, rest = f"{text} {following}", more
    return text


def _review_takeaways(lines: list[str], number: int) -> list[str]:
    heading = re.compile(rf"^###\s+{number}\.\d+\.1\s+Key Takeaways\b")
    for index, line in enumerate(lines):
        if heading.match(line):
            end = next((k for k in range(index + 1, len(lines)) if lines[k].startswith("#")), len(lines))
            return _items("\n".join(lines[index + 1:end]))
    return []


# -- shapes -------------------------------------------------------------------------------------


TABLE_CHARACTERS = 1100  # the most text a table may carry and still be read on a card


def _fits(table: dict[str, Any]) -> bool:
    columns = len(table["columns"])
    return 2 <= columns <= 4 and 3 <= len(table["rows"]) <= 16 and all(len(r) == columns for r in table["rows"])


def _compact(table: dict[str, Any]) -> bool:
    return _fits(table) and sum(len(c) for row in table["rows"] for c in row) <= TABLE_CHARACTERS


def _levels_table(tables: list[dict[str, Any]]) -> dict[str, Any] | None:
    for table in tables:
        cells = [row[0] for row in table["rows"]]
        if 2 <= len(cells) <= 7 and len(table["columns"]) >= 2 and all(LEVEL.match(c) for c in cells):
            return table
    return None


def _best_table(tables: list[dict[str, Any]], caption: str | None = None) -> dict[str, Any] | None:
    if caption is not None:
        return next((t for t in tables if t["caption"] == caption), None)
    fitting = [t for t in tables if _compact(t)]
    return max(fitting, key=lambda t: len(t["rows"]), default=None)


def _best_decision(chapter: dict[str, Any]) -> dict[str, Any] | None:
    decisions = [d for d in chapter.get("decisions", []) if 2 <= len(d.get("options", [])) <= 4]
    return max(decisions, key=lambda d: len(d["options"]), default=None)


LABEL = re.compile(r"^(?:Definition|In practice)[.:]\s+")


def _lead(section: dict[str, Any]) -> str:
    """The section's first sentence, without the unit's "Definition." label."""

    paragraphs = section.get("text") or [section.get("summary") or ""]
    text = LABEL.sub("", _inline(paragraphs[0] if isinstance(paragraphs, list) else str(paragraphs)))
    return first_sentence(text)[0]


def _sections(chapter: dict[str, Any]) -> list[dict[str, Any]]:
    return [s for s in chapter.get("sections", []) if s.get("level") == 2 and s.get("title") not in SKIP_SECTIONS]


MOMENT_ITEM = re.compile(r"^[-*]\s+(?:\*\*)?(?P<when>[^:*]{1,40}?)(?:\*\*)?:\s+(?P<text>\S.*)$")


def _timeline_list(lines: list[str]) -> dict[str, Any] | None:
    """A list of three to twelve items that each start with a moment ("- Hour 1: ...")."""

    index = 0
    while index < len(lines):
        items = []
        start = index
        while index < len(lines) and (m := MOMENT_ITEM.match(lines[index])) and MOMENT.match(m.group("when")):
            items.append({"when": m.group("when").strip(), "text": _clean(m.group("text"))})
            index += 1
        if 3 <= len(items) <= 12:
            return {"caption": _introduction(lines, start) or None, "items": items}
        index += 1 if index == start else 0
    return None


def _timeline_table(tables: list[dict[str, Any]]) -> dict[str, Any] | None:
    for table in tables:
        cells = [row[0] for row in table["rows"]]
        if 3 <= len(cells) <= 8 and len(table["columns"]) >= 2 and all(MOMENT.match(c) for c in cells):
            return table
    return None


def _figure_column(table: dict[str, Any]) -> int | None:
    """The first column after the label whose every cell is a short figure."""

    for column in range(1, len(table["columns"])):
        cells = [row[column] for row in table["rows"]]
        if REFERENCE.search(table["columns"][column]) or table["columns"][column].strip().lower() in {"see", "where"}:
            continue
        if all(FIGURE.search(c) and len(c) <= FIGURE_LENGTH and not REFERENCE.search(c) for c in cells):
            return column
    return None


def _stats_table(tables: list[dict[str, Any]]) -> dict[str, Any] | None:
    """A table of two to eight named figures: its first column names them in words."""

    for table in tables:
        named = not any(FIGURE.match(row[0]) for row in table["rows"])
        if 2 <= len(table["rows"]) <= 8 and named and _figure_column(table) is not None:
            return table
    return None


def _clauses(chapter: dict[str, Any]) -> list[str]:
    """The Key Takeaway's sentences and clauses (split at semicolons), when there are three to six."""

    text = chapter.get("key_takeaway") or ""
    sentences = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", text) if p.strip()]
    clauses = [c.strip() for sentence in sentences for c in sentence.split("; ") if c.strip()]
    # Each clause is one step of the cycle: it reads as a statement of its own, without the
    # sentence's "and", with a capital letter (the quote check allows that letter).
    clauses = [re.sub(r"^(?:and|or|but)\s+", "", c) for c in clauses]
    clauses = [c[:1].upper() + c[1:] for c in clauses]
    return clauses if 3 <= len(clauses) <= 6 else []


def _checklist(lines: list[str]) -> tuple[str, list[str]] | None:
    for index, line in enumerate(lines):
        match = CHECKLIST.search(line) if line.startswith(":::") else None
        if match:
            end = next((k for k in range(index + 1, len(lines)) if lines[k].startswith(":::")), len(lines))
            items = [_clean(m.group("text")) for m in map(BOX.match, lines[index + 1:end]) if m]
            if 3 <= len(items) <= 12:
                return match.group("title"), items
    return None


WORKED = re.compile(r"^##\s+[\d.]+\s+Worked Example\s*(?:[—:–-]\s*(?P<title>[^{]+?))?\s*(?:\{[^}]*\})?\s*$")
PART = re.compile(r"^\*\*(?P<label>[A-Z][^*]{2,48}?)\.\*\*\s+(?P<text>\S.*)$")


def _case(lines: list[str]) -> dict[str, Any] | None:
    """The worked example's labelled parts (context, alternatives, outcome...), three to six of them.

    Numbered steps ("Step 2 — ...") are left out: the case tells the story, not the procedure.
    """

    for index, line in enumerate(lines):
        match = WORKED.match(line)
        if not match:
            continue
        end = next((k for k in range(index + 1, len(lines)) if lines[k].startswith("## ")), len(lines))
        parts = []
        for k in range(index + 1, end):
            part = PART.match(lines[k])
            if part and not part.group("label").startswith("Step"):
                paragraph = [lines[k]]
                for nxt in lines[k + 1:end]:
                    if not nxt.strip():
                        break
                    paragraph.append(nxt)
                text = _clean(PART.match(" ".join(paragraph)).group("text"))  # type: ignore[union-attr]
                sentence, rest = first_sentence(text)
                while len(sentence) < CASE_SENTENCE and rest:
                    # A part that opens briefly ("Three approaches were compared.") says what comes next.
                    following, rest = first_sentence(rest)
                    sentence = f"{sentence} {following}"
                parts.append({"label": part.group("label"), "text": sentence})
        if 3 <= len(parts) <= 6:
            return {"caption": _clean(match.group("title") or "") or None, "items": parts}
        return None
    return None


def candidates(chapter: dict[str, Any], lines: list[str]) -> list[str]:
    """The shapes the chapter can take, in the order of preference (``SHAPES``)."""

    tables = _tables(lines)
    found = {
        "levels": _levels_table(tables) is not None,
        "timeline": _timeline_table(tables) is not None or _timeline_list(lines) is not None,
        "stats": _stats_table(tables) is not None,
        "cycle": bool(_clauses(chapter)),
        "compare": _best_decision(chapter) is not None,
        "table": _best_table(tables) is not None,
        "steps": 3 <= len(_sections(chapter)) <= 10,
        "checklist": _checklist(lines) is not None,
        "case": _case(lines) is not None,
    }
    return [shape for shape in SHAPES if found[shape]]


def choose_shapes(options: dict[int, list[str]], fixed: dict[int, str]) -> dict[int, str]:
    """One shape per chapter, in reading order.

    A chapter leaves out the shapes of the chapters just before it (``RECENT``, then fewer when
    nothing is left) and takes, of the rest, the one the book has used least so far; a tie goes to
    the rarer shape (the order of ``SHAPES``). So every shape a book can take turns up, spread out.
    """

    chosen: dict[int, str] = {}
    recent: list[str] = []
    used: dict[str, int] = {}
    for number in sorted(options):
        if number in fixed:
            shape = fixed[number]
        else:
            usable = options[number]
            shape = ""
            for window in range(RECENT, -1, -1):
                free = [s for s in usable if s not in recent[max(0, len(recent) - window):]] if window else usable
                if free:
                    shape = min(free, key=lambda s: (used.get(s, 0), SHAPES.index(s) if s in SHAPES else 99))
                    break
        if shape:
            chosen[number] = shape
            used[shape] = used.get(shape, 0) + 1
        recent.append(shape)
    return chosen


# -- card data ----------------------------------------------------------------------------------


def _main_block(shape: str, chapter: dict[str, Any], lines: list[str], config: dict[str, Any],
                page: str) -> dict[str, Any]:
    icons = config.get("icons") or {}
    tables = _tables(lines)
    if shape == "levels":
        table = _levels_table(tables)
        if table is None:
            raise CardError("no table of numbered levels")
        # The pyramid's top is the highest level: the table's last row.
        return {"levels": {"caption": table["caption"], "items": [
            {"label": row[0], **({"text": row[1]} if row[1] else {}),
             **({"note": row[2]} if len(row) > 2 and row[2] else {})} for row in reversed(table["rows"])]}}
    if shape == "timeline":
        table = _timeline_table(tables)
        if table is None:
            listed = _timeline_list(lines)
            if listed is None:
                raise CardError("no table or list of moments (Day 1, Week 2, Hour 3...)")
            return {"timeline": {k: v for k, v in listed.items() if v}}
        return {"timeline": {"caption": table["caption"], "items": [
            {"when": row[0], **({"title": row[1]} if row[1] else {}),
             **({"text": row[2]} if len(row) > 2 and row[2] else {})} for row in table["rows"]]}}
    if shape == "stats":
        table = _stats_table(tables)
        if table is None:
            raise CardError("no table of figures")
        column = _figure_column(table)
        # The note is the first column in words; another column of figures only when there is none.
        others = sorted((c for c in range(1, len(table["columns"])) if c != column),
                        key=lambda c: (all(FIGURE.search(row[c]) for row in table["rows"]), c))
        return {"stats": {"caption": table["caption"], "measure": table["columns"][column], "items": [
            {"value": row[column], "label": row[0], **({"note": row[others[0]]} if others and row[others[0]] else {})}
            for row in table["rows"]]}}
    if shape == "cycle":
        clauses = _clauses(chapter)
        if not clauses:
            raise CardError("the Key Takeaway has fewer than three clauses")
        return {"cycle": {"centre": "Key Takeaway", "items": clauses}}
    if shape == "checklist":
        found = _checklist(lines)
        if found is None:
            raise CardError("no review checklist with three to twelve questions")
        return {"checklist": {"caption": found[0], "items": found[1]}}
    if shape == "case":
        case = _case(lines)
        if case is None:
            raise CardError("no worked example with three to six labelled parts")
        return {"case": {k: v for k, v in case.items() if v}}
    if shape == "compare":
        decision = _best_decision(chapter)
        if decision is None:
            raise CardError("no Decision & Trade-off with two to four options")
        # Each field keeps the label of its column in the chapter's table (as the posters do).
        # The study data joins the text before and after the table; the card keeps the part before it.
        caption = decision["question"]
        flat = re.sub(r"\s+", " ", _flat("\n".join(lines)))
        if re.sub(r"\s+", " ", caption.replace("’", "'")) not in flat:
            caption = first_sentence(caption)[0]
        return {"compare": {"caption": caption, "options": [
            {"title": o["option"], "fields": [{"label": _heading(k), "text": v}
                                              for k, v in o.items() if k != "option" and v][:4]}
            for o in decision["options"]]}}
    if shape == "table":
        table = _best_table(tables, config.get("table"))
        if table is None:
            raise CardError(f"no table captioned {config.get('table')!r}" if config.get("table") else "no table fits a card")
        if not _fits(table):
            raise CardError(f"table {table['caption']!r} does not fit a card (2-4 columns, 3-16 rows)")
        return {"table": {"caption": table["caption"], "columns": table["columns"], "rows": [
            {"cells": row, "icon": icons.get(row[0], "auto")} for row in table["rows"]]}}
    if shape == "steps":
        return {"steps": {"items": [
            {"number": s["section"], "title": s["title"], "text": _lead(s) or None,
             **({"link": f"{page}#{s['id']}"} if s.get("id") else {})} for s in _sections(chapter)]}}
    raise CardError(f"unknown card shape {shape!r}; use one of {', '.join(SHAPES)}")


def chapter_card(chapter: dict[str, Any], source: str, shape: str, *, book: str, edition: str,
                 orientation: str, config: dict[str, Any] | None = None, page: str = "") -> dict[str, Any]:
    """The card of one chapter, every text checked against the chapter's own words."""

    from diagramforge.card import auto_icon

    lines = source.splitlines()
    number = chapter["number"]
    when = [_inline(t) for t in _items("\n".join(_callout(lines, WHEN)))]
    takeaways = _review_takeaways(lines, number)
    opening = _opening(lines)
    subtitle = _headline(first_sentence(chapter.get("key_takeaway", ""))[0])
    # The three boxes (What it is, Key Takeaways, When to use this chapter) stay in the card's data
    # for the wide video copy; the book's own card leaves them out, since the chapter says it.
    panels = [{"kind": "info", "title": "What it is", "text": opening}] if opening else []
    if takeaways:
        panels.append({"kind": "takeaways", "title": "Key Takeaways", "items": takeaways[:10]})
    if when:
        panels.append({"kind": "when", "title": "When to use this chapter", "items": when[:10]})
    card = {
        "type": "reference-card", "orientation": orientation,
        "icon": auto_icon(chapter["title"]) or "book-half",
        "eyebrow": f"{book} · Chapter {number} at a glance", "title": chapter["title"],
        **({"subtitle": subtitle} if subtitle else {}),
        **_main_block(shape, chapter, lines, config or {}, page),
        "panels": panels,
        # A path of steps already shows the sections; any other shape lists them as chips.
        **({} if shape == "steps" else {"chips_label": "Sections", "chips": [
            {"text": f"{s['section']} {s['title'].split(':')[0]}",
             **({"link": f"{page}#{s['id']}"} if s.get("id") else {})} for s in _sections(chapter)][:24]}),
        "footer": f"Edition {edition} · every text quoted from the chapter",
    }
    labels = {f["label"] for o in card.get("compare", {}).get("options", []) for f in o["fields"]}
    _check_quotes(card, source, skip={card["eyebrow"], card["footer"], "What it is", "Key Takeaways",
                                      "When to use this chapter", "Sections"} | labels)
    return card


# -- the full-page sheet (HF-DEC-017, owner request 2027-01-01) ----------------------------------

SHEET_LABELS = {
    "key": "Key Takeaway", "takeaways": "Remember", "decisions": "The decisions this chapter helps you take",
    "pitfalls": "Avoid", "checklist": "Before you sign off", "results": "In the worked example",
    "links": "Standards, other books and cases",
}
RESULT_LABEL = re.compile(r"measure|cost|result", re.IGNORECASE)
FROM_TO = re.compile(r"(?:^|: |, |and )(?P<what>the [^,(:;]+?) \((?P<value>from [^)]+)\)")
VALUE = re.compile(r"from \S+ to [^\s,;]+|\d[\d,.]*\s?%|\d[\d,.]*(?: (?:million|working days|days|hours|months|weeks|"
                   r"per account|euros|applications|positions|teams|stores|people|milliseconds|seconds|minutes|years|instances))?|\b(?:none|no) [a-z-]+")
SPAN = re.compile(r"\[(?P<text>[^\]]+)\]\{source=(?P<id>[^}]+)\}")
KEYED = re.compile(r"\{(?P<key>[A-Z]{2,4}):(?P<target>[^}\s]+)\}")
SHEET_RESULTS = 4
REFERS = re.compile(r"\b(?:table|figure|below|following|above)\b", re.IGNORECASE)
SHEET_LINKS = 10


def _worked_measures(lines: list[str]) -> tuple[str, list[dict[str, str]]]:
    """The worked example's section number and two to four of its measures, each a value and the
    clause it comes from, quoted from the labelled paragraph on costs, measures or results."""

    for index, line in enumerate(lines):
        match = WORKED.match(line)
        if not match:
            continue
        number = line.split()[1]
        end = next((k for k in range(index + 1, len(lines)) if lines[k].startswith("## ")), len(lines))
        for k in range(index + 1, end):
            part = PART.match(lines[k])
            if not part or not RESULT_LABEL.search(part.group("label")):
                continue
            paragraph = [lines[k]]
            for nxt in lines[k + 1:end]:
                if not nxt.strip():
                    break
                paragraph.append(nxt)
            text = _clean(PART.match(" ".join(paragraph)).group("text"))  # type: ignore[union-attr]
            pairs = [{"title": m.group("value"), "text": m.group("what")[:1].upper() + m.group("what")[1:]}
                     for m in FROM_TO.finditer(text)]
            if len(pairs) >= 2:
                return number, pairs[:SHEET_RESULTS]
            clauses = []
            for sentence in SENTENCE.split(text):
                for clause in re.split(r";\s|:\s|,\s(?=(?:and\s)?(?!compared)(?:[a-z0-9]|No\b))", sentence.rstrip(".")):
                    clause = re.sub(r"^and ", "", clause.strip())
                    if 25 <= len(clause) <= 140 and not re.search(r"Chapter|Section|^After|^as ", clause):
                        # a figure or table number ("(Figure 1.6)") is not a result either
                        value = VALUE.search(re.sub(r"\b(?:Figure|Table|Appendix)\s+[A-Z]?[\d.]+", "", clause))
                        # A number that names a standard ("ISO/IEC 27001", "SP 800-53") is not a result.
                        standard = value and re.search(r"\b[A-Z]{2,}[A-Za-z/]*[ -]+(?:[A-Z]{2,}\s+)?" + re.escape(value.group(0).strip()) + r"\b", clause)
                        if value and re.search(r"\d|none|no ", value.group(0)) and not standard:
                            clauses.append({"title": value.group(0).strip(), "text": clause[:1].upper() + clause[1:]})
            clauses.sort(key=lambda c: 0 if c["title"].startswith("from") or "%" in c["title"] else 1)
            if len(clauses) >= 2:
                return number, clauses[:SHEET_RESULTS]
        return number, []
    return "", []


def _sheet_links(source: str, chapter: dict[str, Any], lock: dict[str, Any] | None) -> tuple[list[dict[str, str]], set[str]]:
    """Chips: the standards the chapter cites (as it writes them), the sections of other books it
    points to and the worked cases of its sections (from the cross-reference lock). Returns the
    chips and the texts that come from the lock rather than the chapter."""

    chips: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in SPAN.finditer(source):
        text = _clean(match.group("text"))
        if match.group("id") not in seen and text not in {c["title"] for c in chips}:
            seen.add(match.group("id"))
            chips.append({"title": text})
    standards = chips[:6]
    outside: list[dict[str, str]] = []
    from_lock: set[str] = set()
    targets = (lock or {}).get("targets", {})
    for match in KEYED.finditer(source):
        reference = f"{match.group('key')}:{match.group('target')}"
        target = targets.get(reference)
        if target and reference not in seen:
            seen.add(reference)
            title = target.get("title", "")
            outside.append({"note": match.group("key"), "title": title, **({"link": target["url"]} if target.get("url") else {})})
            from_lock |= {title, match.group("key"), f"{match.group('key')} · {title}"}
    numbers = {s["section"] for s in _sections(chapter)}
    cases = []
    for companion in (lock or {}).get("companions", []):
        for case in companion.get("cases", []):
            if any(".".join(n.split(".")[:2]) in numbers for n in case.get("sections", [])):
                cases.append({"note": "Case", "title": case["title"], **({"link": case["url"]} if case.get("url") else {})})
                from_lock |= {case["title"], f"Case · {case['title']}"}
    chosen = standards + cases[:2] + outside[:max(0, SHEET_LINKS - len(standards) - len(cases[:2]))]
    return chosen, from_lock


SHEET_SHAPES = ("levels", "timeline", "stats", "cycle")  # drawings the rest of the sheet does not repeat


def chapter_sheet(chapter: dict[str, Any], source: str, *, book: str, edition: str, orientation: str,
                  page: str = "", lock: dict[str, Any] | None = None, shape: str = "",
                  config: dict[str, Any] | None = None) -> dict[str, Any]:
    """The chapter on a full page in the book look: its Key Takeaway, the review takeaways, the
    decisions with their options, the pitfalls with their fixes, the review checklist, measures of
    the worked example and the standards, other books and cases it points to. Every text but the
    panels' labels and the lock's titles is checked against the chapter's own words."""

    from diagramforge.card import auto_icon

    lines = source.splitlines()
    number = chapter["number"]
    flat = re.sub(r"\s+", " ", _flat(source))
    panels: list[dict[str, Any]] = []
    # A drawing the chapter holds (a pyramid, a timeline, figures, the Key Takeaway as a cycle) stays,
    # under the Key Takeaway; the cycle is the Key Takeaway, so it takes the blue box's place.
    main = _main_block(shape, chapter, lines, config or {}, page) if shape in SHEET_SHAPES else {}
    for block in main.values():
        # A caption that points at the chapter's table or figure ("as the table shows") would point
        # at nothing on the sheet.
        if REFERS.search(block.get("caption") or ""):
            block.pop("caption")
    if chapter.get("key_takeaway") and shape != "cycle":
        panels.append({"kind": "key", "title": SHEET_LABELS["key"], "text": _clean(chapter["key_takeaway"])})
    takeaways = _review_takeaways(lines, number)
    if takeaways:
        panels.append({"kind": "takeaways", "title": SHEET_LABELS["takeaways"], "items": takeaways[:8], "columns": 2})
    decisions = []
    for decision in chapter.get("decisions", [])[:6]:
        question = decision["question"]
        if re.sub(r"\s+", " ", question.replace("’", "'")) not in flat:
            question = first_sentence(question)[0]
        where = decision.get("where") or {}
        section = ".".join(str(where.get("section", "")).split(".")[:2])
        options = [o["option"] for o in decision.get("options", [])][:6]
        if options:
            decisions.append({"title": question, "items": options, **({"note": section} if section else {}),
                              **({"link": f"{page}#{where['id']}"} if page and where.get("id") else {})})
    if decisions:
        panels.append({"kind": "decisions", "title": SHEET_LABELS["decisions"], "entries": decisions})
    pitfalls = []
    for pitfall in chapter.get("pitfalls", [])[:6]:
        fix = [p for p in SENTENCE.split(_clean(pitfall.get("fix", ""))) if p.strip()]
        name = _clean(pitfall["name"])
        # The name keeps its full stop where the chapter writes one after it ("The god event.");
        # a name that ends in a quotation keeps the chapter's own punctuation.
        dotted = f"{name}." if not name.endswith((".", "?", "!")) else name
        pitfalls.append({"title": dotted if re.sub(r"\s+", " ", dotted.replace("’", "'")) in flat else name, **({"text": fix[-1]} if fix else {})})
    checklist = [_clean(item) for item in chapter.get("review_checklist", [])][:9]
    if pitfalls:
        panels.append({"kind": "pitfalls", "title": SHEET_LABELS["pitfalls"], "entries": pitfalls, "half": bool(checklist)})
    if checklist:
        panels.append({"kind": "checklist", "title": SHEET_LABELS["checklist"], "items": checklist, "half": bool(pitfalls)})
    worked, measures = _worked_measures(lines)
    if measures:
        panels.append({"kind": "results", "title": f"{SHEET_LABELS['results']} ({worked})", "entries": measures})
    links, from_lock = _sheet_links(source, chapter, lock)
    if links:
        panels.append({"kind": "links", "title": SHEET_LABELS["links"], "entries": links})
    card = {
        "type": "reference-card", "orientation": orientation, "look": "book",
        "icon": auto_icon(chapter["title"]) or "book-half",
        "eyebrow": f"{book} · Chapter {number} at a glance", "title": chapter["title"],
        **main, "panels": panels,
        "footer": f"Edition {edition} · every text quoted from the chapter",
    }
    skip = {card["eyebrow"], card["footer"], "Key Takeaway"} | {p["title"] for p in panels} | from_lock | {"Case", *{k for k in (lock or {}).get("books", {})}}
    _check_quotes(card, source, skip=skip)
    return card


def book_card(intro: str, chapters: dict[int, tuple[str, str]], *, book: str, edition: str,
              orientation: str) -> dict[str, Any]:
    """The book card from the Introduction: its chapter groups, Objectives and readers' table.

    ``chapters`` maps each chapter number to its title and the link to its page.
    """

    from diagramforge.card import auto_icon

    lines = intro.splitlines()
    groups = [m for m in map(GROUP.match, lines) if m]
    if not groups:
        raise CardError("the Introduction lists no chapter groups ('- **Label (Chapters 1–8):** text')")
    phases = []
    for group in groups:
        first, last = int(group.group("first")), int(group.group("last"))
        missing = [n for n in range(first, last + 1) if n not in chapters]
        if missing:
            raise CardError(f"chapter group {group.group('label')!r} names chapters that do not exist: {missing}")
        text = _inline(group.group("text"))
        phases.append({"label": _inline(group.group("label")), "range": f"Chapters {first}–{last}",
                       "text": text[:1].upper() + text[1:],
                       "steps": [{"label": chapters[n][0], "number": str(n),
                                  "icon": auto_icon(chapters[n][0]) or "book",
                                  **({"link": chapters[n][1]} if chapters[n][1] else {})}
                                 for n in range(first, last + 1)]})
    panels = []
    objectives = _section_body(lines, "Objectives")
    if objectives:
        lead = next((_inline(line) for line in objectives if line.strip() and not line.startswith((":::", "1."))), None)
        items = [_inline(m.group(1)) for m in (re.match(r"^\d+\.\s+(.+)$", line) for line in objectives) if m]
        if items:
            panels.append({"kind": "outcomes", "title": "Objectives", **({"text": lead} if lead else {}), "items": items[:10]})
    # Every edition shows the Objectives and where each reader starts, as text under the picture.
    routes = _start_with(lines)
    if routes:
        panels.append({"kind": "routes", "title": "Start with", "rows": routes[:16]})
    purpose = _section_body(lines, "Purpose")
    paragraph = _inline(" ".join(line for line in purpose if line.strip()).split("\n\n")[0]) if purpose else ""
    card = {
        "type": "process", "orientation": orientation, "icon": "book-half",
        "eyebrow": f"Edition {edition} · {len(chapters)} chapters", "title": f"{book} at a glance",
        **({"subtitle": _headline(first_sentence(paragraph)[0])} if paragraph else {}),
        "phases": phases, "panels": panels,
        "footer": "Chapter groups and objectives quoted from the Introduction · each chapter links to its page",
    }
    skip = {card["eyebrow"], card["title"], card["footer"], "Objectives", "Start with"}
    skip |= {p["range"] for p in phases} | {p["text"] for p in phases}
    skip |= {s["label"] for p in phases for s in p["steps"]}
    _check_quotes(card, intro, skip=skip)
    return card


def _section_body(lines: list[str], heading: str) -> list[str]:
    for index, line in enumerate(lines):
        if re.match(rf"^##\s+{re.escape(heading)}\s*(?:\{{[^}}]*\}})?\s*$", line):
            end = next((k for k in range(index + 1, len(lines)) if lines[k].startswith("## ")), len(lines))
            return lines[index + 1:end]
    return []


def _start_with(lines: list[str]) -> list[list[str]]:
    """The readers' table: each reader (first column) and its "Start with" cell."""

    for table in _tables(lines):
        names = [c.lower() for c in table["columns"]]
        if "start with" in names:
            column = names.index("start with")
            return [[row[0], row[column]] for row in table["rows"] if len(row) > column]
    return []


def _texts(card: dict[str, Any]) -> list[str]:
    from diagramforge.card import card_visible_text, validate_card_data

    return [t for t in card_visible_text(validate_card_data(card)) if t]


def _check_quotes(card: dict[str, Any], source: str, skip: set[str]) -> None:
    flat = re.sub(r"\s+", " ", _flat(source))
    skip = skip | {s.upper() for s in skip}
    missing = []
    for text in _texts(card):
        if text in skip:
            continue
        if re.fullmatch(r"[\d.]+ .+", text) and text.split(" ", 1)[1] in flat:
            continue  # a chip or a step: its number and the section's title
        quote = re.sub(r"\s+", " ", text.replace("’", "'"))
        if quote not in flat and quote[:1].lower() + quote[1:] not in flat:
            missing.append(text)
    if missing:
        raise CardError("card text not found in the manuscript: " + "; ".join(repr(m) for m in missing[:5]))


# -- configuration and build --------------------------------------------------------------------


def read_config(root: Path) -> dict[str, Any]:
    path = root / "study.yaml"
    if not path.is_file():
        return {}
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise CardError(f"study.yaml: {exc}") from exc
    cards = document.get("cards") or {}
    if not isinstance(cards, dict):
        raise CardError("study.yaml: cards must be a mapping")
    unknown = set(cards) - {"book", "chapters", "shapes", "layout"}
    if unknown:
        raise CardError(f"study.yaml: unknown cards keys {sorted(unknown)}")
    if cards.get("layout", "card") not in ("card", "sheet"):
        raise CardError("study.yaml: cards.layout must be card (one shape and the sections) or sheet (a full page)")
    shapes = cards.get("shapes") or {}
    for number, entry in shapes.items():
        if not isinstance(entry, dict) or (entry.get("shape") and entry["shape"] not in SHAPES):
            raise CardError(f"study.yaml: cards.shapes.{number}.shape must be one of {', '.join(SHAPES)}")
    return cards


def build_cards(root: Path, study: dict[str, Any], *, edition: str, chapter_pages: dict[int, str] | None = None,
                intro: tuple[str, str] | None = None,
                sources: dict[str, str] | None = None) -> dict[str, dict[str, dict[str, Any]]]:
    """Every card the book asks for, by key (``book``, ``ch1``...), each in both orientations.

    ``chapter_pages`` maps a chapter number to the link of its page from the page that shows the
    card; ``intro`` is the Introduction's path and text, for the book card; ``sources`` holds the
    pages' text as written, when the files on disk already carry build marks.
    """
    from .crossbook import BOOK_TITLES, titles_of

    token = BOOK_TITLES.set(titles_of(root))
    try:
        return _build_cards(root, study, edition=edition, chapter_pages=chapter_pages, intro=intro,
                            sources=sources)
    finally:
        BOOK_TITLES.reset(token)


def _build_cards(root: Path, study: dict[str, Any], *, edition: str, chapter_pages: dict[int, str] | None,
                 intro: tuple[str, str] | None,
                 sources: dict[str, str] | None) -> dict[str, dict[str, dict[str, Any]]]:

    config = read_config(root)
    if not config:
        return {}
    book = str(study.get("book", {}).get("title", ""))
    chapters = {c["number"]: c for c in study.get("chapters", [])}
    written = sources or {}
    sources = {n: written.get(c["file"]) or (root / c["file"]).read_text(encoding="utf-8")
               for n, c in chapters.items()}
    shapes_config = {int(k): v for k, v in (config.get("shapes") or {}).items()}
    fixed = {n: v["shape"] for n, v in shapes_config.items() if v.get("shape")}
    for n, v in shapes_config.items():
        if v.get("table") and n not in fixed:
            fixed[n] = "table"
    shapes = choose_shapes({n: candidates(c, sources[n].splitlines()) for n, c in chapters.items()}, fixed)
    if config.get("layout") == "sheet":
        # A sheet keeps the card's drawing where it is one the rest of the page does not say (a
        # pyramid, a timeline, figures, a cycle); a path of sections, a table, a decision, the
        # checklist or the worked example are already on the page.
        card_shapes = shapes  # the classic card's shapes, for the video copy
        shapes = {n: s for n, s in shapes.items() if s in SHEET_SHAPES}
    lock_path = root / "xrefs.lock.json"
    lock = None
    if config.get("layout") == "sheet" and lock_path.is_file():
        import json

        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    wanted = config.get("chapters") or []
    numbers = sorted(chapters) if wanted == "all" else [int(n) for n in wanted]
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for number in numbers:
        if number not in chapters:
            raise CardError(f"study.yaml: cards.chapters names chapter {number}, which does not exist")
        if number not in shapes and config.get("layout") != "sheet":
            raise CardError(f"chapter {number}: no card shape fits (no table, decision or sections)")
        if config.get("layout") == "sheet":
            try:
                out[f"ch{number}"] = {o: chapter_sheet(chapters[number], sources[number], book=book, edition=edition,
                                                       orientation=o, page=(chapter_pages or {}).get(number, ""),
                                                       lock=lock, shape=shapes.get(number, ""),
                                                       config=shapes_config.get(number))
                                      for o in ("landscape", "portrait")}
                # The video copy stays the classic wide card, with the parts the chapter videos
                # reveal (main, panel-info, panel-takeaways, panel-when, sections): a sheet's parts
                # differ, and MediaForge refuses a script that names a part the card lacks.
                if number in card_shapes:
                    out[f"ch{number}"]["video"] = chapter_card(
                        chapters[number], sources[number], card_shapes[number], book=book, edition=edition,
                        orientation="landscape", config=shapes_config.get(number),
                        page=(chapter_pages or {}).get(number, ""))
            except CardError as exc:
                raise CardError(f"chapter {number}: {exc}") from exc
            continue
        try:
            out[f"ch{number}"] = {o: chapter_card(chapters[number], sources[number], shapes[number], book=book,
                                                  edition=edition, orientation=o, config=shapes_config.get(number),
                                                  page=(chapter_pages or {}).get(number, ""))
                                  for o in ("landscape", "portrait")}
        except CardError as exc:
            raise CardError(f"chapter {number}: {exc}") from exc
    if config.get("book"):
        if intro is None:
            raise CardError("study.yaml asks for a book card, but no front-matter page has '## Objectives'")
        links = chapter_pages or {}
        titles = {n: (c["title"], links.get(n, "")) for n, c in chapters.items()}
        try:
            out["book"] = {o: book_card(intro[1], titles, book=book, edition=edition, orientation=o)
                           for o in ("landscape", "portrait")}
            if config.get("layout") == "sheet":
                # The book card takes the same sober look as the chapter sheets.
                out["book"] = {o: dict(card, look="book") for o, card in out["book"].items()}
        except CardError as exc:
            raise CardError(f"book card ({intro[0]}): {exc}") from exc
    return out


WEB_DIRECTORY = f"{CARDS_DIRECTORY}/web"
WEB_FONTS = {"regular": "Inter-Regular.woff2", "semibold": "Inter-SemiBold.woff2", "bold": "Inter-Bold.woff2"}


def _font_css() -> str:
    weights = {"regular": 400, "semibold": 600, "bold": 700}
    return "".join(f'@font-face{{font-family:Inter;font-weight:{weights[k]};src:url("fonts/{name}") format("woff2")}}'
                   for k, name in WEB_FONTS.items())


def write_video_card(key: str, card: dict[str, Any], folder: Path) -> Path:
    """The wide card with its panels, its parts named (``<key>-header``, ``<key>-main``,
    ``<key>-panel-<kind>``, ``<key>-sections``, ``<key>-footer``), for videos that reveal them in
    turn (MediaForge). Readers never see it; the book's own card is unchanged."""
    from diagramforge.card import render_card_svg, validate_card_data

    svg = render_card_svg(validate_card_data(card), "light", font_css=_font_css(), id_prefix=key,
                          background=False, parts=True)
    path = folder / f"{key}-landscape-light.svg"
    path.write_text(svg, encoding="utf-8")
    return path


VIDEO_SCRIPTS = "video/*/script.md"
_VIDEO_CARD = re.compile(r"^- card:\s*(\S+)\s*$", re.MULTILINE)
_VIDEO_REVEAL = re.compile(r"^- reveal:\s*(.*)$", re.MULTILINE)


def video_card_problems(root: Path, study: dict[str, Any]) -> list[str]:
    """Each part a video script reveals (``- card: ch3`` then ``- reveal: main @cue | panel-info``)
    against the parts of the book's video copy of that card, as MediaForge reads them.

    A video names the card's parts; when a part is missing MediaForge stops with ``no part``. A
    book without ``video/`` scripts that name a card has nothing to check.
    """

    plans: list[tuple[Path, str, list[str]]] = []
    for script in sorted(root.glob(VIDEO_SCRIPTS)):
        text = script.read_text(encoding="utf-8")
        card = _VIDEO_CARD.search(text)
        if not card:
            continue
        names: list[str] = []
        for line in _VIDEO_REVEAL.findall(text):
            for step in line.split("|"):
                names += step.partition("@")[0].split()
        plans.append((script, card.group(1), names))
    if not plans:
        return []
    # The book card, when asked for, is drawn from the Introduction (the page with Objectives).
    intro = None
    for path in sorted((root / "manuscript").rglob("*.qmd")):
        text = path.read_text(encoding="utf-8")
        if re.search(r"^##\s+Objectives\b", text, re.MULTILINE):
            intro = (str(path.relative_to(root)), text)
            break
    try:
        cards = build_cards(root, study, edition="check", intro=intro)
    except CardError as exc:
        return [f"reference cards: {exc}"]
    from diagramforge.card import render_card_svg, validate_card_data

    problems = []
    found: dict[str, set[str]] = {}
    for script, key, names in plans:
        where = script.relative_to(root).as_posix()
        if key not in cards:
            problems.append(f"{where}: the book has no card {key!r}")
            continue
        if key not in found:
            both = cards[key]
            svg = render_card_svg(validate_card_data(both.get("video", both["landscape"])), "light",
                                  id_prefix=key, background=False, parts=True)
            found[key] = set(re.findall(r'data-part="([^"]+)"', svg))
        missing = [name for name in names if name not in found[key]]
        if missing:
            problems.append(f"{where}: card {key} has no part {', '.join(missing)}; "
                            f"it has {', '.join(sorted(found[key]))}")
    return problems


def _web_html(key: str, both: dict[str, Any], card: dict[str, Any], link_base: str, labels: dict[str, str]) -> str:
    """The card for the web as HTML, laid out as the printed sheet (``cards_html``): text that can
    be selected and searched, one column on a phone. A chapter card adds its sections' links."""
    from .cards_html import CARD_HTML_CSS, card_html

    sections = (both.get("video") or both.get("landscape") or {}).get("chips") if key != "book" else None
    return (f"<style>{CARD_HTML_CSS}</style>"
            + card_html(key, card, link_base=link_base, sections=sections,
                        sections_label=labels.get("cardsSections", "Sections")))


def _web_block(key: str, card: dict[str, Any], folder: Path, link: str) -> str:
    """The card's picture for the web: two SVG files (light and dark) shown by the site's scheme.

    The page links the files rather than carrying them inline: a long book's HTML pass keeps every
    page in memory, and twenty inline cards took Quarto past its heap. An ``<object>`` lets the
    SVG load the site's Inter and keeps every tile and chip a link (``target="_top"``).
    """
    from diagramforge.card import describe, render_card_svg, validate_card_data

    model = validate_card_data(card)
    size = None
    for scheme in ("light", "dark"):
        svg = render_card_svg(model, scheme, font_css=_font_css(), id_prefix=f"{key}-{scheme}",
                              background=False)
        (folder / f"{key}-{scheme}.svg").write_text(svg, encoding="utf-8")
        size = size or re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups()
    alt = describe(model).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    ratio = f"aspect-ratio:{size[0]}/{size[1]}"
    return (
        '<style>.handbook-card{margin:1.5rem 0}.handbook-card object{display:block;width:100%;height:auto}'
        ".handbook-card .handbook-card-dark{display:none}"
        "body.quarto-dark .handbook-card .handbook-card-light{display:none}"
        "body.quarto-dark .handbook-card .handbook-card-dark{display:block}</style>"
        f'<figure class="handbook-card" id="{key}-card">'
        f'<object class="handbook-card-light" type="image/svg+xml" data="{link}/{key}-light.svg" style="{ratio}" '
        f'aria-label="{alt}"></object>'
        f'<object class="handbook-card-dark" type="image/svg+xml" data="{link}/{key}-dark.svg" style="{ratio}" '
        f'aria-label="{alt}"></object></figure>'
    )


def publish_web_cards(workspace: Path, output: Path, font_dir: Path) -> int:
    """After the HTML render: copy the web cards and the fonts they load into the site."""

    import shutil

    source = workspace / WEB_DIRECTORY
    if not source.is_dir():
        return 0
    target = output / WEB_DIRECTORY
    shutil.copytree(source, target, dirs_exist_ok=True)
    (target / "fonts").mkdir(exist_ok=True)
    for name in WEB_FONTS.values():
        shutil.copy2(font_dir / name, target / "fonts" / name)
    return len(list(source.glob("*.svg")))


def _page(entry: str) -> str:
    return str(Path(entry).with_suffix(".html"))


PAGE_SHARE = 0.86  # the most of the printed text block's height a card may take, under its heading
CARDS_PAGE = "reference-cards.qmd"
CARDS_TITLE = "Reference Cards"
# In the PDF and the Word file a card has a page of its own: the text before it ends its page, and
# the text after it starts a new one.
TYPST_BREAK = "```{=typst}\n#pagebreak(weak: true)\n```"
WORD_SUFFIX = ".word.xml"
WORD_MARK = "HANDBOOKFORGE-CARD:"


def word_mark(key: str) -> str:
    """The paragraph that stands in Quarto's Word output for a card's drawing, until docx_post."""

    return f"<w:p><w:r><w:t>{WORD_MARK}{key}</w:t></w:r></w:p>"


WORD_BREAK = '```{=openxml}\n<w:p><w:r><w:br w:type="page"/></w:r></w:p>\n```'


def _typst_picture(key: str, alt: str, size: str, svg: str = "", config: dict[str, Any] | None = None,
                   labels: set[str] | None = None) -> str:
    """The printed card as raw Typst: a Markdown image would be a figure, which the book prints at
    85 % of its width (``handbook-print-scale``); the card takes the full text width, or the page
    height when it is taller. The path is from the project root, where Quarto writes the book.

    A picture carries no links, so each link of the drawing (a decision's section, another book)
    is laid over it as a link box of the same place and size (owner request 2027-01-02). A link to
    a section of this book needs its heading's label in ``labels``, or Typst would stop."""

    measure = size.split("=", 1)[1].strip('"')
    argument = "width: 100%" if measure.endswith("%") else f"height: {measure}"
    text = alt.replace("\\", "\\\\").replace('"', '\\"')
    printed, boxes = _typst_links(svg, measure, config, labels or set()) if svg and config else (0.0, [])
    if boxes:  # the links are placed in points, so the picture is too
        argument = f"width: {printed:.1f}pt"
    image = f'image("{CARDS_DIRECTORY}/{key}.svg", {argument}, alt: "{text}")'
    if not boxes:
        return f"#align(center, {image})"
    return f"#align(center, box({{\n  {image}\n" + "".join(f"  {b}\n" for b in boxes) + "}))"


def _typst_links(svg: str, measure: str, config: dict[str, Any], labels: set[str]) -> tuple[float, list[str]]:
    from xml.etree import ElementTree as ET

    from diagramforge.card import text_width

    from .page_geometry import text_width_inches

    root = ET.fromstring(svg)
    width, height = float(root.get("width")), float(root.get("height"))
    printed = text_width_inches(config) * 72 if measure.endswith("%") else float(measure[:-2]) * 72 * width / height
    scale = printed / width
    ns = "{http://www.w3.org/2000/svg}"
    weights = {"600": "semibold", "700": "bold", "bold": "bold"}
    out = []
    for anchor in root.iter(ns + "a"):
        href = anchor.get("href") or anchor.get("{http://www.w3.org/1999/xlink}href") or ""
        if href.startswith(("http://", "https://")):
            destination = '"' + href.replace("\\", "\\\\").replace('"', '\\"') + '"'
        elif "#" in href and href.split("#", 1)[1] in labels:
            destination = f'label("{href.split("#", 1)[1]}")'
        else:
            continue
        boxes = []
        for node in anchor.iter():
            tag = node.tag.replace(ns, "")
            if tag == "rect":
                x, y = float(node.get("x", 0)), float(node.get("y", 0))
                boxes.append((x, y, x + float(node.get("width", 0)), y + float(node.get("height", 0))))
            elif tag == "text" and (node.text or "").strip():
                size = float(node.get("font-size", 10))
                run = text_width(node.text, size, weights.get(node.get("font-weight", ""), "regular"))
                x, y = float(node.get("x", 0)), float(node.get("y", 0))
                x -= {"middle": run / 2, "end": run}.get(node.get("text-anchor", "start"), 0)
                boxes.append((x, y - size * 0.8, x + run, y + size * 0.25))
        if not boxes:
            continue
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
        out.append(f"place(top + left, dx: {x0 * scale:.1f}pt, dy: {y0 * scale:.1f}pt, link({destination}, "
                   f"box(width: {(x1 - x0) * scale:.1f}pt, height: {(y1 - y0) * scale:.1f}pt)))")
    return printed, out


PORTRAIT_WIDTH, MAX_PRINT_WIDTH = 640, 1000
SHEET_SHARE = 0.92  # a sheet fills its page: only the card's heading sits above it
WORD_DENSITY = 0.9  # Word's sheet is at most this share of the drawing's height (LibreOffice, 48 cards)
SHEET_MAX_WIDTH = 700  # a sheet's text is printed at no less than 640/700 of its size



SHEET_CUTS = (
    ("links", lambda p: dict(p, entries=[e for e in p["entries"] if "note" not in e])),
    ("checklist", lambda p: dict(p, items=p["items"][:7])),
    ("results", lambda p: dict(p, entries=p["entries"][:3])),
    ("pitfalls", lambda p: dict(p, entries=[{"title": e["title"]} for e in p["entries"]])),
    ("checklist", lambda p: dict(p, items=p["items"][:5])),
    ("results", lambda p: None),
    ("takeaways", lambda p: None),
)


def _cut(card: dict[str, Any], kind: str, change) -> dict[str, Any]:
    changed = [change(p) if p["kind"] == kind else p for p in card["panels"]]
    return dict(card, panels=[p for p in changed if p and (p.get("entries") or p.get("items") or p.get("text") or p.get("rows"))])


def fit_sheet(card: dict[str, Any], box: tuple[float, float], id_prefix: str) -> tuple[Any, str]:
    """The sheet that fits ``box`` (points). The whole sheet is tried first, printed down to
    640/``SHEET_MAX_WIDTH`` of its size; then, in the order of ``SHEET_CUTS``, the links keep only
    the standards, the checklist its first seven items, the measures three, the pitfalls only their
    names, the checklist five items, and the measures and the review takeaways go. A cut that does
    not make the page shorter (it shortens the lower of two half panels) is not made."""

    from diagramforge.card import render_card_svg, validate_card_data

    def draw(version: dict[str, Any], width: int) -> tuple[Any, str]:
        model = validate_card_data(dict(version, width=width) if width != PORTRAIT_WIDTH else version)
        return model, render_card_svg(model, "light", id_prefix=id_prefix, background=False)

    def height(svg: str) -> float:
        return float(re.search(r'height="([\d.]+)"', svg).group(1))

    def fits(version: dict[str, Any]) -> tuple[Any, str] | None:
        for width in range(PORTRAIT_WIDTH, SHEET_MAX_WIDTH + 1, 10):
            model, svg = draw(version, width)
            if not _too_tall(svg, box):
                return model, svg
        return None

    version = card
    found = fits(version)
    for cut in SHEET_CUTS:
        if found:
            break
        shorter = _cut(version, *cut)
        if shorter == version or height(draw(shorter, PORTRAIT_WIDTH)[1]) >= height(draw(version, PORTRAIT_WIDTH)[1]) - 1:
            continue
        version = shorter
        found = fits(version)
    if not found:
        return draw(version, SHEET_MAX_WIDTH)
    # Room left under a cut: give back what fits, the most useful first (the review takeaways,
    # the measures, the pitfalls' fixes, the checklist), in part when not whole.
    original = {p["kind"]: p for p in card["panels"]}
    for kind, field in (("takeaways", "items"), ("results", "entries"), ("pitfalls", "entries"), ("checklist", "items")):
        full = original.get(kind)
        if not full:
            continue
        current = next((p for p in version["panels"] if p["kind"] == kind), None)
        have = len(current[field]) if current else 0
        if kind == "pitfalls":
            # the fixes come back from the first pitfall on, as many as fit
            if current == full or not current:
                continue
            options = [dict(full, entries=full["entries"][:k] + current["entries"][k:])
                       for k in range(len(full["entries"]), 0, -1)]
        else:
            options = [dict(full, **{field: full[field][:k]}) for k in range(len(full[field]), max(have, 1), -1)]
        for option in options:
            if kind != "pitfalls" and len(option[field]) <= have:
                break
            order = [p["kind"] for p in card["panels"]]
            panels = [p for p in version["panels"] if p["kind"] != kind] + [option]
            panels.sort(key=lambda p: order.index(p["kind"]))
            trial = dict(version, panels=panels)
            better = fits(trial)
            if better:
                version, found = trial, better
                break
    return found


def _too_tall(svg: str, box: tuple[float, float]) -> bool:
    """Whether the card, at the width of ``box`` (points), would be taller than its height."""

    width, height = (float(v) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups())
    return height / width * box[0] > box[1]


def _print_size(svg: str, config: dict[str, Any], share: float = 0.86) -> str:
    """The card's size on the printed page: the text width, or less when it would be taller than
    the page, so that it always fits on one page (neither Typst nor Word splits a picture)."""

    from .page_geometry import text_height_inches, text_width_inches

    width, height = (float(v) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups())
    text_w, text_h = text_width_inches(config), text_height_inches(config) * share
    if height / width * text_w <= text_h:
        return 'width="100%"'
    return f'height="{text_h:.2f}in"'


def write_png(quarto: str, svg: Path, target: Path, font_dir: Path | None, ppi: int = PNG_DPI) -> None:
    """A PNG of the card through Quarto's own Typst, so it needs no other renderer."""

    import subprocess

    width, height = (float(v) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"',
                                                 svg.read_text(encoding="utf-8")).groups())
    source = svg.with_suffix(".typ")
    source.write_text(f'#set page(width: {width}pt, height: {height}pt, margin: 0pt)\n'
                      f'#image("{svg.name}", width: 100%)\n', encoding="utf-8")
    command = [quarto, "typst", "compile", str(source), str(target), "--ppi", str(ppi)]
    if font_dir is not None:
        command += ["--font-path", str(font_dir)]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    source.unlink()
    if result.returncode != 0:
        raise BuildError(f"reference cards: cannot draw {target.name}: {result.stderr.strip()}")


def stage_cards(workspace: Path, entries: list[str], study: dict[str, Any] | None, *, edition: str,
                quarto: str, config: dict[str, Any], sources: dict[str, str],
                font_dir: Path | None = None, before: str | None = None) -> int:
    """Build step: write the cards and gather them on one page of their own; return how many.

    The cards quote ``sources``, the pages as written. They no longer interrupt the Introduction
    and the chapters (owner request 2026-12-24): the page ``CARDS_PAGE`` holds the book card and
    every chapter card, one per printed page, and joins ``entries`` before ``before`` (the
    references) or at the end.
    """

    if study is None:
        return 0
    try:
        wanted = read_config(workspace)
    except CardError as exc:
        raise BuildError(str(exc)) from exc
    if not wanted:
        return 0
    by_file = {c["file"]: c["number"] for c in study.get("chapters", [])}
    intro_entry = next((e for e in entries if e not in by_file and e in sources and re.search(
        r"^##\s+Objectives\b", sources[e], re.MULTILINE)), None)
    # Links in a card resolve from the card's own file, in the web folder.
    pages = {n: posixpath.relpath(_page(f), WEB_DIRECTORY) for f, n in by_file.items() if f in entries}
    try:
        cards = build_cards(workspace, study, edition=edition, chapter_pages=pages, sources=sources,
                            intro=(intro_entry, sources[intro_entry]) if intro_entry else None)
    except CardError as exc:
        raise BuildError(f"reference cards: {exc}") from exc
    from diagramforge.card import describe, render_card_svg, validate_card_data

    from .cards_docx import card_openxml
    from .page_geometry import text_height_inches, text_width_inches

    word_box = (text_width_inches(config) * 72, text_height_inches(config) * PAGE_SHARE * 72)
    titles = {f"ch{c['number']}": c.get("title", "") for c in study.get("chapters", [])}
    page = workspace / CARDS_PAGE
    sections = [f"# {CARDS_TITLE} {{.unnumbered #sec-reference-cards}}\n"]
    from .learning import words as learning_words

    labels = learning_words(str(study.get("language", "en")))
    index = [("book", labels["cardsIndexBook"], "")] + [
        (key, key[2:], titles.get(key, "")) for key, _ in sorted(cards.items(), key=lambda item: item[0] != "book")
        if key != "book"]
    sections.append(cards_index_html(index, labels) + "\n")

    folder = workspace / CARDS_DIRECTORY
    web = workspace / WEB_DIRECTORY
    # Headings a printed card may link to: Typst stops on a link to a label it lacks.
    section_labels = set(re.findall(r"\{#(sec-[\w-]+)", "\n".join(sources.values())))
    web.mkdir(parents=True, exist_ok=True)
    inserted = 0
    # The book card opens the page, then the chapters in order.
    ordered = sorted(cards.items(), key=lambda item: item[0] != "book")
    for key, both in ordered:
        # The picture holds the header, the main shape and the chips; the boxes would repeat the
        # chapter, so the book's card leaves them out.
        # A sheet (the book look) is the full page: its panels are the card.
        sheet = both["portrait"].get("look") == "book" and both["portrait"]["type"] == "reference-card"
        picture = both["portrait"] if sheet else dict(both["portrait"], panels=[])
        portrait = validate_card_data(picture)
        svg = render_card_svg(portrait, "light", id_prefix=f"{key}-print", background=False)
        box = (word_box[0], word_box[1] / PAGE_SHARE * SHEET_SHARE) if sheet else word_box
        if sheet:
            # The printed page may drop a block to fit (fit_sheet); the web page has room for all.
            portrait, svg = fit_sheet(picture, box, f"{key}-print")
        # A card too tall for the page at the text width (the book's process card) is laid out on a
        # wider page, so that it prints at the full text width like every chapter card.
        width = PORTRAIT_WIDTH
        while not sheet and _too_tall(svg, word_box) and width < MAX_PRINT_WIDTH:
            width += 20
            portrait = validate_card_data(dict(picture, width=width))
            svg = render_card_svg(portrait, "light", id_prefix=f"{key}-print", background=False)
        (folder / f"{key}.svg").write_text(svg, encoding="utf-8")
        write_png(quarto, folder / f"{key}.svg", folder / f"{key}.png", font_dir)
        size = _print_size(svg, config, SHEET_SHARE if sheet else PAGE_SHARE)
        relative = os.path.relpath(folder, page.parent).replace(os.sep, "/")
        alt = describe(portrait).replace('"', "'")
        write_video_card(key, both.get("video", both["landscape"]), web)
        # The Word drawing is large; it joins the document after Quarto (docx_post), so the
        # manuscript Quarto holds in memory for every format carries only a marker.
        # Word text laid out as the printed page (owner request 2027-01-02): paragraphs and tables,
        # only the small drawing as shapes. Word sets the same text tighter than the drawing, so a
        # sheet is fitted to a taller page and gives back more of what the PDF had to cut.
        words = fit_sheet(picture, (box[0], box[1] / WORD_DENSITY), f"{key}-word")[0] if sheet else portrait
        (folder / f"{key}{WORD_SUFFIX}").write_text(
            card_openxml(words.model_dump(mode="json", exclude_none=True), box[0]), encoding="utf-8")
        heading = "The Handbook at a Glance" if key == "book" else f"Chapter {key[2:]}: {titles.get(key, '')}".rstrip(": ")
        # The first card shares its page with the page title; each other card starts a page.
        breaks = "" if inserted == 0 else (f'::: {{.content-visible when-format="typst"}}\n{TYPST_BREAK}\n:::\n\n'
                                           f'::: {{.content-visible when-format="docx"}}\n{WORD_BREAK}\n:::\n\n')
        sections.append(
            breaks
            + f"## {heading} {{.unnumbered #sec-card-{key}}}\n\n"
            '::: {.content-visible when-format="html:js"}\n```{=html}\n'
            + _web_html(key, both, picture, os.path.relpath(web, page.parent).replace(os.sep, "/"), labels)
            + "\n```\n:::\n\n"
            + f'::: {{.content-visible when-format="typst"}}\n```{{=typst}}\n{_typst_picture(key, alt, size, svg, config, section_labels)}\n```\n:::\n\n'
            + f'::: {{.content-visible when-format="docx"}}\n```{{=openxml}}\n{word_mark(key)}\n```\n:::\n\n'
            + f'::: {{.content-visible when-format="epub"}}\n![]({relative}/{key}.png){{fig-alt="{alt}" width="100%"}}\n:::\n'
        )
        inserted += 1
    page.write_text("\n".join(sections), encoding="utf-8")
    entries.insert(entries.index(before) if before in entries else len(entries), CARDS_PAGE)
    return inserted


CARDS_WEB_CSS = (
    ".handbook-cards-index{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0.5rem 0 1.5rem;"
    "padding:0.75rem 0.9rem;border:1px solid var(--border);border-radius:var(--card-radius,12px);background:var(--surface)}"
    ".handbook-cards-index b{margin-right:4px;font-size:0.9rem;color:var(--muted)}"
    ".handbook-cards-index a{display:inline-flex;align-items:center;justify-content:center;min-width:2.1rem;"
    "padding:0.2rem 0.55rem;border:1px solid var(--border);border-radius:999px;background:var(--canvas);"
    "font-size:0.85rem;text-decoration:none!important}"
    ".handbook-cards-index a:hover{border-color:var(--accent)}"
    ".handbook-card{position:relative;padding-bottom:2.6rem}"
    ".handbook-card-full{position:absolute;bottom:0;right:0;z-index:2;display:inline-flex;gap:6px;align-items:center;"
    "padding:0.3rem 0.6rem;border:1px solid var(--border);border-radius:8px;background:var(--canvas);color:var(--text);"
    "font-size:0.8rem;cursor:pointer;opacity:0.85}"
    ".handbook-card-full:hover{opacity:1;border-color:var(--accent)}"
    ".handbook-card:fullscreen{margin:0;display:flex;align-items:center;justify-content:center;padding:2vh 2vw;"
    "background:var(--canvas,Canvas);overflow:auto}"
    ".handbook-card:fullscreen .handbook-card-full{position:fixed;top:12px;right:12px;bottom:auto;opacity:1}.handbook-card:fullscreen object{width:auto;max-width:100%;height:96vh;max-height:96vh}"
)
CARDS_WEB_SCRIPT = (
    "(function(){var nav=document.currentScript&&document.currentScript.previousElementSibling;if(!nav)return;"
    "var full=nav.dataset.full,exit=nav.dataset.exit;function add(){"
    "document.querySelectorAll('figure.handbook-card').forEach(function(f){if(!f.requestFullscreen)return;"
    "var b=document.createElement('button');b.type='button';b.className='handbook-card-full';"
    "b.innerHTML='<i class=\"bi bi-arrows-fullscreen\" aria-hidden=\"true\"></i><span></span>';"
    "var t=b.querySelector('span');function label(){var on=document.fullscreenElement===f;t.textContent=on?exit:full;"
    "b.setAttribute('aria-label',on?exit:full);}label();"
    "b.addEventListener('click',function(){if(document.fullscreenElement===f)document.exitFullscreen();else f.requestFullscreen();});"
    "document.addEventListener('fullscreenchange',label);f.appendChild(b);});}"
    "if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',add);else add();})();"
)


def cards_index_html(index: list[tuple[str, str, str]], labels: dict[str, str]) -> str:
    """The top of the web page: a link to every card, and a full-screen button on each card."""

    from html import escape

    links = "".join(f'<a href="#sec-card-{key}"' + (f' title="{escape(title)}"' if title else "")
                    + f'>{escape(text)}</a>' for key, text, title in index)
    return ('::: {.content-visible when-format="html:js"}\n```{=html}\n'
            f"<style>{CARDS_WEB_CSS}</style>"
            f'<nav class="handbook-cards-index" aria-label="{escape(labels["cardsIndex"])}" '
            f'data-full="{escape(labels["fullScreen"])}" data-exit="{escape(labels["exitFullScreen"])}">'
            f'<b>{escape(labels["cardsIndex"])}</b>{links}</nav>'
            f"<script>{CARDS_WEB_SCRIPT}</script>\n```\n:::\n")


def add_cards_nav(config: dict[str, Any], before: str | None = None) -> None:
    """The reference-cards page in the web book's sidebar, before the part or page that holds
    ``before`` (the references), or at the end."""

    chapters = config.setdefault("book", {}).setdefault("chapters", [])

    def holds(item: Any) -> bool:
        return item == before or (isinstance(item, dict) and before in (item.get("chapters") or []))

    position = next((i for i, item in enumerate(chapters) if before and holds(item)), len(chapters))
    chapters.insert(position, CARDS_PAGE)
