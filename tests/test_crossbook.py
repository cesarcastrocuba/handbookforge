"""Keyed cross-book references: index, lock, check and rendering (crossbook.py)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401
from handbookforge import crossbook  # noqa: E402
from handbookforge.build_types import BuildError  # noqa: E402

TARGET_CHAPTER = """# 1. Foundations {#sec-foundations}

## 1.1 Drivers {#sec-drivers}

Text.

### 1.1.1 Quality Attributes

## 1.2 Trade-offs

Text.
"""

TARGET_APPENDIX = """# Appendix A — Cases

## A.1 First Case

Text.
"""


def _book(root: Path, book_id: str, chapters: dict[str, str], appendices: dict[str, str] | None = None,
          links: bool = True) -> Path:
    (root / "manuscript/chapters").mkdir(parents=True)
    (root / "manuscript/appendices").mkdir(parents=True)
    for name, text in chapters.items():
        (root / "manuscript/chapters" / name).write_text(text, encoding="utf-8")
    for name, text in (appendices or {}).items():
        (root / "manuscript/appendices" / name).write_text(text, encoding="utf-8")
    order = {"chapters": [f"chapters/{n}" for n in chapters],
             "appendices": [f"appendices/{n}" for n in (appendices or {})]}
    (root / "manuscript/book.yml").write_text(json.dumps(order), encoding="utf-8")
    publication = {"cross_reference_links": links, "formats": ["html"]}
    (root / "book.yaml").write_text(json.dumps({
        "id": book_id,
        "manuscript": {"root": "manuscript", "reading_order": "manuscript/book.yml"},
        "publication": publication,
    }), encoding="utf-8")
    return root


class CrossBookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.base = Path(self.scratch.name)
        target = _book(self.base / "target", "target-handbook",
                       {"ch01-foundations.qmd": TARGET_CHAPTER},
                       {"appendix-a-cases.qmd": TARGET_APPENDIX})
        self.source_zip = self.base / "book-source.zip"
        with zipfile.ZipFile(self.source_zip, "w") as archive:
            for path in sorted(target.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(target).as_posix())
            archive.writestr("../escape.qmd", "ignored")
        self.catalog = self.base / "catalog.json"
        self.catalog.write_text(json.dumps({"books": [{
            "slug": "target-handbook",
            "reading_url": "https://example.org/target/",
            "latest_release": {"version": "2.0.0", "tag": "v2.0.0",
                               "assets": {"source": str(self.source_zip)}},
        }]}), encoding="utf-8")
        self.registry = self.base / "xref-books.yaml"
        self.registry.write_text("books:\n  TG:\n    slug: target-handbook\n", encoding="utf-8")

    def test_index_uses_explicit_ids_then_numbers(self) -> None:
        index = crossbook.section_index(self.base / "target")
        sections = index["sections"]
        self.assertEqual(sections["1"]["id"], "sec-foundations")
        self.assertEqual(sections["1.1"]["id"], "sec-drivers")
        self.assertEqual(sections["1.1.1"]["id"], "sec_1_1_1")
        self.assertEqual(sections["1.2"]["id"], "sec_1_2")
        self.assertEqual(sections["A"]["id"], "sec_app_a")
        self.assertEqual(sections["A.1"]["page"], "manuscript/appendices/appendix-a-cases.html")
        self.assertEqual(sections["1.2"]["page"], "manuscript/chapters/ch01-foundations.html")

    def test_index_refuses_a_book_without_stable_anchors(self) -> None:
        root = _book(self.base / "plain", "plain", {"ch01.qmd": TARGET_CHAPTER}, links=False)
        with self.assertRaises(BuildError):
            crossbook.section_index(root)

    def test_references_skip_code_and_attributes(self) -> None:
        text = ("Prose {TG:1.1} and [the cases]({TG:A.1}).\n\n`{TG:9.9}` stays.\n\n"
                "```\n{TG:9.8}\n```\n\n## Heading {#sec-x .unnumbered}\n<!-- {TG:9.7} -->\n")
        found = [reference for _line, reference in crossbook.find_references(text)]
        self.assertEqual(found, ["TG:1.1", "TG:A.1"])

    def _citing_book(self, prose: str) -> Path:
        return _book(self.base / "citing", "citing", {"ch01.qmd": "# 1. Intro\n\n" + prose + "\n"})

    def test_lock_check_and_render(self) -> None:
        root = self._citing_book("See {TG:1.2}, {TG:#sec-drivers}, {TG:1} and [the case]({TG:A.1}).")
        self.assertFalse(crossbook.check_book(root).ok)  # no lock yet
        lock, problems = crossbook.write_lock(root, registry=str(self.registry), catalog=str(self.catalog))
        self.assertEqual(problems, [])
        self.assertEqual(lock["books"]["TG"]["edition"], "2.0.0")
        self.assertEqual(lock["targets"]["TG:#sec-drivers"]["number"], "1.1")
        self.assertTrue(crossbook.check_book(root).ok)
        rendered = crossbook.render_references((root / "manuscript/chapters/ch01.qmd").read_text(),
                                               crossbook.read_lock(root))
        self.assertIn("[Section 1.2](https://example.org/target/manuscript/chapters/"
                      "ch01-foundations.html#sec_1_2)", rendered)
        self.assertIn("[Section 1.1](https://example.org/target/manuscript/chapters/"
                      "ch01-foundations.html#sec-drivers)", rendered)
        self.assertIn("[Chapter 1](https://example.org/target/manuscript/chapters/"
                      "ch01-foundations.html#sec-foundations)", rendered)
        self.assertIn("[the case](https://example.org/target/manuscript/appendices/"
                      "appendix-a-cases.html#sec_a_1)", rendered)
        self.assertNotIn("{TG:", rendered)
        self.assertEqual(crossbook.check_drift(root, registry=str(self.registry),
                                               catalog=str(self.catalog)), [])

    def test_a_reference_names_its_book_unless_the_sentence_does(self) -> None:
        root = self._citing_book("Ports are in {TG:1.2}. The *Target Guide* covers drivers in {TG:1}, "
                                 "and {TG:1.1} too.")
        lock, problems = crossbook.write_lock(root, registry=str(self.registry), catalog=str(self.catalog))
        self.assertEqual(problems, [])
        lock["books"]["TG"]["title"] = "Target Guide Handbook"
        rendered = crossbook.render_references((root / "manuscript/chapters/ch01.qmd").read_text(), lock)
        self.assertIn("Ports are in [Section 1.2 of the *Target Guide Handbook*](", rendered)
        self.assertIn("covers drivers in [Chapter 1](", rendered)
        self.assertIn("and [Section 1.1](", rendered)
        wrapped = crossbook.render_references("The *Target Guide* covers the drivers\n(see {TG:1.1}).\n\n{TG:1}.\n", lock)
        self.assertIn("(see [Section 1.1](", wrapped)
        self.assertIn("[Chapter 1 of the *Target Guide Handbook*](", wrapped)
        titles = crossbook.book_titles(lock)
        self.assertEqual(crossbook.plain_references("The *Target Guide*\ncovers {TG:1.1}.\n\n{TG:1}.", titles),
                         "The *Target Guide*\ncovers Section 1.1.\n\nChapter 1 of the *Target Guide Handbook*.")
        self.assertEqual(crossbook.plain_references("{TG:1.2} starts it. Then {TG:1.1} and {TG:2}.", titles),
                         "Section 1.2 of the *Target Guide Handbook* starts it. Then Section 1.1 of the "
                         "*Target Guide Handbook* and Chapter 2.")

    def test_missing_section_and_unknown_key_fail_the_lock(self) -> None:
        root = self._citing_book("See {TG:7.4} and {ZZ:1.1}.")
        lock, problems = crossbook.write_lock(root, registry=str(self.registry), catalog=str(self.catalog))
        self.assertEqual(len(problems), 2)
        self.assertTrue(any(problem.startswith("TG:7.4: no such section") for problem in problems))
        self.assertTrue(any(problem.startswith("ZZ: not in the book registry") for problem in problems))
        self.assertFalse((root / crossbook.LOCK_NAME).exists())

    def test_check_names_a_reference_added_after_the_lock(self) -> None:
        root = self._citing_book("See {TG:1.2}.")
        crossbook.write_lock(root, registry=str(self.registry), catalog=str(self.catalog))
        chapter = root / "manuscript/chapters/ch01.qmd"
        chapter.write_text(chapter.read_text() + "\nAlso {TG:1.1}.\n")
        result = crossbook.check_book(root)
        self.assertEqual(len(result.issues), 1)
        self.assertIn("{TG:1.1}", result.issues[0].message)
        with self.assertRaises(BuildError):
            crossbook.render_references(chapter.read_text(), crossbook.read_lock(root), "ch01.qmd")

    def test_drift_reports_a_renumbered_target(self) -> None:
        root = self._citing_book("See {TG:1.2}.")
        crossbook.write_lock(root, registry=str(self.registry), catalog=str(self.catalog))
        moved = _book(self.base / "moved", "target-handbook", {
            "ch01-foundations.qmd": TARGET_CHAPTER.replace("## 1.2 Trade-offs", "## 1.2 Costs")})
        moved_zip = self.base / "moved.zip"
        with zipfile.ZipFile(moved_zip, "w") as archive:
            for path in sorted(moved.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(moved).as_posix())
        catalog = json.loads(self.catalog.read_text())
        catalog["books"][0]["latest_release"] = {"version": "3.0.0", "tag": "v3.0.0",
                                                 "assets": {"source": str(moved_zip)}}
        self.catalog.write_text(json.dumps(catalog))
        notes = crossbook.check_drift(root, registry=str(self.registry), catalog=str(self.catalog))
        self.assertIn("TG: locked 2.0.0, registry now names 3.0.0", notes)
        self.assertTrue(any(note.startswith("TG:1.2: now 1.2") for note in notes))

    def test_registry_rejects_bad_keys_and_entries(self) -> None:
        bad = self.base / "bad.yaml"
        bad.write_text("books:\n  sa:\n    slug: x\n")
        with self.assertRaises(BuildError):
            crossbook.load_registry(str(bad))
        bad.write_text("books:\n  SA:\n    repository: https://github.com/o/r\n")
        with self.assertRaises(BuildError):
            crossbook.load_registry(str(bad))

    def test_draft_entry_uses_codeload(self) -> None:
        book = crossbook.describe_book("SEC1", {
            "repository": "https://github.com/owner/handbook-security", "ref": "main",
            "reading_url": "https://owner.github.io/handbook-security/"}, None)
        self.assertEqual(book["source"], "https://codeload.github.com/owner/handbook-security/zip/main")
        with self.assertRaises(BuildError):
            crossbook.describe_book("X", {"repository": "http://evil.example/r", "ref": "main",
                                          "reading_url": "https://x/"}, None)


if __name__ == "__main__":
    unittest.main()
