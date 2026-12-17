"""Study pages on the book's site and the study index (``HF-DEC-010``).

At each web build, every chapter with cards or questions in the study data
(``handbookforge.practice``) gets a page ``study/<chapter>.html`` with two DesignForge viewers
(``DF-DEC-007``): its flashcards and its quiz. Each card and question links back to its section.
The chapter's header gets a "Study this chapter" link to that page.

The site also gets ``study-index.json`` (``handbookforge.study-index/1``): every study product of
the edition, chapter by chapter, with the section anchors it uses. Products the book site does not
build itself (a deck, a mind map, a report or an infographic published elsewhere) are listed in the
book's optional ``study.yaml``; they appear in the index and on the study pages. ``study_index_problems``
reports a product that cites an anchor the edition no longer has, or that was made from another
edition, so a product never silently drifts from the book.
"""

from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path
from typing import Any

import yaml

INDEX_SCHEMA = "handbookforge.study-index/1"
INDEX_FILE = "study-index.json"
STUDY_DIR = "study"
PRODUCT_KINDS = ("cards", "quiz", "deck", "mindmap", "report", "infographic")
LABELS = {
    "en": {"cards": "Flashcards", "quiz": "Quiz", "deck": "Presentation", "mindmap": "Mind map",
           "report": "Report", "infographic": "Infographic", "study": "Study this chapter",
           "back": "Back to the chapter", "more": "More to study", "kinds": {
               "terms": "Term", "pitfalls": "Pitfall", "decisions": "Decision"}},
    "es": {"cards": "Tarjetas", "quiz": "Cuestionario", "deck": "Presentación", "mindmap": "Mapa mental",
           "report": "Informe", "infographic": "Infografía", "study": "Estudiar este capítulo",
           "back": "Volver al capítulo", "more": "Más para estudiar", "kinds": {
               "terms": "Término", "pitfalls": "Error común", "decisions": "Decisión"}},
}


class StudySiteError(ValueError):
    """``study.yaml`` is not valid."""


def _labels(language: str) -> dict[str, Any]:
    return LABELS["es"] if str(language or "").lower().startswith("es") else LABELS["en"]


def chapter_page(chapter: dict[str, Any]) -> str:
    """The site path of a chapter: ``manuscript/chapters/ch06-x.qmd`` -> ``chapters/ch06-x.html``."""

    page = str(chapter.get("file", ""))
    page = page.split("/", 1)[1] if page.startswith("manuscript/") else page
    return page[:-4] + ".html" if page.endswith(".qmd") else page


def study_page(chapter: dict[str, Any]) -> str:
    return f"{STUDY_DIR}/{Path(chapter_page(chapter)).stem}.html"


def _section_href(chapter: dict[str, Any], where: dict[str, Any] | None) -> str:
    """The section's address relative to the study page."""

    page = os.path.relpath(chapter_page(chapter), STUDY_DIR).replace(os.sep, "/")
    anchor = (where or {}).get("id") or chapter.get("id")
    return f"{page}#{anchor}" if anchor else page


def _source(chapter: dict[str, Any], where: dict[str, Any] | None) -> dict[str, str]:
    out = {"link": _section_href(chapter, where)}
    if where and where.get("section"):
        out["cite"] = str(where["section"])
    return out


