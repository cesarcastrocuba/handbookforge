"""The design-contract checks of tools/scripts/visual_audit.py (change 0127)."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import support

SCRIPT = support.REPO_ROOT / "tools" / "scripts" / "visual_audit.py"
WORKFLOW = support.REPO_ROOT / ".github" / "workflows" / "ci.yml"


def _load():
    spec = importlib.util.spec_from_file_location("visual_audit", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


audit = _load()


def _page(**overrides):
    """A measurement that satisfies every check; tests override one field to break one check."""
    page = {
        "bodySize": 15, "h1": {"size": 48, "weight": "700"},
        "monoChrome": [], "loadedWeights": ["Inter 400", "Inter 700"], "sansFamily": "Inter",
        "usedWeights": ["400", "700"], "phoneBar": ["Menu", "Search", "Toggle dark mode"],
        "quartoHeaderVisible": False,
        "hubLinks": [{"visible": True, "inHeader": False, "inSidebar": True}],
        "transitionNames": {"handbook-phone-bar": "handbook-topbar", "handbook-phone-nav": "handbook-bottombar"},
        "transitionDuplicates": [], "hubReachable": True,
        "navRenderBlocked": True,
        "sidebarFirst": "Document Control", "brand": "Probe Book", "sidebarEnhanced": True,
        "scrollWidth": 390,
        "accessibility": {"contrast": [], "small": [], "targets": [], "alts": []},
    }
    page.update(overrides)
    return page


def _measure(**pages):
    measure = {}
    for name in ("portal-home", "portal-guide", "book-home", "book-chapter", "book-next"):
        for viewport in ("desktop", "phone"):
            for scheme in ("light", "dark"):
                measure[f"{name}/{viewport}/{scheme}"] = _page()
    measure["book-chapter/desktop/light"].update(
        railTitle={"tag": "P", "size": 12}, track={"scroll": 400, "client": 400, "clamped": []})
    measure["nojs"] = {"book-chapter/phone": _page(), "book-chapter/desktop": _page()}
    for viewport in ("desktop", "phone"):
        measure[f"transition/{viewport}"] = {"frames": 40, "sheet": f"transition.{viewport}.png", "reveal": "ready"}
    for name in ("book-chapter", "portal-guide"):
        for viewport in ("desktop", "phone"):
            measure[f"palette/{name}/{viewport}"] = {"markPadding": 0, "titleSize": 16, "bodySize": 15, "mono": []}
    for name in ("book-chapter", "portal-guide"):
        measure[f"drawer/{name}"] = {"menu": True, "opened": True, "focusInside": True,
                                     "closed": True, "focusBack": True}
    measure["anchor/phone"] = {"heading": 60, "bar": 49}
    for key, value in pages.items():
        measure[key].update(value)
    return measure


def _results(measure):
    return {item["id"]: item["pass"] for item in audit.evaluate_checks(measure)}


class CheckTests(unittest.TestCase):
    def test_a_conforming_site_passes_every_check(self):
        results = _results(_measure())
        self.assertTrue(all(results.values()), results)
        self.assertTrue(audit.KNOWN_GAPS <= set(results), audit.KNOWN_GAPS - set(results))

    def test_each_finding_is_detected(self):
        cases = {
            "A1-chrome-without-js": {"nojs": {"book-chapter/phone": _page(phoneBar=None, quartoHeaderVisible=True),
                                              "book-chapter/desktop": _page()}},
            "A2-bars-own-transition-layer": {"book-chapter/phone/light": {"transitionNames": {
                "handbook-phone-bar": "none", "handbook-phone-nav": "none"}}},
            "A4-hub-link-on-phone": {"book-home/phone/light": {"hubReachable": False}},
            "A5-same-phone-bar": {"portal-home/phone/light": {"phoneBar": ["Menu", "Search"]}},
            "B1-same-title-scale": {"portal-home/desktop/light": {"h1": {"size": 40, "weight": "700"}}},
            "B2-loaded-font-weights": {"book-home/desktop/light": {"usedWeights": ["400", "600"]}},
            "C1-rail-title-size": {"book-chapter/desktop/light": {"railTitle": {"tag": "H2", "size": 24}}},
            "C2-track-fits": {"book-chapter/desktop/light": {"track": {"scroll": 512, "client": 465, "clamped": []}}},
            "C4-no-mono-in-chrome": {"book-chapter/desktop/light": {"monoChrome": [".chapter-number: 01"]}},
            "D1-palette-mark-padding": {"palette/book-chapter/phone": {"markPadding": 11.2}},
            "D1-palette-title-size": {"palette/portal-guide/desktop": {"titleSize": 20}},
            "D1-no-mono-in-palette": {"palette/book-chapter/desktop": {"mono": ["search-palette-close: esc"]}},
            "E2-sidebar-no-duplicate-title": {"book-home/desktop/light": {"sidebarFirst": "Probe Book"}},
            "G-no-horizontal-scroll-on-phone": {"book-chapter/phone/light": {"scrollWidth": 420}},
            "H1-text-contrast": {"book-chapter/desktop/light": {"accessibility": {
                "contrast": ['.callout-title-container "Common Pitfall" 3.19'], "small": [], "targets": [], "alts": []}}},
            "H2-text-at-least-12px": {"book-chapter/phone/dark": {"accessibility": {
                "contrast": [], "small": ['span.handbook-nav-count "0/19" 11.5px'], "targets": [], "alts": []}}},
            "H3-targets-at-least-24px": {"book-home/desktop/light": {"accessibility": {
                "contrast": [], "small": [], "targets": ['a.sidebar-link "Intro" 181x16'], "alts": []}}},
            "H4-figure-alternatives": {"book-next/desktop/dark": {"accessibility": {
                "contrast": [], "small": [], "targets": [], "alts": ["figure.svg"]}}},
            "H5-drawer-focus-and-escape": {"drawer/book-chapter": {"closed": False}},
            "H6-anchor-below-phone-bar": {"anchor/phone": {"heading": 0, "bar": 49}},
        }
        for check, change in cases.items():
            with self.subTest(check=check):
                measure = _measure()
                for key, value in change.items():
                    if key == "nojs":
                        measure["nojs"] = value
                    else:
                        measure[key].update(value)
                results = _results(measure)
                self.assertFalse(results[check])
                self.assertEqual([name for name, passed in results.items() if not passed], [check])

    def test_regressions_from_the_0127_review(self):
        """Each case breaks the contract in a way the first version of the checks accepted."""
        cases = [
            ("A5-same-phone-bar", {"portal-home/phone/light": {"phoneBar": ["Delete", "Search", "Sign out"]}}),
            ("A2-bars-own-transition-layer", {"book-chapter/phone/light": {"transitionNames": {
                "handbook-phone-bar": "same", "handbook-phone-nav": "same"}}}),
            ("A2-bars-own-transition-layer", {"book-chapter/phone/light": {"transitionDuplicates": ["handbook-content"]}}),
            ("A2-bars-own-transition-layer", {"transition/phone": {
                "reveal": "aborted: Transition was aborted because of invalid state"}}),
            ("A4-hub-link-on-phone", {"book-chapter/phone/light": {"hubReachable": False, "hubLinks": [
                {"visible": False, "inHeader": False, "inSidebar": True}]}}),
            ("G-no-horizontal-scroll-on-phone", {"book-chapter/phone/dark": {"scrollWidth": 900}}),
        ]
        for check, change in cases:
            with self.subTest(check=check, change=change):
                measure = _measure(**change)
                results = _results(measure)
                self.assertEqual([name for name, passed in results.items() if not passed], [check])

    def test_a_bar_without_search_fails_both_phone_bar_checks(self):
        measure = _measure(**{"book-next/phone/light": {"phoneBar": ["Menu", "Toggle dark mode", "x"]}})
        results = _results(measure)
        self.assertEqual(sorted(name for name, passed in results.items() if not passed),
                         ["A5-same-phone-bar", "A5-search-on-phone"])

    def test_control_roles_ignore_labels_and_name_the_title(self):
        self.assertEqual([audit.control_role(label) for label in
                          ("Open navigation", "Menu", "Search", "Toggle dark mode", "handbook-phone-title")],
                         ["menu", "menu", "search", "theme", "title"])

    def test_a_bottom_bar_parsed_after_the_reveal_fails_the_transition_check(self):
        measure = _measure(**{"book-chapter/phone/light": {"navRenderBlocked": False}})
        self.assertFalse(_results(measure)["A2-bars-own-transition-layer"])

    def test_clamped_track_labels_fail_even_without_overflow(self):
        measure = _measure(**{"book-chapter/desktop/light": {
            "track": {"scroll": 465, "client": 465, "clamped": ["Worked Example — Diagnosis"]}}})
        self.assertFalse(_results(measure)["C2-track-fits"])


GAPS = frozenset({"X1-known-gap", "X2-known-gap"})


@patch.object(audit, "KNOWN_GAPS", GAPS)
class VerdictTests(unittest.TestCase):
    """The verdict logic, independent of which gaps the toolkit still has."""

    def test_known_gaps_do_not_fail_and_fixed_gaps_are_reported(self):
        known = sorted(GAPS)
        checks = [{"id": known[0], "pass": False}, {"id": known[1], "pass": True},
                  {"id": "G-no-horizontal-scroll-on-phone", "pass": False}]
        failed, fixed = audit.verdict(checks)
        self.assertEqual(failed, ["G-no-horizontal-scroll-on-phone"])
        self.assertEqual(fixed, [known[1]])

    def test_summary_labels_each_state(self):
        known = sorted(GAPS)[0]
        text = audit.summary([{"id": known, "pass": False}, {"id": "G-x", "pass": False}, {"id": "G-y", "pass": True}])
        self.assertIn(f"| `{known}` | known gap |", text)
        self.assertIn("| `G-x` | FAIL |", text)
        self.assertIn("| `G-y` | pass |", text)


class PageSetTests(unittest.TestCase):
    def test_pages_need_two_chapters_with_a_built_header(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            chapters = root / "book/manuscript/chapters"
            chapters.mkdir(parents=True)
            (root / "portal").mkdir()
            (root / "portal/how-it-works.html").write_text("guide")
            (chapters / "ch01.html").write_text('<div class="handbook-chapter-head"></div>')
            with self.assertRaises(audit.AuditError):
                audit.page_set(root)
            (chapters / "ch02.html").write_text('<div class="handbook-chapter-head"></div>')
            (chapters / "notes.html").write_text("no header")
            pages = audit.page_set(root)
        self.assertEqual(pages["book-chapter"], "book/manuscript/chapters/ch01.html")
        self.assertEqual(pages["book-next"], "book/manuscript/chapters/ch02.html")
        self.assertEqual(pages["portal-guide"], "portal/how-it-works.html")

    def test_existing_output_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(audit.AuditError):
                audit.capture(Path(folder), Path(folder), Path(folder))


class HubReachableBrowserTests(unittest.TestCase):
    """A4 measures what a reader can do: a real click, and a link that is opaque and on top."""

    HUB = "https://cesarcastrocuba.github.io/handbooks-hub/"
    PAGE = """<style>
      #handbook-phone-bar { position: fixed; top: 0; left: 0; z-index: 1; }
      #cover { position: fixed; inset: 0; z-index: 2; background: white; }
      #quarto-sidebar { display: none; position: fixed; top: 100px; }
    </style>
    <div id="handbook-phone-bar"><button aria-label="Open navigation" onclick="
      document.querySelector('#cover')?.remove();
      document.querySelector('#quarto-sidebar').style.display = 'block'">Menu</button></div>
    COVER
    <div id="quarto-sidebar"><a href="HUB">Hub</a></div>"""

    def _reachable(self, markup):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright is installed by the edition-preview job")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.set_content(markup.replace("HUB", self.HUB))
                return audit.hub_reachable(page)
            finally:
                browser.close()

    def test_a_menu_that_opens_the_link_is_reachable(self):
        self.assertTrue(self._reachable(self.PAGE.replace("COVER", "")))

    def test_a_covered_menu_is_not_reachable(self):
        self.assertFalse(self._reachable(self.PAGE.replace("COVER", '<div id="cover">Overlay</div>')))

    def test_a_transparent_link_is_not_reachable(self):
        self.assertFalse(self._reachable(
            '<div style="opacity:0"><a href="HUB" style="display:block;padding:20px">Invisible hub</a></div>'))
        self.assertFalse(self._reachable('<a href="HUB" style="opacity:0">Invisible hub</a>'))

    def test_no_menu_and_a_hidden_link_is_not_reachable(self):
        self.assertFalse(self._reachable('<div style="display:none"><a href="HUB">Hub</a></div>'))


class WorkflowTests(unittest.TestCase):
    def test_the_sample_preview_runs_the_strict_audit_and_uploads_it(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("tools/scripts/visual_audit.py capture", text)
        self.assertIn("--strict", text.split("tools/scripts/visual_audit.py capture", 1)[1].split("\n\n", 1)[0])
        self.assertIn("if: matrix.book == 'sample'", text)


if __name__ == "__main__":
    unittest.main()
