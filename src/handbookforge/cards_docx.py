"""The reference cards as native Word text (owner request 2027-01-02).

A chapter's sheet is written as Word paragraphs and tables laid out like the printed page: the
dark header with its icon, the key box, the labelled blocks with their line, the review points in
two columns, the decisions, the pitfalls beside the checklist, the worked-example tiles and the
standards as tags. Only the small drawing (a pyramid, a cycle's circle, figures, a timeline) stays
a drawing of Word shapes. The book card's parts are a table, one column per part. The text, its
order and the cuts that make the sheet fit one page are the PDF's; nothing here adds or rewords.

A link to a section of this book becomes an internal hyperlink to its heading; a link to another
book an external hyperlink, whose relationship ``docx_post`` adds (``EXTERNAL`` marks it here).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from xml.sax.saxutils import escape

EXTERNAL = "hbcard:"  # r:id="hbcard:<url>" until docx_post writes the relationship

def _colours() -> dict[str, str]:
    from diagramforge.card_sheet import SHEET  # the printed sheet's own colours

    return {k: v.lstrip("#").upper() for k, v in SHEET["light"].items() if v.startswith("#")}


_S = _colours()
INK, MUTED, LINE, TILE, CHIP, HEAD = _S["ink"], _S["muted"], _S["line"], _S["panel"], _S["chip"], _S["head"]
KEY_EDGE, KEY_FILL, LINK, EDGE, HEAD_INK = _S["accent"], _S["accent_light"], _S["accent"], _S["border"], _S["head_ink"]
BODY = 7.0  # points, as printed


def _x(text: Any) -> str:
    return escape(str(text or ""), {'"': "&quot;"})


def _run(text: str, size: float = BODY, *, bold: bool = False, colour: str = INK, caps: bool = False,
         extra: str = "") -> str:
    props = ("<w:b/><w:bCs/>" if bold else "") + ("<w:caps/>" if caps else "") + extra
    half = round(size * 2)
    return (f'<w:r><w:rPr>{props}<w:color w:val="{colour}"/><w:sz w:val="{half}"/><w:szCs w:val="{half}"/></w:rPr>'
            f'<w:t xml:space="preserve">{_x(text)}</w:t></w:r>')


def target(link: str | None) -> tuple[str, str] | None:
    """A card link as a Word target: ("anchor", id) for a section of this book, ("url", address)
    for another site; a link to a whole page of this book has no heading to point at."""
    if not link:
        return None
    if link.startswith(("http://", "https://")):
        return ("url", link)
    if "#" in link:
        return ("anchor", link.split("#", 1)[1])
    return None


def _link(runs: str, link: str | None) -> str:
    found = target(link)
    if not found:
        return runs
    runs = runs.replace(f'<w:color w:val="{INK}"/>', f'<w:color w:val="{LINK}"/><w:u w:val="single"/>')
    if found[0] == "anchor":
        return f'<w:hyperlink w:anchor="{_x(found[1])}" w:history="1">{runs}</w:hyperlink>'
    return f'<w:hyperlink r:id="{EXTERNAL}{_x(found[1])}" w:history="1">{runs}</w:hyperlink>'


def _p(runs: Iterable[str] | str, *, after: float = 0, before: float = 0, align: str | None = None,
       indent: float = 0, hanging: float = 0, extra: str = "", keep: bool = True) -> str:
    body = runs if isinstance(runs, str) else "".join(runs)
    props = ("<w:keepNext/>" if keep else "") + "<w:keepLines/>" + extra
    props += f'<w:spacing w:before="{int(before * 20)}" w:after="{int(after * 20)}" w:line="240" w:lineRule="auto"/>'
    if indent or hanging:
        props += f'<w:ind w:left="{int(indent * 20)}" w:hanging="{int(hanging * 20)}"/>'
    props += f'<w:jc w:val="{align or "left"}"/>'
    return f"<w:p><w:pPr>{props}</w:pPr>{body}</w:p>"


def _edges(colour: str | None, size: int = 6) -> str:
    if not colour:
        return "".join(f'<w:{s} w:val="nil"/>' for s in ("top", "left", "bottom", "right"))
    return "".join(f'<w:{s} w:val="single" w:sz="{size}" w:space="0" w:color="{colour}"/>'
                   for s in ("top", "left", "bottom", "right"))


def _tc(content: str, width: int, *, fill: str | None = None, edge: str | None = None,
        margin: Sequence[int] = (0, 0, 0, 0), valign: str = "top") -> str:
    top, left, bottom, right = margin
    shade = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/><w:tcBorders>{_edges(edge)}</w:tcBorders>{shade}'
            f'<w:tcMar><w:top w:w="{top}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/>'
            f'<w:bottom w:w="{bottom}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>'
            f'<w:vAlign w:val="{valign}"/></w:tcPr>{content or _p("")}</w:tc>')


def _table(rows: Sequence[Sequence[str]], widths: Sequence[int], *, spacing: int = 0) -> str:
    total = sum(widths) + spacing * (len(widths) + 1)
    gap = f'<w:tblCellSpacing w:w="{spacing}" w:type="dxa"/>' if spacing else ""
    props = (f'<w:tblW w:w="{total}" w:type="dxa"/><w:jc w:val="left"/>{gap}<w:tblInd w:w="{-spacing}" w:type="dxa"/>'
             f'<w:tblBorders>{_edges(None)}<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders>'
             '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/>'
             '</w:tblCellMar><w:tblLook w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" w:noVBand="1"/>')
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    body = "".join(f'<w:tr><w:trPr><w:cantSplit/>{gap}</w:trPr>{"".join(row)}</w:tr>' for row in rows)
    return f"<w:tbl><w:tblPr>{props}</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{body}</w:tbl>"


def _gap(points: float) -> str:
    """A thin paragraph between two tables, so Word does not join them."""
    return (f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="0" w:after="0" w:line="{max(20, int(points * 20))}" '
            f'w:lineRule="exact"/></w:pPr><w:r><w:rPr><w:sz w:val="2"/></w:rPr></w:r></w:p>')


def _label(title: str, width: int, *, before: float = 5) -> str:
    """A block's title in small capitals, with a line to the right edge as on the page."""
    tab = f'<w:tabs><w:tab w:val="right" w:leader="underscore" w:pos="{width}"/></w:tabs>'
    return _p([_run(title, 6.0, bold=True, colour=MUTED, caps=True),
               '<w:r><w:rPr><w:color w:val="' + LINE + '"/><w:sz w:val="13"/></w:rPr><w:tab/></w:r>'],
              before=before, after=2, extra=tab)


