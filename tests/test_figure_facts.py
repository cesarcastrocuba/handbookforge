"""Figures say only what the section that holds them says (check step ``figures``)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from handbookforge.figure_facts import dot_text, figure_problems, with_numbers, yaml_text

CHAPTER = """# 1 Example

## 1.1 Recovery {#sec-recovery}

Identity came back in 6 hours and fifty-two rules ran. [ISO/IEC 27001]{source=iso-iec-27001} applies.

![Figure 1.1 — Recovery](../../assets/diagrams/rendered/ch01-recovery.png){#fig-1-1}

## 1.2 Worked Example

Stores traded offline for 2 hours at 35% of throughput.
"""


def book(root: Path, figure: str, suffix: str = ".dot", facts: str = "") -> list[tuple[str, str]]:
    (root / "manuscript/chapters").mkdir(parents=True)
    (root / "manuscript/chapters/01.qmd").write_text(CHAPTER, encoding="utf-8")
    src = root / "assets/diagrams/src"
    src.mkdir(parents=True)
    (src / f"ch01-recovery{suffix}").write_text(figure, encoding="utf-8")
    if facts:
        (root / "assets/diagrams/facts.yaml").write_text(facts, encoding="utf-8")
    lock = {"sources": {"iso-iec-27001": {"kind": "standard", "label": "ISO/IEC 27001"},
                        "iso-iec-42001": {"kind": "standard", "label": "ISO/IEC 42001"}}, "products": {}}
    (root / "library.lock.json").write_text(json.dumps(lock), encoding="utf-8")
    return figure_problems(root, ["manuscript/chapters/01.qmd"])


class FigureFactsTests(unittest.TestCase):
    def test_text_of_dot_and_yaml_figures(self):
        self.assertEqual(dot_text('a [label="Identity\\n6 h"]; b [shape=box]'), "Identity 6 h")
        self.assertEqual(yaml_text({"type": "durations", "tasks": [{"label": "Identity", "start": 0, "end": 6}]}).strip(),
                         "Identity")

    def test_numbers_in_words_count(self):
        self.assertIn("fifty-two 52", with_numbers("fifty-two rules"))
        self.assertIn("two 2", with_numbers("for two hours"))

    def test_numbers_and_standards_from_the_section_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(book(Path(tmp), 'g { a [label="Identity in 6 h, 52 rules, ISO/IEC 27001"]; }'), [])

    def test_a_number_the_section_does_not_say_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            problems = book(Path(tmp), 'g { a [label="Identity in 8 h"]; }')
        self.assertEqual(len(problems), 1)
        self.assertIn("shows 8", problems[0][1])

    def test_a_standard_the_section_does_not_name_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            problems = book(Path(tmp), 'g { a [label="ISO/IEC 42001"]; }')
        self.assertIn("ISO/IEC 42001", problems[0][1])

    def test_facts_yaml_widens_the_scope(self):
        figure = "type: steps\nitems:\n  - {label: Offline 2 h, text: 35% of throughput}\n"
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(book(Path(tmp), figure, ".yaml"))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(book(Path(tmp), figure, ".yaml", 'ch01-recovery:\n  sections: ["1.2"]\n'), [])

    def test_an_unknown_section_in_facts_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            problems = book(Path(tmp), 'g { a [label="6 h"]; }', facts='ch01-recovery:\n  sections: ["9.9"]\n')
        self.assertIn("no section 9.9", problems[0][1])


if __name__ == "__main__":
    unittest.main()
