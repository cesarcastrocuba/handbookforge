"""Search-engine metadata for book reading sites (change 0099)."""
from __future__ import annotations

import html
from datetime import date
import json
import os
import re
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
import zipfile

from test_build import BUILD_AVAILABLE, PROFILE, commit_all, make_book

from handbook_toolkit.artifacts import SITEMAP_NAMESPACE
from handbook_toolkit.book_seo import (
    MAX_DESCRIPTION_CHARS,
    PageSpec,
    build_jsonld_blocks,
    collect_book_seo_context,
    enrich_html_head,
    extract_page_description,
    first_body_paragraph,
    first_list_item,
    first_table_caption,
    resolve_locale,
    serialize_jsonld,
    stamp_book_sitemap,
    trim_description,
)


def _git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, **(env or {})},
    )
    if result.returncode:
        raise AssertionError(result.stderr or result.stdout)
    return result.stdout.strip()


def _meta(html_text: str, pattern: str) -> str | None:
    match = re.search(pattern, html_text, flags=re.IGNORECASE | re.DOTALL)
    return html.unescape(match.group(1)) if match else None


def _jsonld(html_text: str) -> list[dict]:
    blocks = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.DOTALL
    )
    return [json.loads(block) for block in blocks]


class DescriptionTests(unittest.TestCase):
    def test_trim_uses_a_word_boundary_and_160_characters(self) -> None:
        text = "word " * 80
        trimmed = trim_description(text)
        self.assertLessEqual(len(trimmed), MAX_DESCRIPTION_CHARS)
        self.assertTrue(trimmed.endswith("word…"))
        self.assertNotIn("wordword", trimmed)

    def test_short_description_is_untouched(self) -> None:
        self.assertEqual(trim_description("  A short   summary.  "), "A short summary.")

    def test_explicit_front_matter_description_wins(self) -> None:
        qmd = (
            "---\n"
            "description: Explicit **description** with [a link](https://example.com).\n"
            "---\n\n"
            "# A Page\n\n"
            "::: {.callout-note}\n"
            "A callout that must not be used.\n"
            ":::\n\n"
            "The first real body paragraph.\n"
        )
        self.assertEqual(
            extract_page_description(qmd, page_title="A Page", book_title="A Book"),
            "Explicit description with a link.",
        )

    def test_first_paragraph_skips_callouts_lists_captions_and_tables(self) -> None:
        qmd = (
            "# A Page\n\n"
            "::: {.callout-note appearance=\"simple\" title=\"Note\"}\n"
            "Callout text only.\n"
            ":::\n\n"
            "- A list item that must not be used.\n\n"
            "| Field | Detail |\n"
            "| :--- | :--- |\n"
            "| Reader | Someone |\n\n"
            ": A caption that must not be used.\n\n"
            "The first real paragraph with `code` and a [link](https://example.com).\n\n"
            "A second paragraph.\n"
        )
        self.assertEqual(
            first_body_paragraph(qmd),
            "The first real paragraph with code and a link.",
        )

    def test_page_with_only_a_table_uses_its_caption(self) -> None:
        qmd = (
            "# Appendix E — Cross-Artifact Consistency Matrix\n\n"
            "| Concern | Check |\n"
            "| :--- | :--- |\n"
            "| Business outcome | Same outcome |\n\n"
            ": Cross-artifact consistency matrix\n\n"
            "**Rules.**\n\n"
            "1. Requirement to decision to test.\n"
        )
        self.assertEqual(first_table_caption(qmd), "Cross-artifact consistency matrix")
        self.assertEqual(
            extract_page_description(qmd, page_title="Appendix E", book_title="A Book"),
            "Cross-artifact consistency matrix",
        )
        self.assertNotEqual(
            extract_page_description(qmd, page_title="Appendix E", book_title="A Book"),
            "Appendix E in A Book.",
        )

    def test_page_with_only_a_list_uses_its_first_item(self) -> None:
        qmd = (
            "# A Page\n\n"
            "- The first rule with `code` and [a link](https://example.com).\n"
            "- A second rule.\n"
        )
        self.assertEqual(
            first_list_item(qmd), "The first rule with code and a link."
        )
        self.assertEqual(
            extract_page_description(qmd, page_title="A Page", book_title="A Book"),
            "The first rule with code and a link.",
        )

    def test_empty_page_uses_the_book_summary_not_a_title_restatement(self) -> None:
        description = extract_page_description(
            "# A Page\n",
            page_title="A Page",
            book_title="A Book",
            book_summary="A real book summary.",
        )
        self.assertEqual(description, "A real book summary.")
        self.assertNotIn("A Page in A Book", description)

    def test_fallback_descriptions_cover_generated_pages(self) -> None:
        description = extract_page_description(
            "", page_title="List of Tables", book_title="A Book", generated_role="tables"
        )
        self.assertEqual(
            description, "List of numbered tables in A Book, linked to their sections."
        )
        self.assertLessEqual(len(description), MAX_DESCRIPTION_CHARS)

    def test_locale_uses_metadata_then_language(self) -> None:
        self.assertEqual(resolve_locale("en", {}), "en_US")
        self.assertEqual(resolve_locale("fr-CA", {}), "fr_CA")
        self.assertEqual(resolve_locale("en", {"locale": "pt_BR"}), "pt_BR")
        self.assertEqual(resolve_locale("en", {"locale": "not a locale"}), "en_US")


