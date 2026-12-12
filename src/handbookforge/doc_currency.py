"""Documentation currency: release facts stated in prose must match their source of truth.

A version written into a status sentence goes stale silently at the next release. This check ties
the few statements that name a current version to the file that owns it:

- the toolkit version belongs to ``pyproject.toml`` (in development) and to the template's
  pin in ``template/book/book.yaml`` (released);
- the template version belongs to the heading of ``template/book/README.md``;
- the current-state documents and the portal guide pages state the same toolkit and template
  versions; the portal's stack rows and its "Pinned toolkit" / ``toolkit <code>`` statements use
  narrow patterns, and the template's own pinned toolkit is read from ``template/book/book.yaml``;
- where the repository holds a library catalog, a book's current release belongs to
  ``catalog/catalog.json``. The catalog moves through an automated pull request that changes nothing
  else, so no other file may repeat that tag as current;
- wording that describes shipped work as future is rejected outright.

Dated records (decisions, the implementation plan, upgrade notes, change records) are history and
are not checked.

The engine is CoreForge's (``coreforge.currency``, ``CF-DEC-010``); this module only declares the
facts HandbookForge's files own and the statements that repeat them.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

import yaml
from coreforge.currency import (
    FORBID,
    CurrencyConfig,
    Fact,
    Stale,
    Statement,
    check_currency,
)

from .validation import CheckResult, Issue

LABEL = "documentation currency"

VERSION_STATEMENT_FILES = ("README.md", "STATUS.md")
DOCUMENTATION_VERSION_FILES = (
    "docs/architecture.md", "docs/design.md", "docs/portal.md", "docs/setup.md")
PORTAL_DIRECTORY = "src/handbookforge/render_data/portal"
CATALOG_FREE_FILES = ("README.md",)
HISTORY_FILES = frozenset(
    {"docs/decisions.md", "docs/implementation-plan.md", "docs/book-upgrade.md", "CHANGELOG.md"}
)
STALE_PHRASES = ("future publication", "status: planned")

TOOLKIT_STATEMENT = re.compile(r"\btoolkit `(\d+\.\d+\.\d+)`", re.IGNORECASE)
TEMPLATE_STATEMENT = re.compile(r"\btemplate `(\d+\.\d+\.\d+)`", re.IGNORECASE)
RELEASE_STATEMENT = re.compile(r"`([a-z0-9][a-z0-9-]*)` `(v\d+\.\d+\.\d+)`")
TEMPLATE_HEADING = re.compile(r"^# Book template (\d+\.\d+\.\d+)\s*$", re.MULTILINE)
PORTAL_TOOLKIT_ROW = re.compile(
    r'<b>handbookforge</b><span class="stack-version">(\d+\.\d+\.\d+)</span>')
PORTAL_TEMPLATE_ROW = re.compile(
    r'<b>Template</b><span class="stack-version">(\d+\.\d+\.\d+)</span>')
PORTAL_PINNED_TOOLKIT = re.compile(r"\bPinned toolkit (\d+\.\d+\.\d+)")
PORTAL_TOOLKIT_CODE = re.compile(r"\btoolkit <code>(\d+\.\d+\.\d+)</code>")
PORTAL_TEMPLATE_CODE = re.compile(r"\bTemplate <code>(\d+\.\d+\.\d+)</code>")


class SourceError(Exception):
    """A source of truth is missing or unreadable."""


@dataclass(frozen=True)
class ReleaseFacts:
    """The versions the repository's own files declare."""

    toolkit: frozenset[str]
    template: str
    template_pin: str
    slugs: frozenset[str]


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SourceError(f"cannot read {path}: {exc}") from exc


def load_release_facts(root: Path) -> ReleaseFacts:
    try:
        development = tomllib.loads(_read(root / "pyproject.toml"))["project"]["version"]
        released = yaml.safe_load(_read(root / "template/book/book.yaml"))["toolkit"]
        catalog = root / "catalog/catalog.json"
        books = json.loads(_read(catalog))["books"] if catalog.is_file() else []
        slugs = frozenset(book["slug"] for book in books)
    except (KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        raise SourceError(f"a source of truth has an unexpected shape: {exc!r}") from exc
    heading = TEMPLATE_HEADING.search(_read(root / "template/book/README.md"))
    if heading is None:
        raise SourceError("template/book/README.md has no '# Book template X.Y.Z' heading")
    return ReleaseFacts(frozenset({development, released}), heading.group(1), released, slugs)


TOOLKIT_MESSAGE = "states toolkit {found}; pyproject.toml and the template pin say {expected}"
TEMPLATE_MESSAGE = "states template {found}; template/book/README.md says {expected}"
PIN_MESSAGE = "states the template's pinned toolkit {found}; template/book/book.yaml says {expected}"
CATALOG_MESSAGE = (
    "repeats the release {groups[1]} of {found}; link to the catalog instead, because the catalog "
    "changes without this file"
)


def currency_config(facts: ReleaseFacts) -> CurrencyConfig:
    """HandbookForge's facts and the statements that repeat them, for ``coreforge.currency``."""

    portal = f"{PORTAL_DIRECTORY}/*.qmd"
    prose = (TOOLKIT_STATEMENT, TEMPLATE_STATEMENT)
    statements: list[Statement] = []
    for files, stop in ((VERSION_STATEMENT_FILES, False), (DOCUMENTATION_VERSION_FILES, True), ((portal,), False)):
        for pattern in prose:
            is_toolkit = pattern is TOOLKIT_STATEMENT
            statements.append(
                Statement(
                    "toolkit" if is_toolkit else "template",
                    pattern,
                    tuple(files),
                    stop_at_history=stop,
                    message=TOOLKIT_MESSAGE if is_toolkit else TEMPLATE_MESSAGE,
                )
            )
    statements += [
        Statement("toolkit", PORTAL_TOOLKIT_ROW, (portal,), message=TOOLKIT_MESSAGE),
        Statement("template", PORTAL_TEMPLATE_ROW, (portal,), message=TEMPLATE_MESSAGE),
        Statement("template", PORTAL_TEMPLATE_CODE, (portal,), message=TEMPLATE_MESSAGE),
        Statement("pin", PORTAL_PINNED_TOOLKIT, (portal,), message=PIN_MESSAGE),
        Statement("pin", PORTAL_TOOLKIT_CODE, (portal,), message=PIN_MESSAGE),
        Statement("catalog", RELEASE_STATEMENT, CATALOG_FREE_FILES, mode=FORBID, message=CATALOG_MESSAGE),
    ]
    return CurrencyConfig(
        facts={
            "toolkit": Fact("toolkit", facts.toolkit, "pyproject.toml and the template pin"),
            "template": Fact("template", frozenset({facts.template}), "template/book/README.md"),
            "pin": Fact("pin", frozenset({facts.template_pin}), "template/book/book.yaml"),
            "catalog": Fact("catalog", facts.slugs, "catalog/catalog.json"),
        },
        statements=tuple(statements),
        stale=Stale(STALE_PHRASES, ("*.md", "docs/*.md")),
        history=HISTORY_FILES,
    )


def check_documentation_currency(root: Path) -> CheckResult:
    """Compare version statements with their sources and reject wording about a past future."""

    root = root.resolve()
    try:
        facts = load_release_facts(root)
    except SourceError as exc:
        return CheckResult(LABEL, (Issue(str(root), str(exc)),))
    problems = check_currency(root, currency_config(facts))
    return CheckResult(LABEL, tuple(Issue(problem.location, problem.message) for problem in problems))
