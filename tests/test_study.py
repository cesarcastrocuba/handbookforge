"""handbookforge study: study data from the standard callouts and the glossary (HF-DEC-010)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.study import SCHEMA, first_sentence, study_data, study_problems, write_study  # noqa: E402

BOOK = """schema_version: "1.0"
id: "sample-handbook"
title: "Sample Handbook"
catalog:
  slug: "sample-handbook"
manuscript:
  root: manuscript
  reading_order: manuscript/book.yml
repository:
  url: "https://github.com/example/sample"
"""

ORDER = """front:
  - front-matter/intro.qmd
chapters:
  - chapters/ch01-identity.qmd
appendices:
  - appendices/glossary.qmd
"""

CHAPTER = """# 1. Identity {#sec-identity}

::: {.callout-note appearance="simple" icon=false title="When to Use This Chapter"}
- Several directories exist and nobody owns the picture.
- Tokens are validated
  inconsistently.
:::

::: {.callout-tip appearance="simple" icon=false title="Key Takeaway"}
Design identity as a **fabric** with one source
per population.
:::

## 1.1 The Fabric {#sec-fabric}

### 1.1.1 Sources of Truth

::: {.callout-warning appearance="simple" icon=false title="Common Pitfall"}
Email address as the identifier. Emails change and are reassigned. Use a stable identifier.
:::

```markdown
::: {.callout-warning title="Common Pitfall"}
Not a pitfall: inside a code block.
:::
```

::: {.callout-important appearance="simple" icon=false title="Decision & Trade-off"}
Choose the target topology.

| Option | Choose when | Consequences |
| :--- | :--- | :--- |
| One cloud provider | Mostly cloud estate | One policy point; legacy needs bridging |
| Broker over several | Frequent acquisitions | Flexibility; one more component to run |
:::

::: {.callout-note .review appearance="simple" icon=false title="Review Checklist — Identity"}
- [ ] Each population has one authoritative source.
- [ ] Two-way trusts are justified
  or removed.
:::
"""

GLOSSARY = """# Appendix A — Glossary

| Term | Meaning | Defined in |
| :--- | :--- | :--- |
| AAL | Authenticator assurance level. | 1.1.1 |
| Broker | Mediates between providers, a \\| b. | 1.1, 2.3 |
| Ghost | Points nowhere. | 9.9 |

