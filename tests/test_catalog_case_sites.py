"""Case sites in the catalog (catalog schema 1.4, HF-DEC-009)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402
from handbookforge import companions  # noqa: E402
from handbookforge.catalog import validate_catalog  # noqa: E402
from handbookforge.validation import load_schema  # noqa: E402

FIXTURE = support.REPO_ROOT / "tests/fixtures/catalog.json"
REPO = "https://github.com/example/cases"


def _site(slug: str, book: str, tag: str = "v1.0.0") -> dict:
    return {"slug": slug, "title": f"{slug} cases", "companion_of": book,
            "site_url": f"https://example.github.io/{slug}/", "repository": f"{REPO}-{slug}",
            "status": "published",
            "latest_release": {"version": tag[1:], "tag": tag, "url": f"{REPO}-{slug}/releases/tag/{tag}",
                               "published_at": "2026-12-16"}}


def with_sites(*sites: dict) -> dict:
    document = json.loads(FIXTURE.read_text(encoding="utf-8"))
    document["schema_version"] = "1.4"
    document["case_sites"] = list(sites)
    return document


class CaseSiteValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.schema = load_schema(support.SCHEMAS / "catalog.schema.json")
        self.book = json.loads(FIXTURE.read_text(encoding="utf-8"))["books"][0]["slug"]

    def check(self, document: dict) -> list[str]:
        path = Path(self._temp.name) / "catalog.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        return [issue.message for issue in validate_catalog(path, self.schema).issues]

    def test_a_published_case_site_of_a_listed_book_is_valid(self) -> None:
        self.assertEqual(self.check(with_sites(_site("alpha", self.book), _site("beta", self.book))), [])

    def test_case_sites_need_schema_1_4_a_listed_book_and_their_own_release(self) -> None:
        document = with_sites(_site("alpha", self.book))
        document["schema_version"] = "1.3"
        self.assertTrue(any("1.4" in message for message in self.check(document)))
        self.assertTrue(any("not a listed book" in message
                            for message in self.check(with_sites(_site("alpha", "missing-book")))))
        wrong = _site("alpha", self.book)
        wrong["latest_release"]["url"] = f"{REPO}-other/releases/tag/v1.0.0"
        self.assertTrue(any("release of that tag" in message for message in self.check(with_sites(wrong))))
        self.assertTrue(any("sorted" in message
                            for message in self.check(with_sites(_site("beta", self.book), _site("alpha", self.book)))))
        draft = copy.deepcopy(_site("alpha", self.book))
        draft["status"] = "planned"
        self.assertNotEqual(self.check(with_sites(draft)), [])


class CaseSiteCompanionTests(unittest.TestCase):
    BOOKS = {"MY": {"slug": "my-handbook"}, "OB": {"slug": "other-handbook"}}

    def test_companions_come_from_the_catalog_when_it_lists_case_sites(self) -> None:
        catalog = {"case_sites": [_site("alpha", "my-handbook")]}
        found = companions.load_companions({"books": self.BOOKS}, catalog=catalog)
        self.assertEqual(found, {"MY": [{"title": "alpha cases", "site": "https://example.github.io/alpha/",
                                         "repository": f"{REPO}-alpha"}]})
        # A catalog with an empty list lists no companion; it does not fall back to the registry.
        self.assertEqual(companions.load_companions({"books": self.BOOKS}, catalog={"case_sites": []}), {})

    def test_the_book_registry_companions_still_win(self) -> None:
        listed = {"MY": [{"title": "t", "site": "https://a/", "repository": "https://github.com/a/b"}]}
        found = companions.load_companions({"books": self.BOOKS, "companions": listed},
                                           catalog={"case_sites": [_site("alpha", "my-handbook")]})
        self.assertEqual(found["MY"][0]["title"], "t")


if __name__ == "__main__":
    unittest.main()
