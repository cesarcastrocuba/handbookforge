"""Allow the deprecated ``python -m handbook_toolkit``."""

from handbookforge.cli import legacy_main

raise SystemExit(legacy_main())
