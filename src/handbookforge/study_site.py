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
from html.parser import HTMLParser
from urllib.parse import urlsplit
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
           "back": "Back to the chapter", "more": "More to study", "sections": "Sections of this chapter",
           "chapters": "Related chapters", "books": "In other books", "cases": "Worked cases",
           "products": "Study material", "refs": "references", "ref": "reference", "map": "Mind map",
           "mapHint": "Point at a node to read its summary; select it again to open the section.",
           "readSection": "Read the section", "noteRefs": "References", "tags": {"sections": "Section", "subsections": "Subsection",
                                                 "chapters": "Chapter", "books": "Other book", "cases": "Case"},
           "decisions": "Decisions this chapter frames",
           "models": {"road": "The road", "cycle": "The cycle", "compare": "The choice",
                      "timeline": "The timeline", "levels": "The levels"},
           "kinds": {
               "terms": "Term", "pitfalls": "Pitfall", "decisions": "Decision"}},
    "es": {"cards": "Tarjetas", "quiz": "Cuestionario", "deck": "Presentación", "mindmap": "Mapa mental",
           "report": "Informe", "infographic": "Infografía", "study": "Estudiar este capítulo",
           "back": "Volver al capítulo", "more": "Más para estudiar", "sections": "Secciones del capítulo",
           "chapters": "Capítulos relacionados", "books": "En otros libros", "cases": "Casos desarrollados",
           "products": "Material de estudio", "refs": "referencias", "ref": "referencia", "map": "Mapa mental",
           "mapHint": "Señala un nodo para leer su resumen; vuelve a pulsarlo para abrir la sección.",
           "readSection": "Leer la sección", "noteRefs": "Referencias", "tags": {"sections": "Sección", "subsections": "Subsección",
                                                  "chapters": "Capítulo", "books": "Otro libro", "cases": "Caso"},
           "decisions": "Decisiones que plantea el capítulo",
           "models": {"road": "El camino", "cycle": "El ciclo", "compare": "La elección",
                      "timeline": "La línea de tiempo", "levels": "Los niveles"},
           "kinds": {
               "terms": "Término", "pitfalls": "Error común", "decisions": "Decisión"}},
}


class StudySiteError(ValueError):
    """``study.yaml`` is not valid."""


def _labels(language: str) -> dict[str, Any]:
    return LABELS["es"] if str(language or "").lower().startswith("es") else LABELS["en"]


def chapter_page(chapter: dict[str, Any]) -> str:
    """The site path of a chapter: Quarto keeps the source path, so ``manuscript/chapters/ch06-x.qmd``
    is published as ``manuscript/chapters/ch06-x.html``."""

    page = str(chapter.get("file", ""))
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
    if data.get("learning"):
        # A book with learning inside it (HF-DEC-018) keeps each reader's progress in the browser.
        from .learning import chapter_key, store_name
        for mode, manifest in out.items():
            manifest["store"] = store_name(data, chapter_key(chapter), mode)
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


