"""Shared library records cited by key (HF-DEC-022)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from handbookforge import library
from handbookforge.build_markdown import _clean_markdown
from handbookforge.crossbook import plain_references

SOURCES = {
    "schema_version": "1.0",
    "sources": {
        "iso-iec-42001": {"kind": "standard", "label": "ISO/IEC 42001:2023", "aliases": ["ISO/IEC 42001"],
                          "citation": "ISO/IEC 42001:2023. *Artificial intelligence — Management system*."},
        "rumelt-2011": {"kind": "book", "citation": "Rumelt, R. *Good Strategy/Bad Strategy*. Crown Business, 2011."},
    },
}
TERMS = {"schema_version": "1.0", "terms": {
    "agent": {"term": "Agent", "definition": "An AI system that takes steps through tools.", "source": "book:AIG:1.2.4"},
}}
PRODUCTS = {"schema_version": "1.0", "products": {}}
CHAPTER = """# 1. Foundations

## 1.1 Scope

An [ISO/IEC 42001]{source=iso-iec-42001} certificate is not a proof of compliance.

## 1.2 Further Reading

<!-- library:further-reading ch01 -->
<!-- /library -->
"""
REFERENCES = """# References

## Strategy

<!-- library:references strategy -->
- stale entry
<!-- /library -->
"""
GLOSSARY = """# Glossary

