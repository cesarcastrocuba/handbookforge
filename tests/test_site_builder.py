"""HandbookForge's own site builder (``docsite/``): every page builds and every link resolves."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HAVE_TEMPLATE = all(
    importlib.util.find_spec(name) is not None for name in ("coreforge.sitebuild", "designforge.quartosite")
)


@unittest.skipUnless(HAVE_TEMPLATE, "the site template needs CoreForge 0.25 and DesignForge 0.16")
class SiteBuilderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        sys.path.insert(0, str(ROOT))
        try:
            from docsite import build
        finally:
            sys.path.remove(str(ROOT))
        cls.build = build
        cls.temporary = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temporary.name)
        build.build_site(cls.out, log=lambda _: None)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temporary.cleanup()

    def test_every_link_resolves(self) -> None:
        self.assertEqual(self.build.check_site(self.out), [])

    def test_every_heading_of_the_setup_guide_is_on_a_page(self) -> None:
        for page in ("get-started/install", "get-started/troubleshooting", "guides/develop-handbookforge"):
            self.assertTrue((self.out / f"{page}.qmd").is_file(), page)

    def test_the_portal_guides_are_pages(self) -> None:
        quickstart = (self.out / "get-started" / "quickstart.qmd").read_text(encoding="utf-8")
        self.assertIn("Create your handbook", quickstart)
        self.assertNotIn("{{library}}", quickstart)

    def test_the_profile_page_lists_every_part_of_the_profile(self) -> None:
        profile = (self.out / "reference" / "profile.qmd").read_text(encoding="utf-8")
        for part in ("Chapter", "Section", "Unit", "Validation"):
            self.assertIn(f"## {part}", profile)

    def test_the_old_addresses_redirect(self) -> None:
        for page in ("create.html", "how-it-works.html", "examples.html", "design.html"):
            self.assertIn("http-equiv", (self.out / page).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