def _number(text: str, *, boxed: bool = False) -> str:
    edge = (f'<w:bdr w:val="single" w:sz="4" w:space="0" w:color="{EDGE}"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{TILE}"/>') if boxed else ""
    return _run(f"\u00a0{text}\u00a0" if boxed else text, 6.5 if not boxed else 7, bold=True, colour=INK, extra=edge)


def _header(card: dict[str, Any], width: int) -> str:
    from diagramforge.card_word import _icon_run

    icon = _icon_run(card.get("icon"), 20.0, "#" + HEAD_INK) if card.get("icon") else ""
    icon = icon.rsplit("<w:r>", 1)[0] if icon else ""  # the icon without its trailing space
    text = _p(_run(card.get("eyebrow"), 6.5, bold=True, colour=HEAD_INK, caps=True), after=1)
    text += _p(_run(card.get("title"), 13, bold=True, colour=HEAD_INK), after=0)
    if card.get("subtitle") and card.get("phases"):
        text += _p(_run(card["subtitle"], BODY, colour=CHIP), before=3)
    cells = [_tc(_p(icon, align="center"), 700, fill=HEAD, margin=(110, 160, 110, 0), valign="center"),
             _tc(text, width - 700, fill=HEAD, margin=(110, 120, 110, 200), valign="center")]
    if not icon:
        cells = [_tc(text, width, fill=HEAD, margin=(160, 200, 160, 200), valign="center")]
        return _table([cells], [width])
    return _table([cells], [700, width - 700])


