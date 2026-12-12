"""Companion case sites: lock, check, drift and the build's case links (companions.py, HF-DEC-007)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401
from handbookforge import companions, crossbook  # noqa: E402
from handbookforge.build_types import BuildError  # noqa: E402
from test_crossbook import _book  # noqa: E402

CHAPTER = """# 1. Foundations

## 1.1 Drivers

Text.

## 1.2 Worked Example — The Sale

The example.

### 1.2.1 Readiness

More of the example.

```text
## 9.9 not a heading
```

## 1.3 Next

Text.
"""

APPENDIX = """# Appendix A — Cases

## A.1 First Case

Text.

## A.2 Case Index

| Case | Problem |
| :--- | :--- |
| 1.2 The sale | Peak load |
| A.1 First case | Something |
| 1.3 Next | Nothing developed |

: Index of cases

| Area | Value |
| :--- | :--- |
| 1.2 Not a case table | x |
"""


def _index(cases: list[dict]) -> bytes:
    return json.dumps({"schema": companions.INDEX_SCHEMA, "title": "Cases", "site_url": "https://example.org/cases/",
                       "release_url": "https://example.org/r/v1/", "cases": cases}).encode()


def _case(slug: str, title: str, sections: list[str]) -> dict:
    return {"slug": slug, "title": title, "url": f"https://example.org/cases/site/{slug}/index.html",
            "source": {"title": "Book", "url": "https://example.org/book", "sections": sections}}


class CompanionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.base = Path(self.scratch.name)
        self.root = _book(self.base / "book", "my-handbook", {"ch01.qmd": CHAPTER}, {"appendix-a.qmd": APPENDIX})
        self.index = self.base / "cases-index.json"
        self.index.write_bytes(_index([_case("sale", "The sale", ["1.2"]), _case("first", "First | case", ["A.1"])]))
        self.registry = self.base / "xref-books.yaml"
        self.registry.write_text(
            "books:\n  MY:\n    slug: my-handbook\n  OB:\n    slug: other-handbook\n"
            "companions:\n  MY:\n    - title: My worked cases\n      site: https://example.org/cases/\n"
            "      repository: https://github.com/example/cases\n"
            f"      index: {self.index}\n",
            encoding="utf-8",
        )
        self.catalog = self.base / "catalog.json"
        self.catalog.write_text(json.dumps({"books": []}), encoding="utf-8")

    def lock(self) -> tuple[dict, list[str]]:
        return crossbook.write_lock(self.root, registry=str(self.registry), catalog=str(self.catalog))

    def test_lock_keeps_the_cases_of_this_book(self) -> None:
        lock, problems = self.lock()
        self.assertEqual(problems, [])
        self.assertEqual(lock["schema_version"], "1.1")
        [site] = lock["companions"]
        self.assertEqual(site["site"], "https://example.org/cases/")
        self.assertEqual([c["slug"] for c in site["cases"]], ["sale", "first"])
        self.assertEqual(len(site["index_sha256"]), 64)
        self.assertEqual(crossbook.read_lock(self.root)["companions"], lock["companions"])
        self.assertTrue(crossbook.check_book(self.root).ok)

    def test_lock_names_a_case_whose_section_the_book_lacks(self) -> None:
        self.index.write_bytes(_index([_case("lost", "Lost", ["7.7"])]))
        _lock, problems = self.lock()
        self.assertEqual(len(problems), 1)
        self.assertIn("section 7.7", problems[0])
        self.assertFalse((self.root / crossbook.LOCK_NAME).exists())

    def test_check_fails_when_the_manuscript_drops_a_case_section(self) -> None:
        self.lock()
        chapter = self.root / "manuscript/chapters/ch01.qmd"
        chapter.write_text(CHAPTER.replace("## 1.2 Worked Example", "## 1.4 Worked Example"), encoding="utf-8")
        result = crossbook.check_book(self.root)
        self.assertFalse(result.ok)
        self.assertIn("section 1.2", str(result.issues[0]))

    def test_drift_reports_new_moved_and_gone_cases(self) -> None:
        self.lock()
        self.index.write_bytes(_index([_case("sale", "The sale", ["1.3"]), _case("new", "New", ["1.1"])]))
        notes = crossbook.check_drift(self.root, registry=str(self.registry), catalog=str(self.catalog))
        self.assertIn("My worked cases: new case 'New' (1.1)", notes)
        self.assertIn("My worked cases: case 'First | case' is gone", notes)
        self.assertIn("My worked cases: case 'The sale' moved from 1.2 to 1.3", notes)

    def test_a_book_without_companions_locks_none(self) -> None:
        self.registry.write_text("books:\n  MY:\n    slug: my-handbook\n", encoding="utf-8")
        lock, problems = self.lock()
        self.assertEqual((lock["companions"], problems), ([], []))

    def test_companions_come_from_the_coreforge_registry_when_not_listed(self) -> None:
        found = companions.load_companions({"books": {"SW": {"slug": "software-architecture-handbook"},
                                                      "MY": {"slug": "my-handbook"}}})
        self.assertEqual(found, {"SW": [{
            "title": "Software architecture cases",
            "site": "https://cesarcastrocuba.github.io/docforge-software-architecture/",
            "repository": "https://github.com/cesarcastrocuba/docforge-software-architecture"}]})
        self.assertEqual(companions.load_companions({"books": {"SW": {"slug": "software-architecture-handbook"}},
                                                     "companions": {}}), {})

    def test_registry_rejects_bad_companions(self) -> None:
        books = {"MY": {"slug": "my-handbook"}}
        for raw in ({"ZZ": [{"title": "t", "site": "https://a", "repository": "https://b"}]},
                    {"MY": []}, {"MY": [{"title": "t"}]},
                    {"MY": [{"title": "t", "site": "http://a", "repository": "https://b"}]}):
            with self.assertRaises(BuildError):
                companions.load_companions({"books": books, "companions": raw})

    def test_index_location_defaults_to_the_latest_release(self) -> None:
        site = {"title": "t", "site": "https://a/", "repository": "https://github.com/o/r.git"}
        self.assertEqual(companions.index_location(site),
                         "https://github.com/o/r/releases/latest/download/cases-index.json")
        with self.assertRaises(BuildError):
            companions.parse_index(b'{"schema": "other"}', "x")

    def test_build_links_sections_and_case_tables(self) -> None:
        lock, _ = self.lock()
        entries = ["manuscript/chapters/ch01.qmd", "manuscript/appendices/appendix-a.qmd"]
        self.assertEqual(companions.stage_case_links(self.root, entries, lock), 4)
        chapter = (self.root / entries[0]).read_text(encoding="utf-8")
        line = "*Developed as a case:* [The sale](https://example.org/cases/site/sale/index.html)."
        # At the end of 1.2, after its subsection and code, before 1.3.
        self.assertIn("```\n\n" + line + "\n\n## 1.3 Next", chapter)
        self.assertEqual(chapter.count("Developed as a case"), 1)
        appendix = (self.root / entries[1]).read_text(encoding="utf-8")
        self.assertIn("| Case | Problem | Worked case |\n| :--- | :--- | :--- |", appendix)
        self.assertIn("| 1.2 The sale | Peak load | [The sale](https://example.org/cases/site/sale/index.html) |", appendix)
        self.assertIn("| A.1 First case | Something | [First \\| case](https://example.org/cases/site/first/index.html) |", appendix)
        self.assertIn("| 1.3 Next | Nothing developed | — |", appendix)
        self.assertIn("| Area | Value |\n", appendix)
        self.assertIn("Text.\n\n*Developed as a case:* [First \\| case]", appendix)

    def test_several_cases_share_one_line_and_sites_label_the_cover(self) -> None:
        lock = {"companions": [{"title": "A cases", "site": "https://a/", "cases": [
            {"title": "One", "url": "https://a/1", "sections": ["1.1"]},
            {"title": "Two", "url": "https://a/2", "sections": ["1.1"]}]}]}
        line = companions.case_line(companions.cases_by_section(lock)["1.1"])
        self.assertEqual(line, "*Developed as cases:* [One](https://a/1); [Two](https://a/2).")
        self.assertEqual(companions.site_links(lock), [("Worked cases", "https://a/")])
        lock["companions"].append({"title": "B cases", "site": "https://b/", "cases": []})
        self.assertEqual(companions.site_links(lock), [("A cases", "https://a/"), ("B cases", "https://b/")])
        self.assertEqual(companions.site_links(None), [])

    def test_reading_site_cover_and_header_link_the_case_site(self) -> None:
        from handbookforge import reading_site

        bc = {"navbar": {"right": [{"text": "Source", "href": "https://github.com/o/r"}]}}
        reading_site._add_case_sites(bc, [("Worked cases", "https://a/")])
        reading_site._add_case_sites(bc, [("Worked cases", "https://a")])
        self.assertEqual(bc["navbar"]["right"][-1], {"text": "Worked cases", "href": "https://a/"})
        self.assertEqual(len(bc["navbar"]["right"]), 2)
        book = {"title": "My Handbook", "catalog": {"summary": "A summary."}}
        reading_site._write_cover(self.base, book, {}, "manuscript/chapters/ch01.qmd", "A. Author", "1.0.1",
                                  "2026-12-12", "Release", "CC BY-SA 4.0", {}, [("Worked cases", "https://a/")])
        cover = (self.base / "index.qmd").read_text(encoding="utf-8")
        self.assertIn('<a class="btn btn-outline-primary" href="https://a/">Worked cases</a>', cover)

    def test_portal_card_links_the_companion_sites_of_the_registry(self) -> None:
        from handbookforge import portal_markup

        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_portal import document_with_assets

        books = document_with_assets()["books"]
        books[0]["slug"] = "my-handbook"
        companions.attach_companions(books, self.registry)
        self.assertEqual(books[0]["companions"], [{"title": "My worked cases", "site": "https://example.org/cases/"}])
        html = portal_markup.card(books[0])
        self.assertIn('href="https://example.org/cases/"', html)
        self.assertIn(">Worked cases<", html)
        self.assertNotIn("Worked cases", portal_markup.card(document_with_assets()["books"][0]))


if __name__ == "__main__":
    unittest.main()
