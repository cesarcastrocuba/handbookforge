"""Posters in the study data: models from the callouts, facts from study.yaml checked word for word (HF-DEC-014)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from handbookforge.poster import (  # noqa: E402
    PosterError,
    add_posters,
    chapter_posters,
    poster_manifest,
    read_authored,
    section_text,
)

CHAPTER = {
    "number": 6, "title": "Identity", "id": "sec-identity",
    "sections": [
        {"section": "6.1", "title": "Fabric", "id": "sec-fabric", "level": 2,
         "text": ["**Definition.** A fabric joins directories. More words."], "summary": "Definition."},
        {"section": "6.1.5", "title": "Platform", "level": 3},
        {"section": "6.2", "title": "Assurance", "id": "sec-assurance", "level": 2, "summary": "Assurance is set by risk."},
        {"section": "6.3", "title": "Further Reading", "level": 2},
    ],
    "key_takeaway": "Design the fabric; set assurance by risk; and test it.",
    "decisions": [
        {"question": "Choose the topology.", "where": {"section": "6.1.5", "title": "Platform", "id": "sec-fabric"},
         "options": [{"option": "Cloud", "choose_when": "Mostly cloud", "consequences": "Modern; bridging"},
                     {"option": "On premises", "choose_when": "Legacy", "consequences": "Familiar"}]},
        {"question": "Choose the passkey.", "where": {"section": "6.2", "title": "Assurance", "id": "sec-assurance"},
         "options": [{"option": "Synced", "description": "Cloud copies", "main_drawback": "Provider trust"},
                     {"option": "Bound", "description": "One device", "main_drawback": "Recovery"}]},
    ],
}
SOURCE = """# 6 Identity {#sec-identity}

## 6.1 Fabric {#sec-fabric}

A fabric joins directories.

### 6.1.5 Platform

About 16,500 identities for roughly 13,800 people.

## 6.2 Assurance {#sec-assurance}

### 6.2.2 Levels

AAL1 to AAL3, from single-factor authentication to multi-factor authentication.