class _Links(HTMLParser):
    """The links of a rendered chapter's main content, with their text and whether they sit in a
    "Developed as a case" line."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0  # >0 inside #quarto-document-content
        self.links: list[dict[str, Any]] = []
        self._open: dict[str, Any] | None = None
        self._para: list[str] = []
        self._in_para = False
        self._sections: list[str | None] = []  # ids of the <section> elements around the cursor
        self._ems: list[str] = []  # the emphasised phrases of the current paragraph so far
        self._em: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if self.depth:
            self.depth += 1 if tag not in VOID else 0
        elif values.get("id") == "quarto-document-content":
            self.depth = 1
            return
        if not self.depth:
            return
        if tag == "section":
            self._sections.append(values.get("id"))
        if tag == "p":
            self._in_para, self._para, self._ems = True, [], []
        if tag == "em" and self._in_para:
            self._em = ""
        if tag == "a" and values.get("href"):
            self._open = {"href": values["href"], "text": "", "para": list(self._para) if self._in_para else [],
                          "sections": [sid for sid in self._sections if sid],
                          "book": next((e for e in reversed(self._ems) if _is_book_title(e)), "")}

    def handle_endtag(self, tag: str) -> None:
        if not self.depth:
            return
        if tag == "a" and self._open is not None:
            self._open["text"] = " ".join(self._open["text"].split())
            self._open["case"] = CASE_LINE in " ".join("".join(self._open["para"]).split())
            self.links.append(self._open)
            self._open = None
        if tag == "p":
            self._in_para = False
        if tag == "em" and self._em is not None:
            self._ems.append(" ".join(self._em.split()))
            self._em = None
        if tag == "section" and self._sections:
            self._sections.pop()
        self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self._open is not None:
            self._open["text"] += data
        if self._in_para:
            self._para.append(data)
        if self._em is not None:
            self._em += data


def _is_book_title(text: str) -> bool:
    """An emphasised phrase that names a handbook, as the books write a cross-book reference:
    "The *Software Architecture Handbook* explains ... in [Section 1.3](...)"."""

    return text.endswith("Handbook") or text.startswith("Manual ")


def _book_from_url(href: str) -> str:
    """The name of the handbook a reading-site address belongs to, when the text does not name it."""

    site = urlsplit(href).path.strip("/").split("/", 1)[0]
    words = site.removeprefix("handbook-").replace("-", " ").strip()
    return f"{words[:1].upper()}{words[1:]} handbook" if words else ""


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
CASE_LINE = "Developed as a case"
BOOK_SITES = ("github.io/handbook-",)


def related(output: Path, data: dict[str, Any], chapter: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """What a chapter's study page cross-links, read from the rendered chapter and the study data.

    ``sections``: the chapter's numbered sections; ``chapters``: other chapters of this book the
    chapter links to, with how often and the first section cited; ``books``: sections of the other
    handbooks it cites; ``cases``: the worked cases that develop its sections. ``by_section``: for
    each section anchor, the links cited inside that section (and its subsections), for the
    References block of a mind map or infographic node. All deterministic, in the order of first
    appearance.
    """

    own = chapter_page(chapter)
    sections = [{"title": f"{s.get('section')} {s.get('title', '')}".strip(),
                 "href": _section_href(chapter, s), "section": str(s.get("section"))}
                for s in chapter.get("sections", []) if s.get("level") == 2 and s.get("id")]
    result: dict[str, Any] = {"sections": sections, "chapters": [], "books": [], "cases": [], "by_section": {}}
    by_section: dict[str, list[dict[str, Any]]] = result["by_section"]

    def cite(link: dict[str, Any], entry: dict[str, Any]) -> None:
        for anchor in link.get("sections", []):
            listed = by_section.setdefault(anchor, [])
            if all(item["href"] != entry["href"] for item in listed):
                listed.append(entry)
    path = output / own
    if not path.is_file():
        return result
    parser = _Links()
    parser.feed(path.read_text(encoding="utf-8"))
    pages = {chapter_page(c): c for c in data.get("chapters", [])}
    seen: dict[str, dict[str, Any]] = {}
    external: set[str] = set()
    for link in parser.links:
        href = link["href"]
        parts = urlsplit(href)
        if parts.scheme in ("http", "https"):
            if not link["text"]:
                continue
            kind = "cases" if link["case"] else (
                "books" if any(site in parts.netloc + parts.path for site in BOOK_SITES) else "")
            if kind:
                cite(link, {"title": link["text"], "href": href, "kind": kind})
            if href in external:
                continue
            if link["case"]:
                external.add(href)
                result["cases"].append({"title": link["text"], "href": href})
            elif any(site in parts.netloc + parts.path for site in BOOK_SITES):
                external.add(href)
                result["books"].append({"title": link["text"], "href": href,
                                        "book": link.get("book") or _book_from_url(href)})
            continue
        if parts.scheme or not parts.path.endswith(".html"):
            continue
        target = os.path.normpath(os.path.join(os.path.dirname(own), parts.path)).replace(os.sep, "/")
        other = pages.get(target)
        if other is None or target == own:
            continue
        entry = seen.get(target)
        if entry is None:
            relative = os.path.relpath(target, STUDY_DIR).replace(os.sep, "/")
            entry = seen[target] = {
                "title": f"{other.get('number')}. {other.get('title', '')}",
                "href": f"{relative}#{parts.fragment}" if parts.fragment else relative,
                "count": 0,
            }
            result["chapters"].append(entry)
        entry["count"] += 1
        cite(link, {"title": entry["title"], "href": f"{os.path.relpath(target, STUDY_DIR).replace(os.sep, '/')}"
                    + (f"#{parts.fragment}" if parts.fragment else ""), "kind": "chapters"})
    return result


def node_references(chapter: dict[str, Any], links: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """For each section anchor of the chapter, what a node's References block lists: its
    subsections, then the chapters, books and cases cited inside it. Key ``""`` is the chapter
    node: its numbered sections."""

    refs: dict[str, list[dict[str, str]]] = {"": [{"title": s["title"], "href": s["href"], "kind": "sections"}
                                                   for s in links.get("sections", [])]}
    if chapter.get("id"):
        refs[str(chapter["id"])] = refs[""]
    numbered = chapter.get("sections", [])
    for section in numbered:
        anchor = section.get("id")
        if not anchor:
            continue
        prefix = f"{section.get('section')}."
        children = [{"title": f"{s.get('section')} {s.get('title', '')}".strip(), "href": _section_href(chapter, s),
                     "kind": "subsections"}
                    for s in numbered
                    if str(s.get("section", "")).startswith(prefix) and s.get("id") and s.get("id") != anchor
                    and s.get("level") == section.get("level", 0) + 1]
        items = children + [{key: value for key, value in item.items()}
                            for item in links.get("by_section", {}).get(anchor, [])]
        if items:
            refs[anchor] = items[:REFS_LIMIT]
    return refs


REFS_LIMIT = 10


NOTE_LIMIT = 600


def chapter_mindmap(source: str, chapter: dict[str, Any]) -> str | None:
    """The chapter's mind map as SVG, drawn by DiagramForge from its headings (no AI).

    Nodes link to their sections on the book site and carry the first sentence of each section
    as a note; the chapter node carries the chapter's Key Takeaway.
    """

    from diagramforge.layout import build_scene
    from diagramforge.mindmap import outline_to_mindmap
    from diagramforge.model import DiagramError
    from diagramforge.svg import scene_to_svg

    link_base = os.path.relpath(chapter_page(chapter), STUDY_DIR).replace(os.sep, "/")
    try:
        diagram = outline_to_mindmap(source, depth=2, link_base=link_base,
                                     alt=f"A mind map of chapter {chapter.get('number')}: {chapter.get('title', '')}.")
    except DiagramError:
        return None
    takeaway = " ".join(str(chapter.get("key_takeaway") or "").split())
    if takeaway:
        if len(takeaway) > NOTE_LIMIT:
            takeaway = takeaway[: NOTE_LIMIT - 1].rsplit(" ", 1)[0] + "…"
        nodes = [node.model_copy(update={"note": takeaway}) if node.parent is None else node for node in diagram.nodes]
        diagram = diagram.model_copy(update={"nodes": nodes})
    return scene_to_svg(build_scene(diagram, caption=False))


MAP_SCRIPT = """\
(function () {
  document.querySelectorAll(".handbook-study-map").forEach(function (map) {
    var panel = map.querySelector(".handbook-study-note");
    var title = panel.querySelector("strong"), text = panel.querySelector("p"), read = panel.querySelector("a.handbook-study-read");
    var box = panel.querySelector(".handbook-study-refs"), list = box ? box.querySelector("ul") : null;
    var data = map.querySelector("script.handbook-study-refs-data");
    var refs = data ? JSON.parse(data.textContent) : {};
    var kinds = data ? JSON.parse(data.getAttribute("data-kinds") || "{}") : {};
    var current = null;
    function anchorOf(href) {
      if (!href) return null;
      var at = href.indexOf("#");
      return at < 0 ? "" : href.slice(at + 1);
    }
    function fill(key) {
      if (!list) return;
      list.textContent = "";
      var items = key === null ? [] : (refs[key] || []);
      items.forEach(function (item) {
        var li = document.createElement("li"), a = document.createElement("a");
        a.href = item.href; a.textContent = item.title; li.appendChild(a);
        if (kinds[item.kind]) { var tag = document.createElement("span"); tag.textContent = kinds[item.kind]; li.appendChild(tag); }
        list.appendChild(li);
      });
      box.hidden = !items.length;
    }
    function show(node) {
      var label = Array.prototype.map.call(node.querySelectorAll("text"), function (t) { return t.textContent; }).join(" ");
      title.textContent = label;
      text.textContent = node.getAttribute("data-note") || "";
      text.hidden = !text.textContent;
      var href = node.getAttribute("href") || node.getAttribute("data-href");
      read.hidden = !href;
      if (href) read.setAttribute("href", href);
      fill(anchorOf(href));
      map.querySelectorAll(".diagram-node.is-current").forEach(function (n) { n.classList.remove("is-current"); });
      node.classList.add("is-current");
      current = node;
    }
    map.querySelectorAll(".diagram-node").forEach(function (node) {
      node.addEventListener("mouseenter", function () { show(node); });
      node.addEventListener("focus", function () { show(node); });
      node.addEventListener("click", function (event) {
        if (current !== node) { event.preventDefault(); show(node); return; }
        var to = node.getAttribute("data-href");
        if (to) window.location.href = to;
      });
      node.addEventListener("keydown", function (event) {
        var to = node.getAttribute("data-href");
        if (to && event.key === "Enter") window.location.href = to;
      });
    });
    var first = map.querySelector(".diagram-node");
    if (first) show(first);
  });
})();
"""


def _panel(words: dict[str, Any], refs: dict[str, list[dict[str, str]]]) -> str:
    kinds = words["tags"]
    data = json.dumps(refs, ensure_ascii=False).replace("</", "<\\/")
    return ('<aside class="handbook-study-note" aria-live="polite"><strong></strong><p></p>'
            f'<a class="handbook-study-read" href="#" hidden>{escape(words["readSection"])} &rarr;</a>'
            f'<div class="handbook-study-refs" hidden><h3>{escape(words["noteRefs"])}</h3><ul></ul></div></aside>'
            f'<script type="application/json" class="handbook-study-refs-data" '
            f'data-kinds="{escape(json.dumps(kinds, ensure_ascii=False))}">{data}</script>')


def _map_html(words: dict[str, Any], svg: str | None, refs: dict[str, list[dict[str, str]]] | None = None) -> str:
    if not svg:
        return ""
    return (f'<h2 id="map">{escape(words["map"])}</h2><p class="handbook-study-hint">{escape(words["mapHint"])}</p>'
            f'<div class="handbook-study-map"><figure>{svg}</figure>{_panel(words, refs or {})}</div>')


POSTER_SCRIPT = """\
(function () {
  document.querySelectorAll(".handbook-study-posters").forEach(function (box) {
    var tabs = box.querySelectorAll("[role=tab]");
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        tabs.forEach(function (t) {
          var on = t === tab;
          t.setAttribute("aria-selected", on ? "true" : "false");
          t.tabIndex = on ? 0 : -1;
          document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
        });
      });
      tab.addEventListener("keydown", function (event) {
        var list = Array.prototype.slice.call(tabs), i = list.indexOf(tab);
        var next = event.key === "ArrowRight" ? list[(i + 1) % list.length] : event.key === "ArrowLeft" ? list[(i - 1 + list.length) % list.length] : null;
        if (next) { next.click(); next.focus(); event.preventDefault(); }
      });
    });
  });
})();
"""


def _poster_html(words: dict[str, Any], data: dict[str, Any], chapter: dict[str, Any]) -> str:
    """The chapter's posters (``designforge.poster/1``), the default one shown, the others a tab away."""

    from designforge import poster

    from .poster import MODELS, poster_manifest

    posters = chapter.get("posters") or {}
    models = [m for m in MODELS if m in (posters.get("models") or {})]
    if not models:
        return ""
    default = posters.get("default") if posters.get("default") in models else models[0]
    ordered = [default] + [m for m in models if m != default]
    tabs, panels = [], []
    for model in ordered:
        manifest = poster_manifest(data, chapter, model, lambda where: _section_href(chapter, where))
        if manifest is None or poster.manifest_problems(manifest):
            continue
        on = model == default
        tabs.append(f'<button type="button" role="tab" id="poster-tab-{model}" aria-controls="poster-{model}" '
                    f'aria-selected="{"true" if on else "false"}" tabindex="{0 if on else -1}">'
                    f'{escape(words["models"][model])}</button>')
        panels.append(f'<div role="tabpanel" id="poster-{model}" aria-labelledby="poster-tab-{model}"'
                      f'{"" if on else " hidden"}>{poster.poster_markup(manifest)}</div>')
    if not panels:
        return ""
    tablist = (f'<div class="handbook-study-poster-tabs" role="tablist" aria-label="{escape(words["infographic"])}">'
               f'{"".join(tabs)}</div>') if len(tabs) > 1 else ""
    return (f'<h2 id="infographic">{escape(words["infographic"])}</h2>'
            f'<div class="handbook-study-posters">{tablist}{"".join(panels)}</div>'
            f"<script>{POSTER_SCRIPT}</script>")


