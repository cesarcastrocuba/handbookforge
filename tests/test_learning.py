"""Learning inside the book: practice boxes, study page, paths by role, answers (HF-DEC-018)."""

from __future__ import annotations

import copy
import csv
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.build_types import BuildError
from handbookforge.learning import (
    BOOK_PAGE,
    PATH_CSS,
    LearningError,
    add_study_nav,
    anki_text,
    answer_problems,
    book_pages,
    frame_study_page,
    cards_csv,
    book_parts,
    parse_start,
    path_page,
    read_answers,
    read_config,
    readers_table,
    review_questions,
    role_paths,
    stage_learning,
    web_practice_box,
)

W1 = {"section": "1.1", "title": "Alpha", "id": "sec-alpha"}
W13 = {"section": "1.3", "title": "Gamma"}
W2 = {"section": "2.1", "title": "Delta"}


def _question(text: str, where: dict) -> dict:
    return {"kind": "pitfalls", "context": where["section"], "question": text, "options": ["A", "B"],
            "answer": 0, "explanation": "A.", "where": where}


STUDY = {
    "schema": "handbookforge.study/1",
    "book": {"id": "sample", "title": "Sample Handbook", "slug": "sample-handbook", "edition": "1.2.0"},
    "language": "en",
    "chapters": [
        {"number": 1, "title": "Basics", "file": "manuscript/chapters/ch01-basics.qmd",
         "sections": [{"section": "1.1", "title": "Alpha", "level": 2}, {"section": "1.3", "title": "Gamma", "level": 2}],
         "cards": [{"kind": "terms", "front": "Alpha", "back": "The first\tthing.", "where": W1},
                   {"kind": "terms", "front": "Gamma", "back": "The third thing.", "where": W13}],
         "questions": [_question("Which one?", W1), _question("Which third?", W13)],
         "posters": {"default": "road"}},
        {"number": 2, "title": "More", "file": "manuscript/chapters/ch02-more.qmd",
         "sections": [{"section": "2.1", "title": "Delta", "level": 2}],
         "cards": [{"kind": "terms", "front": "Delta", "back": "The fourth thing.", "where": W2}],
         "questions": [_question(f"Q{n}?", W2) for n in range(30)]},
    ],
}

CHAPTER_1 = """# 1 Basics

## 1.1 Alpha

Text.

## 1.4 Chapter Review

### 1.4.1 Key Takeaways

- One.

### 1.4.2 Review Questions

1. What is alpha
   (Section 1.1)?
2. What is gamma (Section 1.3)?

## 1.5 Further Reading

- A book.
"""
CHAPTER_2 = CHAPTER_1.replace("# 1 Basics", "# 2 More").replace("1.4", "2.4").replace("1.5", "2.5")
INTRO = """# Introduction {.unnumbered}

| Profile | What they use the handbook for | Start with |
| :--- | :--- | :--- |
| Architect | The **whole** method | The Architect Role; Chapters 1–2, then the relevant domain chapter; Appendix D |
| Developer | The contracts | 1.3, 2.1 |
| Reader | Nothing placeable | Part IV |

: Readers
"""
ROLE = "# The Architect Role {.unnumbered}\n\nText.\n"
APPENDIX_D = "# Appendix D — Checklist\n\nText.\n"
ANSWERS = """# Appendix L — Answers to the Review Questions

Short answers.

## L.1 Chapter 1. Basics

1. Alpha is the first thing
   (Section 1.1).
2. Gamma is the third (Section 1.3).

## L.2 Chapter 2. More

1. Alpha.
2. Gamma.
"""
CONFIG = """learning:
  practice: true
  page: true
  paths: true
  answers: appendices/appendix-l-answers.qmd
"""
ENTRIES = ["manuscript/front-matter/introduction.qmd", "manuscript/front-matter/role.qmd",
           "manuscript/chapters/ch01-basics.qmd", "manuscript/chapters/ch02-more.qmd",
           "manuscript/appendices/appendix-d.qmd", "manuscript/appendices/appendix-l-answers.qmd"]
TEXTS = dict(zip(ENTRIES, [INTRO, ROLE, CHAPTER_1, CHAPTER_2, APPENDIX_D, ANSWERS]))