class JsonLdTests(unittest.TestCase):
    def _book(self) -> dict:
        return {
            "title": "A <Book> & Co",
            "catalog": {"summary": "A summary with <tags> & ampersands."},
            "license": {"content": "CC-BY-SA-4.0"},
        }

    def test_home_is_a_book_and_never_invents_a_publisher(self) -> None:
        blocks = build_jsonld_blocks(
            PageSpec("index.html", "home", "A <Book> & Co", "A summary."),
            book=self._book(),
            metadata={"authors": ["An Author"]},
            book_version="1.0.0",
            author="",
            language="en",
            site_url="https://example.github.io/a-book/",
            share_image_url="https://example.github.io/a-book/social-card.png",
        )
        self.assertEqual(len(blocks), 1)
        book = blocks[0]
        self.assertEqual(book["@type"], "Book")
        self.assertEqual(book["author"], {"@type": "Person", "name": "An Author"})
        self.assertNotIn("publisher", book)
        self.assertEqual(book["license"], "https://creativecommons.org/licenses/by-sa/4.0/")
        self.assertEqual(book["url"], "https://example.github.io/a-book/")

    def test_publisher_is_used_only_when_metadata_provides_it(self) -> None:
        blocks = build_jsonld_blocks(
            PageSpec("index.html", "home", "Title", "Summary"),
            book=self._book(),
            metadata={"publisher": {"name": "A Press"}},
            book_version="1.0.0",
            author="",
            language="en",
            site_url=None,
            share_image_url=None,
        )
        self.assertEqual(blocks[0]["publisher"], {"@type": "Organization", "name": "A Press"})

    def test_date_published_only_comes_from_explicit_metadata(self) -> None:
        absent = build_jsonld_blocks(
            PageSpec("index.html", "home", "Title", "Summary"),
            book=self._book(),
            metadata={"authors": ["An Author"]},
            book_version="1.0.0",
            author="",
            language="en",
            site_url=None,
            share_image_url=None,
        )
        self.assertNotIn("datePublished", absent[0])
        declared = build_jsonld_blocks(
            PageSpec("index.html", "home", "Title", "Summary"),
            book=self._book(),
            metadata={"date_published": "2024-05-06"},
            book_version="1.0.0",
            author="",
            language="en",
            site_url=None,
            share_image_url=None,
        )
        self.assertEqual(declared[0]["datePublished"], "2024-05-06")
        published_at = build_jsonld_blocks(
            PageSpec("index.html", "home", "Title", "Summary"),
            book=self._book(),
            metadata={"published_at": "2024-07-08"},
            book_version="1.0.0",
            author="",
            language="en",
            site_url=None,
            share_image_url=None,
        )
        self.assertEqual(published_at[0]["datePublished"], "2024-07-08")
        yaml_date = build_jsonld_blocks(
            PageSpec("index.html", "home", "Title", "Summary"),
            book=self._book(),
            metadata={"date_published": date(2024, 9, 10)},
            book_version="1.0.0",
            author="",
            language="en",
            site_url=None,
            share_image_url=None,
        )
        self.assertEqual(yaml_date[0]["datePublished"], "2024-09-10")

    def test_page_has_chapter_and_breadcrumbs(self) -> None:
        blocks = build_jsonld_blocks(
            PageSpec("chapters/one.html", "chapter", "1. One", "A page.", position=1),
            book=self._book(),
            metadata={"authors": ["An Author"]},
            book_version="1.0.0",
            author="An Author",
            language="en",
            site_url="https://example.github.io/a-book/",
            share_image_url=None,
        )
        self.assertEqual([block["@type"] for block in blocks], ["Chapter", "BreadcrumbList"])
        chapter, breadcrumbs = blocks
        self.assertEqual(chapter["position"], 1)
        self.assertEqual(chapter["isPartOf"]["@type"], "Book")
        self.assertEqual(
            [item["name"] for item in breadcrumbs["itemListElement"]],
            ["A <Book> & Co", "1. One"],
        )

    def test_jsonld_is_safe_inside_a_script_element(self) -> None:
        blocks = build_jsonld_blocks(
            PageSpec("index.html", "home", "A <Book> & Co", "A summary."),
            book=self._book(),
            metadata={},
            book_version="1.0.0",
            author="",
            language="en",
            site_url=None,
            share_image_url=None,
        )
        raw = serialize_jsonld(blocks[0])
        self.assertNotIn("<", raw)
        self.assertNotIn("&", raw)
        self.assertEqual(json.loads(raw)["name"], "A <Book> & Co")