def chapter_manifests(data: dict[str, Any], chapter: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The viewer manifests (``cards``, ``quiz``) of one chapter; a mode without items is left out."""

    language = str(data.get("language", "en"))
    words = _labels(language)
    title = f"{chapter.get('number')}. {chapter.get('title', '')}"
    base = {"schema": "designforge.viewer/1", "language": language.split("_")[0]}
    out: dict[str, dict[str, Any]] = {}
    cards = [
        {"kind": words["kinds"].get(card["kind"], card["kind"]), "front": card["front"], "back": card["back"],
         **_source(chapter, card.get("where"))}
        for card in chapter.get("cards", [])
    ]
    if cards:
        out["cards"] = {**base, "mode": "cards", "title": f"{words['cards']}: {title}", "items": cards}
    questions = []
    for question in chapter.get("questions", []):
        item = {"kind": words["kinds"].get(question["kind"], question["kind"]), "question": question["question"],
                "options": question["options"], "answer": question["answer"], **_source(chapter, question.get("where"))}
        for key in ("context", "explanation"):
            if question.get(key):
                item[key] = question[key]
        questions.append(item)
    if questions:
        out["quiz"] = {**base, "mode": "quiz", "title": f"{words['quiz']}: {title}", "items": questions}
    return out


def read_products(root: Path) -> list[dict[str, Any]]:
    """The study products the book lists in ``study.yaml`` (none when the file is absent)."""

    path = root / "study.yaml"
    if not path.is_file():
        return []
    document = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    products = document.get("products") or []
    if not isinstance(products, list):
        raise StudySiteError(f"{path}: `products` must be a list")
    out = []
    for index, product in enumerate(products):
        if not isinstance(product, dict):
            raise StudySiteError(f"{path}: product {index + 1} is not a mapping")
        kind, title, url = product.get("kind"), product.get("title"), product.get("url")
        if kind not in PRODUCT_KINDS:
            raise StudySiteError(f"{path}: product {index + 1} has kind {kind!r}; use {', '.join(PRODUCT_KINDS)}")
        if not title or not isinstance(url, str) or not url.startswith("https://"):
            raise StudySiteError(f"{path}: product {index + 1} needs a title and an https url")
        entry = {"kind": kind, "title": str(title), "url": url,
                 "chapters": [int(n) for n in product.get("chapters") or []],
                 "anchors": [str(a) for a in product.get("anchors") or []]}
        if product.get("edition"):
            entry["edition"] = str(product["edition"])
        out.append(entry)
    return out


def read_study(root: Path) -> dict[str, Any] | None:
    """The book's study data for the web build, or None when the book cannot give any."""

    from .study import StudyError, study_data

    try:
        return study_data(root)
    except StudyError:
        return None


def _anchors(chapter: dict[str, Any], items: list[dict[str, Any]]) -> list[str]:
    found = [chapter.get("id")] + [(item.get("where") or {}).get("id") for item in items]
    return [anchor for anchor in dict.fromkeys(found) if anchor]


def study_index(data: dict[str, Any], products: list[dict[str, Any]]) -> dict[str, Any]:
    """Every study product of the edition, with the chapters and anchors each one uses."""

    book = data.get("book") or {}
    entries: list[dict[str, Any]] = []
    for chapter in data.get("chapters", []):
        page = study_page(chapter)
        for kind, key in (("cards", "cards"), ("quiz", "questions")):
            items = chapter.get(key) or []
            if items:
                entries.append({"kind": kind, "chapters": [chapter.get("number")],
                                "url": f"{page}#{kind}", "anchors": _anchors(chapter, items),
                                "count": len(items)})
    for product in products:
        entries.append(dict(product))
    index: dict[str, Any] = {"schema": INDEX_SCHEMA, "book": {k: book[k] for k in ("id", "title", "slug") if k in book},
                             "products": entries}
    if book.get("edition"):
        index["edition"] = book["edition"]
    return index


def study_index_problems(index: dict[str, Any], data: dict[str, Any]) -> list[str]:
    """Products that cite an anchor or chapter the edition lacks, or come from another edition."""

    anchors: set[str] = set()
    numbers = set()
    for chapter in data.get("chapters", []):
        numbers.add(chapter.get("number"))
        if chapter.get("id"):
            anchors.add(chapter["id"])
        anchors.update(section["id"] for section in chapter.get("sections", []) if section.get("id"))
    edition = (data.get("book") or {}).get("edition")
    problems = []
    for product in index.get("products", []):
        name = product.get("title") or product.get("url")
        missing = [a for a in product.get("anchors", []) if a not in anchors]
        if missing:
            problems.append(f"{product['kind']} {name}: anchors not in this edition: {', '.join(missing)}")
        unknown = [str(n) for n in product.get("chapters", []) if n not in numbers]
        if unknown:
            problems.append(f"{product['kind']} {name}: chapters not in this edition: {', '.join(unknown)}")
        if edition and product.get("edition") and product["edition"] != edition:
            problems.append(f"{product['kind']} {name}: made from edition {product['edition']}, the book is {edition}")
    return problems


def _page(data: dict[str, Any], chapter: dict[str, Any], manifests: dict[str, dict[str, Any]],
          products: list[dict[str, Any]]) -> str:
    from designforge import viewer

    language = str(data.get("language", "en"))
    words = _labels(language)
    title = f"{chapter.get('number')}. {chapter.get('title', '')}"
    book = (data.get("book") or {}).get("title", "")
    back = escape(os.path.relpath(chapter_page(chapter), STUDY_DIR).replace(os.sep, "/"))
    parts = [
        "<!doctype html>",
        f'<html lang="{escape(language.split("_")[0])}">',
        '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{escape(words['study'])}: {escape(title)} | {escape(book)}</title>",
        '<link rel="stylesheet" href="assets/viewer.css"><script src="assets/viewer.js" defer></script>',
        "</head><body>",
        '<main class="site-viewer-page">',
        f'<p><a href="{back}">&larr; {escape(words["back"])}</a></p>',
        f"<h1>{escape(words['study'])}: {escape(title)}</h1>",
    ]
    for mode, hash_name in (("cards", "card"), ("quiz", "question")):
        if mode in manifests:
            parts.append(f'<h2 id="{mode}">{escape(words[mode])}</h2>')
            parts.append(viewer.viewer_markup(manifests[mode], hash_name=hash_name))
    extra = [p for p in products if chapter.get("number") in p.get("chapters", []) or not p.get("chapters")]
    if extra:
        parts.append(f'<h2 id="more">{escape(words["more"])}</h2><ul>')
        for product in extra:
            parts.append(f'<li><a href="{escape(product["url"])}">{escape(words[product["kind"]])}: '
                         f"{escape(product['title'])}</a></li>")
        parts.append("</ul>")
    parts.append("</main></body></html>\n")
    return "\n".join(parts)


def _write_assets(out: Path) -> None:
    from designforge import design, viewer
    from designforge.themes import load_theme, use_theme

    assets = out / STUDY_DIR / "assets"
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    with use_theme(load_theme().id):
        for name, blob in {**design.font_assets(), **design.font_licenses()}.items():
            target = assets / "fonts" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)
        (assets / "viewer.css").write_text(
            viewer.page_css() + "\n.site-viewer-page h2{margin:2.2rem 0 0.8rem}"
            "\n.site-viewer-page a{color:var(--accent)}\n", encoding="utf-8")
    (assets / "viewer.js").write_text(viewer.viewer_js(), encoding="utf-8")


