"""The reference cards as HTML for the reading site (owner request 2027-01-02).

The printed card is a drawing (PDF, Word, EPUB, the video copy). On the web the same card data
is written as HTML: the text can be selected, the site search finds it, a screen reader reads it
in order, it reflows to one column on a phone and follows the light and dark schemes. The data
and its order are the drawing's; nothing here adds or rewords text.
"""

from __future__ import annotations

import posixpath
from collections.abc import Callable
from html import escape
from typing import Any

PANEL_ORDER = ("key", "takeaways", "decisions", "pitfalls", "checklist", "results", "links",
               "info", "when", "outcomes", "routes")


def _e(text: Any) -> str:
    return escape(str(text or ""), quote=True)


def _a(text: str, link: str | None, resolve: Callable[[str], str]) -> str:
    if not link:
        return text
    external = link.startswith(("http://", "https://"))
    return f'<a href="{_e(resolve(link))}"{" rel=\"noopener\"" if external else ""}>{text}</a>'


def _label(title: str) -> str:
    return f'<p class="hb-card-label" role="heading" aria-level="3">{_e(title)}</p>'


def _drawing(key: str, card: dict[str, Any]) -> str:
    """The card's small drawing (pyramid, cycle, figures, timeline) as inline SVG, as printed:
    the drawing's own block, without the card's header and footer, in both schemes."""
    import re

    from diagramforge.card import render_card_svg, validate_card_data

    model = validate_card_data(dict(card, panels=[], footer=" "))
    out = []
    for scheme in ("light", "dark"):
        svg = render_card_svg(model, scheme, id_prefix=f"{key}-web-{scheme}", background=False, parts=True)
        header = re.search(r'data-part="header">.*?<rect[^>]*\by="([\d.]+)"[^>]*\bheight="([\d.]+)"', svg, re.DOTALL)
        top = float(header.group(1)) + float(header.group(2)) if header else 0.0
        width, height = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
        bottom = height - 30  # the footer line
        svg = re.sub(r'<g id="[^"]*" data-part="(header|footer)">.*?</g>(?=<g id|</svg>)', "", svg, flags=re.DOTALL)
        svg = re.sub(r'viewBox="0 0 [\d.]+ [\d.]+" width="[\d.]+" height="[\d.]+"',
                     f'viewBox="0 {top:.1f} {width:.0f} {bottom - top:.1f}" width="100%"', svg, count=1)
        svg = re.sub(r'\srole="img" aria-label="[^"]*"', ' aria-hidden="true"', svg, count=1)
        svg = re.sub(r'\sdata-part="[^"]*"', "", svg)  # the blocks' ids belong to the HTML card
        out.append(f'<div class="hb-card-drawing hb-card-{scheme}">{svg}</div>')
    return "".join(out)


def _circle(key: str, card: dict[str, Any]) -> str:
    """A cycle's circle alone: its steps follow as text."""
    import re

    drawing = _drawing(key + "-circle", card)
    # the steps drawn beside the circle go: the card gives them as text
    drawing = re.sub(r'<text x="([\d.]+)"[^>]*>[^<]*</text>',
                     lambda m: "" if float(m.group(1)) >= 170 else m.group(0), drawing)
    drawing = re.sub(r'<circle cx="([\d.]+)"[^>]*/>', lambda m: "" if float(m.group(1)) >= 170 else m.group(0), drawing)
    drawing = re.sub(r'viewBox="0 ([\d.]+) [\d.]+ ([\d.]+)" width="100%"',
                     lambda m: f'viewBox="20 {m.group(1)} 150 {m.group(2)}" width="100%"', drawing)
    return f'<div class="hb-card-circle">{drawing}</div>'