class HeadEnrichmentTests(unittest.TestCase):
    def _enrich(self, text: str) -> str:
        return enrich_html_head(
            text,
            description="A page description.",
            og_type="article",
            site_name="A Book",
            locale="en_US",
            canonical_url="https://example.github.io/a-book/page.html",
            share_image_url="https://example.github.io/a-book/social-card.png",
            share_image_alt="A Book cover",
            share_image_width=1200,
            share_image_height=630,
            jsonld_blocks=[
                {"@context": "https://schema.org", "@type": "WebPage", "name": "A Page"}
            ],
        )

    def test_head_is_replaced_and_body_is_byte_identical(self) -> None:
        original = (
            "<!doctype html>\n<html><head>\n"
            "  <meta name=\"description\" content=\"stale\">\n"
            "  <meta property=\"og:description\" content=\"stale\">\n"
            "  <script type=\"application/ld+json\">{\"@type\": \"Old\"}</script>\n"
            "  <title>A Page</title>\n"
            "</head>\n<body class=\"page\"><p>Visible text stays.</p></body></html>\n"
        )
        enriched = self._enrich(original)
        self.assertEqual(
            enriched.split("</head>", 1)[1], original.split("</head>", 1)[1]
        )
        self.assertEqual(
            _meta(enriched, r'<meta name="description" content="([^"]*)"'),
            "A page description.",
        )
        self.assertNotIn('content="stale"', enriched)
        self.assertNotIn('"@type": "Old"', enriched)
        self.assertIn(
            '<meta property="og:type" content="article">', enriched
        )
        self.assertIn(
            '<meta property="og:image:width" content="1200">', enriched
        )
        self.assertIn(
            '<meta name="twitter:card" content="summary_large_image">', enriched
        )
        self.assertEqual(len(_jsonld(enriched)), 1)

    def test_without_a_share_card_twitter_stays_summary(self) -> None:
        original = "<html><head><title>A Page</title></head><body>Text.</body></html>"
        enriched = enrich_html_head(
            original,
            description="A page description.",
            og_type="article",
            site_name="A Book",
            locale="en_US",
            canonical_url=None,
            share_image_url=None,
            share_image_alt=None,
            share_image_width=None,
            share_image_height=None,
            jsonld_blocks=[],
        )
        self.assertIn('<meta name="twitter:card" content="summary">', enriched)


