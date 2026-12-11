"""Book card and chapter summaries extracted from the manuscript (HF-DEC-006)."""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import tempfile
import unittest
import zipfile

from coreforge.result import Severity

from handbookforge import context, forge
from handbookforge.cli import main
from handbookforge.portal import llms_text

TEMPLATE = Path(__file__).resolve().parents[1] / "template" / "book"

CHAPTER = """---
title: "2. Second Chapter"
---

# 2. Second Chapter {#sec-second}

The second chapter explains one idea. It has a second sentence.

::: {.callout-note appearance="simple" icon=false title="When to Use This Chapter"}
- You need the second idea.
- You review the first one.
:::

::: {.callout-tip appearance="simple" icon=false title="Key Takeaway"}
Keep one idea per
chapter.
:::

## 2.1 The Idea {#sec-idea}

Text.

## 2.2 Further Reading

Text.
"""

GLOSSARY = """# Appendix A — Glossary

| Term | Meaning | Defined in |
| :--- | :--- | :--- |
| Idea | One thing worth keeping. | 2.1 |
| Lost term | Points nowhere. | 9.9 |
"""


def write_book(root: Path, *, glossary: bool = True, chapter: str = CHAPTER) -> None:
    shutil.copytree(TEMPLATE, root, dirs_exist_ok=True)
    (root / "manuscript/chapters/02-second.qmd").write_text(chapter, encoding="utf-8")
    order = (root / "manuscript/book.yml").read_text(encoding="utf-8")
    order = order.replace("  - chapters/01-example.qmd\n",
                          "  - chapters/01-example.qmd\n  - chapters/02-second.qmd\n", 1)
    if glossary:
        order = order.replace("appendices: []", "appendices:\n  - appendices/glossary.qmd", 1)
    (root / "manuscript/book.yml").write_text(order, encoding="utf-8")
    if glossary:
        (root / "manuscript/appendices").mkdir(parents=True, exist_ok=True)
        (root / "manuscript/appendices/glossary.qmd").write_text(GLOSSARY, encoding="utf-8")
        book = (root / "book.yaml").read_text(encoding="utf-8")
        book = book.replace("  reading_order: manuscript/book.yml\n",
                            "  reading_order: manuscript/book.yml\n  glossary: appendices/glossary.qmd\n", 1)
        (root / "book.yaml").write_text(book, encoding="utf-8")


class SummaryTests(unittest.TestCase):
    def test_chapter_parts_are_extracted_verbatim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            document, problems = context.summaries(root)
        second = next(c for c in document["chapters"] if c["number"] == "2")
        self.assertEqual(second["title"], "Second Chapter")
        self.assertEqual(second["intro"], "The second chapter explains one idea. It has a second sentence.")
        self.assertEqual(second["when_to_use"], ["You need the second idea.", "You review the first one."])
        self.assertEqual(second["key_takeaway"], "Keep one idea per chapter.")
        self.assertEqual([s["number"] for s in second["sections"]], ["2.1", "2.2"])
        self.assertEqual(second["sections"][0]["id"], "sec-idea")
        self.assertEqual(second["terms"], ["Idea"])
        self.assertEqual(document["glossary_terms"], 2)
        self.assertEqual(len(problems.issues), 1)
        self.assertIn("section 9.9", problems.issues[0].message)

    def test_missing_parts_are_reported_not_invented(self):
        chapter = CHAPTER.replace("The second chapter explains one idea. It has a second sentence.\n", "")
        chapter = chapter.replace('title="Key Takeaway"', 'title="Summary"')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, glossary=False, chapter=chapter)
            document, problems = context.summaries(root)
        second = next(c for c in document["chapters"] if c["number"] == "2")
        self.assertEqual(second["intro"], "")
        self.assertEqual(second["key_takeaway"], "")
        messages = " ".join(issue.message for issue in problems.issues)
        self.assertIn("no introduction", messages)
        self.assertIn("'Key Takeaway'", messages)

    def test_a_book_without_anchors_lists_sections_without_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(TEMPLATE, root, dirs_exist_ok=True)
            document, problems = context.summaries(root)
        self.assertTrue(problems.ok)
        [chapter] = document["chapters"]
        self.assertTrue(chapter["sections"])
        self.assertTrue(all(section["id"] == "" for section in chapter["sections"]))
        markdown = context.summaries_markdown(document)
        self.assertNotIn("`#`", markdown)