def _crop_drawing(card: dict[str, Any], width_pt: float, *, circle: bool = False) -> str:
    """The sheet's small drawing alone (without header, panels and footer) as a Word drawing of
    shapes; for a cycle, its circle only, since its steps follow as text."""
    import re
    import zlib

    from diagramforge import card_word as cw
    from diagramforge.card import render_card_svg, validate_card_data
    from lxml import etree

    model = validate_card_data(dict(card, panels=[], footer=" "))
    svg = render_card_svg(model, "light", id_prefix="wordmain", background=False, parts=True)
    root = etree.fromstring(svg.encode("utf-8"))
    ns = "{http://www.w3.org/2000/svg}"
    main = next((g for g in root.iter(ns + "g") if g.get("data-part") == "main"), None)
    if main is None:
        return ""
    for group in [g for g in root if g is not main and g.tag == ns + "g"]:
        root.remove(group)
    header = re.search(r'data-part="header">.*?<rect[^>]*\by="([\d.]+)"[^>]*\bheight="([\d.]+)"', svg, re.DOTALL)
    top = float(header.group(1)) + float(header.group(2)) if header else 0.0
    full = cw._number(root.get("width"))
    left, right, bottom = 0.0, full, cw._number(root.get("height")) - 30
    if circle:
        # the circle alone, cropped to its own box: Word (and LibreOffice) stretch a group's
        # shapes to fill its frame, so empty room in the frame would make the circle an oval
        xs, ys = [], []
        for child in list(main):
            x = cw._number(child.get("x") or child.get("cx"), 0.0)
            if x >= 170.0 or (child.get("points") and min(float(v.split(",")[0]) for v in child.get("points").split()) >= 170.0):
                main.remove(child)
                continue
            if child.get("r"):
                r = cw._number(child.get("r"))
                xs += [x - r, x + r]
                ys += [cw._number(child.get("cy")) - r, cw._number(child.get("cy")) + r]
            for point in (child.get("points") or "").split():
                px, py = (float(v) for v in point.split(","))
                xs.append(px)
                ys.append(py)
        left, right, top, bottom = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
    factor = width_pt / (right - left)
    drawing = cw._Drawing(1 + zlib.crc32((card.get("title") or "").encode("utf-8")) % 9000 * 1000 + 500)
    cw._walk(root, drawing, -left * factor, -top * factor, factor, root.get("fill"))
    drawing.flush()
    cx, cy = int((right - left) * factor * cw.EMU), int((bottom - top) * factor * cw.EMU)
    group = next(drawing.ids)
    return (
        '<w:r><w:drawing>'
        f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
        f'<wp:docPr id="{group}" name="Card drawing {group}" descr=""/>'
        '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup">'
        f'<wpg:wgp xmlns:wpg="{cw.WPG}" xmlns:wps="{cw.WPS}"><wpg:cNvGrpSpPr/><wpg:grpSpPr>'
        f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/><a:chOff x="0" y="0"/>'
        f'<a:chExt cx="{cx}" cy="{cy}"/></a:xfrm></wpg:grpSpPr>' + "".join(drawing.shapes) +
        "</wpg:wgp></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
    )


def _main(card: dict[str, Any], width: int) -> str:
    if cycle := card.get("cycle"):
        steps = "".join(_p([_number(str(n), boxed=True), _run("\u2002" + str(item))], after=4, indent=18, hanging=18)
                        for n, item in enumerate(cycle.get("items", []), 1))
        circle = _crop_drawing(card, 118, circle=True)
        return _table([[_tc(_p(circle, before=3), 2600, valign="top"), _tc(steps, width - 2600, valign="center")]],
                      [2600, width - 2600]) + _gap(2)
    if any(card.get(k) for k in ("levels", "stats", "timeline")):
        return _p(_crop_drawing(card, width / 20 * 0.8), align="center", after=2)
    return ""


def _key(panel: dict[str, Any], width: int) -> str:
    body = _p(_run(panel.get("title", "Key Takeaway"), 6.5, bold=True, colour=KEY_EDGE, caps=True), after=2)
    body += _p(_run(panel.get("text")), after=0)
    return _table([[_tc(body, width, fill=KEY_FILL, edge=KEY_EDGE, margin=(100, 160, 100, 160))]], [width]) + _gap(2)


def _columns(items: Sequence[str], width: int, numbered: bool) -> str:
    half = (len(items) + 1) // 2
    cells = []
    for start, chunk in ((0, items[:half]), (half, items[half:])):
        paras = "".join(
            _p([_number(str(start + i)) if numbered else "", _run("\u2002" + item if numbered else item)],
               after=2, indent=12 if numbered else 0, hanging=12 if numbered else 0)
            for i, item in enumerate(chunk, 1))
        cells.append(paras)
    gutter = 360
    side = (width - gutter) // 2
    return _table([[_tc(cells[0], side), _tc("", gutter), _tc(cells[1], side)]], [side, gutter, side])