class ContextTests(unittest.TestCase):
    def test_root_index_alias_keeps_the_git_source_path(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            workspace = Path(folder)
            alias = "handbook-source-index.qmd"
            context = collect_book_seo_context(
                repo=None,
                commit=None,
                source_epoch=0,
                quarto=None,
                workspace=workspace,
                book={
                    "title": "A Book",
                    "catalog": {"summary": "A summary."},
                    "manuscript": {"reading_order": "manuscript/book.yml"},
                },
                metadata={},
                config={},
                book_version="1.0.0",
                author="",
                language="en",
                site_url=None,
                preview=False,
                optimize=False,
                canonical_groups={"front": [], "chapters": [alias], "back": [],
                                  "appendices": [], "references": []},
                canonical_sources={alias: "# 1. One\n\nA paragraph.\n"},
                source_alias=alias,
                lists=[],
                index_entry=None,
            )
            page = context.pages["handbook-source-index.html"]
            self.assertEqual(page.source_paths, ("index.qmd",))


class SitemapTests(unittest.TestCase):
    def _site(self, root: Path) -> Path:
        site = root / "site"
        site.mkdir()
        (site / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="{SITEMAP_NAMESPACE}">'
            "<url><loc>https://example.github.io/demo/index.html</loc></url>"
            "<url><loc>https://example.github.io/demo/a.html</loc></url>"
            "</urlset>\n",
            encoding="utf-8",
        )
        (site / "downloads.html").write_text("downloads", encoding="utf-8")
        (site / "llms.txt").write_text("llms", encoding="utf-8")
        return site

    def test_lastmod_uses_the_git_commit_of_each_source(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo = root / "book"
            repo.mkdir()
            _git(repo, "init", "-q", "-b", "main")
            (repo / "index.qmd").write_text("# Home\n", encoding="utf-8")
            _git(repo, "add", "index.qmd")
            date = "2020-01-02T03:04:05Z"
            _git(
                repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-q", "-m", "home",
                env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date},
            )
            first = _git(repo, "rev-parse", "HEAD")
            (repo / "a.qmd").write_text("# A\n", encoding="utf-8")
            _git(repo, "add", "a.qmd")
            later = "2021-02-03T04:05:06Z"
            _git(
                repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-q", "-m", "a",
                env={"GIT_AUTHOR_DATE": later, "GIT_COMMITTER_DATE": later},
            )
            commit = _git(repo, "rev-parse", "HEAD")

            site = self._site(root)
            pages = {
                "index.html": PageSpec("index.html", "home", "Home", "Home.", ("index.qmd",)),
                "a.html": PageSpec("a.html", "chapter", "A", "A.", ("a.qmd",)),
            }
            stamp_book_sitemap(
                site,
                site_url="https://example.github.io/demo/",
                pages=pages,
                repo=repo,
                commit=commit,
                default_epoch=0,
            )
            first_bytes = (site / "sitemap.xml").read_bytes()
            text = first_bytes.decode()
            self.assertIn("<loc>https://example.github.io/demo/</loc>", text)
            self.assertNotIn("<loc>https://example.github.io/demo/index.html</loc>", text)
            self.assertIn("<lastmod>2020-01-02T03:04:05Z</lastmod>", text)
            self.assertIn("<lastmod>2021-02-03T04:05:06Z</lastmod>", text)
            self.assertIn("downloads.html", text)
            self.assertIn("<lastmod>1970-01-01T00:00:00Z</lastmod>", text)
            self.assertNotIn("llms.txt", text)
            self.assertEqual(text.count("<url>"), 3)
            self.assertNotEqual(first, commit)

            stamp_book_sitemap(
                site,
                site_url="https://example.github.io/demo/",
                pages=pages,
                repo=repo,
                commit=commit,
                default_epoch=0,
            )
            self.assertEqual((site / "sitemap.xml").read_bytes(), first_bytes)

    def test_missing_sitemap_is_not_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder)
            stamp_book_sitemap(
                site,
                site_url=None,
                pages={},
                repo=None,
                commit=None,
                default_epoch=0,
            )
            self.assertFalse((site / "sitemap.xml").exists())


