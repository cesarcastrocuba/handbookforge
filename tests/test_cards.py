"""Reference cards of the book and its chapters (HF-DEC-017)."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.cards import (
    CARDS_PAGE,
    CardError,
    _tables,
    add_cards_nav,
    cards_index_html,
    book_card,
    candidates,
    chapter_card,
    choose_shapes,
    write_video_card,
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

MORE = """
## 2.5 Rollout

| Moment | Step | Who |
| :--- | :--- | :--- |
| Day 1 | Draft the schema | Producer team |
| Week 2 | Publish to staging | Platform team |
| Month 3 | Retire the old event | Producer team |

: Rollout of a new event

| Hop | p99 latency | Note | See |
| :--- | :--- | :--- | :--- |
| Publish | 40 ms | Broker in region | 2.3 |
| Deliver | 120 ms | Includes retries | 2.3 |

: Latency of one event

::: {.callout-note appearance="simple" icon=false title="Review Checklist — Event Design"}
- [ ] Every event has an owner.
- [ ] Every schema has a level.
- [ ] Old versions have an end\\_of\\_life date.
:::
"""
CASE = """
Each consumer reads a different part, as the table shows.

| Consumer | Reads | Owner |
| :--- | :--- | :--- |
| Billing | Totals | Finance |
| Shipping | Lines | Logistics |
| Search | Titles | Catalogue |

## 2.6 Worked Example — Splitting the Order Event {#sec-order-worked-example}

**Context and constraints.** The order event carried every field the shop had ever needed, and
twelve teams consumed it.

**Alternatives considered.** Two options were compared. One event per change was the other.

**Step 1 — Inventory.** The team listed every consumer.

The rollout went as follows.

- Hour 1: the new events were published beside the old one.
- Hour 4: the first consumer switched.
- Hour 9: the old event stopped.

**Outcome.** The order event was split into three smaller events with one owner each.

