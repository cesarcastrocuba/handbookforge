"""The EPUB edition (HF-DEC-011): stylesheet, Quarto format and package check."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import support  # noqa: F401

from handbookforge.artifacts import inspect_payload
from handbookforge.epub import MIMETYPE, configure_epub, epub_css, epub_identifier, validate_epub


def _epub(path: Path, *, mimetype: bytes = MIMETYPE, stored: bool = True, container: bool = True,
          pages: bool = True) -> Path:
    with ZipFile(path, "w") as archive:
        archive.writestr("mimetype", mimetype, compress_type=ZIP_STORED if stored else ZIP_DEFLATED)
        if container:
            archive.writestr("META-INF/container.xml", "<container/>")
        if pages:
            archive.writestr("EPUB/text/ch001.xhtml", "<html><body><p>Text</p></body></html>")
    return path


class EpubTests(unittest.TestCase):
    def test_identifier_is_stable_per_book_and_version(self) -> None:
        first = epub_identifier("sample", "1.0.0")
        self.assertEqual(first, epub_identifier("sample", "1.0.0"))
        self.assertTrue(first.startswith("urn:uuid:"))
        self.assertNotEqual(first, epub_identifier("sample", "1.0.1"))
        epub = {}
        configure_epub(epub, "a.css", [], None, identifier=first)
        self.assertEqual(epub["identifier"], first)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_stylesheet_uses_the_handbook_tokens(self):
        css = epub_css()
        self.assertIn('font-family: "Inter"', css)
        self.assertIn(".callout-tip", css)
        self.assertIn("#0B5D5F", css)
        self.assertNotIn("background: #F6F1E7", css)  # the reader's own background stays

    def test_configure_keeps_what_the_book_sets(self):
        fmt = {"toc-depth": 1}
        configure_epub(fmt, "style.css", ["fonts/a.ttf"], 2, cover="cover.png")
        self.assertEqual(fmt["toc-depth"], 1)
        self.assertEqual(fmt["css"], "style.css")
        self.assertEqual(fmt["epub-fonts"], ["fonts/a.ttf"])
        self.assertEqual(fmt["cover-image"], "cover.png")
        self.assertTrue(fmt["toc"])

    def test_a_valid_package_passes(self):
        validate_epub(_epub(self.root / "book.epub"))
        self.assertEqual(inspect_payload(_epub(self.root / "ok.epub"), "epub"), [])

    def test_broken_packages_fail(self):
        cases = {
            "mimetype": dict(mimetype=b"application/zip"),
            "uncompressed": dict(stored=False),
            "container.xml": dict(container=False),
            "content documents": dict(pages=False),
        }
        for message, options in cases.items():
            with self.subTest(message):
                with self.assertRaisesRegex(ValueError, message):
                    validate_epub(_epub(self.root / f"{message.replace(' ', '-')}.epub", **options))
        (self.root / "plain.epub").write_bytes(b"not a zip")
        self.assertTrue(inspect_payload(self.root / "plain.epub", "epub"))


if __name__ == "__main__":
    unittest.main()
