"""Standard profile 1.2.0: the chapter review (HF-DEC-015).

A chapter closes with a numbered "Chapter Review" section between its worked example and Further
Reading. It holds "Key Takeaways" (a bullet list) and then "Review Questions" (a numbered list),
each within the profile's item range. Profile 1.1.0 does not ask for it.
"""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from handbookforge.manuscript import validate_manuscript
from handbookforge.profile_resources import load_profile
from handbookforge.profiles import validate_profile
from handbookforge.validation import load_packaged_schema

import support


HEAD = """\
# 1. Synthetic Chapter

Introductory remarks.

::: {.callout-note appearance="simple" icon=false title="When to Use This Chapter"}
- Testing profile 1.2.0 rules.
:::

::: {.callout-tip appearance="simple" icon=false title="Key Takeaway"}
A chapter ends with a review before its further reading.
:::

## 1.1 First Section

**Definition.** A test definition.

**Purpose.** A test purpose.

**What it includes.** Test items.

**Why it is needed.** Test rationale.

**Example.** Test example.

::: {.callout-warning appearance="simple" icon=false title="Common Pitfall"}
Test pitfall.
:::

::: {.callout-important appearance="simple" icon=false title="Decision & Trade-off"}
Test trade-off.
:::

## 1.2 Worked Example — Synthetic Case

A concrete walkthrough of the synthetic case.

::: {.callout-note .review appearance="simple" icon=false title="Review Checklist — Synthetic"}
- Synthetic checklist item.
:::
"""

TAKEAWAYS = """\
### 1.3.1 Key Takeaways

- First takeaway, which wraps
  onto a second line.
- Second takeaway.
- Third takeaway.
"""

QUESTIONS = """\
### 1.3.2 Review Questions

1. Why does Section 1.1 close with a decision?
2. What does the case in Section 1.2 show?
3. When would you choose the other option?
"""

FURTHER = """\
## 1.4 Further Reading

- Synthetic reference item.
"""


def chapter(takeaways: str = TAKEAWAYS, questions: str = QUESTIONS, review_title: str = "1.3 Chapter Review") -> str:
    return f"{HEAD}\n## {review_title}\n\n{takeaways}\n{questions}\n{FURTHER}"


class Profile120Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.profile = load_profile("standard", "1.2.0")

    def tearDown(self) -> None:
        self._temp.cleanup()

    def _check(self, text: str, profile: dict | None = None):
        path = self.root / "chapter.qmd"
        path.write_text(text, encoding="utf-8")
        return validate_manuscript(path, profile or self.profile, "chapter")

    def _messages(self, text: str) -> str:
        result = self._check(text)
        self.assertFalse(result.ok)
        return " | ".join(issue.message for issue in result.issues)

    def test_packaged_profile_is_valid_and_declares_the_review(self) -> None:
        schema = load_packaged_schema("profile.schema.json")
        packaged = support.SRC / "handbookforge/profile_data/standard-1.2.0.yaml"
        self.assertTrue(validate_profile(packaged, schema).ok)
        ids = [element["id"] for element in self.profile["chapter"]["required_elements"]]
        self.assertLess(ids.index("chapter-review"), ids.index("further-reading"))
        self.assertEqual(self.profile["chapter"]["review"]["questions"]["max_items"], 5)

    def test_accepts_a_chapter_with_its_review(self) -> None:
        result = self._check(chapter())
        self.assertTrue(result.ok, [str(issue) for issue in result.issues])

    def test_accepts_unnumbered_review_subsections(self) -> None:
        text = chapter(
            TAKEAWAYS.replace("### 1.3.1 Key Takeaways", "### Key Takeaways"),
            QUESTIONS.replace("### 1.3.2 Review Questions", "### Review Questions"),
        )
        result = self._check(text)
        self.assertTrue(result.ok, [str(issue) for issue in result.issues])

    def test_requires_the_review(self) -> None:
        text = f"{HEAD}\n## 1.3 Further Reading\n\n- Synthetic reference item.\n"
        self.assertIn('missing chapter element "Chapter Review"', self._messages(text))

    def test_profile_110_does_not_require_the_review(self) -> None:
        text = f"{HEAD}\n## 1.3 Further Reading\n\n- Synthetic reference item.\n"
        result = self._check(text, load_profile("standard", "1.1.0"))
        self.assertTrue(result.ok, [str(issue) for issue in result.issues])

    def test_review_must_come_directly_before_further_reading(self) -> None:
        text = f"{HEAD}\n## 1.3 Further Reading\n\n- Item.\n\n## 1.4 Chapter Review\n\n{TAKEAWAYS}\n{QUESTIONS}"
        messages = self._messages(text)
        self.assertIn("must come directly before Further Reading", messages)
        self.assertIn("must be the last numbered section", messages)

    def test_review_must_follow_the_worked_example(self) -> None:
        text = chapter().replace("## 1.2 Worked Example — Synthetic Case", "## 1.2 Another Section")
        self.assertIn("missing chapter element", self._messages(text))

    def test_counts_questions_within_the_range(self) -> None:
        few = "### 1.3.2 Review Questions\n\n1. Only one?\n2. And two?\n"
        self.assertIn('"Review Questions" needs 3–5 numbered items, found 2', self._messages(chapter(questions=few)))
        many = "### 1.3.2 Review Questions\n\n" + "".join(f"{n}. Question {n}?\n" for n in range(1, 7))
        self.assertIn("found 6", self._messages(chapter(questions=many)))

    def test_takeaways_must_be_a_bullet_list(self) -> None:
        numbered = "### 1.3.1 Key Takeaways\n\n1. One.\n2. Two.\n3. Three.\n"
        self.assertIn('"Key Takeaways" needs 3–8 bullet items, found 0', self._messages(chapter(takeaways=numbered)))

    def test_requires_both_subsections_in_order(self) -> None:
        self.assertIn('titled "Review Questions", found 0', self._messages(chapter(questions="")))
        swapped = f"{HEAD}\n## 1.3 Chapter Review\n\n{QUESTIONS}\n{TAKEAWAYS}\n{FURTHER}"
        self.assertIn('"Key Takeaways" must come before "Review Questions"', self._messages(swapped))

    def test_review_is_not_checked_as_a_content_section(self) -> None:
        result = self._check(chapter())
        self.assertFalse(any("Definition" in issue.message for issue in result.issues))

    def test_review_title_as_plain_text_is_a_wrong_form(self) -> None:
        text = chapter().replace("## 1.3 Chapter Review\n", "**Chapter Review.** Below.\n")
        self.assertIn("Chapter Review", self._messages(text))

    def test_profile_rejects_review_ranges_and_missing_parts(self) -> None:
        schema = load_packaged_schema("profile.schema.json")
        document = support.copy_document(self.profile)
        document["chapter"]["review"]["questions"]["min_items"] = 9
        path = support.write_yaml(self.root / "inverted.yaml", document)
        result = validate_profile(path, schema)
        self.assertTrue(any("min_items 9 exceeds" in issue.message for issue in result.issues))

        document = support.copy_document(self.profile)
        document["chapter"].pop("review")
        path = support.write_yaml(self.root / "missing.yaml", document)
        result = validate_profile(path, schema)
        self.assertTrue(any("needs chapter.review" in issue.message for issue in result.issues))


if __name__ == "__main__":
    unittest.main()