**Failure scenario.** A consumer that nobody had listed kept reading the old event until it stopped.
"""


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


    def test_shapes_do_not_repeat_the_chapters_just_before(self):
        every = ["compare", "table", "steps", "checklist"]
        chosen = choose_shapes({n: every for n in range(1, 9)}, {})
        assert [chosen[n] for n in range(1, 9)] == every + every
        # With fewer shapes than the window, the oldest one comes back first.
        chosen = choose_shapes({n: every[:3] for n in range(1, 5)}, {})
        assert [chosen[n] for n in range(1, 5)] == ["compare", "table", "steps", "compare"]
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
        # The unit's "Definition." label is left out; every edition keeps the three boxes.
        assert steps["steps"]["items"][0]["text"] == "A fact states what happened; a command asks for something to happen."
        assert [p["kind"] for p in steps["panels"]] == ["info", "takeaways", "when"] and "chips" not in steps


    def test_timeline_stats_cycle_and_checklist_come_from_the_chapter(self):
        chapter = CHAPTER.replace("An event is a promise to every consumer. Keep it small.",
                                  "An event is a promise. Keep it small; version it. Retire it on a date.") + MORE
        study = {**STUDY_CHAPTER, "key_takeaway": "An event is a promise. Keep it small; version it. Retire it on a date."}
        assert candidates(study, chapter.splitlines()) == [
            "levels", "timeline", "stats", "cycle", "table", "steps", "checklist"]

        def card(shape):
            return chapter_card(study, chapter, shape, book="B", edition="1", orientation="portrait")

        timeline = card("timeline")["timeline"]
        assert [m["when"] for m in timeline["items"]] == ["Day 1", "Week 2", "Month 3"]
        assert timeline["items"][0] == {"when": "Day 1", "title": "Draft the schema", "text": "Producer team"}
        stats = card("stats")["stats"]
        # The figures come from the first column of short numbers; the "See" column is a cross-reference.
        assert stats["measure"] == "p99 latency" and [f["value"] for f in stats["items"]] == ["40 ms", "120 ms"]
        assert stats["items"][0] == {"value": "40 ms", "label": "Publish", "note": "Broker in region"}
        assert card("cycle")["cycle"]["items"] == ["An event is a promise.", "Keep it small", "version it.",
                                                   "Retire it on a date."]
        checklist = card("checklist")["checklist"]
        assert checklist["caption"] == "Review Checklist — Event Design" and len(checklist["items"]) == 3
        assert checklist["items"][2] == "Old versions have an end_of_life date."

    def test_case_introduced_tables_and_listed_moments(self):
        takeaway = "Design events as promises: " + "keep each one small and owned by one team, " * 8 + "and retire it."
        chapter = CHAPTER.replace("An event is a promise to every consumer. Keep it small.", takeaway) + CASE
        lines = chapter.splitlines()
        study = {**STUDY_CHAPTER, "key_takeaway": takeaway}
        assert "case" in candidates(study, lines) and "timeline" in candidates(study, lines)

        def card(shape):
            return chapter_card(study, chapter, shape, book="B", edition="1", orientation="landscape")

        case = card("case")["case"]
        assert case["caption"] == "Splitting the Order Event"
        # The numbered step is left out; a part that opens briefly takes its next sentence too.
        assert [p["label"] for p in case["items"]] == ["Context and constraints", "Alternatives considered",
                                                       "Outcome", "Failure scenario"]
        assert case["items"][1]["text"] == "Two options were compared. One event per change was the other."
        timeline = card("timeline")["timeline"]
        assert timeline["caption"] == "The rollout went as follows."
        assert [m["when"] for m in timeline["items"]] == ["Hour 1", "Hour 4", "Hour 9"]
        # A table without a caption line takes the sentence that introduces it.
        assert any(t["caption"] == "Each consumer reads a different part, as the table shows."
                   for t in _tables(lines))
        # A long Key Takeaway gives the header its first clause.
        assert card("case")["subtitle"] == "Design events as promises"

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
        printed = book_card(INTRO, chapters, book="E", edition="1", orientation="portrait")
        assert [p["title"] for p in printed["panels"]] == ["Objectives", "Start with"]
        with self.assertRaisesRegex(CardError, "do not exist"):
            book_card(INTRO, {1: ("Messaging Basics", "")}, book="E", edition="1", orientation="landscape")


    def test_video_copy_is_the_wide_card_with_named_parts(self):
        import tempfile
        card = chapter_card(STUDY_CHAPTER, CHAPTER, "table", book="B", edition="1", orientation="landscape")
        with tempfile.TemporaryDirectory() as folder:
            path = write_video_card("ch3", card, Path(folder))
            svg = path.read_text(encoding="utf-8")
        assert path.name == "ch3-landscape-light.svg" and 'width="1200"' in svg
        parts = re.findall(r'<g id="ch3-([a-z-]+)" data-part="\1">', svg)
        assert parts[0] == "header" and "main" in parts
        assert sorted(p for p in parts if p.startswith("panel-")) == sorted(f"panel-{p['kind']}" for p in card["panels"])

    def test_cards_page_opens_with_an_index_and_full_screen_buttons(self):
        labels = {"cardsIndex": "Go to card", "fullScreen": "Full screen", "exitFullScreen": "Exit full screen"}
        block = cards_index_html([("book", "Book", ""), ("ch1", "1", "Basics")], labels)
        assert block.startswith('::: {.content-visible when-format="html:js"}')
        assert '<a href="#sec-card-book">Book</a><a href="#sec-card-ch1" title="Basics">1</a>' in block
        assert 'data-full="Full screen"' in block and "requestFullscreen" in block

    def test_cards_page_joins_the_web_book_before_the_references(self):
        config = {"book": {"chapters": ["index.qmd", {"part": "Chapters", "chapters": ["ch01.qmd"]},
                                        {"part": "Back", "chapters": ["references.qmd"]}]}}
        add_cards_nav(config, before="references.qmd")
        assert config["book"]["chapters"][2] == CARDS_PAGE
        bare = {"book": {"chapters": ["index.qmd"]}}
        add_cards_nav(bare)
        assert bare["book"]["chapters"] == ["index.qmd", CARDS_PAGE]


if __name__ == "__main__":
    unittest.main()


def test_a_reference_to_another_book_reads_as_the_reader_sees_it():
    from handbookforge.crossbook import plain_references

    text = "The boundary matters. {SW:5.2} introduces ports; {EA:3} and {SA:B.2} too; {SEC:#sec-x} gone."
    assert plain_references(text) == ("The boundary matters. Section 5.2 introduces ports; Chapter 3 and "
                                      "Section B.2 too;  gone.")


def test_word_card_marker_is_replaced_by_its_drawing(tmp_path):
    from handbookforge.cards import word_mark
    from handbookforge.docx_post import insert_card_drawings

    (tmp_path / "ch1.word.xml").write_text("<w:p><w:r><w:drawing>card</w:drawing></w:r></w:p>", encoding="utf-8")
    document = f"<w:body><w:p/>{word_mark('ch1')}<w:p/></w:body>".encode()
    assert insert_card_drawings(document, tmp_path) == b"<w:body><w:p/><w:p><w:r><w:drawing>card</w:drawing></w:r></w:p><w:p/></w:body>"
    import pytest

    with pytest.raises(ValueError):
        insert_card_drawings(word_mark("ch2").encode(), tmp_path)


SHEET_CHAPTER = CHAPTER.replace("## 2.3 Delivery", """::: {.callout-warning appearance="simple" icon=false title="Common Pitfall"}
The god event. One event carries every field. Split events by the fact they state.
:::

