"""The reference card as HTML (web), as Word text and with links over the printed picture."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_cards import SHEET_CHAPTER, _sheet_study

LOCK = {"targets": {"EA:5.2": {"title": "5.2 Event Storming", "url": "https://example.org/ea#s"}}}
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"')


def _sheet(shape="levels"):
    from handbookforge.cards import chapter_sheet

    source = SHEET_CHAPTER + "\n::: {.callout-note appearance=\"simple\" icon=false title=\"Review Checklist — Event Design\"}\n- [ ] Every event has an owner.\n:::\n"
    return chapter_sheet(_sheet_study(), source, book="Handbook", edition="1.0.0", orientation="portrait",
                         page="ch02.html", lock=LOCK, shape=shape)


def test_web_card_is_text_with_a_stable_id_per_block():
    from handbookforge.cards_html import card_html

    html = card_html("ch2", _sheet(), link_base="../cards/web",
                     sections=[{"text": "2.1 Facts and Commands", "link": "ch02.html#sec-facts"}])
    assert html.startswith('<article class="hb-card" id="ch2-card"') and "<object" not in html
    parts = re.findall(r'data-part="([\w-]+)"', html)
    for part in ("header", "main", "panel-key", "panel-takeaways", "panel-decisions", "decision-1",
                 "panel-pitfalls", "panel-checklist", "panel-results", "panel-links", "sections", "footer"):
        assert part in parts, part
    assert len(parts) == len(set(parts))
    assert "Choose how strict a schema is." in html and "Every event has an owner." in html
    # links are rewritten from the page's folder; another book's link is kept
    assert 'href="../cards/web/ch02.html#sec-schemas"' in html
    assert 'href="https://example.org/ea#s"' in html
    # the drawing is hidden from screen readers: its text follows as a list for phones
    assert 'aria-hidden="true"' in html and 'class="hb-card-phone hb-card-levels"' in html


def test_word_card_is_paragraphs_and_tables_with_links():
    from handbookforge.cards_docx import card_openxml

    xml = card_openxml(_sheet("none"), 450)
    root = ET.fromstring(f"<w:body {NS}>{xml}</w:body>")
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    text = "".join(t.text or "" for t in root.iter(w + "t"))
    assert "Choose how strict a schema is." in text and "Every event has an owner." in text
    assert xml.count("<w:drawing>") == 1  # the header icon only: no small drawing, nothing but text
    anchors = [h.get(w + "anchor") for h in root.iter(w + "hyperlink")]
    assert "sec-schemas" in anchors
    assert 'r:id="hbcard:https://example.org/ea#s"' in xml
    assert len(root.findall(w + "tbl")) >= 4  # header, key, decisions, halves, tiles


def test_word_card_keeps_only_the_small_drawing_as_shapes():
    from handbookforge.cards_docx import card_openxml

    xml = card_openxml(_sheet("levels"), 450)
    assert xml.count("<w:drawing>") == 1 + 1  # the pyramid and the header icon
    ET.fromstring(f"<w:body {NS}>{xml}</w:body>")


def test_external_card_links_get_relationships():
    from handbookforge.docx_post import card_link_relations

    members = {"word/document.xml": b'<w:document><w:hyperlink r:id="hbcard:https://a.example/x"/>'
                                    b'<w:hyperlink r:id="hbcard:https://a.example/x"/></w:document>',
               "word/_rels/document.xml.rels": b"<Relationships></Relationships>"}
    card_link_relations(members)
    assert members["word/document.xml"].count(b'r:id="rIdHbCard1"') == 2
    rels = members["word/_rels/document.xml.rels"].decode()
    assert rels.count("<Relationship ") == 1 and 'Target="https://a.example/x" TargetMode="External"' in rels


def test_printed_card_links_are_laid_over_the_picture():
    from handbookforge.cards import _typst_picture

    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="700" height="900">'
           '<a href="../ch02.html#sec-schemas"><text x="50" y="100" font-size="10">Choose</text></a>'
           '<a href="../ch02.html#sec-missing"><text x="50" y="130" font-size="10">Gone</text></a>'
           '<a href="https://example.org/ea#s"><rect x="10" y="800" width="100" height="20"/></a></svg>')
    config = {"format": {"page": {"width": "8.5in", "height": "11in", "margin": "1in"}}}
    typst = _typst_picture("ch2", "alt", 'width="100%"', svg, config, {"sec-schemas"})
    assert 'link(label("sec-schemas")' in typst and "sec-missing" not in typst
    assert 'link("https://example.org/ea#s"' in typst
    assert typst.startswith("#align(center, box({") and "width: 100%" not in typst


def test_a_standard_number_is_not_a_worked_example_result():
    from handbookforge.cards import chapter_sheet

    source = SHEET_CHAPTER.replace(
        "The programme tracked two measures:",
        "The mapping to ISO/IEC 27001 was kept. The programme tracked two measures:")
    source += "\n::: {.callout-note appearance=\"simple\" icon=false title=\"Review Checklist — Event Design\"}\n- [ ] Every event has an owner.\n:::\n"
    card = chapter_sheet(_sheet_study(), source, book="Handbook", edition="1.0.0", orientation="portrait",
                         page="ch02.html", lock=LOCK, shape="levels")
    results = next(p for p in card["panels"] if p["kind"] == "results")["entries"]
    assert all("27001" not in e["title"] for e in results)
    assert all(e["text"][:1].isupper() for e in results)


def test_a_figure_number_is_not_a_worked_example_result():
    from handbookforge.cards import _worked_measures

    lines = ["## 2.4 Worked Example — Rolling Out Events", "",
             "**Results.** The interviews took 31 working days across the domains; their data went to the "
             "archive tier (Figure 2.4); search lagged by at most 30 seconds."]
    number, results = _worked_measures(lines)
    assert number == "2.4"
    assert [r["title"] for r in results] == ["31 working days", "30 seconds"]