## 6.3 Further Reading
"""


def data() -> dict:
    return {"book": {"title": "Sample", "edition": "1.0.0"}, "language": "en",
            "chapters": [json.loads(json.dumps(CHAPTER))]}


class PosterModelsTest(unittest.TestCase):
    def test_road_cycle_and_compare_come_from_the_callouts(self) -> None:
        posters = chapter_posters(json.loads(json.dumps(CHAPTER)), "en")
        self.assertEqual(posters["default"], "road")
        self.assertEqual(list(posters["models"]), ["road", "cycle", "compare"])
        road = posters["models"]["road"]
        # Sections with an anchor, without a bold lead, each with the decision inside it.
        self.assertEqual([i["tag"] for i in road["items"]], ["6.1", "6.2"])
        self.assertEqual(road["items"][0]["text"], "A fabric joins directories.")
        self.assertEqual(road["items"][0]["detail"]["text"], "Choose the topology.")
        self.assertEqual(road["items"][1]["text"], "Assurance is set by risk.")
        cycle = posters["models"]["cycle"]
        self.assertEqual([i["label"] for i in cycle["items"]], ["Design the fabric", "Set assurance by risk", "Test it"])
        self.assertNotIn("detail", cycle["items"][0])  # three clauses, two decisions: not paired
        compare = posters["models"]["compare"]
        self.assertEqual(compare["title"], "Choose the topology")
        self.assertEqual(compare["items"][0]["tag"], "Choose when")
        self.assertEqual(compare["items"][0]["detail"], {"label": "Consequences", "text": "Modern; bridging"})
        self.assertEqual(compare["others"][0]["options"], ["Synced", "Bound"])

    def test_compare_can_show_another_decision_with_its_own_headings(self) -> None:
        posters = chapter_posters(json.loads(json.dumps(CHAPTER)), "en", {"compare": {"decision": "6.2"}})
        compare = posters["models"]["compare"]
        self.assertEqual(compare["items"][0]["tag"], "Description")
        self.assertEqual(compare["items"][0]["detail"]["label"], "Main drawback")

    def test_manifest_links_every_where_and_names_the_edition(self) -> None:
        d = add_posters(data())
        manifest = poster_manifest(d, d["chapters"][0], None, lambda w: "ch06.html#" + ((w or {}).get("id") or ""))
        self.assertEqual(manifest["schema"], "designforge.poster/1")
        self.assertEqual(manifest["source"], "Sample · edition 1.0.0 · chapter 6")
        self.assertEqual(manifest["items"][0]["link"], "ch06.html#sec-fabric")
        self.assertEqual(manifest["items"][0]["detail"]["link"], "ch06.html#sec-fabric")
        self.assertNotIn("where", json.dumps(manifest))
        from designforge import poster

        for model in d["chapters"][0]["posters"]["models"]:
            m = poster_manifest(d, d["chapters"][0], model, lambda w: "x.html")
            self.assertEqual(poster.manifest_problems(m), [], model)

    def test_section_text_covers_its_subsections(self) -> None:
        text = section_text(SOURCE, "6.1")
        self.assertIn("16,500 identities", text)
        self.assertNotIn("AAL1", text)
        self.assertEqual(section_text(SOURCE, "9.9"), "")


class AuthoredPosterTest(unittest.TestCase):
    def _read(self, yaml_text: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "study.yaml").write_text(yaml_text, encoding="utf-8")
            source = root / "ch06.qmd"
            source.write_text(SOURCE, encoding="utf-8")
            return read_authored(root, data(), {6: source})

    def test_quotes_and_numbers_from_the_section_are_accepted(self) -> None:
        authored = self._read("""posters:
  6:
    default: levels
    levels:
      section: "6.2"
      items:
        - {short: AAL3, label: Strongest, text: "multi-factor authentication"}
        - {short: AAL1, label: Single factor, text: "single-factor authentication"}
    timeline:
      section: "6.1"
      axis: {start: 0, end: 12}
      items:
        - {at: 1, label: Start, text: "A fabric joins directories"}
        - {at: 6, label: Later, text: "About 16,500 identities"}
      figures: [{value: "16,500 → 13,800", label: Identities}]
""")
        self.assertEqual(authored[6]["default"], "levels")
        levels = authored[6]["levels"]["poster"]
        self.assertEqual(levels["model"], "levels")
        self.assertEqual(levels["title"], "Assurance")  # the section's title by default
        self.assertEqual(levels["items"][0]["where"]["id"], "sec-assurance")
        posters = chapter_posters(json.loads(json.dumps(CHAPTER)), "en", authored[6])
        self.assertEqual(posters["default"], "levels")
        self.assertEqual(list(posters["models"])[-2:], ["timeline", "levels"])

    def test_paraphrases_and_new_numbers_are_refused(self) -> None:
        with self.assertRaises(PosterError) as raised:
            self._read("""posters:
  6:
    timeline:
      section: "6.1"
      axis: {start: 0, end: 12}
      items:
        - {at: 1, label: Start, text: "Fabrics join many directories"}
        - {at: 6, label: Month 7, text: "About 16,500 identities"}
""")
        message = str(raised.exception)
        self.assertIn("posters/6/timeline/items/0/text: not found word for word", message)
        self.assertIn("items/1/label: the number 7 does not appear in the section", message)

    def test_unknown_section_chapter_model_and_schema_problems_are_named(self) -> None:
        with self.assertRaises(PosterError) as raised:
            self._read("""posters:
  6:
    default: map
    levels: {section: "6.9", items: []}
  7:
    levels: {section: "7.1"}
""")
        message = str(raised.exception)
        self.assertIn("posters/6/default: 'map' is not one of", message)
        self.assertIn("posters/6/levels/section: 6.9 is not a section of chapter 6", message)
        self.assertIn("posters/7: chapter 7 is not in the reading order", message)
        with self.assertRaises(PosterError) as raised:
            self._read("""posters:
  6:
    timeline:
      section: "6.1"
      items:
        - {at: 1, label: Start, text: "A fabric joins directories"}
        - {at: 2, label: Next, text: "A fabric joins directories"}
""")
        self.assertIn("axis", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
