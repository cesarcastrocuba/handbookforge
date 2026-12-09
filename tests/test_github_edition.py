"""The GitHub edition: entry markers, heading anchors, figures, links and the written files."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401
from handbook_toolkit.build_types import BuildError  # noqa: E402
from handbook_toolkit.github_edition import (  # noqa: E402
    anchor_headings,
    mark_entries,
    place_markers,
    rewrite_links,
    write_github_edition,
)


RENDERED = """<!-- github-edition-entry: manuscript/chapters/ch01.qmd -->

<a id="sec-one"></a>

# 1. One

See <a href="#fig-2-1" class="handbook-xref">Figure 2.1</a> and [Section 1.1](#sec_1_1).

<a id="sec_1_1"></a>

## 1.1 Part

> [!WARNING]
>
> ### Common Pitfall
>
> Text.

The [*Other Handbook*](https://owner.github.io/handbook-other/manuscript/chapters/ch10-x.html#sec-y) covers it.

<!-- github-edition-entry: manuscript/chapters/ch02.qmd -->

<a id="sec-two"></a>

# 2. Two

<div id="fig-2-1">

<img src="../../assets/diagrams/rendered/two.png" class="handbook-raster" style="width:100.0%" />

Figure 2.1: The [second] figure

</div>

<div id="tbl-2-1">

| A | B |
|---|---|
| 1 | 2 |

</div>

Back to [Section 1.1](#sec_1_1).
"""


class AnchorHeadingsTest(unittest.TestCase):
    def test_heading_with_identifier_gets_an_anchor(self) -> None:
        source = "# Title {#sec-title}\n\n## Plain\n\n```\n# not a heading {#sec-code}\n```\n"
        anchored = anchor_headings(source)
        self.assertIn('<a id="sec-title"></a>\n\n# Title {#sec-title}', anchored)
        self.assertNotIn('<a id="sec-code"></a>', anchored)
        self.assertEqual(anchored.count("<a id="), 1)

    def test_identifier_among_classes(self) -> None:
        anchored = anchor_headings("# Intro {.unnumbered #sec_intro}\n")
        self.assertIn('<a id="sec_intro"></a>', anchored)


class PlaceMarkersTest(unittest.TestCase):
    def test_marker_moves_above_the_title_staging_put_first(self) -> None:
        source = (
            "# One {#sec-one}\n\n<!-- github-edition-entry: a.qmd -->\n\nText.\n\n"
            "# Two {#sec-two}\n\n<!-- github-edition-entry: b.qmd -->\n\n## Part\n"
        )
        placed = place_markers(source).splitlines()
        self.assertEqual(placed[0], "<!-- github-edition-entry: a.qmd -->")
        self.assertEqual(placed[2], "# One {#sec-one}")
        two = placed.index("# Two {#sec-two}")
        self.assertEqual(placed[two - 2], "<!-- github-edition-entry: b.qmd -->")
        self.assertEqual(sum(1 for line in placed if "github-edition-entry" in line), 2)


class MarkEntriesTest(unittest.TestCase):
    def test_marker_follows_front_matter(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.qmd").write_text("---\ntitle: A\n---\n# A\n", encoding="utf-8")
            (root / "b.qmd").write_text("# B\n", encoding="utf-8")
            mark_entries(root, ["a.qmd", "b.qmd"])
            a = (root / "a.qmd").read_text(encoding="utf-8")
            self.assertTrue(a.startswith("---\ntitle: A\n---\n"))
            self.assertIn("<!-- github-edition-entry: a.qmd -->", a)
            self.assertTrue((root / "b.qmd").read_text(encoding="utf-8").startswith(
                "<!-- github-edition-entry: b.qmd -->"))


class RewriteLinksTest(unittest.TestCase):
    def test_fragment_to_another_page(self) -> None:
        owners = {"sec-x": "manuscript/chapters/ch02.md"}
        text = rewrite_links('[x](#sec-x) <a href="#sec-x">', "manuscript/chapters/ch01.md", owners)
        self.assertEqual(text, '[x](ch02.md#sec-x) <a href="ch02.md#sec-x">')

    def test_fragment_on_the_same_page_is_kept(self) -> None:
        owners = {"sec-x": "manuscript/chapters/ch01.md"}
        self.assertEqual(rewrite_links("[x](#sec-x)", "manuscript/chapters/ch01.md", owners), "[x](#sec-x)")

    def test_reading_site_page_becomes_github_edition(self) -> None:
        text = rewrite_links(
            "[b](https://owner.github.io/book/manuscript/chapters/ch10-x.html#sec-y)", "x.md", {})
        self.assertEqual(text, "[b](https://github.com/owner/book/blob/read/manuscript/chapters/ch10-x.md#sec-y)")

    def test_other_site_links_are_kept(self) -> None:
        link = "[d](https://owner.github.io/docforge/examples.html)"
        self.assertEqual(rewrite_links(link, "x.md", {}), link)


class WriteEditionTest(unittest.TestCase):
    def _write(self, rendered: str, with_figure: bool = True):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        workspace = Path(directory.name) / "work"
        if with_figure:
            figure = workspace / "assets/diagrams/rendered/two.png"
            figure.parent.mkdir(parents=True)
            figure.write_bytes(b"\x89PNG")
        output = Path(directory.name) / "edition"
        edition = write_github_edition(
            rendered, workspace, output, title="Book", fields=[("Version", "1.0.0")],
            commit="0123456789abcdef")
        return output, edition

    def test_pages_figures_and_contents(self) -> None:
        output, edition = self._write(RENDERED)
        self.assertEqual(edition.pages, ("manuscript/chapters/ch01.md", "manuscript/chapters/ch02.md"))
        self.assertEqual(edition.figures, ("assets/diagrams/rendered/two.png",))
        self.assertTrue((output / "assets/diagrams/rendered/two.png").is_file())
        readme = (output / "README.md").read_text(encoding="utf-8")
        self.assertIn("# Book", readme)
        self.assertIn("- [1. One](manuscript/chapters/ch01.md)", readme)
        self.assertNotIn("1. [1. One]", readme)
        self.assertIn("`0123456`", readme)

    def test_cross_references_and_figures_render_for_github(self) -> None:
        output, _ = self._write(RENDERED)
        one = (output / "manuscript/chapters/ch01.md").read_text(encoding="utf-8")
        two = (output / "manuscript/chapters/ch02.md").read_text(encoding="utf-8")
        self.assertIn('<a href="ch02.md#fig-2-1">Figure 2.1</a>', one)
        self.assertIn("https://github.com/owner/handbook-other/blob/read/manuscript/chapters/ch10-x.md#sec-y", one)
        self.assertIn("> [!WARNING]", one)
        self.assertIn("[2. Two](ch02.md) →", one)
        self.assertIn('<a id="fig-2-1"></a>', two)
        self.assertIn("![The (second) figure](../../assets/diagrams/rendered/two.png)", two)
        self.assertIn("*Figure 2.1: The [second] figure*", two)
        self.assertIn('<a id="tbl-2-1"></a>', two)
        self.assertNotIn("<div", two)
        self.assertIn("[Section 1.1](ch01.md#sec_1_1)", two)
        self.assertIn("[Contents](../../README.md)", two)

    def test_missing_figure_fails(self) -> None:
        with self.assertRaises(BuildError):
            self._write(RENDERED, with_figure=False)

    def test_no_markers_fails(self) -> None:
        with self.assertRaises(BuildError):
            self._write("# Just text\n")


if __name__ == "__main__":
    unittest.main()
