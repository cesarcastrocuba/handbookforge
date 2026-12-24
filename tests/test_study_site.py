"""Study pages on the book site and study-index.json (HF-DEC-010)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.study_site import (  # noqa: E402
    StudySiteError,
    chapter_downloads,
    chapter_manifests,
    map_practice,
    node_references,
    read_products,
    related,
    study_index,
    study_index_problems,
    quiz_csv,
    tour_markdown,
    write_study_site,
)

WHERE = {"section": "1.1", "title": "Alpha", "id": "sec-alpha"}
DATA = {
    "schema": "handbookforge.study/1",
    "book": {"id": "sample", "title": "Sample Handbook", "edition": "1.2.0"},
    "language": "en",
    "chapters": [
        {"number": 1, "title": "Basics", "id": "sec-basics", "file": "manuscript/chapters/ch01-basics.qmd",
         "sections": [{"section": "1.1", "title": "Alpha", "id": "sec-alpha", "level": 2}],
         "cards": [{"kind": "terms", "front": "Alpha", "back": "The first thing.", "where": WHERE}],
         "questions": [{"kind": "pitfalls", "context": "1.1 Alpha", "question": "Which practice?",
                        "options": ["Run tests", "Skip tests"], "answer": 0, "explanation": "Run them.",
                        "where": WHERE}]},
        {"number": 2, "title": "Empty", "id": "sec-empty", "file": "manuscript/chapters/ch02-empty.qmd",
         "sections": [], "cards": [], "questions": []},
    ],
}
PRODUCTS = """products:
  - kind: deck
    title: Basics deck
    url: https://example.org/deck/
    chapters: [1]
    anchors: [sec-alpha]
    edition: "1.2.0"
