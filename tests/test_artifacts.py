"""Format/container and deterministic archive regressions."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo
import yaml

import support  # noqa: F401
from coreforge.reproducible import zip_tree as archive_tree

from handbookforge.artifacts import inspect_payload, omit_sitemap_times


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def site(self, html):
        source = self.root / "site"
        source.mkdir(exist_ok=True)
        (source / "index.html").write_text(html)
        output = self.root / "site.zip"
        archive_tree(source, output, 1793993016)
        return output

    def test_a_site_with_a_hidden_path_is_rejected(self):
        source = self.root / "site"
        (source / ".hidden" / "html").mkdir(parents=True)
        (source / ".hidden" / "html" / "site.css").write_text("body{}")
        archive = self.site('<link rel="stylesheet" href=".hidden/html/site.css"><h1>Hello</h1>')
        issues = [str(issue) for issue in inspect_payload(archive, "html")]
        self.assertEqual(len(issues), 1)
        self.assertIn("static hosts do not publish: .hidden/html/site.css", issues[0])
        self.assertEqual(inspect_payload(archive, "html", build_invariants=False), [])

    def test_archives_have_reproducible_bytes_and_normalized_permissions(self):
        one = self.site('<h1 id="intro">Hello</h1><a href="#intro">Read</a>')
        source = self.root / "site"
        (source / "index.html").chmod(0o777)
        two = self.root / "second.zip"
        archive_tree(source, two, 1793993016)
        self.assertEqual(one.read_bytes(), two.read_bytes())
        self.assertFalse(inspect_payload(one, "html"))

    def test_sitemap_render_times_are_omitted(self):
        # Quarto writes render times as lastmod; they made book-html.zip differ per build (#98).
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            omit_sitemap_times(site)  # a site without a sitemap is left alone
            self.assertEqual(list(site.iterdir()), [])
            (site / "sitemap.xml").write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                '<url><loc>https://example.org/a.html</loc>'
                '<lastmod>2026-11-21T14:23:43.106Z</lastmod></url>'
                '<url><loc>https://example.org/b.html</loc></url></urlset>',
                encoding="utf-8",
            )
            omit_sitemap_times(site)
            text = (site / "sitemap.xml").read_text(encoding="utf-8")
            self.assertNotIn("lastmod", text)
            self.assertIn("<loc>https://example.org/a.html</loc>", text)
            self.assertIn("<loc>https://example.org/b.html</loc>", text)
            self.assertIn('xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"', text)
            (site / "sitemap.xml").write_text("<urlset", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "cannot parse Quarto sitemap"):
                omit_sitemap_times(site)

    def test_html_missing_fragment_crossfile_and_asset_fail(self):
        for link in ("#absent", "chapter.html", "missing.js", "../escape.html"):
            with self.subTest(link=link):
                output = self.site(f'<h1 id="intro">Hello</h1><a href="{link}">Read</a>')
                self.assertTrue(inspect_payload(output, "html"))
                output.unlink()

    def test_encoded_fragment_and_crossfile_targets_resolve(self):
        source = self.root / "site"
        source.mkdir()
        (source / "index.html").write_text('<a href="chapter.html#some%20id">Read</a>')
        (source / "chapter.html").write_text('<h1 id="some id">Chapter</h1>')
        output = self.root / "site.zip"
        archive_tree(source, output, 1)
        self.assertFalse(inspect_payload(output, "html"))

    def test_unsafe_members_and_symlinks_are_rejected(self):
        for index, name in enumerate(("../outside", "/absolute", "a\\b", "C:drive")):
            output = self.root / f"bad-{index}.zip"
            with ZipFile(output, "w") as archive:
                archive.writestr(name, "data")
            self.assertTrue(inspect_payload(output, "html"))
        output = self.root / "symlink.zip"
        with ZipFile(output, "w") as archive:
            info = ZipInfo("link")
            info.create_system = 3
            info.external_attr = 0o120777 << 16
            archive.writestr(info, "/outside")
        self.assertTrue(inspect_payload(output, "html"))

    def test_docx_requires_word_document_parts_and_text(self):
        output = self.root / "book.docx"
        with ZipFile(output, "w") as archive:
            archive.writestr("word/document.xml", "<not-word/>")
        self.assertTrue(inspect_payload(output, "docx"))
        with ZipFile(output, "w") as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("_rels/.rels", "<Relationships/>")
            archive.writestr("word/styles.xml", '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:style w:type="paragraph" w:styleId="Normal"/></w:styles>')
            archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:body></w:document>')
        self.assertFalse(inspect_payload(output, "docx"))

    def test_source_bundle_requires_expected_commit_and_notices(self):
        output = self.root / "source.zip"
        with ZipFile(output, "w") as archive:
            archive.comment = ("a" * 40).encode()
            for name in ("LICENSE", "LICENSE-CODE", "NOTICE.md", "manuscript/ch01.qmd"):
                archive.writestr(name, "fixture")
            archive.writestr("book.yaml", yaml.safe_dump(support.book_document()))
            archive.writestr("manuscript/book.yml", yaml.safe_dump({"chapters": ["ch01.qmd"]}))
        self.assertFalse(inspect_payload(output, "source", source_commit="a" * 40))
        self.assertTrue(inspect_payload(output, "source", source_commit="b" * 40))
        self.assertTrue(inspect_payload(output, "source"))

    def test_source_missing_reading_order_and_unlisted_chapters_fail(self):
        for entries in ({}, {"chapters": ["missing.qmd"]}):
            output = self.root / "incomplete.zip"
            with ZipFile(output, "w") as archive:
                archive.comment = ("a" * 40).encode()
                for name in ("LICENSE", "LICENSE-CODE", "NOTICE.md", "manuscript/ch01.qmd"):
                    archive.writestr(name, "fixture")
                archive.writestr("book.yaml", yaml.safe_dump(support.book_document()))
                if entries:
                    archive.writestr("manuscript/book.yml", yaml.safe_dump(entries))
            self.assertTrue(inspect_payload(output, "source", source_commit="a" * 40))

    def test_zip_bounds_and_encryption_fail_as_structured_issues(self):
        output = self.site("a sufficiently long HTML fixture")
        with patch("handbookforge.artifacts.MAX_MEMBER_BYTES", 8):
            self.assertTrue(inspect_payload(output, "html"))
        info = ZipInfo("index.html")
        info.flag_bits = 1
        with patch("handbookforge.artifacts.ZipFile.infolist", return_value=[info]):
            issues = inspect_payload(output, "html")
            self.assertTrue(any("encrypted" in issue.message for issue in issues))

    def test_false_pdf_and_non_zip_document_are_rejected(self):
        output = self.root / "fake.pdf"
        output.write_bytes(b"%PDF-1.7\nnot a PDF document")
        self.assertTrue(inspect_payload(output, "pdf"))
        output.write_text("not a ZIP container")
        self.assertTrue(inspect_payload(output, "docx"))

    def test_archive_output_inside_source_and_symlink_inputs_fail(self):
        source = self.root / "source"
        source.mkdir()
        (source / "data.txt").write_text("payload")
        with self.assertRaises(ValueError):
            archive_tree(source, source / "recursive.zip", 1)
        (source / "link").symlink_to(source / "data.txt")
        with self.assertRaises(ValueError):
            archive_tree(source, self.root / "source.zip", 1)

    def markdown(self, text: str) -> Path:
        path = self.root / "book.md"
        path.write_text(text, encoding="utf-8")
        return path

    def header(self, version: str = "1.0.0", commit: str = "a" * 40) -> str:
        return (
            "# Fixture Handbook\n\n"
            "| Field | Value |\n"
            "| :--- | :--- |\n"
            "| Title | Fixture Handbook |\n"
            f"| Version | {version} |\n"
            f"| Commit | {commit} |\n"
            "| Content license | CC BY-SA 4.0 |\n\n"
            "> Markdown edition.\n\n"
            "# Introduction\n\nText.\n"
        )

    def test_markdown_requires_header_and_identity(self):
        output = self.markdown(self.header())
        self.assertFalse(inspect_payload(output, "markdown", source_commit="a" * 40, version="1.0.0"))
        self.assertTrue(inspect_payload(output, "markdown", version="1.0.1"))
        self.assertTrue(inspect_payload(output, "markdown", source_commit="b" * 40))

        output.write_text("No header.\n")
        self.assertTrue(inspect_payload(output, "markdown"))

        output.write_text(self.header().replace("| Field | Value |\n", ""))
        self.assertTrue(inspect_payload(output, "markdown"))

        output.write_text(self.header().replace("| Commit | " + "a" * 40 + " |\n", ""))
        self.assertTrue(inspect_payload(output, "markdown"))

        output.write_text("")
        self.assertTrue(inspect_payload(output, "markdown"))

    def test_markdown_content_may_show_paths_and_code_markup(self):
        output = self.markdown(
            self.header()
            + "\nThe demo writes to /tmp/demo and reads /home/user/data and /Users/dev/x.\n\n"
            "An escaped base URL looks like file:///srv/book.\n\n"
            "```html\n<script>alert(1)</script>\n```\n\n"
            "~~~html\n<script src=\"app.js\"></script>\n~~~\n\n"
            "Inline code such as `<script>` is documentation, not markup.\n"
        )
        self.assertFalse(inspect_payload(output, "markdown"))

    def test_markdown_prose_script_is_rejected(self):
        output = self.markdown(self.header() + "\n<script>alert(1)</script>\n")
        self.assertTrue(inspect_payload(output, "markdown"))

        output.write_text(self.header() + "\nEmbed an <script src=\"app.js\"> tag.\n")
        self.assertTrue(inspect_payload(output, "markdown"))

    def test_markdown_must_be_utf8(self):
        path = self.root / "book.md"
        path.write_bytes(self.header().encode("utf-8") + b"\xff\xfe")
        issues = inspect_payload(path, "markdown")
        self.assertTrue(any("UTF-8" in issue.message for issue in issues))


if __name__ == "__main__":
    unittest.main()