def _main(card: dict[str, Any], resolve: Callable[[str], str]) -> str:
    """The card's small drawing as HTML: a pyramid's levels, a cycle, figures or a timeline."""
    if levels := card.get("levels"):
        rows = "".join(
            f'<li style="--hb-level:{i}"><b>{_e(item.get("label"))}</b> <span>{_e(item.get("text"))}</span>'
            + (f' <em>{_e(item["note"])}</em>' if item.get("note") else "") + "</li>"
            for i, item in enumerate(levels.get("items", [])))
        caption = f'<figcaption>{_e(levels.get("caption"))}</figcaption>' if levels.get("caption") else ""
        return f'<figure class="hb-card-main hb-card-levels">{caption}<ol>{rows}</ol></figure>'
    if cycle := card.get("cycle"):
        rows = "".join(f"<li>{_e(item)}</li>" for item in cycle.get("items", []))
        return f'<figure class="hb-card-main hb-card-cycle"><ol>{rows}</ol></figure>'
    if stats := card.get("stats"):
        tiles = "".join(
            f'<div><strong>{_e(item.get("value"))}</strong> <b>{_e(item.get("label"))}</b>'
            + (f' <span>{_e(item["note"])}</span>' if item.get("note") else "") + "</div>"
            for item in stats.get("items", []))
        caption = _e(stats.get("caption")) + (f' · {_e(stats["measure"])}' if stats.get("measure") else "")
        return f'<figure class="hb-card-main hb-card-stats"><figcaption>{caption}</figcaption><div>{tiles}</div></figure>'
    if timeline := card.get("timeline"):
        rows = "".join(
            f'<li><b>{_e(item.get("label") or item.get("when"))}</b> <span>{_e(item.get("text"))}</span></li>'
            for item in timeline.get("items", []))
        caption = f'<figcaption>{_e(timeline.get("caption"))}</figcaption>' if timeline.get("caption") else ""
        return f'<figure class="hb-card-main hb-card-timeline">{caption}<ol>{rows}</ol></figure>'
    return ""


def _entries(panel: dict[str, Any], resolve: Callable[[str], str]) -> str:
    kind = panel["kind"]
    entries = panel.get("entries") or []
    if kind == "decisions":
        rows = "".join(
            f'<li data-part="decision-{n}"><span class="hb-card-num">{_a(_e(e.get("note")), e.get("link"), resolve)}</span>'
            f'<span><b>{_e(e.get("title"))}</b> <span class="hb-card-muted">{" · ".join(_e(i) for i in e.get("items", []))}</span></span></li>'
            for n, e in enumerate(entries, start=1))
        return f'<ol class="hb-card-decisions">{rows}</ol>'
    if kind == "pitfalls":
        return '<ul class="hb-card-plain">' + "".join(
            f'<li><b>{_e(e.get("title"))}</b> <span class="hb-card-muted">{_e(e.get("text"))}</span></li>'
            for e in entries) + "</ul>"
    if kind == "results":
        return '<div class="hb-card-tiles">' + "".join(
            f'<div><b>{_e(e.get("title"))}</b><span>{_e(e.get("text"))}</span></div>' for e in entries) + "</div>"
    if kind == "links":
        return '<ul class="hb-card-chips">' + "".join(
            f'<li>{_a((f"<small>{_e(e["note"])}</small> " if e.get("note") else "") + _e(e.get("title")), e.get("link"), resolve)}</li>'
            for e in entries) + "</ul>"
    return '<ul class="hb-card-plain">' + "".join(
        f'<li><b>{_e(e.get("title"))}</b> {_e(e.get("text"))}</li>' for e in entries) + "</ul>"


def _panel(panel: dict[str, Any], resolve: Callable[[str], str]) -> str:
    kind = panel["kind"]
    body = ""
    if kind == "key":
        return (f'<section class="hb-card-key" data-part="panel-key">{_label(panel.get("title", "Key Takeaway"))}'
                f'<p>{_e(panel.get("text"))}</p></section>')
    if panel.get("text"):
        body += f"<p>{_e(panel['text'])}</p>"
    if panel.get("entries"):
        body += _entries(panel, resolve)
    if items := panel.get("items"):
        tag = "ol" if kind == "takeaways" else "ul"
        css = {"takeaways": "hb-card-numbered", "checklist": "hb-card-checks"}.get(kind, "hb-card-plain")
        cols = " hb-card-two" if panel.get("columns", 1) > 1 else ""
        body += f'<{tag} class="{css}{cols}">' + "".join(f"<li>{_e(i)}</li>" for i in items) + f"</{tag}>"
    if rows := panel.get("rows"):
        body += '<dl class="hb-card-rows">' + "".join(
            f"<dt>{_e(r[0])}</dt><dd>{_e(r[1] if len(r) > 1 else '')}</dd>" for r in rows) + "</dl>"
    half = " hb-card-half" if panel.get("half") else ""
    return f'<section class="hb-card-panel hb-card-{kind}{half}" data-part="panel-{kind}">{_label(panel.get("title", ""))}{body}</section>'