def related_groups(words: dict[str, Any], links: dict[str, list[dict[str, Any]]],
                   products: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The related links as viewer groups (``designforge.viewer/1`` ``related``), in reading order."""

    groups = []
    if products:
        groups.append({"title": words["products"], "links": [
            {"title": p["title"], "href": p["url"], "meta": words[p["kind"]]} for p in products]})
    if links["sections"]:
        groups.append({"title": words["sections"], "links": [
            {"title": s["title"], "href": s["href"], **({"section": s["section"]} if s.get("section") else {})}
            for s in links["sections"]]})
    if links["chapters"]:
        groups.append({"title": words["chapters"], "links": [
            {"title": c["title"], "href": c["href"],
             "meta": f"{c['count']} {words['refs'] if c['count'] != 1 else words['ref']}"}
            for c in links["chapters"]]})
    if links["books"]:
        groups.append({"title": words["books"], "links": [
            {"title": item["title"], "href": item["href"], **({"book": item["book"]} if item.get("book") else {})}
            for item in links["books"]]})
    if links["cases"]:
        groups.append({"title": words["cases"], "links": [
            {"title": item["title"], "href": item["href"]} for item in links["cases"]]})
    return groups


def _related_html(words: dict[str, Any], groups: list[dict[str, Any]]) -> str:
    if not groups:
        return ""
    out = [f'<h2 id="more">{escape(words["more"])}</h2><div class="handbook-study-related">']
    for group in groups:
        out.append(f'<section class="handbook-study-group"><h3>{escape(group["title"])}</h3>')
        books = list(dict.fromkeys(link.get("book", "") for link in group["links"]))
        for book in books:
            # Links that name another handbook are listed under its name, in order of first citation.
            if book:
                out.append(f"<h4>{escape(book)}</h4>")
            out.append("<ul>")
            for link in (item for item in group["links"] if item.get("book", "") == book):
                meta = f'<span>{escape(link["meta"])}</span>' if link.get("meta") else ""
                out.append(f'<li><a href="{escape(link["href"])}">{escape(link["title"])}</a>{meta}</li>')
            out.append("</ul>")
        out.append("</section>")
    out.append("</div>")
    return "".join(out)


def _page(data: dict[str, Any], chapter: dict[str, Any], manifests: dict[str, dict[str, Any]],
          products: list[dict[str, Any]], links: dict[str, Any] | None = None,
          mindmap: str | None = None) -> str:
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
        f'<p class="handbook-study-back"><a href="{back}">&larr; {escape(words["back"])}</a></p>',
        f"<h1>{escape(words['study'])}: {escape(title)}</h1>",
    ]
    extra = [p for p in products if chapter.get("number") in p.get("chapters", []) or not p.get("chapters")]
    empty: dict[str, Any] = {"sections": [], "chapters": [], "books": [], "cases": [], "by_section": {}}
    groups = related_groups(words, links or empty, extra)
    previews = _previews(data, chapter, manifests, groups)
    for group in groups:
        for link in group["links"]:
            if link.get("section") not in previews:
                link.pop("section", None)
    for mode, hash_name in (("cards", "card"), ("quiz", "question")):
        if mode in manifests and groups:
            # The viewer's related links carry a title, an address and a note: a handbook's name is the note.
            viewer_groups = [{**g, "links": [{k: v for k, v in {**link, "meta": link.get("book") or link.get("meta")}.items()
                                              if k != "book" and v} for link in g["links"]]} for g in groups]
            manifests[mode] = {**manifests[mode], "related": viewer_groups}
        if mode in manifests and previews:
            manifests[mode] = {**manifests[mode], "book": _book(data), "sections": previews}
        if mode in manifests:
            parts.append(f'<h2 id="{mode}">{escape(words[mode])}</h2>')
            parts.append(viewer.viewer_markup(manifests[mode], hash_name=hash_name))
    refs = node_references(chapter, links or empty)
    parts.append(_map_html(words, mindmap, refs))
    if mindmap:
        parts.append(f"<script>{MAP_SCRIPT}</script>")
    tour = None
    if data.get("learning"):
        # Learning inside the book (HF-DEC-018): a guided tour replaces the posters, which repeat
        # what the chapter's reference card already condenses on one page.
        from .learning import chapter_tour, words as learning_words
        tour = chapter_tour(data, chapter, lambda where: _section_href(chapter, where))
    if tour:
        parts.append(f'<h2 id="tour">{escape(learning_words(language)["tour"])}</h2>')
        parts.append(viewer.viewer_markup(tour, hash_name="step"))
    else:
        parts.append(_poster_html(words, data, chapter))
    parts.append(_related_html(words, groups))
    parts.append("</main></body></html>\n")
    return "\n".join(parts)


def _book(data: dict[str, Any]) -> dict[str, str]:
    book = data.get("book") or {}
    out = {"title": str(book.get("title") or "")}
    if book.get("edition"):
        out["edition"] = str(book["edition"])
    return out


def _previews(data: dict[str, Any], chapter: dict[str, Any], manifests: dict[str, dict[str, Any]],
              groups: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The section previews the page's viewers open: every section an item cites or a link names."""

    from .study import section_previews

    if not (data.get("book") or {}).get("title"):
        return {}
    keys = [str(item["cite"]) for m in manifests.values() for item in m.get("items", []) if item.get("cite")]
    keys += [str(link["section"]) for g in groups for link in g["links"] if link.get("section")]
    return section_previews(data, chapter, keys, lambda where: _section_href(chapter, where))


def _write_assets(out: Path) -> None:
    from designforge import design, poster, viewer
    from designforge.themes import load_theme, use_theme

    from .learning import PATH_CSS

    assets = out / STUDY_DIR / "assets"
    (assets / "fonts").mkdir(parents=True, exist_ok=True)
    with use_theme(load_theme().id):
        for name, blob in {**design.font_assets(), **design.font_licenses()}.items():
            target = assets / "fonts" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)
        (assets / "viewer.css").write_text(
            viewer.page_css() + "\n" + poster.poster_css() + "\n" + STUDY_CSS + "\n" + PATH_CSS, encoding="utf-8")
    (assets / "viewer.js").write_text(viewer.viewer_js(), encoding="utf-8")