def _panel(panel: dict[str, Any], width: int) -> str:
    kind = panel["kind"]
    out = _label(panel.get("title", ""), width)
    if panel.get("text"):
        out += _p(_run(panel["text"]), after=2)
    entries = panel.get("entries") or []
    if kind == "decisions":
        rows = [[_tc(_p(_link(_run(e.get("note"), bold=True), e.get("link")), after=2), 560),
                 _tc(_p([_run(e.get("title"), bold=True), _run("  " + " · ".join(e.get("items", [])), colour=MUTED)],
                        after=2), width - 560)] for e in entries]
        out += _table(rows, [560, width - 560])
    elif kind == "pitfalls":
        out += "".join(_p([_run(e.get("title"), bold=True)] + ([_run(" " + e["text"], colour=MUTED)] if e.get("text") else []),
                          after=2) for e in entries)
    elif kind == "results":
        gap = 120
        columns = max(1, min(len(entries), 4))
        cell = (width - gap * (columns - 1)) // columns
        rows = []
        for start in range(0, len(entries), columns):
            row = []
            for n, e in enumerate(entries[start:start + columns]):
                if n:
                    row.append(_tc("", gap))
                row.append(_tc(_p(_run(e.get("title"), bold=True), after=1) + _p(_run(e.get("text"), colour=MUTED)),
                               cell, fill=TILE, edge=LINE, margin=(70, 110, 70, 110)))
            while len(row) < 2 * columns - 1:
                row += [_tc("", gap), _tc("", cell)]
            rows.append(row)
        widths = [cell if i % 2 == 0 else gap for i in range(2 * columns - 1)]
        out += _table(rows, widths) + _gap(2)
    elif kind == "links":
        tag = (f'<w:bdr w:val="single" w:sz="4" w:space="1" w:color="{CHIP}"/>'
               f'<w:shd w:val="clear" w:color="auto" w:fill="{CHIP}"/>')
        runs = []
        for e in entries:
            text = ((e["note"] + " ") if e.get("note") else "") + str(e.get("title"))
            runs.append(_link(_run("\u00a0" + text.replace(" ", "\u00a0") + "\u00a0", 7, bold=True, extra=tag), e.get("link")))
            runs.append(_run("   ", 7))
        out += _p(runs, after=2, extra="")
    elif entries:
        out += "".join(_p([_run(e.get("title"), bold=True), _run(" " + str(e.get("text") or ""))], after=2) for e in entries)
    if items := panel.get("items"):
        if kind == "takeaways" and panel.get("columns", 1) > 1:
            out += _columns(items, width, numbered=True)
        else:
            mark = {"checklist": "\u2610\u2002", "takeaways": None}.get(kind, "\u2022\u2002")
            out += "".join(_p([_number(str(n)) + _run("\u2002") if mark is None else _run(mark, colour=MUTED), _run(item)],
                              after=2, indent=12, hanging=12) for n, item in enumerate(items, 1))
    for row in panel.get("rows") or []:
        out += _p([_run(row[0] + ": ", bold=True), _run(" ".join(row[1:]))], after=2)
    return out


def _phases(card: dict[str, Any], width: int) -> str:
    phases = card.get("phases") or []
    if not phases:
        return ""
    columns = min(3, len(phases))
    gap = 100
    cell = (width - gap * (columns + 1)) // columns
    rows = []
    for start in range(0, len(phases), columns):
        row = []
        for phase in phases[start:start + columns]:
            body = _p([_run(phase.get("label"), 9, bold=True)] + ([_run("  " + phase["range"], colour=MUTED)]
                                                                   if phase.get("range") else []), after=2)
            if phase.get("text"):
                body += _p(_run(phase["text"], 7, colour=MUTED), after=2)
            body += "".join(_p([_run(str(s.get("number")), bold=True, colour=MUTED), _run("\u2002"),
                                _link(_run(s.get("label")), s.get("link"))], after=2, indent=12, hanging=12)
                            for s in phase.get("steps", []))
            row.append(_tc(body, cell, fill=TILE, edge=EDGE, margin=(100, 120, 100, 120)))
        row += [_tc("", cell) for _ in range(columns - len(row))]
        rows.append(row)
    return _table(rows, [cell] * columns, spacing=gap)


ORDER = ("key", "takeaways", "decisions", "pitfalls", "checklist", "results", "links",
         "info", "when", "outcomes", "routes")


def card_openxml(card: dict[str, Any], width_pt: float) -> str:
    """The card as Word paragraphs and tables ``width_pt`` wide (the text width)."""
    width = int(width_pt * 20)
    panels = sorted(card.get("panels") or [], key=lambda p: ORDER.index(p["kind"]) if p["kind"] in ORDER else 99)
    out = [_header(card, width), _gap(6), _main(card, width), _phases(card, width)]
    index = 0
    while index < len(panels):
        panel = panels[index]
        nxt = panels[index + 1] if index + 1 < len(panels) else None
        if panel["kind"] == "key":
            out.append(_key(panel, width))
        elif panel.get("half") and nxt and nxt.get("half"):
            gutter = 360
            side = (width - gutter) // 2
            out.append(_table([[_tc(_panel(panel, side), side), _tc("", gutter), _tc(_panel(nxt, side), side)]],
                              [side, gutter, side]))
            index += 1
        else:
            out.append(_panel(panel, width))
        index += 1
    if card.get("footer"):
        out.append(_p(_run(card["footer"], 6.5, colour=MUTED), before=6, align="right", keep=False))
    else:
        out.append(_p("", keep=False))
    return "".join(x for x in out if x)
