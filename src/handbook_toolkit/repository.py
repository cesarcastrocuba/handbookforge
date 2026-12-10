"""Repository-level checks and relative documentation-link verification."""

from __future__ import annotations

import re
from pathlib import Path

from .books import validate_book
from .catalog import validate_catalog
from .doc_currency import check_documentation_currency
from .profiles import validate_profile
from .validation import CheckResult, DocumentError, Issue, load_schema_source

SCHEMA_NAMES = ("book.schema.json", "catalog.schema.json", "profile.schema.json")

COMMON_FILES = (
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "STATUS.md",
    "NOTICE.md",
    "LICENSE",
    "LICENSE-CODE",
    "docs/decisions.md",
)

# HandbookForge: the toolkit, the standard profile and the template source.
FORGE_FILES = COMMON_FILES + (
    "CHANGELOG.md",
    "pyproject.toml",
    "docs/architecture.md",
    "docs/editorial-contract.md",
    "docs/publication-contract.md",
    "docs/setup.md",
    "profiles/standard/profile.yaml",
    "src/handbook_toolkit/schemas/book.schema.json",
    "src/handbook_toolkit/schemas/catalog.schema.json",
    "src/handbook_toolkit/schemas/profile.schema.json",
    "template/book/book.yaml",
    "template/book/requirements.txt",
)

# Handbook Hub: the library catalog and its portal.
LIBRARY_FILES = COMMON_FILES + (
    "docs/catalog-contract.md",
    "catalog/catalog.json",
    "requirements.txt",
)


DOC_FILES = (
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "STATUS.md",
    "NOTICE.md",
    "CHANGELOG.md",
)

LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def repository_kind(root: Path) -> str:
    """``forge`` for the HandbookForge source tree, ``library`` for the hub catalog repository."""

    return "forge" if (root / "src/handbook_toolkit").is_dir() else "library"


def _required_files(root: Path) -> list[Issue]:
    issues: list[Issue] = []
    names = FORGE_FILES if repository_kind(root) == "forge" else LIBRARY_FILES
    for relative in names:
        if not (root / relative).is_file():
            issues.append(Issue(str(root / relative), "required file is missing"))
    return issues


def _documentation_files(root: Path) -> list[Path]:
    files = [root / name for name in DOC_FILES]
    for directory in ("docs", "sdd"):
        base = root / directory
        if base.is_dir():
            files.extend(sorted(base.rglob("*.md")))
    return [path for path in files if path.is_file()]


def check_documentation_links(root: Path) -> CheckResult:
    """Check relative Markdown links and images; skip URLs, anchors and fenced code."""

    issues: list[Issue] = []
    for path in _documentation_files(root):
        in_fence = False
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if line.lstrip().startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in LINK.finditer(line):
                target = match.group(1).strip()
                if target.startswith("<") and target.endswith(">"):
                    target = target[1:-1].strip()
                if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                    continue
                target = target.split("#", 1)[0]
                if not target:
                    continue
                resolved = (path.parent / target).resolve()
                try:
                    resolved.relative_to(root.resolve())
                except ValueError:
                    issues.append(
                        Issue(f"{path}:{number}", f"link target {target!r} escapes the repository")
                    )
                    continue
                if not resolved.exists():
                    issues.append(Issue(f"{path}:{number}", f"link target {target!r} does not exist"))
    return CheckResult("documentation links", tuple(issues))


def verify_repository(
    root: Path, full: bool = False, schemas: Path | None = None
) -> list[CheckResult]:
    """Run the repository's deterministic checks (HandbookForge or the library hub).

    Schemas come from the installed toolkit package unless *schemas* overrides the directory.
    Full mode adds documentation links, documentation currency and manuscript completeness.
    """

    root = root.resolve()
    results: list[CheckResult] = [CheckResult("repository files", tuple(_required_files(root)))]

    catalog_path = root / "catalog/catalog.json"
    profile_path = root / "profiles/standard/profile.yaml"
    book_path = root / "template/book/book.yaml"

    try:
        loaded = {name: load_schema_source(name, schemas) for name in SCHEMA_NAMES}
    except DocumentError as exc:
        results.append(CheckResult("packaged schemas", (Issue("packaged schemas", str(exc)),)))
        return results

    results.append(CheckResult("packaged schemas", ()))

    if catalog_path.is_file():
        results.append(validate_catalog(catalog_path, loaded["catalog.schema.json"]))
    if profile_path.is_file():
        results.append(validate_profile(profile_path, loaded["profile.schema.json"]))
    if book_path.is_file():
        results.append(validate_book(book_path, loaded["book.schema.json"], full=full))

    if full:
        results.append(check_documentation_links(root))
        if repository_kind(root) == "forge":
            results.append(check_documentation_currency(root))

    return results
