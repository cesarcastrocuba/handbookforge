"""``python3 -m handbookforge.site_check URL``: kept so pinned book and hub workflows keep working.

The check itself lives in CoreForge (``coreforge site-check``, ``CF-DEC-005``): it fetches each
page of a deployed site and every stylesheet, script and image it loads on the same origin. New
workflows call ``python3 -m coreforge site-check URL --product NAME``; this entry point forwards
its arguments there and goes away once the template and the hub use that command.
"""

from __future__ import annotations

import sys

from coreforge.cli import main as coreforge_main


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    return coreforge_main(["site-check", *arguments, "--product", "handbookforge"])


if __name__ == "__main__":
    raise SystemExit(main())