::: {.callout-important appearance="simple" icon=false title="Decision & Trade-off"}
Choose how strict a schema is.

| Option | Choose when | Consequences |
| :--- | :--- | :--- |
| Loose | Internal streams | Fast to change |
| Strict | Public streams | Safe for consumers |
:::

Teams follow [ISO/IEC 27001]{source=iso-iec-27001} and the design in {EA:5.2}.

## 2.3 Delivery""").replace("## 2.4 Chapter Review", """## 2.4 Worked Example — Rolling Out Events

**Context.** The retailer had many streams.

**Costs and measures.** The programme tracked two measures: the share of events with a schema (from 20% to 95%) and the number of broken consumers (from 12 to 1).

## 2.5 Chapter Review""").replace("### 2.4.1 Key Takeaways", "### 2.5.1 Key Takeaways").replace("### 2.4.2 Review", "### 2.5.2 Review")


def _sheet_study():
    return dict(STUDY_CHAPTER, sections=STUDY_CHAPTER["sections"][:3] + [
        {"section": "2.4", "title": "Worked Example — Rolling Out Events", "level": 2, "text": []}],
        pitfalls=[{"name": "The god event", "fix": "One event carries every field. Split events by the fact they state."}],
        decisions=[{"question": "Choose how strict a schema is.", "where": {"section": "2.2.1", "id": "sec-schemas"},
                    "options": [{"option": "Loose"}, {"option": "Strict"}]}],
        review_checklist=["Every event has an owner."])


def test_sheet_quotes_the_chapter_in_the_book_look():
    from handbookforge.cards import chapter_sheet

    source = SHEET_CHAPTER + "\n::: {.callout-note appearance=\"simple\" icon=false title=\"Review Checklist — Event Design\"}\n- [ ] Every event has an owner.\n:::\n"
    lock = {"targets": {"EA:5.2": {"title": "5.2 Event Storming", "url": "https://example.org/ea#s"}},
            "companions": [{"cases": [{"sections": ["2.2"], "title": "Schemas at the retailer", "url": "https://example.org/c"}]}]}
    card = chapter_sheet(_sheet_study(), source, book="Handbook", edition="1.0.0", orientation="portrait",
                         page="ch02.html", lock=lock, shape="levels")
    kinds = [p["kind"] for p in card["panels"]]
    assert card["look"] == "book" and "levels" in card
    assert kinds == ["key", "takeaways", "decisions", "pitfalls", "checklist", "results", "links"]
    decisions = card["panels"][2]["entries"][0]
    assert decisions == {"title": "Choose how strict a schema is.", "items": ["Loose", "Strict"], "note": "2.2",
                         "link": "ch02.html#sec-schemas"}
    assert card["panels"][3]["entries"][0] == {"title": "The god event.", "text": "Split events by the fact they state."}
    assert card["panels"][5]["title"] == "In the worked example (2.4)"
    assert card["panels"][5]["entries"][0] == {"title": "from 20% to 95%", "text": "the share of events with a schema"}
    links = card["panels"][6]["entries"]
    assert links[0] == {"title": "ISO/IEC 27001"}
    assert {"note": "Case", "title": "Schemas at the retailer", "link": "https://example.org/c"} in links
    assert {"note": "EA", "title": "5.2 Event Storming", "link": "https://example.org/ea#s"} in links


def test_sheet_refuses_text_the_chapter_does_not_hold():
    from handbookforge.cards import chapter_sheet

    study = dict(_sheet_study(), review_checklist=["Every event is perfect."])
    try:
        chapter_sheet(study, SHEET_CHAPTER, book="Handbook", edition="1.0.0", orientation="portrait")
    except CardError as exc:
        assert "Every event is perfect." in str(exc)
    else:
        raise AssertionError("a checklist item the chapter does not hold was accepted")