class CardTests(unittest.TestCase):
    CATALOG = {
        "books": [
            {"slug": "demo-book", "title": "Demo Handbook", "status": "published",
             "reading_url": "https://example.org/demo/",
             "latest_release": {"version": "1.0.0", "tag": "v1.0.0", "assets": {"source": "SOURCE"}},
             "series": {"id": "demo", "title": "Demo series", "position": 2}},
            {"slug": "first-book", "title": "First Handbook", "series": {"id": "demo", "title": "Demo series",
                                                                          "position": 1}},
        ]
    }

    def test_card_has_identity_series_structure_and_citation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            book = (root / "book.yaml").read_text(encoding="utf-8")
            (root / "book.yaml").write_text(book.replace("  slug: ", "  slug: demo-book #", 1), encoding="utf-8")
            entry = self.CATALOG["books"][0]
            series = context._series_books(self.CATALOG, entry)
            context.write_book_context(root, root / "out", key="DM", catalog_entry=entry, series_books=series,
                                       keys_by_slug={"demo-book": "DM", "first-book": "FB"})
            card = (root / "out" / context.CARD_NAME).read_text(encoding="utf-8")
            data = json.loads((root / "out" / context.SUMMARIES_JSON).read_text(encoding="utf-8"))
            markdown = (root / "out" / context.SUMMARIES_MD).read_text(encoding="utf-8")
        self.assertIn("| Cross-book key | `DM` |", card)
        self.assertIn("| Latest edition | 1.0.0 (v1.0.0) |", card)
        self.assertIn("| Status | published |", card)
        self.assertIn("Demo series, book 2 of 2.", card)
        self.assertIn("1. First Handbook `FB`", card)
        self.assertIn("(this book)", card)
        self.assertIn("2. **Second Chapter**: The second chapter explains one idea.", card)
        self.assertIn("`{DM:#", card)
        self.assertEqual(data["schema_version"], context.SUMMARY_SCHEMA)
        self.assertIn("https://example.org/demo/manuscript/chapters/02-second.html#sec-second", markdown)

    def test_library_context_reads_each_release_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            book = base / "src" / "demo-book-1.0.0"
            write_book(book)
            text = (book / "book.yaml").read_text(encoding="utf-8")
            (book / "book.yaml").write_text(text.replace("  slug: ", "  slug: demo-book #", 1), encoding="utf-8")
            archive = base / "book-source.zip"
            with zipfile.ZipFile(archive, "w") as handle:
                for path in sorted(book.rglob("*")):
                    if path.is_file():
                        handle.write(path, path.relative_to(base / "src").as_posix())
            catalog = json.loads(json.dumps(self.CATALOG))
            catalog["books"] = catalog["books"][:1]
            catalog["books"][0]["latest_release"]["assets"]["source"] = str(archive)
            (base / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            (base / "registry.yaml").write_text("books:\n  DM:\n    slug: demo-book\n", encoding="utf-8")
            slugs = context.library_context(str(base / "catalog.json"), str(base / "registry.yaml"), base / "site")
            card = (base / "site" / "demo-book" / context.CARD_NAME).read_text(encoding="utf-8")
        self.assertEqual(slugs, ["demo-book"])
        self.assertIn("`DM`", card)


class IntegrationTests(unittest.TestCase):
    def test_check_reports_context_problems_as_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            result, steps = forge.check(root)
        self.assertEqual([s.command for s in steps][-1], "context")
        [problem] = steps[-1].problems
        self.assertEqual(problem.severity, Severity.WARNING)
        self.assertEqual(problem.file, "manuscript/appendices/glossary.qmd")

    def test_cli_writes_into_build_context_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            with redirect_stdout(io.StringIO()) as out:
                code = main(["--root", str(root), "context", "book", "--offline"])
            written = sorted(p.name for p in (root / "_build" / "context").iterdir())
        self.assertEqual(code, 0)
        self.assertIn("CONTEXT: wrote", out.getvalue())
        self.assertEqual(written, sorted([context.CARD_NAME, context.SUMMARIES_JSON, context.SUMMARIES_MD]))

    def test_llms_txt_lists_context_only_for_published_slugs(self):
        books = [{"slug": "a", "title": "A", "summary": "S", "reading_url": "https://e/a/",
                  "latest_release": {"version": "1.0.0", "assets": {}}},
                 {"slug": "b", "title": "B", "summary": "S", "reading_url": "https://e/b/",
                  "latest_release": {"version": "1.0.0", "assets": {}}}]
        self.assertNotIn("## Context", llms_text(books))
        text = llms_text(books, {"a"})
        self.assertIn("(context/a/book-card.md)", text)
        self.assertIn("(context/a/chapter-summaries.md)", text)
        self.assertNotIn("context/b/", text)


if __name__ == "__main__":
    unittest.main()