<!-- library:glossary terms -->
<!-- /library -->
"""
CONFIG = {
    "book": "AIG",
    "references": {"groups": {"strategy": ["iso-iec-42001", "rumelt-2011"]}},
    "further_reading": {"groups": {"ch01": [{"iso-iec-42001": "Clause 4."}]}},
    "glossary": {"groups": {"terms": {"columns": ["Term", "Meaning", "Defined in"], "terms": {"agent": "1.2.4"},
                                     "caption": "Terms"}}},
}


def _hub(path: Path, sources: dict = SOURCES) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    for name, document in (("sources", sources), ("terms", TERMS), ("products", PRODUCTS)):
        (path / f"{name}.yaml").write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")
    return path


def _book(root: Path) -> Path:
    (root / "manuscript" / "chapters").mkdir(parents=True)
    (root / "manuscript" / "back").mkdir()
    (root / "manuscript" / "chapters" / "ch01.qmd").write_text(CHAPTER, encoding="utf-8")
    (root / "manuscript" / "back" / "references.qmd").write_text(REFERENCES, encoding="utf-8")
    (root / "manuscript" / "back" / "glossary.qmd").write_text(GLOSSARY, encoding="utf-8")
    (root / library.CONFIG).write_text(yaml.safe_dump(CONFIG), encoding="utf-8")
    return root


class LibraryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._dir.name)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def test_plain_keeps_the_words(self) -> None:
        text = "The [EU AI Act]{source=eu-ai-act} and [Agent]{term=agent} in {SW:5.2}."
        assert library.plain(text) == "The EU AI Act and Agent in {SW:5.2}."
        assert plain_references(text) == "The EU AI Act and Agent in Section 5.2."

    def test_lock_generate_and_check(self) -> None:
        tmp_path = self.tmp
        hub = _hub(tmp_path / "hub")
        root = _book(tmp_path / "book")
        lock, missing = library.write_lock(root, str(hub))
        assert missing == [] and set(lock["sources"]) == {"iso-iec-42001", "rumelt-2011"}
        assert [message for _s, _l, message in library.check(root) if "out of date" in message]
        assert library.generate(root, write=True) == []
        references = (root / "manuscript/back/references.qmd").read_text(encoding="utf-8")
        assert "stale entry" not in references and "- Rumelt, R. *Good Strategy/Bad Strategy*." in references
        chapter = (root / "manuscript/chapters/ch01.qmd").read_text(encoding="utf-8")
        assert "*Artificial intelligence — Management system*. Clause 4.\n\n<!-- /library -->" in chapter
        glossary = (root / "manuscript/back/glossary.qmd").read_text(encoding="utf-8")
        assert "| Agent | An AI system that takes steps through tools. | 1.2.4 |\n\n: Terms\n\n<!-- /library -->" in glossary
        assert library.check(root) == []

    def test_review_dates_missing_and_old(self) -> None:
        import datetime as dt
        sources = json.loads(json.dumps(SOURCES))
        sources["sources"]["iso-iec-42001"]["reviewed"] = dt.date(2026, 1, 10)
        sources["sources"]["rumelt-2011"]["reviewed"] = dt.date(2026, 1, 10)
        hub = _hub(self.tmp / "hub", sources)
        root = _book(self.tmp / "book")
        library.write_lock(root, str(hub))
        library.generate(root, write=True)
        found = library.review_problems(root, dt.date(2027, 1, 15))
        messages = " ".join(message for _s, _l, message in found)
        # A standard is checked every 12 months; a book every 24; a term without a date is reported.
        assert "sources.iso-iec-42001 was last reviewed 2026-01-10" in messages
        assert "rumelt-2011" not in messages
        assert "terms.agent has no review date" in messages
        assert all(severity == "warning" for severity, _l, _m in found)
        assert [m for _s, _l, m in library.review_problems(root, dt.date(2026, 6, 1)) if "iso-iec" in m] == []
        config = yaml.safe_load((root / library.CONFIG).read_text(encoding="utf-8"))
        config["review"] = {"standard": 3}
        (root / library.CONFIG).write_text(yaml.safe_dump(config), encoding="utf-8")
        assert [m for _s, _l, m in library.review_problems(root, dt.date(2026, 6, 1)) if "iso-iec" in m]

    def test_market_table_date(self) -> None:
        import datetime as dt
        hub = _hub(self.tmp / "hub")
        root = _book(self.tmp / "book")
        chapter = root / "manuscript/chapters/ch01.qmd"
        chapter.write_text(chapter.read_text(encoding="utf-8") + "\n**Market examples (as of December 2026).**\n",
                           encoding="utf-8")
        library.write_lock(root, str(hub))
        old = [m for _s, _l, m in library.review_problems(root, dt.date(2027, 3, 2)) if "market table" in m]
        assert old and "as of December 2026" in old[0]
        assert not [m for _s, _l, m in library.review_problems(root, dt.date(2027, 2, 28)) if "market table" in m]

    def test_market_table_date_from_its_caption(self) -> None:
        import datetime as dt
        hub = _hub(self.tmp / "hub")
        root = _book(self.tmp / "book")
        chapter = root / "manuscript/chapters/ch01.qmd"
        chapter.write_text(chapter.read_text(encoding="utf-8")
                           + "\n| Kind | Examples |\n| --- | --- |\n| A | B |\n\n: Market examples of gateways (December 2026)\n",
                           encoding="utf-8")
        library.write_lock(root, str(hub))
        old = [m for _s, _l, m in library.review_problems(root, dt.date(2027, 3, 2)) if "market table" in m]
        assert old and "as of December 2026" in old[0]

    def test_check_reports_unknown_keys_and_other_words(self) -> None:
        tmp_path = self.tmp
        hub = _hub(tmp_path / "hub")
        root = _book(tmp_path / "book")
        library.write_lock(root, str(hub))
        library.generate(root, write=True)
        path = root / "manuscript/chapters/ch01.qmd"
        path.write_text(path.read_text(encoding="utf-8")
                        .replace("[ISO/IEC 42001]{source=iso-iec-42001}", "[the standard]{source=iso-iec-42001}")
                        + "\nSee [Rumelt]{source=unknown-key}.\n", encoding="utf-8")
        found = library.check(root)
        assert ("error", library.CONFIG, f"sources.unknown-key is used but not in {library.LOCK_NAME}: run library lock") in found
        assert any(severity == "warning" and "'the standard' is not a name" in message for severity, _l, message in found)
        _lock, missing = library.write_lock(root, str(hub))
        assert missing == ["sources.unknown-key: not in the hub"]

    def test_further_reading_must_be_in_the_references(self) -> None:
        tmp_path = self.tmp
        hub = _hub(tmp_path / "hub")
        root = _book(tmp_path / "book")
        config = dict(CONFIG, references={"groups": {"strategy": ["rumelt-2011"]}})
        (root / library.CONFIG).write_text(yaml.safe_dump(config), encoding="utf-8")
        library.write_lock(root, str(hub))
        library.generate(root, write=True)
        assert ("error", library.CONFIG, "further reading source iso-iec-42001 is not in the references") in library.check(root)

    def test_status_lists_changes_with_their_sections(self) -> None:
        tmp_path = self.tmp
        hub = _hub(tmp_path / "hub")
        root = _book(tmp_path / "book")
        library.write_lock(root, str(hub))
        changed = json.loads(json.dumps(SOURCES))
        changed["sources"]["iso-iec-42001"].update(citation="ISO/IEC 42001:2027. *New edition*.", edition="2027")
        _hub(hub, changed)
        changes = library.status(root, str(hub))
        assert changes == [{"record": "sources.iso-iec-42001", "changed": ["citation", "edition"],
                            "places": ["manuscript/chapters/ch01.qmd:5 (1.1 Scope)",
                                       "manuscript/back/references.qmd:5 (Strategy)",
                                       "manuscript/chapters/ch01.qmd:9 (1.2 Further Reading)"]}]

    def test_hub_records_are_checked(self) -> None:
        tmp_path = self.tmp
        broken = {"sources": {"Bad Key": {"kind": "poem", "citation": "x"},
                              "old": {"kind": "standard", "citation": "y", "status": "superseded", "superseded_by": "none"}}}
        problems = library.record_problems({"sources": broken["sources"], "terms": {}, "products": {}})
        assert any("lowercase" in p for p in problems)
        assert any("kind must be" in p for p in problems)
        assert any("superseded_by" in p for p in problems)
        with self.assertRaises(library.LibraryError):
            library.load_hub(str(_hub(tmp_path / "hub", {"sources": broken["sources"]})))

    def test_import_book_keeps_the_text(self) -> None:
        tmp_path = self.tmp
        root = tmp_path / "book"
        (root / "manuscript").mkdir(parents=True)
        references = ("# References\n\n## Governance and Risk\n\n"
                      "- ISO/IEC 42001:2023. *Information technology — Artificial intelligence — Management\n"
                      "  system*.\n- Regulation (EU) 2024/1689 laying down harmonised rules on artificial intelligence.\n"
                      "- Rumelt, R. *Good Strategy/Bad Strategy*. Crown Business, 2011.\n\n## Next\n\nText.\n")
        glossary = ("# Glossary\n\n## H.1 Terms\n\n| Term | Meaning | Defined in |\n| :--- | :--- | :--- |\n"
                    "| Agent | Takes steps through tools. | 1.2.4, 19.1 |\n\n: Terms\n")
        (root / "manuscript/references.qmd").write_text(references, encoding="utf-8")
        (root / "manuscript/glossary.qmd").write_text(glossary, encoding="utf-8")
        hub = tmp_path / "hub"
        _hub(hub, {"sources": {}})
        counts = library.import_book(root, hub, "AIG", "manuscript/references.qmd", "manuscript/glossary.qmd")
        assert counts == {"sources": 3, "terms": 1}
        sources = yaml.safe_load((hub / "sources.yaml").read_text(encoding="utf-8"))["sources"]
        assert sources["iso-iec-42001"]["kind"] == "standard" and sources["iso-iec-42001"]["label"] == "ISO/IEC 42001:2023"
        assert sources["eu-regulation-2024-1689"]["kind"] == "law"
        assert sources["rumelt-2011-good-strategy-bad"]["kind"] == "book"
        terms = yaml.safe_load((hub / "terms.yaml").read_text(encoding="utf-8"))["terms"]
        assert terms["agent"]["source"] == "book:AIG:1.2.4"
        library.write_lock(root, str(hub))
        assert library.generate(root, write=True) == []
        after = (root / "manuscript/references.qmd").read_text(encoding="utf-8")
        unmarked = after.replace("<!-- library:references governance-and-risk -->\n", "").replace("<!-- /library -->\n", "")
        assert unmarked.split() == references.split()  # the same words; only the line breaks may move
        assert "| Agent | Takes steps through tools. | 1.2.4, 19.1 |\n\n: Terms\n\n<!-- /library -->\n" in \
            (root / "manuscript/glossary.qmd").read_text(encoding="utf-8")

    def test_markdown_edition_drops_spans_and_markers(self) -> None:
        text = ('The <span data-source="eu-ai-act">EU AI Act</span> and <span class="other">kept</span>.\n\n'
                "<!-- library:references a -->\n\n- One. <!-- /library -->\n")
        cleaned = _clean_markdown(text)
        assert "data-source" not in cleaned and "library:" not in cleaned and '<span class="other">kept</span>' in cleaned

    def test_case_site_maps_its_source_ids(self) -> None:
        tmp_path = self.tmp
        hub = _hub(tmp_path / "hub")
        root = tmp_path / "cases"
        (root / "cases" / "one").mkdir(parents=True)
        (root / "cases" / "one" / "draft.md").write_text("# Plan\n\n## Limits\n\nA red line [@one-std].\n", encoding="utf-8")
        (root / library.CONFIG).write_text(yaml.safe_dump({"sources": {"one-std": "iso-iec-42001"}}), encoding="utf-8")
        library.write_lock(root, str(hub))
        assert library.check(root) == []
        changed = json.loads(json.dumps(SOURCES))
        changed["sources"]["iso-iec-42001"]["status"] = "withdrawn"
        _hub(hub, changed)
        assert library.status(root, str(hub)) == [{"record": "sources.iso-iec-42001", "changed": ["status"],
                                                   "places": ["cases/one/draft.md:5 (Limits)"]}]

