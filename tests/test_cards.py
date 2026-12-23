"""Reference cards of the book and its chapters (HF-DEC-017)."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.cards import (
    CardError,
    _insert_after,
    _insert_objectives,
    book_card,
    candidates,
    chapter_card,
    choose_shapes,
)

CHAPTER = """# 2. Event Design

Event design decides which facts a system publishes and who may rely on them.

::: {.callout-note appearance="simple" icon=false title="When to Use This Chapter"}
- Designing a new event stream.
- Reviewing a contract between two teams.
:::

::: {.callout-tip appearance="simple" icon=false title="Key Takeaway"}
An event is a promise to every consumer. Keep it small.
:::

## 2.1 Facts and Commands

**Definition.** A fact states what happened; a command asks for something to happen.

| Kind | Meaning | Owner |
| :--- | :--- | :--- |
| Fact | Something that happened | Producer |
| Command | A request to act | Consumer |
| Query | A question with no side effect | Consumer |

: Kinds of message and who owns them

## 2.2 Schemas

**Definition.** A schema is the contract of an event.

| Level | Guarantee | Typical use |
| :--- | :--- | :--- |
| Level 1 | Fields exist | Internal streams |
| Level 2 | Types are checked | Shared streams |
| Level 3 | Compatibility is enforced | Public streams |

: Schema levels

## 2.3 Delivery

**Definition.** Delivery is how an event reaches its consumers.

## 2.4 Chapter Review

### 2.4.1 Key Takeaways

- An event is a promise to every consumer.
- Schemas carry the contract.

### 2.4.2 Review Questions

1. What is a fact? (Section 2.1)
"""

STUDY_CHAPTER = {
    "number": 2,
    "title": "Event Design",
    "file": "manuscript/chapters/ch02.qmd",
    "key_takeaway": "An event is a promise to every consumer. Keep it small.",
    "sections": [
        {"section": "2.1", "title": "Facts and Commands", "level": 2,
         "text": ["**Definition.** A fact states what happened; a command asks for something to happen."]},
        {"section": "2.2", "title": "Schemas", "level": 2,
         "text": ["**Definition.** A schema is the contract of an event."]},
        {"section": "2.3", "title": "Delivery", "level": 2,
         "text": ["**Definition.** Delivery is how an event reaches its consumers."]},
        {"section": "2.4", "title": "Chapter Review", "level": 2, "text": []},
    ],
    "decisions": [],
}



INTRO = """# Introduction {.unnumbered}

## Purpose

This handbook is a reference for event design. It is short.

## Objectives

The handbook aims to help an architect:

1. Design events.
2. Review contracts.

## Structure of the Handbook

- **Foundations (Chapters 1–2):** facts, commands and schemas.

## Audience

| Profile | What they use it for | Start with |
| :--- | :--- | :--- |
| Architect | Design | 1, 2 |
| Developer | Contracts | 2 |
| Reviewer | Reviews | 2.2 |

: Readers
"""


class CardTests(unittest.TestCase):
    def test_candidates_follow_what_the_chapter_holds(self):
        assert candidates(STUDY_CHAPTER, CHAPTER.splitlines()) == ["levels", "table", "steps"]
        with_decision = {**STUDY_CHAPTER, "decisions": [{"question": "Q?", "options": [
            {"option": "A", "choose_when": "a", "consequences": "x"},
            {"option": "B", "choose_when": "b", "consequences": "y"}]}]}
        assert candidates(with_decision, CHAPTER.splitlines())[:2] == ["levels", "compare"]


    def test_shapes_do_not_repeat_the_two_chapters_before(self):
        every = ["compare", "table", "steps"]
        chosen = choose_shapes({n: every for n in range(1, 7)}, {})
        assert [chosen[n] for n in range(1, 7)] == ["compare", "table", "steps", "compare", "table", "steps"]
        # A chapter with one possible shape keeps it; a fixed shape wins.
        chosen = choose_shapes({1: ["table"], 2: ["table"], 3: every}, {3: "table"})
        assert chosen == {1: "table", 2: "table", 3: "table"}


    def test_chapter_card_quotes_the_chapter(self):
        card = chapter_card(STUDY_CHAPTER, CHAPTER, "levels", book="Events Handbook", edition="1.0.0",
                            orientation="landscape")
        assert card["subtitle"] == "An event is a promise to every consumer."
        # The pyramid's top is the table's last (highest) level.
        assert [i["label"] for i in card["levels"]["items"]] == ["Level 3", "Level 2", "Level 1"]
        kinds = [p["kind"] for p in card["panels"]]
        assert kinds == ["info", "takeaways", "when"]
        assert [c["text"] for c in card["chips"]] == ["2.1 Facts and Commands", "2.2 Schemas", "2.3 Delivery"]
        steps = chapter_card(STUDY_CHAPTER, CHAPTER, "steps", book="Events Handbook", edition="1.0.0",
                             orientation="portrait")
        # The unit's "Definition." label is left out; the printed card leaves out what the page shows.
        assert steps["steps"]["items"][0]["text"] == "A fact states what happened; a command asks for something to happen."
        assert [p["kind"] for p in steps["panels"]] == ["takeaways"] and "chips" not in steps


    def test_a_card_never_carries_words_the_chapter_does_not_have(self):
        changed = {**STUDY_CHAPTER, "key_takeaway": "Events are always cheap."}
        with self.assertRaisesRegex(CardError, "not found in the manuscript"):
            chapter_card(changed, CHAPTER, "table", book="B", edition="1", orientation="landscape")



    def test_book_card_reads_the_introduction(self):
        chapters = {1: ("Messaging Basics", "../chapters/ch01.html"), 2: ("Event Design", "../chapters/ch02.html")}
        card = book_card(INTRO, chapters, book="Events Handbook", edition="1.0.0", orientation="landscape")
        assert card["subtitle"] == "This handbook is a reference for event design."
        assert card["phases"][0]["steps"][1] == {"label": "Event Design", "number": "2", "icon": card["phases"][0]["steps"][1]["icon"],
                                                  "link": "../chapters/ch02.html"}
        assert [p["title"] for p in card["panels"]] == ["Objectives", "Start with"]
        assert book_card(INTRO, chapters, book="E", edition="1", orientation="portrait")["panels"] == []
        with self.assertRaisesRegex(CardError, "do not exist"):
            book_card(INTRO, {1: ("Messaging Basics", "")}, book="E", edition="1", orientation="landscape")


    def test_cards_go_after_the_when_box_and_the_objectives(self):
        marker = re.compile(r'^:::.*title="When to Use This Chapter"')
        placed = _insert_after(CHAPTER, marker, "CARD", r"^:::\s*$")
        assert placed.index("CARD") > placed.index("- Reviewing a contract") and placed.index("CARD") < placed.index("Key Takeaway")
        placed = _insert_objectives(INTRO, "CARD")
        assert placed.index("2. Review contracts.") < placed.index("CARD") < placed.index("## Structure")


if __name__ == "__main__":
    unittest.main()