def _phases(card: dict[str, Any], resolve: Callable[[str], str]) -> str:
    parts = []
    for phase in card.get("phases") or []:
        steps = "".join(
            f'<li><span class="hb-card-num">{_e(s.get("number"))}</span>{_a(_e(s.get("label")), s.get("link"), resolve)}</li>'
            for s in phase.get("steps", []))
        head = f'<b>{_e(phase.get("label"))}</b>' + (f' <span class="hb-card-muted">{_e(phase["range"])}</span>'
                                                      if phase.get("range") else "")
        text = f'<p class="hb-card-muted">{_e(phase["text"])}</p>' if phase.get("text") else ""
        parts.append(f'<section class="hb-card-phase"><p class="hb-card-phase-head">{head}</p>{text}<ol>{steps}</ol></section>')
    return f'<div class="hb-card-phases">{"".join(parts)}</div>' if parts else ""


def card_html(key: str, card: dict[str, Any], *, link_base: str, sections: list[dict[str, Any]] | None = None,
              sections_label: str = "Sections") -> str:
    """The card ``key`` as one ``<article>``. Links in the data are relative to ``link_base`` (the
    folder the drawing's links were written for); they are rewritten from the page's own folder."""

    def resolve(link: str) -> str:
        if link.startswith(("http://", "https://", "#")):
            return link
        return posixpath.normpath(posixpath.join(link_base, link))

    from diagramforge.card import _icon

    icon = _icon(card.get("icon"), 0, 0, 30, "currentColor") if card.get("icon") else ""
    icon = icon.replace('x="0" y="0" ', 'class="hb-card-icon" ', 1)
    head = (f'<header class="hb-card-head" data-part="header">{icon}<div><p class="hb-card-eyebrow">{_e(card.get("eyebrow"))}</p>'
            f'<p class="hb-card-title">{_e(card.get("title"))}</p>'
            + (f'<p class="hb-card-sub">{_e(card["subtitle"])}</p>' if card.get("subtitle") and card.get("phases") else "")
            + "</div></header>")
    panels = sorted(card.get("panels") or [], key=lambda p: PANEL_ORDER.index(p["kind"]) if p["kind"] in PANEL_ORDER else 99)
    drawn = any(card.get(k) for k in ("levels", "cycle", "stats", "timeline"))
    main = ""
    if card.get("cycle"):
        # a cycle: its circle, and its steps beside it (under it on a phone) as text, once
        steps = _main(card, resolve).replace('<figure class="hb-card-main ', '<div class="hb-card-steps ', 1)
        steps = steps.replace("</figure>", "</div>")
        main = f'<figure class="hb-card-main hb-card-cyclewrap" data-part="main">{_circle(key, card)}{steps}</figure>'
    elif drawn:
        phone = _main(card, resolve).replace('class="hb-card-main ', 'class="hb-card-phone ', 1)
        main = (f'<figure class="hb-card-main" data-part="main"><div class="hb-card-wide">{_drawing(key, card)}</div>'
                f'{phone}</figure>')
    body = [main, _phases(card, resolve)]
    body += [_panel(p, resolve) for p in panels]
    if sections:
        chips = "".join(f'<li>{_a(_e(s.get("text")), s.get("link"), resolve)}</li>' for s in sections)
        body.append(f'<section class="hb-card-panel hb-card-sections" data-part="sections">{_label(sections_label)}'
                    f'<ul class="hb-card-chips">{chips}</ul></section>')
    foot = f'<footer class="hb-card-foot" data-part="footer">{_e(card.get("footer"))}</footer>' if card.get("footer") else ""
    return (f'<article class="hb-card" id="{_e(key)}-card" aria-label="{_e(card.get("title"))}">{head}'
            f'<div class="hb-card-body">{"".join(b for b in body if b)}</div>{foot}</article>')