class SeoBuildTests(unittest.TestCase):
    @unittest.skipUnless(BUILD_AVAILABLE, "Quarto and pdfinfo are required for the build test")
    def test_pages_get_distinct_bounded_descriptions_valid_jsonld_and_stable_lastmod(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo, commit = make_book(root)
            descriptor = repo / "book.yaml"
            descriptor.write_text(
                descriptor.read_text(encoding="utf-8").replace(
                    "  url: null\n", "  url: https://github.com/example/build-fixture\n"
                ),
                encoding="utf-8",
            )
            commit = commit_all(repo, "a GitHub repository for the reading site")
            from handbook_toolkit.build import build_book

            out1 = root / "dist1"
            out2 = root / "dist2"
            build_book(repo, commit, out1, profile=PROFILE, mode="section-pilot", optimize=False)
            build_book(repo, commit, out2, profile=PROFILE, mode="section-pilot", optimize=False)

            with zipfile.ZipFile(out1 / "book-html.zip") as archive:
                pages = {
                    name: archive.read(name).decode("utf-8")
                    for name in archive.namelist()
                    if name.endswith(".html")
                }
                sitemap1 = archive.read("sitemap.xml").decode("utf-8")
                card = archive.read("handbook-render/html/social-card.png")
            with zipfile.ZipFile(out2 / "book-html.zip") as archive:
                sitemap2 = archive.read("sitemap.xml").decode("utf-8")
                card2 = archive.read("handbook-render/html/social-card.png")

            self.assertGreaterEqual(len(pages), 3)
            descriptions = []
            for name, text in pages.items():
                description = _meta(text, r'<meta name="description" content="([^"]*)"')
                self.assertIsNotNone(description, name)
                self.assertLessEqual(len(description), MAX_DESCRIPTION_CHARS, name)
                self.assertEqual(
                    description,
                    _meta(text, r'<meta property="og:description" content="([^"]*)"'),
                    name,
                )
                self.assertEqual(
                    description,
                    _meta(text, r'<meta name="twitter:description" content="([^"]*)"'),
                    name,
                )
                canonical = _meta(text, r'<link rel="canonical" href="([^"]*)"')
                self.assertIsNotNone(canonical, name)
                self.assertEqual(
                    _meta(text, r'<meta property="og:url" content="([^"]*)"'), canonical, name
                )
                self.assertEqual(
                    _meta(text, r'<meta property="og:image:width" content="([^"]*)"'), "1200", name
                )
                self.assertEqual(
                    _meta(text, r'<meta property="og:image:height" content="([^"]*)"'), "630", name
                )
                blocks = _jsonld(text)
                types = [block.get("@type") for block in blocks]
                if name == "index.html":
                    self.assertEqual(types, ["Book"])
                    self.assertEqual(
                        _meta(text, r'<meta property="og:type" content="([^"]*)"'), "book", name
                    )
                    self.assertNotIn("publisher", blocks[0], name)
                    self.assertNotIn("datePublished", blocks[0], name)
                else:
                    self.assertIn(types[0], {"Chapter", "WebPage"}, name)
                    self.assertEqual(types[1], "BreadcrumbList", name)
                    self.assertEqual(blocks[0]["isPartOf"]["@type"], "Book", name)
                    self.assertEqual(
                        _meta(text, r'<meta property="og:type" content="([^"]*)"'), "article", name
                    )
                descriptions.append(description)
            self.assertEqual(len(set(descriptions)), len(descriptions))
            self.assertTrue(card)
            self.assertEqual(card[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", card[16:24]), (1200, 630))
            self.assertEqual(card, card2)

            self.assertEqual(sitemap1, sitemap2)
            self.assertEqual(sitemap1.count("<lastmod>"), sitemap1.count("<url>"))
            self.assertEqual(sitemap1.count("<url>"), len(pages))
            self.assertIn("<loc>https://example.github.io/build-fixture/</loc>", sitemap1)
            self.assertNotIn("<loc>https://example.github.io/build-fixture/index.html</loc>", sitemap1)

    @unittest.skipUnless(BUILD_AVAILABLE, "Quarto and pdfinfo are required for the build test")
    def test_published_date_and_publisher_come_only_from_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo, commit = make_book(root)
            descriptor = repo / "book.yaml"
            descriptor.write_text(
                descriptor.read_text(encoding="utf-8").replace(
                    "  url: null\n", "  url: https://github.com/example/build-fixture\n"
                ),
                encoding="utf-8",
            )
            metadata = repo / "publishing/metadata.yaml"
            metadata.write_text(
                "version: '1.0.0-preview'\n"
                "date_published: '2024-05-06'\n"
                "publisher:\n"
                "  name: Fixture Press\n",
                encoding="utf-8",
            )
            commit = commit_all(repo, "a released edition with metadata")
            from handbook_toolkit.build import build_book

            output = root / "dist"
            build_book(repo, commit, output, profile=PROFILE, mode="section-pilot", optimize=False)
            with zipfile.ZipFile(output / "book-html.zip") as archive:
                home = archive.read("index.html").decode("utf-8")
            book = _jsonld(home)[0]
            self.assertEqual(book["@type"], "Book")
            self.assertEqual(book["datePublished"], "2024-05-06")
            self.assertEqual(book["publisher"], {"@type": "Organization", "name": "Fixture Press"})


if __name__ == "__main__":
    unittest.main()
