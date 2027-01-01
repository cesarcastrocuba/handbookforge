"""The forge commands built on CoreForge: doctor, status, release-check, release, upgrade."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

from coreforge.result import Severity

from handbookforge import __version__, forge
from handbookforge.cli import main
from handbookforge.validation import CheckResult, Issue

OLD = "16bac1c543f9f63ab7df528536e036298007f216"
NEW = "5a0bf66d2d4b816c921b22303273d69a1a5dd50d"
NEXT = "1" * 40
HEAD = "a" * 40


TEMPLATE = Path(__file__).resolve().parents[1] / "template" / "book"


def write_book(root: Path, *, toolkit: str = __version__, edition: str = "1.2.0", pin: str = NEW,
               name: str = "handbookforge", comment: str = "# HandbookForge v0.26.0 (5a0bf66).") -> None:
    """A copy of the template book with the given pin, descriptor toolkit and edition."""
    shutil.copytree(TEMPLATE, root, dirs_exist_ok=True)
    (root / "publishing/metadata.yaml").write_text(
        re.sub(r'^version:.*$', f'version: "{edition}"',
               (root / "publishing/metadata.yaml").read_text(encoding="utf-8"), count=1, flags=re.M),
        encoding="utf-8")
    (root / "requirements.txt").write_text(
        f"# Pinned toolkit.\n{comment}\n{name} @ git+https://github.com/cesarcastrocuba/handbookforge.git@{pin}\n",
        encoding="utf-8")
    book = (root / "book.yaml").read_text(encoding="utf-8")
    book = re.sub(r'^toolkit:.*$', f'toolkit: "{toolkit}"', book, count=1, flags=re.M)
    book = re.sub(r'^id: .*$', 'id: demo-book', book, count=1, flags=re.M)
    book = re.sub(r'^  slug: .*$', '  slug: demo-book', book, count=1, flags=re.M)
    book = re.sub(r'^  url: null$', '  url: "https://github.com/example/demo-book"', book, count=1, flags=re.M)
    (root / "book.yaml").write_text(book, encoding="utf-8")


class FakeGit:
    """Answers the git commands the forge commands run."""

    def __init__(self, tags: dict[str, str] | None = None, *, dirty: bool = False, head: str = HEAD,
                 tip: str = HEAD) -> None:
        self.tags = tags if tags is not None else {"v0.25.0": OLD, "v0.26.0": NEW}
        self.dirty, self.head, self.tip = dirty, head, tip
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str]) -> str:
        self.calls.append(argv)
        if argv[:3] == ["git", "ls-remote", "--tags"]:
            return "".join(f"{sha}\trefs/tags/{tag}\n" for tag, sha in self.tags.items())
        if argv[:2] == ["git", "ls-remote"]:
            return f"{self.tip}\t{argv[-1]}\n"
        if argv[-2:] == ["status", "--porcelain"]:
            return " M book.yaml\n" if self.dirty else ""
        if argv[-2:] == ["rev-parse", "HEAD"]:
            return self.head + "\n"
        raise AssertionError(f"unexpected git call {argv}")


class FakeGitHub:
    def __init__(self, conclusion: str = "success") -> None:
        self.dispatched: list[tuple[str, str, str, dict]] = []
        self.conclusion = conclusion
        self.polls = 0

    def dispatch(self, repo, workflow, ref, inputs):
        self.dispatched.append((repo, workflow, ref, inputs))

    def runs(self, repo, workflow):
        return [{"id": 7, "created_at": "9999-01-01T00:00:00Z"}]

    def request(self, method, path, body=None):
        self.polls += 1
        done = self.polls > 1
        return {"id": 7, "status": "completed" if done else "in_progress",
                "conclusion": self.conclusion if done else None, "html_url": "https://example.test/run/7"}


def codes(result) -> set[str]:
    return {problem.code for problem in result.problems}


class AdapterTests(unittest.TestCase):
    def test_issues_become_problems_with_relative_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            check = CheckResult(str(root / "book.yaml"), (Issue(str(root / "manuscript/one.qmd"), "bad"),))
            [problem] = forge.to_problems(check, root=root)
        self.assertEqual((problem.code, problem.file, problem.message), ("book-yaml", "manuscript/one.qmd", "bad"))
        self.assertIs(problem.severity, Severity.ERROR)

    def test_result_is_ok_without_issues(self):
        self.assertTrue(forge.to_result("verify", [CheckResult("x", ())]).ok)


class DoctorTests(unittest.TestCase):
    def test_build_tools_are_optional_unless_building(self):
        names = {r.name: r.required for r in forge.requirements(build=False)}
        self.assertFalse(names["quarto"])
        self.assertTrue({r.name: r.required for r in forge.requirements(build=True)}["quarto"])

    def test_doctor_reports_versions_and_mode(self):
        result = forge.doctor(build=False, runner=lambda argv: "tool 99.0.0\n")
        self.assertEqual(result.data["mode"], "check")
        self.assertEqual(result.data["handbookforge"], __version__)
        self.assertIn("quarto", result.data["tools"])
        self.assertNotIn("missing-required", {p.code for p in result.problems if p.ids == ("quarto",)})


class StatusTests(unittest.TestCase):
    def test_current_book(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, comment=f"# HandbookForge v{__version__} (5a0bf66).")
            result = forge.status(root, online=True, runner=FakeGit({f"v{__version__}": NEW}))
        self.assertTrue(result.ok, result.problems)
        self.assertEqual(result.data["pin"], {"name": "handbookforge", "commit": NEW, "tag": f"v{__version__}"})
        self.assertNotIn("newer-release", codes(result))

    def test_old_name_mismatch_and_newer_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, toolkit="0.25.0", name="handbook-toolkit", comment="# HandbookForge v0.26.0 (16bac1c).")
            (root / "Makefile").write_text("TOOLKIT ?= handbook-toolkit\n", encoding="utf-8")
            result = forge.status(root, online=True, runner=FakeGit({"v99.0.0": NEXT}))
        self.assertIn("old-package-name", codes(result))
        self.assertIn("toolkit-mismatch", codes(result))
        self.assertIn("old-name", codes(result))
        self.assertIn("newer-release", codes(result))
        self.assertEqual(result.data["latest"]["tag"], "v99.0.0")

    def test_tag_on_the_pin_line_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, comment="# Pinned.")
            req = root / "requirements.txt"
            req.write_text(req.read_text(encoding="utf-8").rstrip("\n") + " # v0.26.0\n", encoding="utf-8")
            self.assertEqual(forge.read_pin(root).tag, "v0.26.0")

    def test_outside_a_book(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = forge.status(Path(tmp))
        self.assertTrue(result.ok)
        self.assertIsNone(result.data["book"])


class ReleaseCheckTests(unittest.TestCase):
    def test_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            result = forge.release_check(root, "1.2.0", runner=FakeGit())
        self.assertTrue(result.ok, result.problems)
        self.assertEqual(result.data["repository"], "example/demo-book")

    def test_prerelease_matches_the_base_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            result = forge.release_check(root, "1.2.0-rc.1", runner=FakeGit())
        self.assertTrue(result.ok, result.problems)
        self.assertTrue(result.data["prerelease"])

    def test_every_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, edition="1.1.0")
            result = forge.release_check(root, "1.2.0", runner=FakeGit({"v1.2.0": NEXT}, dirty=True, tip=NEXT))
        self.assertTrue({"version-mismatch", "tag-exists", "dirty-tree"} <= codes(result))
        self.assertIn("not-at-branch-tip", codes(result))
        self.assertFalse(result.ok)

    def test_invalid_version_and_changelog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            (root / "CHANGELOG.md").write_text("# Changelog\n\n## [1.1.0]\n\n- old\n", encoding="utf-8")
            result = forge.release_check(root, "v1.2", online=False, runner=FakeGit())
        self.assertIn("version-invalid", codes(result))
        self.assertIn("changelog-section-missing", codes(result))


class ReleaseTests(unittest.TestCase):
    def test_without_dispatch_lists_the_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            github = FakeGitHub()
            result = forge.release(root, "1.2.0", github=github, runner=FakeGit())
        self.assertTrue(result.ok)
        self.assertEqual(github.dispatched, [])
        self.assertIn("dry-run", codes(result))
        self.assertIn("releases=demo-book=v1.2.0", result.data["steps"][1])

    def test_dispatch_wait_and_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            github = FakeGitHub()
            result = forge.release(root, "1.2.0", dispatch=True, catalog=True, github=github,
                                   runner=FakeGit(), sleep=lambda _s: None)
        self.assertTrue(result.ok, result.problems)
        self.assertEqual(github.dispatched[0], ("example/demo-book", "release.yml", "main", {"version": "1.2.0"}))
        self.assertEqual(github.dispatched[1][:2], (forge.HUB_REPO, "catalog-update.yml"))
        self.assertEqual(github.dispatched[1][3], {"releases": "demo-book=v1.2.0", "dry_run": "false"})
        self.assertIn("released", codes(result))

    def test_prerelease_is_not_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            github = FakeGitHub()
            result = forge.release(root, "1.2.0-rc.1", dispatch=True, catalog=True, github=github,
                                   runner=FakeGit(), sleep=lambda _s: None)
        self.assertEqual(len(github.dispatched), 1)
        self.assertIn("catalog-skipped", codes(result))

    def test_failed_run_stops_before_the_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            github = FakeGitHub(conclusion="failure")
            result = forge.release(root, "1.2.0", dispatch=True, catalog=True, github=github,
                                   runner=FakeGit(), sleep=lambda _s: None)
        self.assertIn("release-failed", codes(result))
        self.assertEqual(len(github.dispatched), 1)

    def test_blocked_checks_never_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, edition="1.1.0")
            github = FakeGitHub()
            result = forge.release(root, "1.2.0", dispatch=True, github=github, runner=FakeGit())
        self.assertFalse(result.ok)
        self.assertEqual(github.dispatched, [])


class UpgradeTests(unittest.TestCase):
    def test_moves_pin_comment_and_descriptor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, toolkit="0.25.0", pin=OLD, name="handbook-toolkit",
                       comment="# HandbookForge v0.25.0 (16bac1c; hub HUB-DEC-066).")
            result = forge.upgrade(root, runner=FakeGit())
            requirements = (root / "requirements.txt").read_text(encoding="utf-8")
            book = (root / "book.yaml").read_text(encoding="utf-8")
        self.assertTrue(result.ok)
        self.assertEqual(result.data["tag"], "v0.26.0")
        self.assertIn(f"handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge.git@{NEW}\n",
                      requirements)
        self.assertIn("# HandbookForge v0.26.0 (5a0bf66; hub HUB-DEC-066).", requirements)
        self.assertRegex(book, r'\ntoolkit: "0\.26\.0"\n\n')

    def test_dry_run_and_up_to_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, toolkit="0.26.0")
            before = (root / "requirements.txt").read_text(encoding="utf-8")
            result = forge.upgrade(root, to="v0.25.0", write=False, runner=FakeGit())
            self.assertIn("would-upgrade", codes(result))
            self.assertEqual((root / "requirements.txt").read_text(encoding="utf-8"), before)
            self.assertIn("up-to-date", codes(forge.upgrade(root, to="0.26.0", runner=FakeGit())))

    def test_unknown_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            self.assertIn("tag-unknown", codes(forge.upgrade(root, to="v9.9.9", runner=FakeGit())))


class CheckTests(unittest.TestCase):
    def test_template_book_passes_with_one_row_per_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            result, steps = forge.check(root)
            summary = root / "summary.md"
            os.environ["GITHUB_STEP_SUMMARY"] = str(summary)
            try:
                with redirect_stdout(io.StringIO()):
                    code = forge.emit(result, github=True, steps=steps)
            finally:
                del os.environ["GITHUB_STEP_SUMMARY"]
            table = summary.read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertEqual([s.command for s in steps],
                         ["validate-book", "validate-references", "xref", "context", "diagrams", "study", "video-cards",
                          "figures", "tables", "catalogs", "library"])
        self.assertEqual(table.count("✅ OK"), 11)

    def test_a_study_yaml_that_no_longer_quotes_the_text_fails_the_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            (root / "study.yaml").write_text("posters: [unclosed\n", encoding="utf-8")
            result, steps = forge.check(root)
        study = next(s for s in steps if s.command == "study")
        self.assertFalse(study.ok)
        self.assertFalse(result.ok)

    def test_a_chapter_table_without_a_caption_fails_the_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            chapter = root / "manuscript/chapters/01-example.qmd"
            chapter.write_text(chapter.read_text(encoding="utf-8")
                               + "\n| A | B |\n| :--- | :--- |\n| 1 | 2 |\n", encoding="utf-8")
            result, steps = forge.check(root)
        tables = next(s for s in steps if s.command == "tables")
        self.assertFalse(tables.ok)
        self.assertFalse(result.ok)
        self.assertEqual(tables.problems[0].file, "manuscript/chapters/01-example.qmd")

    def test_a_broken_reading_order_skips_the_reference_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            order = root / "manuscript/book.yml"
            order.write_text(order.read_text(encoding="utf-8").replace(
                "  - chapters/01-example.qmd\n", "  - chapters/01-example.qmd\n  - chapters/missing.qmd\n"),
                encoding="utf-8")
            result, steps = forge.check(root)
        self.assertFalse(result.ok)
        self.assertIn("skipped", codes(steps[1]))
        self.assertNotIn("validate-references", codes(result))


class DiagramTests(unittest.TestCase):
    """The book's Graphviz figures through DiagramForge (DG-DEC-002)."""

    SOURCE = 'digraph G { a [label="Shop"]; b [label="Pay", class="focal"]; a -> b [label="order"]; }\n'

    def test_a_book_without_diagram_sources_has_nothing_to_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(forge.diagram_problems(Path(tmp)), [])
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["--root", tmp, "diagrams", "--check"])
        self.assertEqual(code, 0)
        self.assertIn("DIAGRAMS_OK", out.getvalue())

    def test_sources_without_a_manifest_fail_the_check_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root)
            src = root / "assets/diagrams/src"
            src.mkdir(parents=True)
            (src / "ch01-flow.dot").write_text(self.SOURCE, encoding="utf-8")
            result, steps = forge.check(root)
        self.assertFalse(result.ok)
        diagrams = next(step for step in steps if step.command == "diagrams")
        self.assertFalse(diagrams.ok)
        self.assertEqual(diagrams.problems[0].file, "assets/diagrams/render-manifest.json")
        self.assertIn("handbookforge diagrams", diagrams.problems[0].message)

    @unittest.skipUnless(shutil.which("dot"), "Graphviz is not installed")
    def test_render_then_check_and_detect_an_edited_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "assets/diagrams/src"
            src.mkdir(parents=True)
            (src / "ch01-flow.dot").write_text(self.SOURCE, encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--root", tmp, "diagrams"]), 0)
            manifest = json.loads((root / "assets/diagrams/render-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["style"]["name"], "transparent")
            self.assertTrue((root / "assets/diagrams/rendered/ch01-flow.png").is_file())
            self.assertEqual(forge.diagram_problems(root), [])
            (src / "ch01-flow.dot").write_text(self.SOURCE.replace("Pay", "Settle"), encoding="utf-8")
            problems = forge.diagram_problems(root)
        self.assertEqual(len(problems), 1)
        self.assertIn("ch01-flow", problems[0].message)


class CliTests(unittest.TestCase):
    def test_json_output_is_one_result_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(["--root", tmp, "status", "--json"])
        document = json.loads(buffer.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual((document["schema"], document["command"]), ("coreforge.result/v1", "status"))

    def test_text_output_has_the_summary_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_book(root, edition="1.1.0")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(["--root", tmp, "release-check", "1.2.0", "--offline"])
        self.assertEqual(code, 1)
        self.assertIn("handbookforge release-check: FAILED", buffer.getvalue())
        self.assertIn("publishing/metadata.yaml: error[version-mismatch]", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