Text after the table.
"""


def make_book(root: Path, chapter: str = CHAPTER, glossary: str = GLOSSARY) -> Path:
    (root / "manuscript" / "chapters").mkdir(parents=True)
    (root / "manuscript" / "appendices").mkdir()
    (root / "manuscript" / "front-matter").mkdir()
    (root / "book.yaml").write_text(BOOK, encoding="utf-8")
    (root / "manuscript" / "book.yml").write_text(ORDER, encoding="utf-8")
    (root / "manuscript" / "front-matter" / "intro.qmd").write_text("# Introduction\n", encoding="utf-8")
    (root / "manuscript" / "chapters" / "ch01-identity.qmd").write_text(chapter, encoding="utf-8")
    (root / "manuscript" / "appendices" / "glossary.qmd").write_text(glossary, encoding="utf-8")
    return root


class StudyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_book(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_book_and_chapter(self) -> None:
        data = study_data(self.root, edition="1.2.0")
        self.assertEqual(data["schema"], SCHEMA)
        self.assertEqual(data["book"]["edition"], "1.2.0")
        self.assertEqual(data["book"]["slug"], "sample-handbook")
        [chapter] = data["chapters"]
        self.assertEqual((chapter["number"], chapter["title"], chapter["id"]), (1, "Identity", "sec-identity"))
        self.assertEqual(chapter["file"], "manuscript/chapters/ch01-identity.qmd")
        self.assertEqual(
            chapter["sections"],
            [
                {"section": "1.1", "title": "The Fabric", "id": "sec-fabric", "level": 2},
                {"section": "1.1.1", "title": "Sources of Truth", "level": 3},
            ],
        )

    def test_callouts_word_for_word(self) -> None:
        [chapter] = study_data(self.root)["chapters"]
        self.assertEqual(
            chapter["when_to_use"],
            ["Several directories exist and nobody owns the picture.", "Tokens are validated inconsistently."],
        )
        self.assertEqual(chapter["key_takeaway"], "Design identity as a fabric with one source per population.")
        [pitfall] = chapter["pitfalls"]
        self.assertEqual(pitfall["name"], "Email address as the identifier")
        self.assertEqual(pitfall["fix"], "Emails change and are reassigned. Use a stable identifier.")
        # A subsection without an anchor is linked through the anchored section above it.
        self.assertEqual(pitfall["where"], {"section": "1.1.1", "title": "Sources of Truth", "id": "sec-fabric"})
        [decision] = chapter["decisions"]
        self.assertEqual(decision["question"], "Choose the target topology.")
        self.assertEqual(
            decision["options"][1],
            {"option": "Broker over several", "choose_when": "Frequent acquisitions",
             "consequences": "Flexibility; one more component to run"},
        )
        self.assertEqual(
            chapter["review_checklist"],
            ["Each population has one authoritative source.", "Two-way trusts are justified or removed."],
        )

    def test_glossary_terms_go_to_their_chapters(self) -> None:
        data = study_data(self.root)
        self.assertEqual([t["term"] for t in data["glossary"]], ["AAL", "Broker", "Ghost"])
        self.assertEqual(data["glossary"][1]["meaning"], "Mediates between providers, a | b.")
        self.assertEqual(data["glossary"][1]["sections"], ["1.1", "2.3"])
        self.assertEqual([t["term"] for t in data["chapters"][0]["terms"]], ["AAL", "Broker"])

    def test_problems_name_what_a_product_would_miss(self) -> None:
        problems = study_problems(study_data(self.root))
        self.assertIn('glossary term "Ghost" points to section 9.9, which does not exist', problems)
        self.assertIn('glossary term "Broker" points to section 2.3, which does not exist', problems)
        bare = Path(self.tmp.name) / "bare"
        make_book(bare, chapter="# 1. Bare\n\n## 1.1 Only\n", glossary="# Glossary\n")
        problems = study_problems(study_data(bare))
        self.assertIn('chapter 1: no "Key Takeaway"', problems)
        self.assertIn("no glossary table (| Term | Meaning | Defined in |) in the appendices or back matter", problems)

    def test_checklist_with_ballot_boxes(self) -> None:
        chapter = CHAPTER.replace("- [ ] Each population", "☐  Each population").replace(
            "- [ ] Two-way trusts are justified\n  or removed.", "\n☐  Two-way trusts are justified or removed."
        )
        bare = Path(self.tmp.name) / "boxes"
        make_book(bare, chapter=chapter)
        [found] = study_data(bare)["chapters"]
        self.assertEqual(len(found["review_checklist"]), 2)

    def test_written_json_is_stable(self) -> None:
        out = Path(self.tmp.name) / "build" / "study.json"
        write_study(study_data(self.root), out)
        first = out.read_bytes()
        write_study(study_data(self.root), out)
        self.assertEqual(first, out.read_bytes())
        self.assertEqual(json.loads(first)["schema"], SCHEMA)

    def test_sections_carry_their_first_sentence_and_chapters_their_infographic(self) -> None:
        chapter = CHAPTER.replace("## 1.1 The Fabric {#sec-fabric}\n", "## 1.1 The Fabric {#sec-fabric}\n\n"
                                  "A **fabric** joins the directories. It has owners.\n")
        root = Path(self.tmp.name) / "other"
        make_book(root, chapter)
        [data] = study_data(root)["chapters"]
        self.assertEqual(data["sections"][0]["summary"], "A fabric joins the directories.")
        self.assertNotIn("summary", data["sections"][1])
        self.assertIn("infographic", data)

    def test_first_sentence(self) -> None:
        self.assertEqual(first_sentence("One. Two three."), ("One.", "Two three."))
        self.assertEqual(first_sentence("Only one"), ("Only one", ""))


if __name__ == "__main__":
    unittest.main()
