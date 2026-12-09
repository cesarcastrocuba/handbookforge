"""Toolkit release workflow: manual, main only, checked before it tags, never moves a tag."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402

WORKFLOW = support.REPO_ROOT / ".github/workflows/toolkit-release.yml"


class ToolkitReleaseWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.document = yaml.safe_load(self.text)
        # PyYAML reads the bare key `on` as True.
        self.triggers = self.document.get("on", self.document.get(True))
        self.job = self.document["jobs"]["release"]
        self.steps = self.job["steps"]

    def test_it_is_dispatched_by_hand_only(self) -> None:
        self.assertEqual(list(self.triggers), ["workflow_dispatch"])
        inputs = self.triggers["workflow_dispatch"]["inputs"]
        self.assertTrue(inputs["version"]["required"])
        self.assertIs(inputs["dry_run"]["default"], True)

    def test_only_the_release_job_can_write(self) -> None:
        self.assertEqual(self.document["permissions"], {"contents": "read"})
        self.assertEqual(self.job["permissions"], {"contents": "write"})

    def test_it_refuses_a_ref_other_than_main(self) -> None:
        self.assertIn('"$GITHUB_REF" != "refs/heads/main"', self.steps[0]["run"])

    def test_the_checks_run_before_the_release(self) -> None:
        check = next(step for step in self.steps if step.get("name", "").startswith("Check"))
        release = self.steps[-1]
        self.assertLess(self.steps.index(check), self.steps.index(release))
        for needle in (
            "merge-base --is-ancestor",
            "tools/pyproject.toml",
            "__version__",
            "CHANGELOG.md",
            "git/ref/tags/toolkit-v$VERSION",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, check["run"])

    def test_a_dry_run_creates_nothing(self) -> None:
        release = self.steps[-1]
        self.assertEqual(release["if"], "${{ !inputs.dry_run }}")
        self.assertIn('gh release create "toolkit-v$VERSION"', release["run"])
        self.assertIn('--target "$TARGET"', release["run"])
        self.assertNotIn("--force", self.text)


if __name__ == "__main__":
    unittest.main()