# Links as on the book's site: accent colour, underlined only on hover.
STUDY_CSS = """\
.site-viewer-page h2{margin:2.2rem 0 0.8rem}
.site-viewer-page a{color:var(--accent);text-decoration:none}
.site-viewer-page a:hover{text-decoration:underline;text-underline-offset:0.2em}
.handbook-study-back{font-size:0.9rem;margin:0 0 0.6rem}
.handbook-study-related{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.handbook-study-group{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 18px}
.handbook-study-group h3{margin:0 0 0.5rem;font-size:0.8rem;letter-spacing:0.06em;text-transform:uppercase;color:var(--muted)}
.handbook-study-group ul{list-style:none;margin:0;padding:0}
.handbook-study-group li{display:flex;justify-content:space-between;gap:12px;padding:6px 0;border-top:1px solid var(--border);font-size:0.92rem;line-height:1.35}
.handbook-study-group li:first-child{border-top:0}
.handbook-study-group li span{color:var(--muted);font-size:0.8rem;white-space:nowrap}
.handbook-study-hint{color:var(--muted);font-size:0.9rem;margin:-0.4rem 0 0.8rem}
.handbook-study-map{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:16px;align-items:start}
.handbook-study-map figure{margin:0;background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px;overflow:auto}
.handbook-study-map svg{display:block;width:100%;height:auto}
.handbook-study-map .diagram-node{cursor:pointer}
.handbook-study-map .diagram-node.is-current rect,.handbook-study-map .diagram-node:focus rect{stroke-width:3px}
.handbook-study-note{position:sticky;top:16px;background:var(--surface);border:1px solid var(--border);border-left:4px solid var(--accent);border-radius:12px;padding:14px 16px;font-size:0.92rem;line-height:1.45}
.handbook-study-note strong{display:block;margin-bottom:0.4rem}
.handbook-study-note p{margin:0 0 0.6rem}
.handbook-study-note p[hidden]{display:none}
.handbook-study-refs{margin-top:0.8rem;padding-top:0.7rem;border-top:1px solid var(--border)}
.handbook-study-refs h3{margin:0 0 0.4rem;font-size:0.72rem;letter-spacing:0.06em;text-transform:uppercase;color:var(--muted)}
.handbook-study-refs ul{list-style:none;margin:0;padding:0}
.handbook-study-refs li{display:flex;justify-content:space-between;gap:10px;padding:4px 0;font-size:0.86rem;line-height:1.35}
.handbook-study-refs li span{color:var(--muted);font-size:0.72rem;white-space:nowrap}
.handbook-study-poster-tabs{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 14px}
.handbook-study-poster-tabs button{min-height:2.25rem;padding:0.3rem 0.9rem;border:1px solid var(--border);border-radius:999px;background:var(--surface);color:var(--text);font:600 0.85rem var(--font-sans);cursor:pointer}
.handbook-study-poster-tabs button[aria-selected=true]{background:var(--accent-solid);border-color:var(--accent-solid);color:var(--on-solid)}
.handbook-study-poster-tabs button:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.handbook-study-posters .site-poster{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:clamp(14px,2.5vw,28px)}
.handbook-study-posters .site-poster a{color:inherit}
@media (max-width:860px){.handbook-study-map{grid-template-columns:1fr}.handbook-study-note{position:static}}
"""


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