"""


class StudySiteTest(unittest.TestCase):
    def test_manifests_link_back_to_the_section(self) -> None:
        manifests = chapter_manifests(DATA, DATA["chapters"][0])
        card = manifests["cards"]["items"][0]
        self.assertEqual(card["link"], "../manuscript/chapters/ch01-basics.html#sec-alpha")
        self.assertEqual(card["cite"], "1.1")
        question = manifests["quiz"]["items"][0]
        self.assertEqual((question["context"], question["explanation"]), ("1.1 Alpha", "Run them."))
        self.assertEqual(chapter_manifests(DATA, DATA["chapters"][1]), {})

    def test_index_lists_every_product_and_checks_anchors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "study.yaml").write_text(PRODUCTS, encoding="utf-8")
            products = read_products(Path(tmp))
        index = study_index(DATA, products)
        self.assertEqual([p["kind"] for p in index["products"]], ["cards", "quiz", "deck"])
        self.assertEqual(index["products"][0]["anchors"], ["sec-basics", "sec-alpha"])
        self.assertEqual(study_index_problems(index, DATA), [])
        stale = dict(products[0], anchors=["sec-gone"], edition="1.0.0")
        problems = study_index_problems(study_index(DATA, [stale]), DATA)
        self.assertEqual(len(problems), 2)

    def test_products_need_a_known_kind_and_https(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "study.yaml").write_text("products:\n  - kind: video\n    title: X\n    url: https://e.org\n",
                                               encoding="utf-8")
            with self.assertRaises(StudySiteError):
                read_products(Path(tmp))
            Path(tmp, "study.yaml").write_text("products:\n  - kind: deck\n    title: X\n    url: http://e.org\n",
                                               encoding="utf-8")
            with self.assertRaises(StudySiteError):
                read_products(Path(tmp))

    def test_write_study_site_adds_pages_header_link_and_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "manuscript/chapters").mkdir(parents=True)
            (out / "manuscript/chapters/ch01-basics.html").write_text(
                '<p class="handbook-chapter-meta"><span>1 min read</span></p>', encoding="utf-8")
            write_study_site(out, DATA, [])
            page = (out / "study/ch01-basics.html").read_text(encoding="utf-8")
            self.assertIn('<h2 id="cards">Flashcards</h2>', page)
            self.assertIn('<h2 id="quiz">Quiz</h2>', page)
            self.assertTrue((out / "study/assets/viewer.js").is_file())
            self.assertFalse((out / "study/ch02-empty.html").exists())
            chapter = (out / "manuscript/chapters/ch01-basics.html").read_text(encoding="utf-8")
            self.assertIn('href="../../study/ch01-basics.html"', chapter)
            index = json.loads((out / "study-index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["schema"], "handbookforge.study-index/1")
            self.assertEqual(index["edition"], "1.2.0")

    def test_related_links_come_from_the_rendered_chapter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "manuscript/chapters").mkdir(parents=True)
            (out / "manuscript/chapters/ch01-basics.html").write_text(
                '<nav><a href="ch02-empty.html">nav link</a></nav>'
                '<main id="quarto-document-content"><p class="handbook-chapter-meta"></p>'
                '<p>See <a href="ch02-empty.html#sec-empty">Chapter 2</a> and again '
                '<a href="./ch02-empty.html">2</a>, and <a href="#sec-alpha">here</a>.</p>'
                '<p>Compare <a href="https://example.github.io/handbook-other/chapters/ch03.html#sec-x">'
                'Other Handbook, Section 3.1</a>.</p>'
                '<p><em>Developed as a case:</em> <a href="https://example.github.io/cases/one/">Case one</a>.</p>'
                '</main>', encoding="utf-8")
            links = related(out, DATA, DATA["chapters"][0])
            self.assertEqual(links["sections"], [{"title": "1.1 Alpha", "href": "../manuscript/chapters/ch01-basics.html#sec-alpha",
                                              "section": "1.1"}])
            self.assertEqual(links["chapters"], [{"title": "2. Empty", "href": "../manuscript/chapters/ch02-empty.html#sec-empty",
                                                  "count": 2}])
            self.assertEqual(links["books"][0]["title"], "Other Handbook, Section 3.1")
            self.assertEqual(links["cases"], [{"title": "Case one", "href": "https://example.github.io/cases/one/"}])
            # A node's References block: what is cited inside its section.
            self.assertEqual(links["by_section"], {})  # the fixture's links sit outside any <section>
            write_study_site(out, DATA, read_products_from(PRODUCTS, out))
            page = (out / "study/ch01-basics.html").read_text(encoding="utf-8")
            self.assertIn("Related chapters", page)
            self.assertIn('"related"', page)  # the viewers' References panel
            self.assertIn("Basics deck", page)

    def test_study_page_draws_the_chapter_mind_map(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out, src = Path(tmp) / "site", Path(tmp) / "src"
            (out / "manuscript/chapters").mkdir(parents=True)
            (src / "manuscript/chapters").mkdir(parents=True)
            (src / "manuscript/chapters/ch01-basics.qmd").write_text(
                "# Basics {#sec-basics}\n\n## 1.1 Alpha {#sec-alpha}\n\nAlpha comes first. More text.\n\n"
                "## 1.2 Beta {#sec-beta}\n\nBeta follows.\n", encoding="utf-8")
            data = json.loads(json.dumps(DATA))
            data["chapters"][0]["key_takeaway"] = "Start small; then grow."
            write_study_site(out, data, [], sources=src)
            page = (out / "study/ch01-basics.html").read_text(encoding="utf-8")
            self.assertIn('<h2 id="map">Mind map</h2>', page)
            self.assertIn('href="../manuscript/chapters/ch01-basics.html#sec-alpha"', page)
            self.assertIn('data-note="Alpha comes first."', page)
            self.assertIn('data-note="Start small; then grow."', page)
            # The map's own control bar: labels, icons and settings travel as JSON beside the map.
            raw = page.split('class="handbook-study-map-data">', 1)[1].split("</script>", 1)[0]
            config = json.loads(raw)
            self.assertEqual(config["labels"]["branch"], "Branch {n} / {total}")
            self.assertIn('viewBox="0 0 16 16"', config["icons"]["zoomIn"])
            self.assertEqual(config["practice"], {"1.1": {"cards": 1, "quiz": 1}})
            self.assertEqual(config["sections"], {"sec-alpha": "1.1"})  # anchors to numbers: labels may omit them
            self.assertEqual(config["svg"], "ch01-basics-mind-map.svg")
            svg = (out / "study/ch01-basics-mind-map.svg").read_text(encoding="utf-8")
            self.assertTrue(svg.startswith("<?xml"))
            self.assertNotIn("handbook-map-full", page)

    def test_each_part_offers_its_own_chapter_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "manuscript/chapters").mkdir(parents=True)
            write_study_site(out, DATA, [])
            page = (out / "study/ch01-basics.html").read_text(encoding="utf-8")
            self.assertIn('"href": "ch01-basics-flashcards-anki.txt"', page)
            self.assertIn('"href": "ch01-basics-flashcards.csv"', page)
            self.assertIn('"href": "ch01-basics-quiz.csv"', page)
            anki = (out / "study/ch01-basics-flashcards-anki.txt").read_text(encoding="utf-8")
            self.assertIn("Alpha", anki)
            self.assertNotIn("Empty", anki)  # only this chapter; the whole book stays on Downloads
            quiz = (out / "study/ch01-basics-quiz.csv").read_text(encoding="utf-8")
            self.assertIn("Which practice?", quiz)

    def test_quiz_csv_names_the_right_answer_and_the_section(self) -> None:
        text = quiz_csv(DATA["chapters"][0], {"pitfalls": "Pitfall"})
        lines = text.splitlines()
        self.assertEqual(lines[0], "chapter,kind,question,options,answer,section,explanation")
        self.assertEqual(lines[1], "1,Pitfall,Which practice?,Run tests | Skip tests,Run tests,1.1,Run them.")

    def test_tour_markdown_keeps_the_book_words(self) -> None:
        tour = {"title": "Guided tour: 1. Basics",
                "items": [{"title": "1.1 Alpha", "paragraphs": ["Alpha comes first."], "points": ["**1.1.1 A.** One."]}]}
        self.assertEqual(tour_markdown(tour),
                         "# Guided tour: 1. Basics\n\n## 1.1 Alpha\n\nAlpha comes first.\n\n- **1.1.1 A.** One.\n")

    def test_downloads_and_practice_by_section(self) -> None:
        files = chapter_downloads(DATA, DATA["chapters"][0], None, None)
        self.assertEqual([(name, fmt) for name, fmt, _label, _text in files["cards"]],
                         [("ch01-basics-flashcards-anki.txt", "txt"), ("ch01-basics-flashcards.csv", "csv")])
        self.assertNotIn("tour", files)
        self.assertNotIn("map", files)
        self.assertEqual(map_practice({"cards": {"items": [{"cite": "1.2"}, {"cite": "1.2"}, {}]},
                                       "quiz": {"items": [{"cite": "1.2.1"}]}}),
                         {"1.2": {"cards": 2}, "1.2.1": {"quiz": 1}})


class NodeReferenceTest(unittest.TestCase):
    def test_links_are_grouped_by_the_section_they_sit_in(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "manuscript/chapters").mkdir(parents=True)
            (out / "manuscript/chapters/ch01-basics.html").write_text(
                '<main id="quarto-document-content">'
                '<section id="sec-alpha" class="level2"><p>See <a href="ch02-empty.html#sec-empty">Chapter 2</a>.</p>'
                '<section id="sec-alpha-one" class="level3"><p><em>Developed as a case:</em> '
                '<a href="https://example.github.io/cases/one/">Case one</a>.</p></section></section>'
                '<section id="sec-beta" class="level2"><p>Nothing cited.</p></section></main>', encoding="utf-8")
            chapter = json.loads(json.dumps(DATA["chapters"][0]))
            chapter["sections"] += [{"section": "1.1.1", "title": "One", "id": "sec-alpha-one", "level": 3}]
            links = related(out, DATA, chapter)
            refs = node_references(chapter, links)
            self.assertEqual([r["title"] for r in refs["sec-alpha"]], ["1.1.1 One", "2. Empty", "Case one"])
            self.assertEqual([r["kind"] for r in refs["sec-alpha"]], ["subsections", "chapters", "cases"])
            self.assertEqual([r["title"] for r in refs["sec-alpha-one"]], ["Case one"])
            self.assertNotIn("sec-beta", refs)
            # The chapter node lists the chapter's sections.
            self.assertEqual(refs[""], refs["sec-basics"])
            self.assertEqual(refs[""][0]["title"], "1.1 Alpha")


class PosterPageTest(unittest.TestCase):
    def _data(self) -> dict:
        from handbookforge.poster import add_posters

        data = json.loads(json.dumps(DATA))
        chapter = data["chapters"][0]
        chapter["sections"] = [
            {"section": "1.1", "title": "Alpha", "id": "sec-alpha", "level": 2, "summary": "Alpha comes first.",
             "text": ["**Lead.** Alpha comes first. Then more."]},
            {"section": "1.1.1", "title": "Alpha one", "level": 3, "text": ["The *first* part."]},
            {"section": "1.2", "title": "Beta", "id": "sec-beta", "level": 2},
        ]
        chapter["key_takeaway"] = "Start small; test often; then grow."
        chapter["decisions"] = [{"question": "Choose a store.", "where": {"section": "1.2", "title": "Beta", "id": "sec-beta"},
                                 "options": [{"option": "Files", "choose_when": "Few"}, {"option": "DB", "choose_when": "Many"}]}]
        return add_posters(data)

    def test_study_page_shows_the_default_poster_and_the_others_a_tab_away(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_study_site(out, self._data(), [])
            page = (out / "study/ch01-basics.html").read_text(encoding="utf-8")
            css = (out / "study/assets/viewer.css").read_text(encoding="utf-8")
        self.assertIn('<h2 id="infographic">Infographic</h2>', page)
        self.assertIn('<div role="tabpanel" id="poster-road" aria-labelledby="poster-tab-road"><section class="site-poster site-poster-model-road"', page)
        self.assertIn('<div role="tabpanel" id="poster-cycle" aria-labelledby="poster-tab-cycle" hidden>', page)
        self.assertIn('aria-controls="poster-compare" aria-selected="false" tabindex="-1">The choice</button>', page)
        self.assertIn('href="../manuscript/chapters/ch01-basics.html#sec-alpha"', page)
        # The road's stop quotes its section, without the bold lead.
        self.assertIn("Alpha comes first.", page)
        self.assertIn(".site-poster-road", css)

    def test_viewers_carry_the_cited_sections_for_the_preview(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_study_site(out, self._data(), [])
            page = (out / "study/ch01-basics.html").read_text(encoding="utf-8")
        start = page.index('<script type="application/json">') + len('<script type="application/json">')
        manifest = json.loads(page[start:page.index("</script>", start)])
        self.assertEqual(manifest["book"], {"title": "Sample Handbook", "edition": "1.2.0"})
        alpha = manifest["sections"]["1.1"]
        self.assertEqual(alpha["trail"], "Chapter 1: Basics")
        self.assertEqual(alpha["subsections"], ["1.1.1 Alpha one"])
        self.assertEqual(alpha["href"], "../manuscript/chapters/ch01-basics.html#sec-alpha")
        self.assertNotIn("1.2", manifest["sections"])  # no text, no preview
        links = manifest["related"][0]["links"]
        self.assertEqual(links[0]["section"], "1.1")
        self.assertNotIn("section", links[1])


def read_products_from(text: str, root: Path) -> list:
    (root / "study.yaml").write_text(text, encoding="utf-8")
    return read_products(root)


if __name__ == "__main__":
    unittest.main()


class RelatedHtmlTest(unittest.TestCase):
    def test_other_books_are_listed_under_their_names_and_one_reference_is_singular(self) -> None:
        from handbookforge.study_site import LABELS, _book_from_url, _related_html, related_groups

        links = {"sections": [], "by_section": {},
                 "chapters": [{"title": "2. Two", "href": "ch02.html", "count": 1},
                              {"title": "3. Three", "href": "ch03.html", "count": 2}],
                 "books": [{"title": "Section 1.3", "href": "https://x.github.io/handbook-a/1.html", "book": "A Handbook"},
                           {"title": "Section 6.1", "href": "https://x.github.io/handbook-b/6.html", "book": "B Handbook"},
                           {"title": "Section 7.2", "href": "https://x.github.io/handbook-b/7.html", "book": "B Handbook"}],
                 "cases": []}
        html = _related_html(LABELS["en"], related_groups(LABELS["en"], links, []))
        self.assertIn("<span>1 reference</span>", html)
        self.assertIn("<span>2 references</span>", html)
        self.assertIn("<h4>A Handbook</h4><ul><li><a href=\"https://x.github.io/handbook-a/1.html\">Section 1.3</a></li></ul>"
                      "<h4>B Handbook</h4><ul><li>", html)
        self.assertEqual(_book_from_url("https://x.github.io/handbook-software-architecture/m/c.html"),
                         "Software architecture handbook")
