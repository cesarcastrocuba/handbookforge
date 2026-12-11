"""Generated surfaces must carry the packaged tokens, not private copies."""

from __future__ import annotations

import re
from pathlib import Path
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402
from handbookforge import design  # noqa: E402

RENDER = support.ASSETS  # the look ships in DesignForge (CF-DEC-005)
HEX = re.compile(r"#[0-9A-Fa-f]{6}")
COLOUR_LITERAL = re.compile(r"#[0-9A-Fa-f]{6}\b|[\"'][0-9A-Fa-f]{6}[\"']")


class GeneratedSurfaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tokens = design.load_tokens()

    def test_all_toolkit_modules_obtain_colours_from_design(self) -> None:
        for path in sorted((support.SRC / "handbookforge").rglob("*.py")):
            if path.name == "design.py":
                continue
            with self.subTest(module=str(path.relative_to(support.SRC))):
                self.assertEqual(COLOUR_LITERAL.findall(path.read_text()), [])

    def test_colour_guard_detects_css_and_word_literals(self) -> None:
        for value in ('fill = "#ABCDEF"', "color = 'D9E2EC'", "color = '#0065b3'"):
            with self.subTest(source=value):
                self.assertIsNotNone(COLOUR_LITERAL.search(value))
        self.assertIsNone(COLOUR_LITERAL.search('color = values["accent"]'))

    def test_portal_theme_contains_every_token_and_font(self) -> None:
        css = design.portal_theme_css()
        for role, values in self.tokens["color"].items():
            with self.subTest(role=role):
                self.assertIn(values["light"], css)
                self.assertIn(values["dark"], css)
        self.assertIn('font-family:"Inter"', css)
        self.assertIn('font-family:"Handbook Mono"', css)
        self.assertNotIn("http", css)

    def test_book_theme_targets_quarto_toggle(self) -> None:
        css = design.book_theme_css()
        self.assertIn("body.quarto-dark", css)
        self.assertIn("prefers-color-scheme:dark", css)
        self.assertIn("../fonts/inter/Inter-Regular.woff2", css)

    def test_book_layout_has_no_private_palette(self) -> None:
        css = (RENDER / "html" / "handbook.css").read_text(encoding="utf-8")
        self.assertEqual(HEX.findall(css), [])
        self.assertIn("var(--accent-solid)", css)
        self.assertIn("var(--font-sans)", css)

    def test_all_packaged_book_styles_use_central_values(self) -> None:
        dimensions = re.compile(r"(?<![\w-])-?(?:\d*\.)?\d+(?:px|rem|em|ch|vw|ms|s)\b")
        # The book and portal styles; DesignForge's docs-site layout (site/) is not a book style.
        for path in [*(RENDER / "html").glob("*.css"), *(RENDER / "portal").glob("*.css")]:
            with self.subTest(resource=path.name):
                source = path.read_text()
                self.assertEqual(HEX.findall(source), [])
                self.assertEqual(dimensions.findall(source), [])
        self.assertNotIn("{{book-metric-", design.book_layout_css())

    def test_layers_and_scale_come_from_the_shared_scale(self) -> None:
        # Change 0129: z-index takes a --z-* property and both stylesheets carry the scale.
        for path in (RENDER / "html").glob("*.css"):
            with self.subTest(resource=path.name):
                self.assertEqual(re.findall(r"z-index:\s*-?\d", path.read_text()), [])
        for css in (design.book_layout_css(), design.reading_css()):
            self.assertTrue(css.startswith(design.scale_css()))
            for name in re.findall(r"var\(--(z-[a-z-]+)\)", css):
                self.assertIn(name, design.SCALE)
        self.assertFalse([name for name in design.BOOK_METRICS if re.search(r"\d+$", name)])
        self.assertEqual({weight for _f, _r, weight, style in design.WEB_FONTS
                          if _f == "Inter" and style == "normal"}, {400, 600, 700})

    def test_typst_theme_uses_generated_constants(self) -> None:
        theme = (RENDER / "typst" / "handbook-typst.typ").read_text(encoding="utf-8")
        self.assertIn("hb-font", theme)
        self.assertIn("hb-text", theme)
        self.assertIn("hb-accent", theme)
        for retired in ("#161616", "#605E5C", "#0065b3", "Selawik"):
            with self.subTest(value=retired):
                self.assertNotIn(retired, theme)

    def test_the_pdf_body_size_comes_from_the_token(self) -> None:
        # Issue 142: a token-only edit must change the PDF. The theme reads the generated constant;
        # the Quarto show partial cannot, so its literals must equal the token.
        size = f'{self.tokens["type"]["body"]["print_size_pt"]:g}pt'
        self.assertIn(f"#let hb-body-size = {size}", design.typst_preamble())
        theme = (RENDER / "typst" / "handbook-typst.typ").read_text(encoding="utf-8")
        self.assertIn("size: hb-body-size", theme)
        self.assertNotRegex(theme, r"(?m)^#set text\(font: hb-font, size: [0-9.]+pt")
        show = (RENDER / "typst" / "typst-show.typ").read_text(encoding="utf-8")
        sizes = re.findall(r"(?:size|fontsize): ([0-9.]+pt)", show)
        self.assertEqual(sizes, [size, size])

    def test_print_layout_uses_generated_constants(self) -> None:
        layout = (support.SRC / "handbookforge" / "print_layout.py").read_text(encoding="utf-8")
        self.assertNotIn("#E1DFDD", layout)
        self.assertNotIn("#605E5C", layout)
        self.assertIn("hb-border", layout)
        self.assertIn("hb-muted", layout)

    def test_docx_reference_uses_tokens(self) -> None:
        reference = RENDER / "docx" / "reference.docx"
        with zipfile.ZipFile(reference) as archive:
            styles = archive.read("word/styles.xml").decode("utf-8")
        self.assertIn('w:ascii="Inter"', styles)
        self.assertNotIn("Source Sans", styles)
        self.assertNotIn("Source Serif", styles)
        self.assertIn('w:ascii="JetBrains Mono"', styles)
        self.assertIn('w:pageBreakBefore', styles)
        self.assertIn('w:tblStylePr w:type="firstRow"', styles)
        self.assertIn('CalloutNoteTitle', styles)
        for role in ("text", "muted", "accent"):
            colour = self.tokens["color"][role]["print"].lstrip("#")
            with self.subTest(role=role):
                self.assertIn(f'w:val="{colour}"', styles)

    def test_packaged_web_fonts_exist_for_every_face(self) -> None:
        assets = design.font_assets()
        self.assertEqual(len(assets), 8)
        for relative, data in assets.items():
            with self.subTest(font=relative):
                self.assertTrue(data.startswith(b"wOF2"))

    def test_license_files_travel_with_the_web_fonts(self) -> None:
        licenses = design.font_licenses()
        self.assertEqual(
            set(licenses),
            {"inter/OFL.txt", "jetbrains-mono/OFL.txt"},
        )
        for relative, data in licenses.items():
            with self.subTest(license=relative):
                self.assertIn(b"SIL OPEN FONT LICENSE", data.upper())

    def test_font_face_output_names_the_license(self) -> None:
        css = design.font_face_css("fonts/")
        self.assertIn("fonts/inter/OFL.txt", css)
        self.assertIn("fonts/jetbrains-mono/OFL.txt", css)

    def test_portal_filled_controls_use_the_solid_role(self) -> None:
        from handbookforge.portal import STYLE_LAYOUT

        self.assertIn(
            "button[aria-pressed=true]{background:var(--accent-solid);color:var(--on-solid)",
            STYLE_LAYOUT,
        )
        self.assertIn(
            ".btn.primary{background:var(--accent-solid);color:var(--on-solid)}",
            STYLE_LAYOUT,
        )
        self.assertNotIn("background:var(--accent);color:var(--accent-ink)", STYLE_LAYOUT)


if __name__ == "__main__":
    unittest.main()
