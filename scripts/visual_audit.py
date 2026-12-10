#!/usr/bin/env python3
"""Capture the reading-site and portal design evidence and check the shared design contract.

``capture`` serves a built book site and a built portal from one local origin and records:

* screenshots of the same pages at 1440x900 and 390x844 in light and dark;
* the search palette open with a real query, at both widths;
* a contact sheet of a native page-to-page navigation in a book, at both widths;
* ``checks.json``: the contract checks below, measured in Chromium.

``compare`` pairs two capture directories by file name and writes a side-by-side sheet and a
changed-pixel count for each screenshot, so a pull request can show its before and after.

Each check carries the finding id of the 2026-12-02 design audit. ``KNOWN_GAPS`` lists the
checks that the current toolkit is known to fail; the change that fixes one removes its id. With
``--strict``, an unexpected failure and a known gap that now passes both fail the run, so the list
can only shrink deliberately.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Thread
import time

VIEWPORTS = {"desktop": (1440, 900), "phone": (390, 844)}
SCHEMES = ("light", "dark")
HUB_HOST = "cesarcastrocuba.github.io/handbooks-hub"
# The library link of a book; the sample handbook (edition 0.7.0 on) links the HandbookForge site.
HUB_HOSTS = [HUB_HOST, "cesarcastrocuba.github.io/handbookforge"]
MONO_ALLOWED = "code, pre, kbd, samp, .sourceCode, .manuscript-card"

# Checks that the toolkit fails today. A fix removes its id in the same pull request.
KNOWN_GAPS: frozenset[str] = frozenset()


class AuditError(RuntimeError):
    pass


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # noqa: D102 - silence the per-request log
        pass


@contextmanager
def serve(root: Path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(root)))
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def chapter_pages(site: Path) -> list[Path]:
    """Chapter pages that carry the built chapter header, in reading order of their file names."""

    pages = sorted(site.glob("manuscript/chapters/*.html"))
    return [page for page in pages if "handbook-chapter-head" in page.read_text(encoding="utf-8")]


def guide_page(portal: Path) -> Path:
    for name in ("how-it-works.html", "create.html"):
        page = portal / name
        if page.is_file() and 'http-equiv="refresh"' not in page.read_text(encoding="utf-8"):
            return page
    raise AuditError(f"the portal has no guide page: {portal}")


def page_set(root: Path) -> dict[str, str]:
    """Named pages relative to the served root: portal home and guide, book home and chapter."""

    chapters = chapter_pages(root / "book")
    if len(chapters) < 2:
        raise AuditError("the book needs two chapters with a built chapter header")
    pages = {
        "portal-home": "portal/index.html",
        "portal-guide": guide_page(root / "portal").relative_to(root).as_posix(),
        "book-home": "book/index.html",
        "book-chapter": chapters[0].relative_to(root).as_posix(),
        "book-next": chapters[1].relative_to(root).as_posix(),
    }
    return pages


# ---------------------------------------------------------------- measurements in the page

MEASURE = """(args) => {
  const visible = (e) => { if (!e) return false; const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'
      && e.checkVisibility({checkOpacity: false}); };
  const px = (value) => parseFloat(value) || 0;
  const out = {};
  const body = getComputedStyle(document.body);
  out.bodySize = px(body.fontSize);
  const h1 = document.querySelector('main h1, #title-block-header h1, h1');
  if (h1) { const s = getComputedStyle(h1); out.h1 = {size: px(s.fontSize), weight: s.fontWeight}; }
  const rail = document.querySelector('.handbook-chapter-rail-title');
  if (rail) out.railTitle = {tag: rail.tagName, size: px(getComputedStyle(rail).fontSize)};
  const track = document.querySelector('.handbook-track-viewport');
  if (track) out.track = {scroll: track.scrollWidth, client: track.clientWidth,
    clamped: [...track.querySelectorAll('.handbook-track-item span')]
      .filter(e => e.scrollHeight > e.clientHeight + 1).map(e => e.textContent.trim())};
  const mono = getComputedStyle(document.documentElement).getPropertyValue('--font-mono')
    .split(',')[0].trim().replace(/["']/g, '');
  out.monoFamily = mono;
  const scope = args.scope ? document.querySelector(args.scope) : document.body;
  out.monoChrome = [];
  if (scope && mono) {
    for (const e of scope.querySelectorAll('*')) {
      if (!e.childNodes.length || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
      if (e.closest(args.monoAllowed)) continue;
      if (!visible(e)) continue;
      const family = getComputedStyle(e).fontFamily.split(',')[0].trim().replace(/["']/g, '');
      if (family === mono) {
        if (!args.scope && e.closest('main p, main li, main td, main th, main figcaption, main blockquote')
            && !e.closest('.handbook-chapter-head')) continue;
        out.monoChrome.push((e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : e.tagName)
          + ': ' + e.textContent.trim().slice(0, 24));
      }
    }
  }
  out.loadedWeights = [...new Set([...document.fonts].filter(f => f.status === 'loaded')
    .map(f => f.family.replace(/["']/g, '') + ' ' + f.weight))];
  const sans = getComputedStyle(document.body).fontFamily.split(',')[0].trim().replace(/["']/g, '');
  out.sansFamily = sans;
  out.usedWeights = [...new Set([...document.querySelectorAll('h1,h2,h3,h4,.btn,.sidebar-link,.nav-link,b,strong')]
    .filter(visible).filter(e => getComputedStyle(e).fontFamily.split(',')[0].trim().replace(/["']/g, '') === sans)
    .map(e => getComputedStyle(e).fontWeight))];
  out.hubLinks = [...document.querySelectorAll('a[href]')]
    .filter(a => [].concat(args.hubHost).some(h => a.href.includes(h)) || /^\\s*Handbook Hub\\s*$/.test(a.textContent))
    .map(a => ({visible: visible(a), inHeader: !!a.closest('#quarto-header'),
                inSidebar: !!a.closest('#quarto-sidebar, .handbook-guide-sidebar, .handbook-phone-bar')}));
  const bar = document.querySelector('#handbook-phone-bar');
  out.phoneBar = bar && visible(bar) ? [...bar.querySelectorAll('a, button')].filter(visible)
    .map(e => e.classList.contains('handbook-phone-title') ? 'handbook-phone-title'
      : e.getAttribute('aria-label') || e.title || e.textContent.trim() || e.className) : null;
  out.quartoHeaderVisible = visible(document.querySelector('#quarto-header'));
  out.transitionNames = {};
  for (const id of ['handbook-phone-bar', 'handbook-phone-nav', 'quarto-header']) {
    const e = document.getElementById(id);
    if (e) out.transitionNames[id] = getComputedStyle(e).viewTransitionName;
  }
  // A name shared by two rendered elements aborts every view transition on the page.
  const seenNames = {};
  for (const e of document.querySelectorAll('body *')) {
    const name = getComputedStyle(e).viewTransitionName;
    if (name && name !== 'none' && visible(e)) seenNames[name] = (seenNames[name] || 0) + 1;
  }
  out.transitionDuplicates = Object.keys(seenNames).filter(name => seenNames[name] > 1);
  out.navRenderBlocked = !!document.querySelector('link[rel="expect"][blocking~="render"][href="#handbook-phone-nav"]');
  const firstSidebar = document.querySelector('#quarto-sidebar .sidebar-item a, #quarto-sidebar .sidebar-link');
  const brand = document.querySelector('.navbar-title, .navbar-brand');
  out.sidebarFirst = firstSidebar ? firstSidebar.textContent.trim() : null;
  out.brand = brand ? brand.textContent.trim() : null;
  out.sidebarEnhanced = !!document.querySelector('#quarto-sidebar .handbook-nav-count');
  out.scrollWidth = document.documentElement.scrollWidth;
  return out;
}"""

# Accessibility floor (change 0136): WCAG 2.2 AA text contrast with the real opacity and
# background stack, a 12 px text floor, 24 px pointer targets (2.5.8) and figure alternatives.
ACCESSIBILITY = """() => {
  const visible = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none'
      && e.checkVisibility({checkOpacity: false}) && !e.closest('.visually-hidden, .visually-hidden-focusable, [aria-hidden="true"]'); };
  const rgba = (value) => { const m = value.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
    const parts = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    return [parts[0], parts[1], parts[2], parts.length > 3 ? parts[3] : 1]; };
  const over = (top, under) => { const a = top[3]; return [0, 1, 2].map(i => top[i] * a + under[i] * (1 - a)).concat(1); };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const background = (e) => { const stack = [];
    for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n);
      if (s.backgroundImage !== 'none' && !/gradient/.test(s.backgroundImage)) return null;
      const c = rgba(s.backgroundColor); if (c && c[3] > 0) { stack.push(c); if (c[3] >= 1) break; } }
    let base = [255, 255, 255, 1]; for (let i = stack.length - 1; i >= 0; i--) base = over(stack[i], base); return base; };
  // The scroll reveal fades objects in once; a page measured mid-reveal is not a contrast defect.
  const reveal = 'main section.level2, main .callout, main figure, main table:has(caption), .card, #book-grid > .book';
  const opacity = (e) => { let o = 1; for (let n = e; n; n = n.parentElement) if (!n.matches(reveal)) o *= parseFloat(getComputedStyle(n).opacity); return o; };
  const name = (e) => (e.id ? '#' + e.id : e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className ? '.' + e.className.trim().split(/\\s+/)[0] : ''))
    + ' "' + (e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 24) + '"';
  const out = {contrast: [], small: [], targets: [], alts: []};
  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walker.nextNode(); t; t = walker.nextNode()) {
    const e = t.parentElement; if (!t.textContent.trim() || !e || seen.has(e) || !visible(e)) continue;
    seen.add(e);
    if (e.closest('svg, code, pre, .search-palette:not(:has(.search-palette-input:focus)), mark')) continue;
    const s = getComputedStyle(e), size = parseFloat(s.fontSize);
    if (size < 11.95 && !e.closest('sup, sub')) out.small.push(name(e) + ' ' + size + 'px');
    const bg = background(e), fg = rgba(s.color); if (!bg || !fg) continue;
    const ink = over([fg[0], fg[1], fg[2], fg[3] * opacity(e)], bg);
    const large = size >= 24 || (size >= 18.66 && parseInt(s.fontWeight, 10) >= 700);
    const value = ratio(ink, bg);
    if (value < (large ? 3 : 4.5) - 0.01) out.contrast.push(name(e) + ' ' + value.toFixed(2));
  }
  for (const e of document.querySelectorAll('a[href], button, input, select, summary, [role="button"], [tabindex]:not([tabindex="-1"])')) {
    if (!visible(e)) continue;
    const s = getComputedStyle(e);
    // WCAG 2.5.8 exempts a target inside a sentence: an inline link beside running text.
    if (s.display === 'inline' && [...e.parentElement.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const r = e.getBoundingClientRect();
    if (r.width < 23.5 || r.height < 23.5) out.targets.push(name(e) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
  }
  out.alts = [...document.querySelectorAll('main img')].filter(i => !i.hasAttribute('alt')).map(i => i.getAttribute('src'));
  out.contrast = [...new Set(out.contrast)].slice(0, 12);
  out.small = [...new Set(out.small)].slice(0, 12);
  out.targets = [...new Set(out.targets)].slice(0, 12);
  return out;
}"""

DRAWER_ESCAPE = """async () => {
  const visible = (e) => { if (!e) return false; const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const menu = document.querySelector('#handbook-phone-bar .handbook-phone-menu');
  if (!visible(menu)) return {menu: false};
  const drawer = document.getElementById(menu.getAttribute('aria-controls'));
  menu.click();
  await new Promise(r => setTimeout(r, 700));
  const opened = visible(drawer) && drawer.getBoundingClientRect().right > 10;
  const focusInside = drawer.contains(document.activeElement);
  document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
  await new Promise(r => setTimeout(r, 700));
  const closed = !visible(drawer) || drawer.getBoundingClientRect().right <= 1;
  return {menu: true, opened, focusInside, closed, focusBack: document.activeElement === menu};
}"""

ANCHOR = """() => {
  const bar = document.getElementById('handbook-phone-bar');
  const target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (!bar || !target) return null;
  const heading = target.matches('h1, h2, h3, h4') ? target : target.querySelector('h1, h2, h3, h4') || target;
  return {heading: Math.round(heading.getBoundingClientRect().top), bar: Math.round(bar.getBoundingClientRect().bottom)};
}"""


MARK_MENU = """() => {
  const visible = (e) => { if (!e) return false; const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const control = [...document.querySelectorAll('#handbook-phone-bar button, #quarto-header button')]
    .filter(visible).find(e => /menu|navigation/i.test(e.getAttribute('aria-label') || e.title || '')
      || e.matches('.navbar-toggler, .quarto-btn-toggle'));
  if (!control) return false;
  control.setAttribute('data-visual-audit-menu', '');
  return true;
}"""

HUB_VISIBLE = """(host) => [...document.querySelectorAll('a[href]')]
  .filter(a => [].concat(host).some(h => a.href.includes(h)) || /^\\s*Handbook Hub\\s*$/.test(a.textContent))
  .some(a => {
    const r = a.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0) || getComputedStyle(a).visibility === 'hidden') return false;
    for (let e = a; e; e = e.parentElement) if (parseFloat(getComputedStyle(e).opacity) === 0) return false;
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return !!hit && (hit === a || a.contains(hit));
  })"""


def hub_reachable(page, host: str | list[str] = HUB_HOSTS) -> bool:
    """A hub link a reader can use: visible, opaque and on top, at once or after a real click on
    the visible menu control. A covered or missing control means unreachable."""

    if page.evaluate(HUB_VISIBLE, host):
        return True
    if not page.evaluate(MARK_MENU):
        return False
    try:
        page.locator("[data-visual-audit-menu]").first.click(timeout=1500)
    except Exception:  # Playwright raises its own TimeoutError when something covers the control.
        return False
    page.wait_for_timeout(500)
    return bool(page.evaluate(HUB_VISIBLE, host))


PALETTE = """(args) => {
  const px = (value) => parseFloat(value) || 0;
  const first = (s) => s.split(',')[0].trim().replace(/["']/g, '');
  const get = (sel) => document.querySelector(sel);
  const out = {open: !!get('.search-palette:not([hidden])')};
  const mark = get('.search-palette-mark');
  if (mark) { const s = getComputedStyle(mark); out.markPadding = px(s.paddingLeft) + px(s.paddingRight); }
  const title = get('.search-palette-title');
  if (title) out.titleSize = px(getComputedStyle(title).fontSize);
  out.bodySize = px(getComputedStyle(document.body).fontSize);
  const mono = first(getComputedStyle(document.documentElement).getPropertyValue('--font-mono'));
  out.mono = [...document.querySelectorAll('.search-palette *')]
    .filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
    .filter(e => first(getComputedStyle(e).fontFamily) === mono)
    .map(e => e.className + ': ' + e.textContent.trim().slice(0, 16));
  return out;
}"""


def _context(browser, width: int, height: int, scheme: str, *, javascript: bool = True):
    return browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme,
                               reduced_motion="no-preference", java_script_enabled=javascript)


def _settle(page) -> None:
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(400)


def _open_palette(page, query: str) -> None:
    page.keyboard.press("Control+K")
    page.wait_for_selector(".search-palette-input", state="visible", timeout=5000)
    page.keyboard.type(query, delay=20)
    page.wait_for_selector(".search-palette-result", timeout=8000)
    page.wait_for_timeout(300)


def contact_sheet(page, frames: list[tuple[str, bytes]], path: Path, width: int) -> None:
    payload = {"frames": [(label, base64.b64encode(data).decode()) for label, data in frames],
               "width": width}
    encoded = page.evaluate("""async data => {
      const images = await Promise.all(data.frames.map(async ([label, s]) => [label,
        await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob())]));
      const w = data.width, h = Math.round(images[0][1].height * w / images[0][1].width), label = 24, cols = 5;
      const c = document.createElement('canvas');
      c.width = cols * w; c.height = Math.ceil(images.length / cols) * (h + label);
      const x = c.getContext('2d'); x.fillStyle = '#ffffff'; x.fillRect(0, 0, c.width, c.height);
      x.fillStyle = '#111111'; x.font = '14px sans-serif';
      images.forEach(([text, image], i) => { const left = i % cols * w, top = Math.floor(i / cols) * (h + label);
        x.fillText(text, left + 6, top + 17); x.drawImage(image, left, top + label, w, h); });
      return c.toDataURL('image/png').split(',')[1];
    }""", payload)
    path.write_bytes(base64.b64decode(encoded))


def navigation_frames(browser, base: str, source: str, target: str, width: int, height: int,
                      compositor, output: Path) -> dict:
    """Follow the native link from *source* to *target* and sample the compositor every 40 ms."""

    context = _context(browser, width, height, "light")
    context.add_init_script("""addEventListener('pagereveal', (event) => {
      if (!event.viewTransition) { window.__handbookReveal = 'none'; return; }
      window.__handbookReveal = 'pending';
      event.viewTransition.ready.then(() => { window.__handbookReveal = 'ready'; },
        (error) => { window.__handbookReveal = 'aborted: ' + error.message; });
    });""")
    page = context.new_page()
    page.goto(base + source, wait_until="networkidle")
    _settle(page)
    initial = page.screenshot()
    frames: list[tuple[float, bytes]] = []
    cdp = context.new_cdp_session(page)

    def receive(event):
        frames.append((time.time() * 1000, base64.b64decode(event["data"])))
        cdp.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})

    cdp.on("Page.screencastFrame", receive)
    cdp.send("Page.startScreencast", {"format": "png", "everyNthFrame": 1})
    clicked = time.time() * 1000
    page.locator("a").evaluate_all("""(nodes, target) => {
      const link = nodes.find(n => n.hasAttribute('href')
        && new URL(n.getAttribute('href'), location.href).href === target);
      if (!link) throw Error('no native link to ' + target);
      link.click();
    }""", base + target)
    page.wait_for_url(base + target)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(600)
    cdp.send("Page.stopScreencast")
    reveal = page.evaluate("window.__handbookReveal || 'none'")
    final = page.screenshot()
    # Time zero is the first compositor frame that differs from the resting page, so the sheet
    # shows the navigation itself whatever the local network and parse time were.
    start = next((stamp for stamp, data in frames if frames and data != frames[0][1]), clicked)
    chosen = [("before", initial)]
    for milliseconds in range(0, 601, 50):
        eligible = [data for stamp, data in frames if stamp <= start + milliseconds]
        chosen.append((f"{milliseconds} ms", eligible[-1] if eligible else initial))
    chosen.append(("settled", final))
    contact_sheet(compositor, chosen, output, 288 if width > 600 else 195)
    context.close()
    return {"frames": len(frames), "sheet": output.name, "reveal": reveal}


# ---------------------------------------------------------------- checks


REQUIRED_CONTROLS = ("menu", "search", "theme")


def control_role(label) -> str:
    """What a phone-bar control does, whatever its exact label; the page title link is "title"."""

    text = str(label).lower()
    for role, pattern in (("menu", r"menu|navigation|sidebar"), ("search", r"search"),
                          ("theme", r"dark|light|theme|colou?r scheme")):
        if re.search(pattern, text):
            return role
    return "title" if "handbook-phone-title" in text else text


def evaluate_checks(measure: dict) -> list[dict]:
    """Turn the raw measurements into named pass/fail checks with their evidence."""

    checks: list[dict] = []

    def check(name: str, passed: bool, detail) -> None:
        checks.append({"id": name, "pass": bool(passed), "detail": detail})

    phone = {key: value for key, value in measure.items() if key.endswith("/phone/light")}
    desk = {key: value for key, value in measure.items() if key.endswith("/desktop/light")}
    nojs = measure.get("nojs", {})

    chapter_phone_nojs = nojs.get("book-chapter/phone", {})
    check("A1-chrome-without-js",
          chapter_phone_nojs.get("phoneBar") is not None and not chapter_phone_nojs.get("quartoHeaderVisible"),
          {"phoneBar": chapter_phone_nojs.get("phoneBar"),
           "quartoHeaderVisible": chapter_phone_nojs.get("quartoHeaderVisible")})
    chapter_phone = measure.get("book-chapter/phone/light", {})
    names = chapter_phone.get("transitionNames", {})
    bar_names = [names.get(key) for key in ("handbook-phone-bar", "handbook-phone-nav")]
    duplicates = chapter_phone.get("transitionDuplicates", [])
    # The bottom bar closes the body: without a render-blocking expect link the new page is
    # revealed before the parser reaches it and the bar misses the transition snapshot.
    blocked = chapter_phone.get("navRenderBlocked")
    reveals = {key: value.get("reveal") for key, value in measure.items() if key.startswith("transition/")}
    check("A2-bars-own-transition-layer",
          all(name not in (None, "none") for name in bar_names) and len(set(bar_names)) == 2
          and not duplicates and bool(reveals) and all(value == "ready" for value in reveals.values())
          and blocked is True,
          {"names": names, "duplicates": duplicates, "reveal": reveals, "navRenderBlocked": blocked})
    check("A3-sidebar-without-js", nojs.get("book-chapter/desktop", {}).get("sidebarEnhanced") is True,
          {"sidebarEnhanced": nojs.get("book-chapter/desktop", {}).get("sidebarEnhanced")})
    book_phone = [value for key, value in phone.items() if key.startswith("book-")]
    check("A4-hub-link-on-phone",
          bool(book_phone) and all(page.get("hubReachable") is True for page in book_phone),
          {key: {"links": value.get("hubLinks"), "reachable": value.get("hubReachable")}
           for key, value in phone.items() if key.startswith("book-")})
    bars = {key.split("/")[0]: value.get("phoneBar") for key, value in phone.items()}
    roles = {key: [control_role(item) for item in bar] if bar is not None else None
             for key, bar in bars.items()}
    check("A5-same-phone-bar",
          all(role is not None for role in roles.values())
          and len({json.dumps(role) for role in roles.values()}) == 1
          and all(set(REQUIRED_CONTROLS) <= set(role) for role in roles.values()),
          roles)
    check("A5-search-on-phone",
          all(bar is not None and any("search" in str(item).lower() for item in bar) for bar in bars.values()),
          bars)

    home, guide = desk.get("portal-home/desktop/light", {}), desk.get("portal-guide/desktop/light", {})
    check("B1-same-title-scale", home.get("h1") == guide.get("h1") and home.get("h1") is not None,
          {"portal-home": home.get("h1"), "portal-guide": guide.get("h1")})
    missing = {}
    for key, value in measure.items():
        if "/" not in key or key.startswith("nojs") or key.startswith("palette"):
            continue
        loaded = {item.rsplit(" ", 1)[1] for item in value.get("loadedWeights", [])
                  if item.rsplit(" ", 1)[0] == value.get("sansFamily")}
        absent = sorted(set(value.get("usedWeights", [])) - loaded)
        if absent:
            missing[key] = {"used": value.get("usedWeights"), "loaded": sorted(loaded)}
    check("B2-loaded-font-weights", not missing, missing)

    chapter = measure.get("book-chapter/desktop/light", {})
    rail = chapter.get("railTitle")
    check("C1-rail-title-size", rail is not None and rail["size"] <= chapter.get("bodySize", 0),
          {"railTitle": rail, "bodySize": chapter.get("bodySize")})
    track = chapter.get("track")
    check("C2-track-fits",
          track is not None and track["scroll"] <= track["client"] + 1 and not track.get("clamped"), track)
    mono = {key: value.get("monoChrome") for key, value in measure.items()
            if isinstance(value, dict) and value.get("monoChrome") and not key.startswith("palette")}
    check("C4-no-mono-in-chrome", not mono, mono)

    palettes = {key: value for key, value in measure.items() if key.startswith("palette/")}
    check("D1-palette-mark-padding",
          bool(palettes) and all(value.get("markPadding", 1) == 0 for value in palettes.values()),
          {key: value.get("markPadding") for key, value in palettes.items()})
    check("D1-palette-title-size",
          bool(palettes) and all(value.get("titleSize", 99) <= value.get("bodySize", 0) * 1.15
                                 for value in palettes.values()),
          {key: [value.get("titleSize"), value.get("bodySize")] for key, value in palettes.items()})
    check("D1-no-mono-in-palette", bool(palettes) and not any(value.get("mono") for value in palettes.values()),
          {key: value.get("mono") for key, value in palettes.items()})

    duplicate = {key: [value.get("sidebarFirst"), value.get("brand")] for key, value in desk.items()
                 if key.startswith("book-") and value.get("sidebarFirst")
                 and value.get("sidebarFirst") == value.get("brand")}
    check("E2-sidebar-no-duplicate-title", not duplicate, duplicate)

    pages_measured = {key: value for key, value in measure.items()
                      if isinstance(value, dict) and "accessibility" in value}
    for check_id, field in (("H1-text-contrast", "contrast"), ("H2-text-at-least-12px", "small"),
                            ("H3-targets-at-least-24px", "targets"), ("H4-figure-alternatives", "alts")):
        found = {key: value["accessibility"][field] for key, value in pages_measured.items()
                 if value["accessibility"][field]}
        check(check_id, bool(pages_measured) and not found, found)
    drawers = {key: value for key, value in measure.items() if key.startswith("drawer/")}
    check("H5-drawer-focus-and-escape",
          bool(drawers) and all(value.get("menu") and value.get("opened") and value.get("focusInside")
                                and value.get("closed") and value.get("focusBack") for value in drawers.values()),
          drawers)
    anchor = measure.get("anchor/phone")
    check("H6-anchor-below-phone-bar", bool(anchor) and anchor["heading"] >= anchor["bar"], anchor)

    wide = {key: value.get("scrollWidth") for key, value in measure.items()
            if "/phone/" in key and isinstance(value, dict) and value.get("scrollWidth", 0) > 390}
    check("G-no-horizontal-scroll-on-phone", not wide, wide)
    return checks


def capture(book: Path, portal: Path, output: Path) -> dict:
    if output.exists():
        raise AuditError(f"output already exists: {output}")
    from playwright.sync_api import sync_playwright

    (output / "screenshots").mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="visual-audit-") as temporary:
        root = Path(temporary)
        shutil.copytree(book, root / "book")
        shutil.copytree(portal, root / "portal")
        pages = page_set(root)
        measure: dict[str, dict] = {}
        with serve(root) as base, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            compositor = browser.new_page()
            for viewport, (width, height) in VIEWPORTS.items():
                for scheme in SCHEMES:
                    context = _context(browser, width, height, scheme)
                    tab = context.new_page()
                    for name, relative in pages.items():
                        tab.goto(base + relative, wait_until="networkidle")
                        _settle(tab)
                        tab.screenshot(path=str(output / "screenshots" / f"{name}.{viewport}.{scheme}.png"))
                        measure[f"{name}/{viewport}/{scheme}"] = tab.evaluate(
                            MEASURE, {"scope": None, "monoAllowed": MONO_ALLOWED, "hubHost": HUB_HOSTS})
                        measure[f"{name}/{viewport}/{scheme}"]["accessibility"] = tab.evaluate(ACCESSIBILITY)
                        if viewport == "phone" and scheme == "light":
                            measure[f"{name}/{viewport}/{scheme}"]["hubReachable"] = hub_reachable(tab)
                    context.close()
                # Without JavaScript the generated markup alone must carry the shared chrome.
                context = _context(browser, width, height, "light", javascript=False)
                tab = context.new_page()
                for name in ("book-chapter", "portal-guide"):
                    tab.goto(base + pages[name], wait_until="load")
                    measure.setdefault("nojs", {})[f"{name}/{viewport}"] = tab.evaluate(
                        MEASURE, {"scope": None, "monoAllowed": MONO_ALLOWED, "hubHost": HUB_HOSTS})
                    tab.screenshot(path=str(output / "screenshots" / f"{name}.{viewport}.nojs.png"))
                context.close()
                context = _context(browser, width, height, "light")
                tab = context.new_page()
                for name in ("book-chapter", "portal-guide"):
                    tab.goto(base + pages[name], wait_until="networkidle")
                    _settle(tab)
                    query = "chapter" if name == "book-chapter" else "book"
                    _open_palette(tab, query)
                    tab.screenshot(path=str(output / "screenshots" / f"palette-{name}.{viewport}.light.png"))
                    measure[f"palette/{name}/{viewport}"] = tab.evaluate(PALETTE, {})
                context.close()
                if viewport == "phone":
                    context = _context(browser, width, height, "light")
                    tab = context.new_page()
                    for name in ("book-chapter", "portal-guide"):
                        tab.goto(base + pages[name], wait_until="networkidle")
                        _settle(tab)
                        measure[f"drawer/{name}"] = tab.evaluate(DRAWER_ESCAPE)
                    tab.goto(base + pages["book-chapter"], wait_until="networkidle")
                    section = tab.evaluate("[...document.querySelectorAll('main section.level2[id]')][1]?.id")
                    if section:
                        tab.goto(base + pages["book-chapter"] + "#" + section, wait_until="networkidle")
                        tab.wait_for_timeout(600)
                        measure["anchor/phone"] = tab.evaluate(ANCHOR)
                    context.close()
                measure[f"transition/{viewport}"] = navigation_frames(
                    browser, base, pages["book-chapter"], pages["book-next"], width, height, compositor,
                    output / "screenshots" / f"transition.{viewport}.png")
            browser.close()
    checks = evaluate_checks(measure)
    report = {"pages": pages, "checks": checks, "known_gaps": sorted(KNOWN_GAPS), "measure": measure}
    (output / "checks.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def verdict(checks: list[dict]) -> tuple[list[str], list[str]]:
    """Unexpected failures and known gaps that now pass."""

    failed = [item["id"] for item in checks if not item["pass"] and item["id"] not in KNOWN_GAPS]
    fixed = [item["id"] for item in checks if item["pass"] and item["id"] in KNOWN_GAPS]
    return failed, fixed


def summary(checks: list[dict]) -> str:
    lines = ["| Check | Result |", "| --- | --- |"]
    for item in checks:
        state = "pass" if item["pass"] else ("known gap" if item["id"] in KNOWN_GAPS else "FAIL")
        lines.append(f"| `{item['id']}` | {state} |")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- before/after


def compare(before: Path, after: Path, output: Path) -> dict:
    from playwright.sync_api import sync_playwright

    if output.exists():
        raise AuditError(f"output already exists: {output}")
    output.mkdir(parents=True)
    names = sorted({path.name for path in (before / "screenshots").glob("*.png")}
                   & {path.name for path in (after / "screenshots").glob("*.png")})
    if not names:
        raise AuditError("the two captures share no screenshot")
    report = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        for name in names:
            pair = [base64.b64encode((root / "screenshots" / name).read_bytes()).decode()
                    for root in (before, after)]
            result = page.evaluate("""async ([a, b]) => {
              const load = async s => createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob());
              const [x, y] = await Promise.all([load(a), load(b)]);
              const w = Math.max(x.width, y.width), h = Math.max(x.height, y.height);
              const read = (image) => { const c = new OffscreenCanvas(w, h); const g = c.getContext('2d');
                g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.drawImage(image, 0, 0); return g.getImageData(0, 0, w, h).data; };
              const p = read(x), q = read(y); let changed = 0;
              for (let i = 0; i < p.length; i += 4)
                if (p[i] !== q[i] || p[i + 1] !== q[i + 1] || p[i + 2] !== q[i + 2]) changed++;
              const gap = 16, label = 28, c = document.createElement('canvas');
              c.width = w * 2 + gap; c.height = h + label;
              const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
              g.fillStyle = '#111'; g.font = 'bold 18px sans-serif';
              g.fillText('Before', 8, 20); g.fillText('After', w + gap + 8, 20);
              g.drawImage(x, 0, label); g.drawImage(y, w + gap, label);
              return {changed, total: w * h, png: c.toDataURL('image/png').split(',')[1]};
            }""", pair)
            (output / name).write_bytes(base64.b64decode(result.pop("png")))
            result["ratio"] = round(result["changed"] / result["total"], 6)
            report[name] = result
        browser.close()
    (output / "compare.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("capture", help="capture screenshots and check the design contract")
    run.add_argument("--book", type=Path, required=True, help="unpacked book reading site")
    run.add_argument("--portal", type=Path, required=True, help="built Quarto portal site")
    run.add_argument("--output", type=Path, required=True, help="new output directory")
    run.add_argument("--strict", action="store_true",
                     help="fail on an unexpected failure or on a known gap that now passes")
    pair = commands.add_parser("compare", help="side-by-side sheets of two captures")
    pair.add_argument("--before", type=Path, required=True)
    pair.add_argument("--after", type=Path, required=True)
    pair.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            report = compare(args.before, args.after, args.output)
            changed = {name: value["ratio"] for name, value in report.items() if value["changed"]}
            print(f"{len(report)} screenshots compared; {len(changed)} changed")
            for name, ratio in sorted(changed.items()):
                print(f"  {name}: {ratio:.4%} of pixels")
            return 0
        report = capture(args.book, args.portal, args.output)
    except AuditError as exc:
        print(f"visual audit: {exc}", file=sys.stderr)
        return 2
    print(summary(report["checks"]))
    failed, fixed = verdict(report["checks"])
    if args.strict and (failed or fixed):
        if failed:
            print("unexpected failures: " + ", ".join(failed), file=sys.stderr)
        if fixed:
            print("known gaps that now pass (remove them from KNOWN_GAPS): " + ", ".join(fixed),
                  file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
