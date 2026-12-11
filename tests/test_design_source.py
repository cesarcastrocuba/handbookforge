"""The Handbook look comes from DesignForge; HandbookForge keeps no copy (CF-DEC-005).

DesignForge's own tests cover the tokens, the stylesheets and the contrast pairs.
"""

from __future__ import annotations

import unittest

import support

import designforge.design
from handbookforge import design


class DesignSourceTest(unittest.TestCase):
    def test_every_exported_name_is_designforge_s(self) -> None:
        for name in design.__all__:
            if name == "example_figure_svg" or name.startswith("asset_"):
                continue
            self.assertIs(getattr(design, name), getattr(designforge.design, name), name)

    def test_no_copy_of_the_look_remains(self) -> None:
        package = support.SRC / "handbookforge"
        self.assertFalse((package / "design").exists())
        self.assertFalse((package / "schemas" / "design-tokens.schema.json").exists())
        for folder in ("html", "fonts", "docx", "typst"):
            self.assertFalse((package / "render_data" / folder).exists(), folder)
        self.assertFalse((package / "render_data" / "portal" / "portal.css").exists())

    def test_the_handbook_theme_is_the_default(self) -> None:
        self.assertEqual(design.load_tokens(), designforge.design.load_tokens(theme="handbook"))


if __name__ == "__main__":
    unittest.main()