def _workspace(root: Path, config: str = CONFIG) -> None:
    for entry, text in TEXTS.items():
        (root / entry).parent.mkdir(parents=True, exist_ok=True)
        (root / entry).write_text(text, encoding="utf-8")
    (root / "study.yaml").write_text(config, encoding="utf-8")


class ConfigTest(unittest.TestCase):
    def test_reads_the_learning_block(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(read_config(root), {})
            (root / "study.yaml").write_text("cards: {book: true}\n")
            self.assertEqual(read_config(root), {})
            (root / "study.yaml").write_text(CONFIG)
            self.assertEqual(read_config(root), {"practice": True, "page": True, "paths": True,
                                                 "answers": "appendices/appendix-l-answers.qmd"})

    def test_rejects_unknown_keys_and_paths_without_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for text in ("learning: {quiz: true}\n", "learning: {paths: true}\n", "learning: {page: yes please}\n",
                         "learning: {answers: answers.md}\n", "learning: [1]\n"):
                (root / "study.yaml").write_text(text)
                with self.assertRaises(LearningError, msg=text):
                    read_config(root)


class AnswersTest(unittest.TestCase):
    def test_review_questions_and_answers_match_one_for_one(self) -> None:
        questions = review_questions(CHAPTER_1)
        self.assertEqual(questions, ["What is alpha (Section 1.1)?", "What is gamma (Section 1.3)?"])
        answers = read_answers(ANSWERS)
        self.assertEqual(answers["letter"], "L")
        self.assertEqual(answers["chapters"][1]["heading"], "L.1 Chapter 1. Basics")
        self.assertEqual(answers["chapters"][1]["answers"][0], "Alpha is the first thing (Section 1.1).")
        self.assertEqual(answer_problems({1: questions, 2: questions}, answers), [])

    def test_reports_missing_and_extra_answers(self) -> None:
        answers = read_answers(ANSWERS)
        problems = answer_problems({1: ["a", "b", "c"], 2: []}, answers)
        self.assertEqual(problems, ["chapter 1: 3 review questions but 2 answers",
                                    "the answers appendix answers chapter 2, which has no review questions"])
        with self.assertRaises(LearningError):
            read_answers("## L.1 Chapter 1\n\n1. A.\n")
        with self.assertRaises(LearningError):
            read_answers("# Appendix L — A\n\n## Chapter 1\n\n1. A.\n\n## Chapter 1\n\n1. B.\n")


class PathsTest(unittest.TestCase):
    PAGES: ClassVar[dict[str, str]] = {"The Architect Role": "manuscript/front-matter/role.qmd"}
    APPENDICES: ClassVar[dict[str, str]] = {"D": "manuscript/appendices/appendix-d.qmd"}

    def test_reads_the_readers_table(self) -> None:
        rows = readers_table(INTRO)
        self.assertEqual([r["profile"] for r in rows], ["Architect", "Developer", "Reader"])
        self.assertEqual(rows[1]["start"], "1.3, 2.1")
        self.assertEqual(readers_table("| Term | Meaning |\n| --- | --- |\n| a | b |\n"), [])

    def test_start_cells_become_steps_and_notes(self) -> None:
        steps, notes = parse_start(
            "The Architect Role; Chapters 1–2, then the relevant domain chapter; Appendix D",
            pages=self.PAGES, appendices=self.APPENDICES, chapters={1, 2}, sections={"1.3"})
        self.assertEqual([s["kind"] for s in steps], ["page", "chapter", "chapter", "appendix"])
        self.assertEqual(notes, ["the relevant domain chapter"])
        steps, notes = parse_start("Chapters 1 and 2; Appendices D and G", pages={}, appendices=self.APPENDICES,
                                   chapters={1, 2}, sections=set())
        self.assertEqual([s.get("number", s.get("letter")) for s in steps], [1, 2, "D"])
        self.assertEqual(notes, ["Appendices D and G"])
        steps, _ = parse_start("1.3, 2.1, 9", pages={}, appendices={}, chapters={1, 2}, sections={"1.3", "2.1"})
        self.assertEqual([s.get("section") for s in steps], ["1.3", "2.1"])

    def test_a_part_named_in_the_outline_becomes_its_chapters(self) -> None:
        intro = ("- **Part I (Chapters 1–2)** covers the basics.\n"
                 "- **Part II (Chapter 3)** covers one more.\n- **Part III (Chapters 4–5)** ends.\n")
        parts = book_parts(intro)
        self.assertEqual(parts, {"I": [1, 2], "II": [3], "III": [4, 5]})
        steps, notes = parse_start("Part II and Part III; Part I, then the parts that match the domain", pages={},
                                   appendices={}, chapters={1, 2, 3, 4, 5}, sections=set(), parts=parts)
        self.assertEqual([s["number"] for s in steps], [3, 4, 5, 1, 2])
        self.assertEqual(notes, ["the parts that match the domain"])
        _, notes = parse_start("Part IX", pages={}, appendices={}, chapters={1}, sections=set(), parts=parts)
        self.assertEqual(notes, ["Part IX"])  # not in the outline: kept as a note

    def test_one_path_per_reader_with_a_chapter_or_section(self) -> None:
        paths = role_paths(INTRO, STUDY, pages=self.PAGES, appendices=self.APPENDICES)
        self.assertEqual([p["slug"] for p in paths], ["architect", "developer"])
        self.assertEqual(paths[0]["purpose"], "The whole method")
        self.assertEqual(paths[0]["notes"], ["the relevant domain chapter"])


class PageTest(unittest.TestCase):
    def test_book_pages_split_overview_paths_practice_exam_and_downloads(self) -> None:
        study = copy.deepcopy(STUDY)
        learning = {"paths": role_paths(INTRO, study, pages={}, appendices={})}
        pages = book_pages(study, learning, answers_page="manuscript/appendices/appendix-l-answers.html",
                           review={1: 2, 2: 2})
        self.assertEqual(list(pages), ["study.qmd", "study-practice.qmd", "study-paths.qmd", "study-exam.qmd",
                                       "study-downloads.qmd"])
        overview = pages["study.qmd"]
        self.assertTrue(overview.startswith("# Overview {.unnumbered}"))
        for href in ("study-practice.html", "study-paths.html", "study-exam.html", "study-downloads.html"):
            self.assertIn(f'href="{href}"', overview)
        # The overview's progress and "continue" come from the browser: reading marks and due cards.
        self.assertIn("handbook-read:", overview)
        self.assertIn("boxes", overview)
        self.assertIn('data-exam="sample/exam/result"', overview)
        downloads = pages["study-downloads.qmd"]
        self.assertIn('href="study/flashcards-anki.txt"', downloads)
        self.assertIn("3 cards, one deck per chapter", downloads)
        self.assertIn('href="study/path-developer.html"', pages["study-paths.qmd"])
        practice = pages["study-practice.qmd"]
        self.assertTrue(practice.startswith("# Practice by chapter {.unnumbered}"))
        self.assertIn('href="study/ch01-basics.html#tour"', practice)
        self.assertNotIn("#infographic", practice)
        self.assertIn("2 answers", practice)
        # Progress per chapter, read from the browser where the viewers keep it (DF-DEC-015).
        self.assertIn('data-progress="sample/ch01"', practice)
        self.assertIn("Your progress is kept in this browser only.", practice)
        self.assertIn("designforge.viewer:", practice)
        # Chapters read in the book (reading-nav marks) show as Read; the marks are only read.
        self.assertIn("handbook-read:", practice)
        for source in pages.values():
            self.assertNotIn("removeItem", source)

    def test_reference_cards_open_the_overview_and_join_each_chapter_row(self) -> None:
        pages = book_pages(STUDY, {}, answers_page=None, review={}, cards_page="reference-cards.html",
                           card_keys=frozenset({"book", "ch1"}))
        overview = pages["study.qmd"]
        first = re.search(r'<div class="handbook-learn-cards">\s*<a href="([^"]+)"><b>([^<]+)</b>', overview)
        self.assertEqual(first.groups(), ("reference-cards.html", "Reference Cards"))
        self.assertIn("2 cards", overview)
        practice = pages["study-practice.qmd"]
        self.assertIn('<a href="reference-cards.html#sec-card-ch1">Reference card</a>', practice)
        self.assertNotIn("#sec-card-ch2", practice)
        plain = book_pages(STUDY, {}, answers_page=None, review={})
        self.assertNotIn("reference-cards", plain["study.qmd"] + plain["study-practice.qmd"])

    def test_exam_draws_from_every_chapter(self) -> None:
        exam = book_pages(STUDY, {}, answers_page=None, review={})["study-exam.qmd"]
        manifests = [json.loads(m) for m in re.findall(r'<script type="application/json">(.*?)</script>', exam, re.DOTALL)]
        total = sum(len(c.get("questions", [])) for c in STUDY["chapters"])
        self.assertEqual(len(manifests[0]["items"]), total)
        self.assertIn(f"m.items=a.slice(0,{min(40, total)})", exam)
        self.assertTrue(exam.startswith("# Final exam {.unnumbered}"))
        self.assertIn('data-key="sample/exam/result"', exam)
        self.assertIn('href="study/assets/viewer.css"', exam)
        # The exam hides each question's section until it is answered, and keeps a side panel.
        self.assertIn('<div class="handbook-learn-exam">', exam)
        self.assertIn('class="handbook-exam-panel" hidden', exam)
        self.assertIn(f"Pass mark: 70 % ({-(-min(40, total) * 70 // 100)} of {min(40, total)})", exam)
        self.assertIn("quarto-margin-sidebar", exam)

    def test_nav_item_goes_after_downloads(self) -> None:
        config = {"book": {"chapters": ["index.qmd"], "navbar": {"right": [
            {"text": "Source", "href": "https://example.org"}, {"text": "Downloads", "href": "https://example.org/r"},
            {"text": "Worked cases", "href": "https://example.org/c"}]}}}
        add_study_nav(config, "Study")
        add_study_nav(config, "Study")
        self.assertEqual([i["text"] for i in config["book"]["navbar"]["right"]],
                         ["Source", "Downloads", "Study", "Worked cases"])
        self.assertEqual(config["book"]["chapters"], ["index.qmd", BOOK_PAGE])
        # Several study pages become one sidebar part.
        parted = {"book": {"chapters": ["index.qmd"]}}
        add_study_nav(parted, "Study", part="Study this book", pages=[BOOK_PAGE, "study-exam.qmd"])
        add_study_nav(parted, "Study", part="Study this book", pages=[BOOK_PAGE, "study-exam.qmd"])
        self.assertEqual(parted["book"]["chapters"],
                         ["index.qmd", {"part": "Study this book", "chapters": [BOOK_PAGE, "study-exam.qmd"]}])

    def test_web_box_closes_the_review_questions(self) -> None:
        html = ('<section id="sec_1_4_2" class="level3"><h3 class="anchored">'
                '<span class="header-section-number">1.4.2</span> Review Questions</h3><ol><li>Q</li></ol>'
                '</section></section><section id="sec_1_5"><h2>1.5 Further Reading</h2></section>')
        out = web_practice_box(html, STUDY["chapters"][0], STUDY, study_href="../../study/ch01-basics.html",
                               answers_href="../appendices/a.html#sec_l_1", book_href="../../study.html")
        box = out.index('<aside class="handbook-practice"')
        self.assertLess(out.index("<ol><li>Q</li></ol>"), box)
        self.assertLess(box, out.index("</section></section>"))
        self.assertIn('href="../../study/ch01-basics.html#quiz"><b>2</b>', out)
        self.assertIn('#tour"><b>Guided tour</b>', out)
        self.assertNotIn("#infographic", out)
        self.assertIn('href="../appendices/a.html#sec_l_1"', out)
        self.assertEqual(web_practice_box(out, STUDY["chapters"][0], STUDY, study_href="x", answers_href=None,
                                          book_href=None), out)
        self.assertEqual(web_practice_box("<p>No review</p>", STUDY["chapters"][0], STUDY, study_href="x",
                                          answers_href=None, book_href=None), "<p>No review</p>")


class DownloadsTest(unittest.TestCase):
    def test_anki_file_has_one_deck_per_chapter(self) -> None:
        lines = anki_text(STUDY).splitlines()
        self.assertEqual(lines[:5], ["#separator:tab", "#html:false", "#notetype:Basic", "#deck column:3",
                                     "#tags column:4"])
        first = lines[6].split("\t")
        self.assertEqual(first[:3], ["Alpha", "The first thing. (Section 1.1)", "Sample Handbook::01 Basics"])
        self.assertIn("ch01", first[3].split())
        self.assertTrue(all(len(line.split("\t")) == 4 for line in lines[6:]))

    def test_csv_has_every_card(self) -> None:
        rows = list(csv.reader(io.StringIO(cards_csv(STUDY))))
        self.assertEqual(rows[0], ["chapter", "chapter_title", "kind", "front", "back", "section"])
        self.assertEqual(len(rows), 4)


class PathPageTest(unittest.TestCase):
    def test_path_page_draws_twenty_questions(self) -> None:
        path = role_paths(INTRO, STUDY, pages={}, appendices={})[1]
        html = path_page(STUDY, path, hrefs={"section:1.3": "../manuscript/chapters/ch01-basics.html#sec_1_3"},
                         minutes={1: 10})
        self.assertIn("<h1>Path: Developer</h1>", html)
        self.assertIn('href="../manuscript/chapters/ch01-basics.html#sec_1_3">1.3 Gamma</a>', html)
        manifests = [json.loads(m) for m in re.findall(r'<script type="application/json">(.*?)</script>', html, re.DOTALL)]
        quiz = next(m for m in manifests if m["mode"] == "quiz")
        self.assertEqual(len(quiz["items"]), 31)  # one from 1.3, all thirty of 2.1
        self.assertIn("m.items=a.slice(0,20)", html)
        self.assertIn("20 questions drawn at random from the 31", html)
        self.assertEqual(quiz["store"], "sample/path-developer/quiz")
        self.assertIn("handbook-read:", html)
        self.assertIn('class="handbook-path-read"', html)
        # A finished attempt is kept (last and best score) and unlocks the certificate at the pass mark.
        self.assertIn('data-key="sample/path-developer/result"', html)
        self.assertIn('data-pass="70"', html)
        self.assertIn('<h2 id="certificate">Certificate</h2>', html)
        self.assertIn("window.print()", html)
        self.assertIn("Every step of the path read", html)
        self.assertIn('class="handbook-cert-form" hidden', html)
        self.assertIn('.handbook-cert-form[hidden]{display:none}', PATH_CSS)

    def test_path_steps_link_their_chapter_card(self) -> None:
        path = role_paths(INTRO, STUDY, pages={}, appendices={})[0]
        number = next(s["number"] for s in path["steps"] if s["kind"] == "chapter")
        html = path_page(STUDY, path, hrefs={}, minutes={},
                         card_links={number: f"../reference-cards.html#sec-card-ch{number}"})
        self.assertIn(f'<a class="handbook-path-card" href="../reference-cards.html#sec-card-ch{number}"', html)

    def test_chapter_viewers_keep_progress_only_in_learning_books(self) -> None:
        from handbookforge.study_site import chapter_manifests
        study = copy.deepcopy(STUDY)
        self.assertNotIn("store", chapter_manifests(study, study["chapters"][0])["cards"])
        study["learning"] = {"practice": True}
        manifests = chapter_manifests(study, study["chapters"][0])
        self.assertEqual(manifests["cards"]["store"], "sample/ch01/cards")
        from designforge import viewer
        self.assertEqual(viewer.manifest_problems(manifests["cards"]), [])


class BuildStepTest(unittest.TestCase):
    def test_stage_learning_puts_print_boxes_and_checks_answers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _workspace(root)
            study = copy.deepcopy(STUDY)
            learning = stage_learning(root, ENTRIES, study, sources=dict(TEXTS),
                                      site="https://example.org/book/")
            self.assertEqual(learning["answers_letter"], "L")
            self.assertEqual([p["slug"] for p in learning["paths"]], ["architect", "developer"])
            self.assertEqual(study["learning"], learning)
            staged = (root / ENTRIES[2]).read_text()
            self.assertLess(staged.index("2. What is gamma"), staged.index('title="Practice this chapter"'))
            self.assertLess(staged.index('title="Practice this chapter"'), staged.index("## 1.5 Further Reading"))
            self.assertIn("<https://example.org/book/study/ch01-basics.html>", staged)
            self.assertIn("Short answers to the review questions are in Appendix L.", staged)
            self.assertIn("2 flashcards, 2 quiz questions, a mind map and a guided tour", staged.replace("\n", " "))
            self.assertIn('when-format="typst"', staged)
            self.assertNotIn('when-format="html', staged)
            self.assertTrue((root / "handbook-render/learning/qr-ch01.png").read_bytes().startswith(b"\x89PNG"))

    def test_stage_learning_refuses_answers_that_do_not_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _workspace(root)
            sources = dict(TEXTS)
            sources[ENTRIES[5]] = ANSWERS.replace("2. Gamma.\n", "")
            with self.assertRaisesRegex(BuildError, "chapter 2: 2 review questions but 1 answers"):
                stage_learning(root, ENTRIES, copy.deepcopy(STUDY), sources=sources, site=None)

    def test_nothing_happens_without_the_learning_block(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _workspace(root, config="cards: {book: true}\n")
            study = copy.deepcopy(STUDY)
            self.assertEqual(stage_learning(root, ENTRIES, study, sources=dict(TEXTS), site=None), {})
            self.assertNotIn("learning", study)
            self.assertEqual((root / ENTRIES[2]).read_text(), CHAPTER_1)

    def test_web_build_adds_boxes_downloads_and_path_pages(self) -> None:
        from handbookforge.study_site import write_study_site

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _workspace(root)
            study = copy.deepcopy(STUDY)
            study["chapters"][0]["sections"][0]["text"] = ["Alpha opens the chapter."]
            stage_learning(root, ENTRIES, study, sources=dict(TEXTS), site=None)
            out = root / "_output"
            review = ('<section id="sec_{n}_4_2" class="level3"><h3>{n}.4.2 Review Questions</h3><ol><li>Q</li></ol>'
                      '</section>')
            for number, entry in ((1, ENTRIES[2]), (2, ENTRIES[3])):
                page = out / entry.replace(".qmd", ".html")
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_text('<p class="handbook-chapter-meta">12 min read</p>'
                                f'<section id="sec_{number}_1" class="level2"><h2>{number}.1 Alpha</h2></section>'
                                '<section id="sec_1_3" class="level2"><h2><span class="header-section-number">1.3</span> Gamma</h2></section>'
                                + review.format(n=number))
            answers = out / ENTRIES[5].replace(".qmd", ".html")
            answers.parent.mkdir(parents=True, exist_ok=True)
            answers.write_text('<section id="sec_l_1" class="level2"><h2>L.1 Chapter 1. Basics</h2></section>')
            (out / "study.html").write_text("<main></main>")
            write_study_site(out, study)
            chapter = (out / ENTRIES[2].replace(".qmd", ".html")).read_text()
            self.assertIn('href="../appendices/appendix-l-answers.html#sec_l_1"', chapter)
            self.assertIn('href="../../study.html"', chapter)
            self.assertTrue((out / "study/flashcards-anki.txt").is_file())
            self.assertTrue((out / "study/flashcards.csv").is_file())
            developer = (out / "study/path-developer.html").read_text()
            self.assertIn('href="../manuscript/chapters/ch01-basics.html#sec_1_3"', developer)
            architect = (out / "study/path-architect.html").read_text()
            self.assertIn("about 0.4 h of reading", architect)
            self.assertIn("Then: the relevant domain chapter", architect)
            page = (out / "study/ch01-basics.html").read_text()
            self.assertIn('<h2 id="tour">Guided tour</h2>', page)
            self.assertIn('"mode": "tour"', page)
            self.assertNotIn('id="infographic"', page)



class FrameTest(unittest.TestCase):
    def test_study_page_goes_inside_the_book_frame_with_tabs(self) -> None:
        template = ('<html><head><title>Practice by chapter</title><link href="site_libs/q.css" rel="stylesheet"></head>'
                    '<body><nav id="quarto-sidebar"><a href="./study.html" class="sidebar-link">Overview</a>'
                    '<a href="./study-practice.html" class="sidebar-link active">Practice by chapter</a></nav>'
                    '<main class="content" id="quarto-document-content"><header id="title-block-header">'
                    '<h1 class="title">Practice by chapter</h1></header><p>table</p>'
                    '<nav class="page-navigation"><a href="./study-exam.html">Next</a></nav></main>'
                    '<a href="https://example.org/x">x</a></body></html>')
        page = ('<!doctype html><html><head><title>Study: 1 Basics</title><link rel="stylesheet" href="assets/viewer.css">'
                '<script src="assets/viewer.js" defer></script></head><body><main class="site-viewer-page">'
                '<p class="handbook-study-back"><a href="../manuscript/chapters/ch01.html">&larr; Back to the chapter</a></p>'
                '<h1>Study this chapter: 1. Basics</h1><h2 id="cards">Flashcards</h2><div>c</div>'
                '<h2 id="quiz">Quiz</h2><div>q</div><div class="handbook-study-map"><figure><svg>'
                '<a href="../manuscript/chapters/ch01.html#s1" class="diagram-node" data-note="a > b"><rect/><text>A</text></a>'
                '</svg></figure></div><h2 id="more">More to study</h2><div class="handbook-study-related"><section>r</section></div>'
                '</main></body></html>')
        html = frame_study_page(template, page)
        # Quarto's link script calls href.replace on every <a>, which fails on SVG links.
        self.assertIn('<g data-href="../manuscript/chapters/ch01.html#s1" class="diagram-node" role="link" tabindex="0" '
                      'data-note="a > b"><rect/><text>A</text></g>', html)
        self.assertIn("<title>Study: 1 Basics</title>", html)
        self.assertIn('href="../site_libs/q.css"', html)
        self.assertIn('href="../study.html"', html)
        self.assertIn('class="sidebar-link active">Practice by chapter', html)
        self.assertIn('href="https://example.org/x"', html)
        self.assertIn('<h1 class="title">Study this chapter: 1. Basics</h1>', html)
        self.assertIn('<link rel="stylesheet" href="assets/viewer.css">', html)
        # The link back to the chapter leaves the top of the page for the head of "More to study".
        self.assertNotIn("handbook-study-back", html)
        self.assertIn('<div class="handbook-study-related"><section class="handbook-study-group handbook-study-this">'
                      '<h3>This chapter</h3><ul><li><a href="../manuscript/chapters/ch01.html">1. Basics</a></li></ul></section>', html)
        self.assertIn('data-toc="Contents"', html)
        # Quarto's scroll tracking takes a toc-active nav as its own and fails on links it did not write.
        self.assertNotIn("toc-active", html)
        self.assertNotIn("page-navigation", html)
        self.assertNotIn("<p>table</p>", html)
        self.assertIn("handbook-tabs", html)
        self.assertEqual(frame_study_page(template, "<p>no main</p>"), "<p>no main</p>")
        carded = frame_study_page(template, page, card=("../reference-cards.html#sec-card-ch1", "Reference card"))
        self.assertIn('<li><a href="../manuscript/chapters/ch01.html">1. Basics</a></li>'
                      '<li><a href="../reference-cards.html#sec-card-ch1">Reference card</a></li>', carded)


class TourTest(unittest.TestCase):
    def test_tour_walks_the_main_sections_then_the_takeaway(self) -> None:
        from handbookforge.learning import chapter_tour
        study = copy.deepcopy(STUDY)
        chapter = study["chapters"][0]
        chapter["sections"] = [
            {"section": "1.1", "title": "Alpha", "level": 2, "text": ["Alpha opens the chapter."]},
            {"section": "1.1.1", "title": "Beta", "level": 3, "text": ["**Definition.** Beta is the second thing."]},
            {"section": "1.2", "title": "Gamma", "level": 2, "text": []},
            {"section": "1.2.1", "title": "Delta", "level": 3, "text": ["**Definition.** Delta is the fourth thing."]},
            {"section": "1.3", "title": "Chapter Review", "level": 2, "text": []},
        ]
        chapter["decisions"] = [{"question": "Which one?", "options": [{"option": "Beta"}, {"option": "Delta"}],
                                 "where": {"section": "1.1.1"}}]
        chapter["key_takeaway"] = "Alpha before Gamma."
        tour = chapter_tour(study, chapter, lambda where: f"ch01.html#{where['section']}")
        from designforge import viewer
        self.assertEqual(viewer.manifest_problems(tour), [])
        self.assertEqual([i["title"] for i in tour["items"]],
                         ["1.1 Alpha", "1.2 Gamma", "What to keep from this chapter"])
        first = tour["items"][0]
        self.assertEqual(first["points"], ["**1.1.1 Beta.** Beta is the second thing.",
                                           "**Decision: Which one.** Options: Beta; Delta."])
        self.assertEqual(tour["items"][1]["paragraphs"], ["**Definition.** Delta is the fourth thing."])
        self.assertEqual(tour["store"], "sample/ch01/tour")


if __name__ == "__main__":
    unittest.main()