_CSS_TEMPLATE = (
    ".hb-card{margin:1rem 0 2rem;font-size:0.95rem;line-height:1.5;text-align:left}"
    ".hb-card-drawing svg{display:block;max-width:100%;height:auto}.hb-card-dark{display:none}"
    "body.quarto-dark .hb-card-light{display:none}body.quarto-dark .hb-card-dark{display:block}"
    ".hb-card p{margin:0}"
    ".hb-card-head{background:@L.head@;color:@L.head_ink@;padding:0.9rem 1.1rem;border-radius:10px;display:flex;gap:0.9rem;align-items:center}"
    ".hb-card-icon{flex:0 0 auto;width:2rem;height:2rem}"
    ".hb-card .hb-card-phone{display:none}.hb-card-circle svg{width:11rem;max-width:100%;margin:0 auto}"
    ".hb-card-cyclewrap{display:flex;gap:1.5rem;align-items:center}.hb-card-cyclewrap>.hb-card-circle{flex:0 0 11rem}"
    ".hb-card-steps{flex:1;min-width:0}"
    ".hb-card-eyebrow{font-size:0.72rem;letter-spacing:0.04em;text-transform:uppercase;opacity:0.85}"
    ".hb-card-title{font-size:1.3rem;font-weight:700;line-height:1.25;margin-top:0.15rem!important}"
    ".hb-card-sub{margin-top:0.4rem!important;opacity:0.9;font-size:0.92rem}"
    ".hb-card-body{display:grid;grid-template-columns:1fr 1fr;gap:1rem 1.5rem;padding:1rem 0}"
    ".hb-card-body>*{grid-column:1/-1;min-width:0}.hb-card-body>.hb-card-half{grid-column:auto}"
    ".hb-card-label{display:flex;align-items:center;gap:0.6rem;font-size:0.72rem;font-weight:700;letter-spacing:0.05em;"
    "text-transform:uppercase;color:var(--muted,@L.muted@);margin-bottom:0.45rem!important}"
    ".hb-card-label::after{content:'';flex:1;height:1px;background:@L.line@}"
    ".hb-card-key{border:1.5px solid @L.accent@;background:@L.accent_light@;border-radius:8px;padding:0.7rem 0.9rem}"
    ".hb-card-key .hb-card-label{color:@L.accent@;margin-bottom:0.2rem!important}.hb-card-key .hb-card-label::after{display:none}"
    ".hb-card ol,.hb-card ul{margin:0;padding:0;list-style:none}"
    ".hb-card li{margin:0 0 0.4rem}"
    ".hb-card-muted{color:var(--muted,@L.muted@)}"
    ".hb-card-numbered{counter-reset:hb}.hb-card-numbered li{counter-increment:hb;position:relative;padding-left:1.6rem}"
    ".hb-card-numbered li::before{content:counter(hb);position:absolute;left:0;top:0.1rem;font-size:0.72rem;font-weight:700;"
    "width:1.15rem;height:1.15rem;border-radius:50%;background:var(--canvas,@L.panel@);text-align:center;line-height:1.15rem}"
    ".hb-card-two{columns:2;column-gap:1.5rem}.hb-card-two li{break-inside:avoid}"
    ".hb-card-decisions li,.hb-card-phase li{display:flex;gap:0.6rem}"
    ".hb-card-num{flex:0 0 2.2rem;font-weight:700;font-variant-numeric:tabular-nums}"
    ".hb-card-checks li{position:relative;padding-left:1.6rem}"
    ".hb-card-checks li::before{content:'';position:absolute;left:0;top:0.25rem;width:0.9rem;height:0.9rem;"
    "border:1.5px solid var(--muted,@L.muted@);border-radius:3px}"
    ".hb-card-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(10rem,1fr));gap:0.6rem}"
    ".hb-card-tiles>div,.hb-card-stats>div>div{border:1px solid var(--border,@L.line@);border-radius:8px;padding:0.55rem 0.7rem;"
    "background:@L.panel@;border-color:@L.line@}"
    ".hb-card-tiles b{display:block}.hb-card-tiles span{color:var(--muted,@L.muted@);font-size:0.88rem}"
    ".hb-card-chips{display:flex;flex-wrap:wrap;gap:0.4rem}"
    ".hb-card-chips li{margin:0;border:1px solid var(--border,@L.line@);border-radius:999px;padding:0.15rem 0.65rem;"
    "background:@L.chip@;border-color:@L.chip@;font-size:0.88rem}.hb-card-chips small{font-weight:700;margin-right:0.2rem}"
    ".hb-card figure,.hb-card figcaption{text-align:left}.hb-card-main{margin:0}.hb-card-main figcaption{font-weight:600;margin-bottom:0.45rem}"
    ".hb-card-levels li{margin:0 auto 0.35rem;padding:0.45rem 0.8rem;border:1px solid @L.border@;background:@L.panel@;border-radius:6px;"
    "width:calc(62% + var(--hb-level) * 19%);max-width:100%}"
    ".hb-card-levels li em{display:block;font-style:normal;color:var(--muted,@L.muted@);font-size:0.88rem}"
    ".hb-card-cycle ol{counter-reset:hb;border-left:2px solid @L.border@;margin-left:0.6rem;padding-left:0.2rem}"
    ".hb-card-cycle li{counter-increment:hb;position:relative;padding-left:1.8rem}"
    ".hb-card-cycle li::before{content:counter(hb);position:absolute;left:0;top:0.05rem;width:1.3rem;height:1.3rem;"
    "border:1.5px solid @L.border@;border-radius:50%;background:@L.panel@;text-align:center;line-height:1.2rem;font-size:0.75rem;font-weight:700}"
    ".hb-card-cycle-back{color:@L.border@;margin-left:0.2rem!important}"
    ".hb-card-stats>div{display:grid;grid-template-columns:repeat(auto-fit,minmax(9rem,1fr));gap:0.6rem}"
    ".hb-card-stats strong{display:block;font-size:1.35rem}.hb-card-stats span{display:block;color:var(--muted,@L.muted@);font-size:0.88rem}"
    ".hb-card-timeline li{border-left:2px solid @L.border@;padding-left:0.7rem}"
    ".hb-card-phases{display:grid;grid-template-columns:repeat(auto-fit,minmax(17rem,1fr));gap:0.8rem}"
    ".hb-card-phase{border:1px solid @L.border@;border-radius:8px;padding:0.7rem 0.8rem;background:var(--canvas,@L.panel@)}"
    ".hb-card-phase-head{font-size:1rem}.hb-card-phase>p.hb-card-muted{font-size:0.88rem;margin:0.2rem 0 0.4rem!important}"
    ".hb-card-phase li{margin:0 0 0.25rem}.hb-card-phase .hb-card-num{flex-basis:1.6rem;color:var(--muted,@L.muted@)}"
    ".hb-card-rows{display:grid;grid-template-columns:minmax(8rem,30%) 1fr;gap:0.3rem 0.8rem;margin:0}"
    ".hb-card-rows dt{font-weight:600}.hb-card-rows dd{margin:0}"
    ".hb-card-foot{padding:0 0 0.8rem;text-align:right;font-size:0.8rem;color:var(--muted,@L.muted@)}"
    "body.quarto-dark .hb-card-head{background:@D.head@}"
    "body.quarto-dark .hb-card-key{background:@D.accent_light@;border-color:@D.accent@}body.quarto-dark .hb-card-key .hb-card-label{color:@D.accent@}"
    "body.quarto-dark .hb-card-levels li,body.quarto-dark .hb-card-cycle li::before{background:transparent}"
    "body.quarto-dark .hb-card-tiles>div,body.quarto-dark .hb-card-stats>div>div{background:@D.panel@;border-color:@D.line@}"
    "body.quarto-dark .hb-card-chips li{background:@D.chip@;border-color:@D.line@}body.quarto-dark .hb-card-label::after{background:@D.line@}"
    "@media (max-width:640px){.hb-card-wide{display:none}.hb-card .hb-card-phone{display:block}"
    ".hb-card-cyclewrap{flex-direction:column;align-items:stretch}.hb-card-cyclewrap>.hb-card-circle{flex:none}"
    ".hb-card-body{grid-template-columns:1fr}.hb-card-body>.hb-card-half{grid-column:1/-1}"
    ".hb-card-two{columns:1}.hb-card-levels li{width:100%}.hb-card-rows{grid-template-columns:1fr}}"
    "@media print{.hb-card{break-inside:auto}}"
)


def _css() -> str:
    """The card's style in the colours of the printed sheet (DiagramForge's book look)."""
    import re

    from diagramforge.card_sheet import SHEET

    schemes = {"L": SHEET["light"], "D": SHEET["dark"]}
    return re.sub(r"@([LD])\.(\w+)@", lambda m: schemes[m.group(1)][m.group(2)].lower(), _CSS_TEMPLATE)


CARD_HTML_CSS = _css()
