"""new-book and retire-book (HF-DEC-004)."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import tempfile
import unittest

from handbookforge import lifecycle
from handbookforge.crossbook import load_registry

REGISTRY = """# Book registry.
schema_version: "1.0"
books:
  SA:
    slug: solutions-architecture-handbook
  EA:
    slug: enterprise-architecture-handbook
"""


def release(repo: str, tag: str) -> dict:
    base = f"https://github.com/cesarcastrocuba/{repo}/releases"
    return {"version": tag[1:], "tag": tag, "url": f"{base}/tag/{tag}",
            "assets": {"source": f"{base}/download/{tag}/book-source.zip"}}


def write_hub(root: Path) -> None:
    (root / "catalog").mkdir()
    (root / "sdd/changes/0166-xref-registry").mkdir(parents=True)
    (root / "catalog/xref-books.yaml").write_text(REGISTRY, encoding="utf-8")
    books = [
        {"slug": "enterprise-architecture-handbook", "title": "Enterprise Architecture Handbook",
         "reading_url": "https://cesarcastrocuba.github.io/handbook-enterprise-architecture/",
         "latest_release": release("handbook-enterprise-architecture", "v1.0.3")},
        {"slug": "solutions-architecture-handbook", "title": "Solutions Architecture Handbook",
         "reading_url": "https://cesarcastrocuba.github.io/handbook-solutions-architecture/",
         "latest_release": release("handbook-solutions-architecture", "v6.1.2")},
    ]
    (root / "catalog/catalog.json").write_text(
        json.dumps({"schema_version": "1.2", "books": books}, indent=2) + "\n", encoding="utf-8")


class FakeGitHub:
    def __init__(self, fail_dispatch: int = 0) -> None:
        self.calls: list[tuple] = []
        self.fail_dispatch = fail_dispatch

    def request(self, method, path, body=None):
        self.calls.append((method, path, body))
        return {}

    def dispatch(self, repo, workflow, ref, inputs):
        if self.fail_dispatch:
            self.fail_dispatch -= 1
            raise RuntimeError("workflow not found yet")
        self.calls.append(("dispatch", repo, workflow, ref, inputs))


ARGS = dict(title="Security Architecture Handbook", author="Ana Author", summary="A vendor-neutral guide.",
            category="security", key="SEC")


def codes(result) -> set[str]:
    return {p.code for p in result.problems}


class NamingTests(unittest.TestCase):
    def test_identifier_and_repository_follow_the_title(self):
        self.assertEqual(lifecycle.book_identifier("Security Architecture Handbook"), "security-architecture-handbook")
        self.assertEqual(lifecycle.repository_name("security-architecture-handbook"), "handbook-security-architecture")


class NewBookTests(unittest.TestCase):
    def test_dry_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = Path(tmp)
            write_hub(hub)
            github = FakeGitHub()
            result = lifecycle.new_book(**ARGS, hub=hub, github=github)
            self.assertEqual((hub / "catalog/xref-books.yaml").read_text(encoding="utf-8"), REGISTRY)
        self.assertTrue(result.ok, result.problems)
        self.assertIn("dry-run", codes(result))
        self.assertEqual(github.calls, [])
        self.assertEqual(result.data["repository"], "https://github.com/cesarcastrocuba/handbook-security-architecture")

    def test_create_generates_initializes_and_registers(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = Path(tmp)
            write_hub(hub)
            github = FakeGitHub(fail_dispatch=2)
            result = lifecycle.new_book(**ARGS, hub=hub, github=github, create=True, sleep=lambda _s: None)
            registry = load_registry(str(hub / "catalog/xref-books.yaml"))
        self.assertTrue(result.ok, result.problems)
        method, path, body = github.calls[0]
        self.assertEqual((method, path), ("POST", "/repos/cesarcastrocuba/handbooks-template/generate"))
        self.assertEqual((body["name"], body["private"]), ("handbook-security-architecture", False))
        dispatch = github.calls[1]
        self.assertEqual(dispatch[1:4], ("cesarcastrocuba/handbook-security-architecture", "initialize-book.yml", "main"))
        self.assertEqual(dispatch[4]["id"], "security-architecture-handbook")
        self.assertEqual(registry["SEC"]["ref"], "main")
        self.assertEqual(registry["SEC"]["reading_url"], "https://cesarcastrocuba.github.io/handbook-security-architecture/")

    def test_refuses_a_taken_key_bad_inputs_and_long_summaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = Path(tmp)
            write_hub(hub)
            taken = lifecycle.new_book(**{**ARGS, "key": "SA"}, hub=hub)
            bad = lifecycle.new_book(**{**ARGS, "key": "sec", "category": "poetry", "summary": ""})
            long = lifecycle.new_book(**{**ARGS, "summary": "x" * 200})
        self.assertIn("key-taken", codes(taken))
        self.assertTrue({"key-invalid", "category-invalid", "summary-invalid"} <= codes(bad))
        self.assertTrue(long.ok)
        self.assertIn("summary-long", codes(long))


class RetireBookTests(unittest.TestCase):
    def test_removes_the_entry_keeps_the_key_and_writes_the_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = Path(tmp)
            write_hub(hub)
            result = lifecycle.retire_book(hub, "enterprise-architecture-handbook", reason="Superseded.",
                                           today=date(2026, 12, 11))
            catalog = json.loads((hub / "catalog/catalog.json").read_text(encoding="utf-8"))
            registry = load_registry(str(hub / "catalog/xref-books.yaml"))
            record = (hub / "sdd/changes/0167-retire-enterprise-architecture-handbook/record.md").read_text(
                encoding="utf-8")
        self.assertTrue(result.ok, result.problems)
        self.assertEqual([b["slug"] for b in catalog["books"]], ["solutions-architecture-handbook"])
        self.assertEqual(registry["EA"]["ref"], "v1.0.3")
        self.assertEqual(registry["EA"]["retired"], "2026-12-11")
        self.assertTrue(registry["EA"]["source"].endswith("/v1.0.3/book-source.zip"))
        self.assertNotIn("slug", registry["EA"])
        self.assertEqual(registry["SA"], {"slug": "solutions-architecture-handbook"})
        self.assertIn("Superseded.", record)
        self.assertIn("# Change 0167", record)

    def test_dry_run_unknown_slug_and_missing_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = Path(tmp)
            write_hub(hub)
            before = (hub / "catalog/catalog.json").read_text(encoding="utf-8")
            dry = lifecycle.retire_book(hub, "solutions-architecture-handbook", reason="r", write=False)
            self.assertEqual((hub / "catalog/catalog.json").read_text(encoding="utf-8"), before)
            unknown = lifecycle.retire_book(hub, "nope", reason="r")
            no_reason = lifecycle.retire_book(hub, "solutions-architecture-handbook", reason=" ")
        self.assertIn("would-retire", codes(dry))
        self.assertIn("slug-unknown", codes(unknown))
        self.assertIn("reason-missing", codes(no_reason))


if __name__ == "__main__":
    unittest.main()
