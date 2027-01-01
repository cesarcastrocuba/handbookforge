"""handbookforge catalogs: appendices generated from callouts and a pattern source (HF-DEC-008)."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.catalogs import CatalogError, catalog_problems, generate, load_config  # noqa: E402
from handbookforge.forge import catalog_check_problems  # noqa: E402

CHAPTER = """# Chapter 2: Integration

## 2.1 Messaging

::: {.callout-warning title="Common Pitfall"}
Shared databases couple teams. They also hide contracts.
:::

## 2.2 Choosing

Event sourcing is discussed here.

::: {.callout-note title="Decision & Trade-off"}
Sync or async calls?

| Option | When |
| --- | --- |
| Synchronous | Low latency |
| Asynchronous | Decoupling |
:::
"""

CONFIG = """appendices:
  - output: appendices/anti.qmd
    heading: "Appendix A — Anti-Patterns"
    prefix: A
    intro: Intro text.
    callout: Common Pitfall
    columns: [Anti-pattern, Section]
    caption: "Anti-patterns from Chapter {number}"
  - output: appendices/decisions.qmd
    heading: "Appendix B — Decisions"
    prefix: B
    callout: Decision & Trade-off
    entry: decision
    caption: "Decisions from Chapter {number}"
  - output: appendices/patterns.qmd
    heading: "Appendix C — Patterns"
    prefix: C
    patterns: patterns.yaml
    caption: "Patterns for {group}"
"""

PATTERNS = """Data Patterns:
  - {name: Event sourcing, problem: Lost history, section: '2.2'}
"""


class CatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "manuscript/chapters").mkdir(parents=True)
        (self.root / "manuscript/chapters/ch02-integration.qmd").write_text(CHAPTER, encoding="utf-8")
        (self.root / "catalogs.yaml").write_text(CONFIG, encoding="utf-8")
        (self.root / "patterns.yaml").write_text(PATTERNS, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_generates_the_three_kinds(self) -> None:
        texts, errors = generate(self.root)
        self.assertEqual(errors, [])
        anti = texts[self.root / "appendices/anti.qmd"]
        self.assertEqual(
            anti,
            "# Appendix A — Anti-Patterns\n\nIntro text.\n\n## A.1 Chapter 2: Integration\n\n"
            "| Anti-pattern | Section |\n| :--- | :--- |\n| Shared databases couple teams. | 2.1 |\n\n"
            ": Anti-patterns from Chapter 2\n",
        )
        decisions = texts[self.root / "appendices/decisions.qmd"]
        self.assertIn("| Sync or async calls? | Synchronous; Asynchronous | 2.2 |", decisions)
        patterns = texts[self.root / "appendices/patterns.qmd"]
        self.assertIn("## C.1 Data Patterns", patterns)
        self.assertIn(": Patterns for data patterns", patterns)

    def test_write_then_check_then_drift(self) -> None:
        self.assertEqual(len(catalog_problems(self.root)), 3)
        self.assertEqual(catalog_problems(self.root, write=True), [])
        self.assertEqual(catalog_problems(self.root), [])
        chapter = self.root / "manuscript/chapters/ch02-integration.qmd"
        chapter.write_text(CHAPTER.replace("Shared databases", "Shared schemas"), encoding="utf-8")
        self.assertEqual(catalog_problems(self.root), [("appendices/anti.qmd", "out of date; run `handbookforge catalogs`")])

    def test_pattern_must_stay_in_its_section(self) -> None:
        (self.root / "patterns.yaml").write_text(PATTERNS.replace("'2.2'", "'2.1'"), encoding="utf-8")
        problems = catalog_problems(self.root, write=True)
        self.assertIn(("catalogs.yaml", 'Event sourcing: "Event sourcing" not found in section 2.1'), problems)
        self.assertFalse((self.root / "appendices/anti.qmd").exists(), "nothing is written while a pattern is wrong")

    def test_config_is_validated_and_optional(self) -> None:
        (self.root / "catalogs.yaml").write_text("appendices:\n  - output: x.qmd\n", encoding="utf-8")
        with self.assertRaises(CatalogError):
            load_config(self.root)
        (self.root / "catalogs.yaml").unlink()
        self.assertIsNone(load_config(self.root))
        self.assertEqual(generate(self.root), ({}, []))

    def test_blocks_parts_name_rest_solutions_and_outro(self) -> None:
        chapter = self.root / "manuscript/chapters/ch02-integration.qmd"
        chapter.write_text(CHAPTER.replace("# Chapter 2: Integration", "# Chapter 2: Integration {#sec-integration}"), encoding="utf-8")
        (self.root / "patterns.yaml").write_text(
            "Data Patterns:\n  - {name: Event sourcing, problem: Lost history, solution: Store events, section: '2.1, 2.2',"
            " match: Event sourcing}\n",
            encoding="utf-8",
        )
        (self.root / "catalogs.yaml").write_text(
            """appendices:
  - output: appendices/both.qmd
    heading: "Appendix E — Patterns and Anti-Patterns"
    prefix: E
    blocks:
      - patterns: patterns.yaml
        columns: [Pattern, Problem it solves, Solution in brief, Section]
        caption: "Patterns for {group}"
      - callout: Common Pitfall
        entry: name-rest
        columns: [Anti-pattern, Why it hurts, Section]
        group: part
        parts: [{title: "Part I — Basics", chapters: [1, 3]}]
        title: "Anti-Patterns in {part}"
        caption: "Anti-patterns from Chapters {first}–{last}"
    outro: "## {next} Using this catalog\n\nRead it by part."
""",
            encoding="utf-8",
        )
        texts, errors = generate(self.root)
        self.assertEqual(errors, [])
        text = texts[self.root / "appendices/both.qmd"]
        self.assertIn("| Event sourcing | Lost history | Store events | 2.1, 2.2 |", text)
        self.assertIn("## E.2 Anti-Patterns in Part I — Basics", text)
        self.assertIn("| Shared databases couple teams | They also hide contracts. | 2.1 |", text)
        self.assertIn(": Anti-patterns from Chapters 1–3", text)
        self.assertIn("## E.3 Using this catalog", text)
        self.assertNotIn("{#sec-integration}", text)

    def test_check_step_reports_stale_appendices(self) -> None:
        problems = catalog_check_problems(self.root)
        self.assertEqual({p.file for p in problems}, {"appendices/anti.qmd", "appendices/decisions.qmd", "appendices/patterns.qmd"})
        self.assertEqual({p.code for p in problems}, {"catalogs"})


if __name__ == "__main__":
    unittest.main()