def _study_link(html: str, href: str, label: str) -> str:
    """The chapter header's metadata line gains a link to the chapter's study page."""

    marker = '<p class="handbook-chapter-meta">'
    at = html.find(marker)
    if at < 0 or "handbook-meta-item--study" in html:
        return html
    end = html.find("</p>", at)
    link = (f'<a class="handbook-meta-item handbook-meta-item--study" href="{escape(href)}">'
            '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
            '<rect x="3" y="5" width="14" height="10" rx="2"/><path d="M7 19h14V9"/></svg>'
            f"{escape(label)}</a>")
    return html[:end] + link + html[end:]


def write_study_site(output: Path, data: dict[str, Any], products: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Write the study pages and ``study-index.json`` into the rendered site at ``output``.

    Returns the index. Chapters without cards or questions get no page and no header link.
    """

    products = products or []
    words = _labels(str(data.get("language", "en")))
    written = False
    for chapter in data.get("chapters", []):
        manifests = chapter_manifests(data, chapter)
        if not manifests:
            continue
        if not written:
            _write_assets(output)
            written = True
        page = output / study_page(chapter)
        page.write_text(_page(data, chapter, manifests, products), encoding="utf-8")
        html_path = output / chapter_page(chapter)
        if html_path.is_file():
            href = os.path.relpath(study_page(chapter), Path(chapter_page(chapter)).parent).replace(os.sep, "/")
            html = html_path.read_text(encoding="utf-8")
            changed = _study_link(html, href, words["study"])
            if changed != html:
                html_path.write_text(changed, encoding="utf-8")
    index = study_index(data, products)
    (output / INDEX_FILE).write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return index
