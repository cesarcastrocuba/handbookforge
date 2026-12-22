"""``python -m docsite build|check|fetch-project|chrome [--out DIR]``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m docsite")
    parser.add_argument(
        "command", choices=["build", "check", "fetch-project", "chrome"]
    )
    parser.add_argument(
        "--out", type=Path, default=None, help="the Quarto project (default: _docsite)"
    )
    args = parser.parse_args(argv)
    from docsite import build

    out = (args.out or build.OUT).resolve()
    if args.command == "build":
        build.build_site(out)
        return 0
    if args.command == "fetch-project":
        build.fetch_project(out)
        return 0
    if args.command == "chrome":
        print(f"chrome: {build.apply_chrome(out / '_site')} pages")
        return 0
    problems = build.check_site(out)
    for line in problems:
        print(line)
    print(f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
