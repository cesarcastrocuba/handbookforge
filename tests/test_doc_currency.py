"""Documentation currency: version statements must match the files that own them."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402

from handbook_toolkit.doc_currency import LABEL, check_documentation_currency  # noqa: E402

SLUG = "sample-book"


def _repository(root: Path, *, readme: str = "", status: str = "", extra: dict[str, str] | None = None) -> Path:
    files = {
        "pyproject.toml": '[project]\nname = "handbook-toolkit"\nversion = "1.3.0"\n',
        "template/book/book.yaml": 'toolkit: "1.2.0"\n',
        "template/book/README.md": "# Book template 2.0.0\n\nText.\n",
        "catalog/catalog.json": '{"books": [{"slug": "%s"}]}\n' % SLUG,
        "README.md": readme,
        "STATUS.md": status,
        **(extra or {}),
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _messages(root: Path) -> list[str]:
    result = check_documentation_currency(root)
    assert result.label == LABEL
    return [str(issue).replace(str(root.resolve()) + "/", "") for issue in result.issues]


class DocumentationCurrencyTests(unittest.TestCase):
    def test_the_repository_itself_is_current(self) -> None:
        self.assertEqual(_messages(support.REPO_ROOT), [])

    def test_released_and_development_toolkit_versions_are_both_current(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                readme="Released in toolkit `1.2.0`; template `2.0.0`.\n",
                status="Toolkit `1.3.0` is in development.\n",
            )
            self.assertEqual(_messages(root), [])

    def test_a_stale_toolkit_version_is_reported_with_its_line(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(Path(temp), status="Line one.\nToolkit `1.1.0` is tagged.\n")
            self.assertEqual(
                _messages(root),
                [
                    "STATUS.md:2: states toolkit 1.1.0; pyproject.toml and the template "
                    "pin say 1.2.0 or 1.3.0"
                ],
            )

    def test_a_stale_template_version_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(Path(temp), readme="Book template `1.9.0` ships workflows.\n")
            self.assertEqual(
                _messages(root),
                ["README.md:1: states template 1.9.0; template/book/README.md says 2.0.0"],
            )

    def test_the_readme_must_not_repeat_a_catalog_release(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                readme=f"The catalog lists `{SLUG}` `v1.0.0`.\n",
                status=f"Catalog: `{SLUG}` `v1.0.0`; unrelated `other-thing` `v9.9.9`.\n",
            )
            messages = _messages(root)
        self.assertEqual(len(messages), 1)
        self.assertTrue(messages[0].startswith(f"README.md:1: repeats the release v1.0.0 of {SLUG}"))

    def test_a_stale_toolkit_version_in_architecture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                extra={"docs/architecture.md": "Built with toolkit `1.1.0`.\n"},
            )
            self.assertEqual(
                _messages(root),
                [
                    "docs/architecture.md:1: states toolkit 1.1.0; pyproject.toml and the "
                    "template pin say 1.2.0 or 1.3.0"
                ],
            )

    def test_a_stale_version_in_a_portal_page_is_reported(self) -> None:
        portal = "src/handbook_toolkit/render_data/portal"
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                extra={
                    f"{portal}/stack.qmd": (
                        '<li class="stack-tool"><b>handbook-toolkit</b>'
                        '<span class="stack-version">1.1.0</span></li>\n'
                        '<li class="stack-tool"><b>Template</b>'
                        '<span class="stack-version">1.9.0</span></li>\n'
                    ),
                },
            )
            self.assertEqual(
                _messages(root),
                [
                    f"{portal}/stack.qmd:1: states toolkit 1.1.0; pyproject.toml and the "
                    "template pin say 1.2.0 or 1.3.0",
                    f"{portal}/stack.qmd:2: states template 1.9.0; template/book/README.md says "
                    "2.0.0",
                ],
            )

    def test_portal_pinned_toolkit_uses_the_template_pin(self) -> None:
        portal = "src/handbook_toolkit/render_data/portal"
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                extra={
                    f"{portal}/agents.qmd": (
                        "Pinned toolkit 1.2.0; toolkit <code>1.2.0</code>.\n"
                    ),
                },
            )
            self.assertEqual(_messages(root), [])
            (root / portal / "agents.qmd").write_text(
                "Pinned toolkit 1.3.0; toolkit <code>1.3.0</code>.\n", encoding="utf-8")
            self.assertEqual(
                _messages(root),
                [
                    f"{portal}/agents.qmd:1: states the template's pinned toolkit 1.3.0; "
                    "template/book/book.yaml says 1.2.0"
                ],
            )

    def test_current_docs_and_portal_pages_pass(self) -> None:
        portal = "src/handbook_toolkit/render_data/portal"
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                extra={
                    "docs/architecture.md": "Toolkit `1.2.0`, template `2.0.0`.\n",
                    "docs/design.md": "Toolkit `1.3.0`, template `2.0.0`.\n",
                    f"{portal}/stack.qmd": (
                        '<b>handbook-toolkit</b><span class="stack-version">1.3.0</span>\n'
                        '<b>Template</b><span class="stack-version">2.0.0</span>\n'
                    ),
                },
            )
            self.assertEqual(_messages(root), [])

    def test_history_sections_and_files_are_not_version_checked(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                extra={
                    "docs/design.md": (
                        "**Status:** current for toolkit `1.3.0`, template `2.0.0`.\n\n"
                        "## Implemented\n\nReleased in toolkit `0.9.1`, template `1.4.1`.\n"
                    ),
                    "docs/decisions.md": "A past change named toolkit `9.9.9`.\n",
                    "CHANGELOG.md": "An old release named template `9.9.9`.\n",
                },
            )
            self.assertEqual(_messages(root), [])

    def test_wording_about_a_past_future_is_rejected_outside_history(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(
                Path(temp),
                extra={
                    "docs/setup.md": "Quarto belongs to the future publication setup.\n",
                    "docs/contract.md": "> **Status: planned.** Nothing exists yet.\n",
                    "docs/decisions.md": "Recorded as future publication work in 2026.\n",
                    "sdd/changes/0001/record.md": "The audit quoted 'future publication'.\n",
                },
            )
            self.assertEqual(
                _messages(root),
                [
                    "docs/contract.md:1: describes shipped work as pending: 'status: planned'",
                    "docs/setup.md:1: describes shipped work as pending: 'future publication'",
                ],
            )

    def test_a_missing_or_malformed_source_of_truth_is_one_clear_issue(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(Path(temp))
            (root / "template/book/README.md").write_text("# Template\n", encoding="utf-8")
            messages = _messages(root)
            self.assertEqual(len(messages), 1)
            self.assertIn("has no '# Book template X.Y.Z' heading", messages[0])
            (root / "pyproject.toml").unlink()
            messages = _messages(root)
            self.assertEqual(len(messages), 1)
            self.assertIn("cannot read", messages[0])

    def test_a_repository_without_a_catalog_has_no_release_statements_to_check(self) -> None:
        # HandbookForge holds no library catalog (HF-DEC-001): the catalog check is skipped.
        with tempfile.TemporaryDirectory() as temp:
            root = _repository(Path(temp), status="`sample-book` `v1.0.0` is current.\n")
            (root / "catalog/catalog.json").unlink()
            self.assertEqual(_messages(root), [])


if __name__ == "__main__":
    unittest.main()