def test_sheet_fits_its_page_by_cutting_in_order():
    from handbookforge.cards import chapter_sheet, fit_sheet

    source = SHEET_CHAPTER + "\n::: {.callout-note appearance=\"simple\" icon=false title=\"Review Checklist — Event Design\"}\n- [ ] Every event has an owner.\n:::\n"
    card = chapter_sheet(_sheet_study(), source, book="Handbook", edition="1.0.0", orientation="portrait", shape="levels")
    model, svg = fit_sheet(card, (470.0, 900.0), "t")
    assert len(model.panels) == len(card["panels"]) and (model.width or 640) == 640
    small, _ = fit_sheet(card, (470.0, 330.0), "t")
    assert [p.kind for p in small.panels] != [p["kind"] for p in card["panels"]]
    assert small.panels[0].kind == "key"


def test_sheet_layout_is_a_known_cards_key(tmp_path):
    from handbookforge.cards import read_config

    (tmp_path / "study.yaml").write_text("cards:\n  chapters: all\n  layout: sheet\n", encoding="utf-8")
    assert read_config(tmp_path)["layout"] == "sheet"
    (tmp_path / "study.yaml").write_text("cards:\n  layout: poster\n", encoding="utf-8")
    import pytest

    with pytest.raises(CardError):
        read_config(tmp_path)


def test_sheet_books_keep_the_classic_video_card(tmp_path):
    """The video copy of a sheet keeps the parts the chapter videos reveal (HF-DEC-017, 0.54.1)."""
    from handbookforge.cards import build_cards

    chapter = tmp_path / "manuscript" / "chapters" / "ch02.qmd"
    chapter.parent.mkdir(parents=True)
    chapter.write_text(CHAPTER, encoding="utf-8")
    (tmp_path / "study.yaml").write_text("cards:\n  chapters: all\n  layout: sheet\n", encoding="utf-8")
    study = {"book": {"title": "Handbook"}, "chapters": [dict(STUDY_CHAPTER, pitfalls=[], review_checklist=[])]}
    cards = build_cards(tmp_path, study, edition="1.0.0")
    assert cards["ch2"]["portrait"]["look"] == "book"
    video = cards["ch2"]["video"]
    assert video["orientation"] == "landscape" and video.get("look", "classic") == "classic"
    assert [p["kind"] for p in video["panels"]] == ["info", "takeaways", "when"]
    svg = write_video_card("ch2", video, tmp_path).read_text(encoding="utf-8")
    for part in ("main", "panel-info", "panel-takeaways", "panel-when"):
        assert f'data-part="{part}"' in svg


def test_video_scripts_are_checked_against_the_card_parts(tmp_path):
    """``check`` reports a part a chapter video reveals that its card lacks (0.54.1)."""
    from handbookforge.cards import video_card_problems

    chapter = tmp_path / "manuscript" / "chapters" / "ch02.qmd"
    chapter.parent.mkdir(parents=True)
    chapter.write_text(CHAPTER, encoding="utf-8")
    (tmp_path / "study.yaml").write_text("cards:\n  chapters: all\n  layout: sheet\n", encoding="utf-8")
    study = {"book": {"title": "Handbook"}, "chapters": [dict(STUDY_CHAPTER, pitfalls=[], review_checklist=[])]}
    script = tmp_path / "video" / "ch02" / "script.md"
    script.parent.mkdir(parents=True)
    script.write_text("- card: ch2\n- reveal: main @a | panel-info panel-takeaways @b | panel-when\n",
                      encoding="utf-8")
    assert video_card_problems(tmp_path, study) == []
    script.write_text("- card: ch2\n- reveal: main | panel-bogus @b\n", encoding="utf-8")
    (problem,) = video_card_problems(tmp_path, study)
    assert "has no part panel-bogus" in problem
    script.write_text("- card: ch9\n- reveal: main\n", encoding="utf-8")
    assert video_card_problems(tmp_path, study) == ["video/ch02/script.md: the book has no card 'ch9'"]


def test_an_underscore_inside_a_word_survives_a_second_cleaning():
    """A card quote is cleaned again for the quote check: ``prompt_v2_final.txt`` keeps its underscores."""
    from handbookforge.study import _inline

    text = "Keep `prompt_v2_final_new.txt`, _emphasis_ and __strong__."
    assert _inline(text) == _inline(_inline(text)) == "Keep prompt_v2_final_new.txt, emphasis and strong."