def write_study_site(output: Path, data: dict[str, Any], products: list[dict[str, Any]] | None = None,
                     sources: Path | None = None) -> dict[str, Any]:
    """Write the study pages and ``study-index.json`` into the rendered site at ``output``.

    Returns the index. Chapters without cards or questions get no page and no header link.
    """

    products = products or []
    words = _labels(str(data.get("language", "en")))
    written = False
    rendered = (output / "index.html").is_file()
    for chapter in data.get("chapters", []):
        manifests = chapter_manifests(data, chapter)
        if not manifests:
            continue
        # A chapter the site does not publish under its own path (the root source shown as the
        # home page) has no page to link back to, so it gets no study page.
        if rendered and not (output / chapter_page(chapter)).is_file():
            continue
        if not written:
            _write_assets(output)
            written = True
        page = output / study_page(chapter)
        links = related(output, data, chapter)
        source = sources / str(chapter.get("file", "")) if sources else None
        mindmap = (chapter_mindmap(source.read_text(encoding="utf-8"), chapter)
                   if source is not None and source.is_file() else None)
        page.write_text(_page(data, chapter, manifests, products, links, mindmap), encoding="utf-8")
        html_path = output / chapter_page(chapter)
        if html_path.is_file():
            href = os.path.relpath(study_page(chapter), Path(chapter_page(chapter)).parent).replace(os.sep, "/")
            html = html_path.read_text(encoding="utf-8")
            changed = _study_link(html, href, words["study"])
            if changed != html:
                html_path.write_text(changed, encoding="utf-8")
    if data.get("learning"):
        from .learning import write_learning_site
        write_learning_site(output, data)
    index = study_index(data, products)
    (output / INDEX_FILE).write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return index
