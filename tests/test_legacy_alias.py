"""The deprecated ``handbook_toolkit`` name loads ``handbookforge`` (HF-DEC-002)."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import unittest
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402,F401

SRC = Path(__file__).resolve().parents[1] / "src"


class LegacyAliasTests(unittest.TestCase):
    def test_submodule_is_the_same_object(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            import handbook_toolkit
            import handbook_toolkit.catalog_verification as old
        import handbookforge
        import handbookforge.catalog_verification as new

        self.assertIs(old, new)
        self.assertEqual(handbook_toolkit.__version__, handbookforge.__version__)

    def test_from_import_resolves(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            from handbook_toolkit.profile_resources import load_profile
        from handbookforge.profile_resources import load_profile as current

        self.assertIs(load_profile, current)

    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ, PYTHONPATH=str(SRC))
        return subprocess.run([sys.executable, *args], capture_output=True, text=True, env=env,
                              check=False)

    def test_python_dash_m_old_package_runs_the_cli(self) -> None:
        result = self._run("-m", "handbook_toolkit", "version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("handbookforge "))
        self.assertIn("handbook-toolkit is now handbookforge", result.stderr)

    def test_python_dash_m_old_submodule_runs_the_module(self) -> None:
        result = self._run("-m", "handbook_toolkit.catalog_verification", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
