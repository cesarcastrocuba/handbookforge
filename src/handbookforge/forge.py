"""Forge commands built on CoreForge: doctor, status, release-check, release and upgrade.

The shared parts (the ``Problem``/``Result`` model, the doctor probes, pins, tags, the release
rules and the CI report) come from ``coreforge`` (CoreForge ``CF-DEC-002``); this module adds what
is about books: the book descriptor, the HandbookForge pin in ``requirements.txt``, the edition
version in ``publishing/metadata.yaml``, the cross-book lock and the book's ``release`` workflow
(``HF-DEC-004``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any, Callable
import urllib.error
import urllib.request

import yaml

from coreforge.ci import report
from coreforge.doctor import Requirement, run_doctor
from coreforge.pins import find_pins, latest_tag, remote_tags
from coreforge.release import changelog_section
from coreforge.result import Problem, Result, Severity, render_text

from . import __version__
from .validation import CheckResult

PRODUCT = "handbookforge"
FORGE_REPO = "cesarcastrocuba/handbookforge"
FORGE_URL = f"https://github.com/{FORGE_REPO}.git"
HUB_REPO = "cesarcastrocuba/handbooks-hub"
API = "https://api.github.com"
REQUIREMENTS_FILE = "requirements.txt"
METADATA_FILE = "publishing/metadata.yaml"
BOOK_VERSION = re.compile(r"^\d+\.\d+\.\d+(-rc\.[1-9]\d*)?$")
PIN_LINE = re.compile(
    r"^(?P<name>handbookforge|handbook-toolkit)\s*@\s*git\+https://github\.com/"
    r"cesarcastrocuba/(?:handbookforge|handbooks-hub)\.git@(?P<ref>[0-9a-f]{7,40})(?P<rest>.*)$",
    re.MULTILINE,
)
TAG_COMMENT = re.compile(r"HandbookForge (v\d+\.\d+\.\d+)")
TOOLKIT_LINE = re.compile(r'^toolkit:[ \t]*"?(?P<version>[^"\s]+)"?[ \t]*$', re.MULTILINE)
OLD_NAMES = re.compile(r"handbook_toolkit|handbook-toolkit|toolkit-venv")

Runner = Callable[[list[str]], str]


def _git(argv: list[str]) -> str:
    return subprocess.run(argv, capture_output=True, text=True, check=True, timeout=60).stdout


# --- adapter -------------------------------------------------------------------------------


def _code(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", Path(label).name.lower()).strip("-") or "check"


def _location(location: str, root: Path | None) -> str | None:
    if not location:
        return None
    if root is not None:
        try:
            return Path(location).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            pass
    return location


def to_problems(check: CheckResult, code: str | None = None, root: Path | None = None,
                severity: Severity = Severity.ERROR) -> list[Problem]:
    """HandbookForge ``Issue(location, message)`` as CoreForge problems of one check.

    The code is the check's label (its file name for file checks); a location under ``root``
    becomes a relative path, so annotations point at the file in the pull request.
    """

    name = code or _code(check.label)
    return [Problem(name, issue.message, severity, file=_location(issue.location, root))
            for issue in check.issues]


def to_result(command: str, checks: list[CheckResult]) -> Result:
    result = Result(command=command, product=PRODUCT)
    for check in checks:
        result.extend(to_problems(check))
    return result


# --- doctor --------------------------------------------------------------------------------


def requirements(build: bool) -> list[Requirement]:
    """What a book repository needs: validators always; build tools when ``build``."""

    return [
        Requirement("git", "version control, status and release checks"),
        Requirement("yaml", "book descriptors", kind="python", distribution="PyYAML"),
        Requirement("jsonschema", "descriptor and catalog schemas", kind="python"),
        Requirement("quarto", "build-book renders every edition", required=build, minimum="1.11.9"),
        Requirement("qpdf", "lossless PDF compaction", required=build, minimum="11"),
        Requirement("pdfinfo", "PDF page checks", required=False, version_args=("-v",)),
        Requirement("soffice", "Word page numbers (--require-page-numbers)", required=False),
        Requirement("dot", "Graphviz figures, in books that draw them", required=False, version_args=("-V",)),
    ]


def doctor(build: bool = False, runner: Runner | None = None) -> Result:
    result = run_doctor(PRODUCT, requirements(build), **({"runner": runner} if runner else {}))
    result.data["handbookforge"] = __version__
    result.data["mode"] = "build" if build else "check"
    return result


# --- book facts ----------------------------------------------------------------------------


@dataclass
class Pin:
    name: str
    ref: str
    tag: str | None
    line: int


def read_pin(root: Path) -> Pin | None:
    """The HandbookForge pin of ``requirements.txt`` and its release tag, when stated."""

    path = root / REQUIREMENTS_FILE
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    match = PIN_LINE.search(text)
    if match is None:
        return None
    line = text.count("\n", 0, match.start()) + 1
    tag = None
    found = find_pins(REQUIREMENTS_FILE, match.group(0))
    if found and found[0].tag:
        tag = found[0].tag
    else:
        before = text[: match.start()].splitlines()[-1:] or [""]
        comment = TAG_COMMENT.search(before[0]) if before[0].lstrip().startswith("#") else None
        tag = comment.group(1) if comment else None
    return Pin(match.group("name"), match.group("ref"), tag, line)


def read_book(root: Path) -> dict[str, Any] | None:
    path = root / "book.yaml"
    if not path.is_file():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def edition_version(root: Path) -> str | None:
    path = root / METADATA_FILE
    if not path.is_file():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    value = data.get("version") if isinstance(data, dict) else None
    return str(value) if value is not None else None


def repository(book: dict[str, Any]) -> tuple[str | None, str]:
    """``(owner/name, default branch)`` from the descriptor's ``repository`` block."""

    repo = book.get("repository") or {}
    url = str(repo.get("url") or "")
    match = re.match(r"https://github\.com/([^/]+/[^/]+?)(?:\.git)?/?$", url)
    return (match.group(1) if match else None, str(repo.get("default_branch") or "main"))


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("-", 1)[0].split("."))


# --- status --------------------------------------------------------------------------------


def status(root: Path, *, online: bool = False, runner: Runner = _git) -> Result:
    result = Result(command="status", product=PRODUCT)
    result.data["installed"] = __version__
    book = read_book(root)
    if book is None:
        result.add("not-a-book", "no book.yaml here; only the installed version is reported", Severity.INFO)
        result.data["book"] = None
    else:
        result.data["book"] = {
            "id": book.get("id"),
            "edition": edition_version(root),
            "toolkit": book.get("toolkit"),
            "profile": book.get("profile"),
        }
        declared = str(book.get("toolkit") or "")
        pin = read_pin(root)
        if pin is None:
            result.add("pin-missing", "no HandbookForge pin found", file=REQUIREMENTS_FILE)
        else:
            result.data["pin"] = {"name": pin.name, "commit": pin.ref, "tag": pin.tag}
            if len(pin.ref) != 40:
                result.add("pin-not-exact", f"{pin.ref} is not a full 40-character commit",
                           file=REQUIREMENTS_FILE, line=pin.line)
            if pin.name != PRODUCT:
                result.add("old-package-name", f"installs {pin.name}; HandbookForge 1.0.0 removes it, "
                           "run `handbookforge upgrade`", Severity.WARNING, file=REQUIREMENTS_FILE, line=pin.line)
            if pin.tag and declared and pin.tag != f"v{declared}":
                result.add("toolkit-mismatch", f"book.yaml says toolkit {declared} but the pin is {pin.tag}",
                           file="book.yaml")
        if declared and declared != __version__:
            result.add("installed-differs", f"installed {__version__}, book.yaml pins {declared}: "
                       "run `pip install -r requirements.txt`", Severity.WARNING)
        _old_names(root, result)
        try:
            from .crossbook import check_book

            result.extend(to_problems(check_book(root), "xref", root))
        except Exception as exc:  # noqa: BLE001 - status reports, it does not stop
            result.add("xref-unreadable", str(exc), Severity.WARNING)
    if online:
        try:
            latest = latest_tag(FORGE_URL, runner=runner)
        except (OSError, subprocess.SubprocessError) as exc:
            result.add("offline", f"cannot list HandbookForge releases: {exc}", Severity.WARNING)
            latest = None
        if latest:
            tag, commit = latest
            result.data["latest"] = {"tag": tag, "commit": commit}
            current = (result.data.get("book") or {}).get("toolkit") or __version__
            if _version_key(tag[1:]) > _version_key(str(current)):
                result.add("newer-release", f"HandbookForge {tag} is out (this repository uses {current}): "
                           f"run `handbookforge upgrade --to {tag}`", Severity.INFO)
    return result


def _old_names(root: Path, result: Result) -> None:
    for name in ("Makefile", ".github/workflows/release.yml", ".github/workflows/ci.yml"):
        path = root / name
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if OLD_NAMES.search(line):
                result.add("old-name", "uses the pre-0.26.0 name; template 1.18.0 shows the new one",
                           Severity.WARNING, file=name, line=number)
                break


# --- release -------------------------------------------------------------------------------


def _clean(root: Path, runner: Runner) -> bool:
    return runner(["git", "-C", str(root), "status", "--porcelain"]).strip() == ""


def release_check(root: Path, version: str, *, online: bool = True, runner: Runner = _git) -> Result:
    """Everything that must hold before the book's ``release`` workflow tags ``vVERSION``."""

    result = Result(command="release-check", product=PRODUCT)
    tag = f"v{version}"
    result.data.update({"version": version, "tag": tag, "prerelease": "-rc." in version})
    book = read_book(root)
    if book is None:
        result.add("not-a-book", "no book.yaml here")
        return result
    if not BOOK_VERSION.fullmatch(version):
        result.add("version-invalid", f"{version!r} is not X.Y.Z or X.Y.Z-rc.N (no leading v)")
    base = version.split("-", 1)[0]
    edition = edition_version(root)
    if edition is None:
        result.add("version-file-missing", "no version stated", file=METADATA_FILE)
    elif edition != base:
        result.add("version-mismatch", f"states {edition}, not {base}", file=METADATA_FILE)
    changelog = root / "CHANGELOG.md"
    if changelog.is_file():
        notes = changelog_section(changelog.read_text(encoding="utf-8"), base)
        if notes is None:
            result.add("changelog-section-missing", f"no '## [{base}]' section", Severity.WARNING,
                       file="CHANGELOG.md")
        else:
            result.data["notes"] = notes
    declared = str(book.get("toolkit") or "")
    if declared != __version__:
        result.add("installed-differs", f"checked with HandbookForge {__version__}; the release workflow "
                   f"installs the pin ({declared})", Severity.WARNING)
    try:
        if not _clean(root, runner):
            result.add("dirty-tree", "uncommitted changes; the release builds the pushed commit only")
    except (OSError, subprocess.SubprocessError) as exc:
        result.add("git-unavailable", str(exc), Severity.WARNING)
    from .books import validate_book
    from .crossbook import check_book
    from .validation import load_schema_source

    result.extend(to_problems(validate_book(root / "book.yaml", load_schema_source("book.schema.json"),
                                            full=True), "validate-book", root))
    result.extend(to_problems(check_book(root), "xref", root))
    repo, branch = repository(book)
    result.data.update({"repository": repo, "branch": branch})
    if repo is None:
        result.add("repository-unknown", "book.yaml has no github.com repository url", file="book.yaml")
    elif online:
        url = f"https://github.com/{repo}.git"
        try:
            tags = remote_tags(url, runner)
            if tag in tags:
                result.add("tag-exists", f"{tag} already exists; released tags are never moved")
            heads = runner(["git", "ls-remote", url, f"refs/heads/{branch}"]).split()
            local = runner(["git", "-C", str(root), "rev-parse", "HEAD"]).strip()
            if heads and heads[0] != local:
                result.add("not-at-branch-tip", f"HEAD {local[:7]} is not {branch} ({heads[0][:7]}); the "
                           f"release workflow builds the tip of {branch}", Severity.WARNING)
        except (OSError, subprocess.SubprocessError) as exc:
            result.add("offline", f"cannot read {url}: {exc}", Severity.WARNING)
    return result


class GitHub:
    """The few REST calls ``release`` makes, with ``GH_TOKEN`` or ``GITHUB_TOKEN``."""

    def __init__(self, token: str | None = None, api: str = API) -> None:
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        self.api = api

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        if not self.token:
            raise RuntimeError("set GH_TOKEN or GITHUB_TOKEN to dispatch workflows")
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f"{self.api}{path}", data=data, method=method, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "handbookforge",
        })
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - fixed https API
            payload = response.read()
        return json.loads(payload) if payload else None

    def dispatch(self, repo: str, workflow: str, ref: str, inputs: dict[str, Any]) -> None:
        self.request("POST", f"/repos/{repo}/actions/workflows/{workflow}/dispatches",
                     {"ref": ref, "inputs": inputs})

    def runs(self, repo: str, workflow: str) -> list[dict[str, Any]]:
        data = self.request("GET", f"/repos/{repo}/actions/workflows/{workflow}/runs"
                            "?event=workflow_dispatch&per_page=10")
        return list((data or {}).get("workflow_runs", []))


def _find_run(github: GitHub, repo: str, workflow: str, since: str) -> dict[str, Any] | None:
    for run in github.runs(repo, workflow):
        if str(run.get("created_at", "")) >= since:
            return run
    return None


def release(
    root: Path,
    version: str,
    *,
    dispatch: bool = False,
    wait: bool = False,
    catalog: bool = False,
    online: bool = True,
    github: GitHub | None = None,
    runner: Runner = _git,
    sleep: Callable[[float], None] = time.sleep,
    poll: float = 30.0,
    timeout: float = 3 * 3600.0,
) -> Result:
    """Check, then (with ``dispatch``) run the book's release workflow and list it in the catalog."""

    result = release_check(root, version, online=online, runner=runner)
    result.command = "release"
    book = read_book(root) or {}
    repo, branch = repository(book)
    slug = (book.get("catalog") or {}).get("slug") or book.get("id")
    steps = [f"gh workflow run release.yml --repo {repo} --ref {branch} -f version={version}"]
    if not result.data["prerelease"]:
        steps.append(f"gh workflow run catalog-update.yml --repo {HUB_REPO} -f releases={slug}=v{version} "
                     "-f dry_run=false")
    result.data["steps"] = steps
    if not result.ok or not dispatch:
        if result.ok:
            result.add("dry-run", "checks passed; add --dispatch to run: " + " && ".join(steps), Severity.INFO)
        return result
    github = github or GitHub()
    since = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        github.dispatch(str(repo), "release.yml", branch, {"version": version})
    except (RuntimeError, urllib.error.URLError) as exc:
        result.add("dispatch-failed", f"cannot start the release workflow: {exc}")
        return result
    result.add("dispatched", f"release workflow started in {repo} for v{version}", Severity.INFO)
    if not (wait or catalog):
        return result
    run = None
    waited = 0.0
    while waited <= timeout:
        run = run or _find_run(github, str(repo), "release.yml", since)
        if run is not None:
            run = github.request("GET", f"/repos/{repo}/actions/runs/{run['id']}")
            if run.get("status") == "completed":
                break
        sleep(poll)
        waited += poll
    if run is None or run.get("status") != "completed":
        result.add("release-timeout", "the release workflow did not finish in time")
        return result
    result.data["run"] = run.get("html_url")
    if run.get("conclusion") != "success":
        result.add("release-failed", f"the release workflow ended {run.get('conclusion')}: {run.get('html_url')}")
        return result
    result.add("released", f"v{version} published: {run.get('html_url')}", Severity.INFO)
    if catalog and not result.data["prerelease"]:
        try:
            github.dispatch(HUB_REPO, "catalog-update.yml", "main",
                            {"releases": f"{slug}=v{version}", "dry_run": "false"})
        except (RuntimeError, urllib.error.URLError) as exc:
            result.add("catalog-failed", f"cannot start catalog-update: {exc}")
            return result
        result.add("catalog-dispatched", f"catalog-update started for {slug}=v{version}; it opens a hub pull "
                   "request for review", Severity.INFO)
    elif catalog:
        result.add("catalog-skipped", "pre-releases are never listed in the catalog", Severity.INFO)
    return result


# --- check (the book's CI gate, reported briefly) ------------------------------------------


def check(root: Path) -> tuple[Result, list[Result]]:
    """``validate-book --full``, ``validate-references``, the cross-book lock, the context, the
    diagram manifest, figure facts, the study data, the video cards, table captions, review dates and the catalog appendices as one result.

    Returns the combined ``check`` result and one result per step for the CI summary table.
    """

    from .books import validate_book
    from .context import context_problems
    from .crossbook import check_book
    from .references import validate_references
    from .validation import load_schema_source

    path = root / "book.yaml"
    combined = Result(command="check", product=PRODUCT)
    if not path.is_file():
        combined.add("not-a-book", "no book.yaml here")
        return combined, [combined]
    schema = load_schema_source("book.schema.json")
    steps = []
    for name, run in (("validate-book", lambda: validate_book(path, schema, full=True)),
                      ("validate-references", lambda: validate_references(path, schema)),
                      ("xref", lambda: check_book(root))):
        step = Result(command=name, product=PRODUCT)
        if name == "validate-references" and not steps[0].ok:
            step.add("skipped", "not run: the descriptor or reading order has errors", Severity.INFO)
        else:
            step.extend(to_problems(run(), name, root))
        steps.append(step)
        combined.extend(step.problems)
    # Book card and chapter summaries (HF-DEC-006): what would come out empty is a warning.
    step = Result(command="context", product=PRODUCT)
    if steps[0].ok:
        step.extend(to_problems(context_problems(root), "context", root, severity=Severity.WARNING))
    else:
        step.add("skipped", "not run: the descriptor or reading order has errors", Severity.INFO)
    steps.append(step)
    combined.extend(step.problems)
    step = Result(command="diagrams", product=PRODUCT)
    step.extend(diagram_problems(root))
    steps.append(step)
    combined.extend(step.problems)
    step = Result(command="study", product=PRODUCT)
    if (root / "study.yaml").is_file():
        # The build reads study.yaml for the reference cards and study pages: it must still quote
        # the text word for word, or the edition would be built without them.
        import yaml

        from .study import StudyError, study_data
        try:
            study_data(root)
        except (StudyError, yaml.YAMLError) as exc:
            for line in str(exc).splitlines():
                if line.startswith("study.yaml:"):
                    step.add("study", line)
            if step.ok:
                step.add("study", str(exc).splitlines()[0])
    steps.append(step)
    combined.extend(step.problems)
    # The videos reveal a chapter card part by part (MediaForge): every part a script names must
    # be on the book's video copy of that card.
    step = Result(command="video-cards", product=PRODUCT)
    if steps[-1].ok and (root / "study.yaml").is_file() and any(root.glob("video/*/script.md")):
        from .cards import video_card_problems
        from .study import study_data

        for line in video_card_problems(root, study_data(root)):
            step.add("video-cards", line)
    steps.append(step)
    combined.extend(step.problems)
    step = Result(command="figures", product=PRODUCT)
    if steps[0].ok:
        step.extend(figure_check_problems(root))
    else:
        step.add("skipped", "not run: the descriptor or reading order has errors", Severity.INFO)
    steps.append(step)
    combined.extend(step.problems)
    step = Result(command="tables", product=PRODUCT)
    if steps[0].ok:
        step.extend(table_check_problems(root))
    else:
        step.add("skipped", "not run: the descriptor or reading order has errors", Severity.INFO)
    steps.append(step)
    combined.extend(step.problems)
    step = Result(command="catalogs", product=PRODUCT)
    step.extend(catalog_check_problems(root))
    steps.append(step)
    combined.extend(step.problems)
    step = Result(command="library", product=PRODUCT)
    step.extend(library_check_problems(root))
    steps.append(step)
    combined.extend(step.problems)
    combined.data["checks"] = [{"command": s.command, "ok": s.ok, "counts": s.counts()} for s in steps]
    return combined, steps


def figure_check_problems(root: Path) -> list[Problem]:
    """Numbers and library names a figure shows that the section holding it does not say."""

    from .crossbook import _book_entries
    from .figure_facts import figure_problems

    _book, groups, _entries = _book_entries(root)
    return [Problem("figures", message, Severity.ERROR, file=location)
            for location, message in figure_problems(root, groups["chapters"])]


def table_check_problems(root: Path) -> list[Problem]:
    """Tables of the text without a caption (unnumbered and missing from the list of tables), and
    "Table N.M" references that the build does not number that way."""

    from .crossbook import _book_entries
    from .table_captions import table_problems, table_reference_problems

    _book, _groups, entries = _book_entries(root)
    found = [Problem("tables", message, Severity.ERROR, file=entry, line=line)
             for entry, line, message in table_problems(root, entries)]
    # "Table N.M" written in the text against the numbers the build gives (0.54.1).
    return found + [Problem("table-references", message, Severity.ERROR if severity == "error" else Severity.WARNING,
                            file=entry, line=line)
                    for entry, line, severity, message in table_reference_problems(root, entries)]


def catalog_check_problems(root: Path) -> list[Problem]:
    """Committed catalog appendices against the chapters (``HF-DEC-008``); none without catalogs.yaml."""

    from .catalogs import CatalogError, catalog_problems

    try:
        found = catalog_problems(root)
    except (CatalogError, OSError, KeyError) as exc:
        return [Problem("catalogs", str(exc), Severity.ERROR, file="catalogs.yaml")]
    return [Problem("catalogs", message, Severity.ERROR, file=location) for location, message in found]


def library_check_problems(root: Path) -> list[Problem]:
    """Shared library records against the lock and the manuscript (``HF-DEC-022``); none without library.yaml."""

    from .library import problems_for_check

    found = problems_for_check(root)
    return [Problem("library", message, Severity.ERROR if severity == "error" else Severity.WARNING, file=location)
            for severity, location, message in found]


def diagram_problems(root: Path) -> list[Problem]:
    """The book's Graphviz figures against their manifest (DiagramForge ``DG-DEC-002``).

    Needs no Graphviz. A book without ``assets/diagrams/src`` has nothing to check.
    """

    from diagramforge.graphviz import Book, check_manifest

    book = Book(root)
    if not book.src.is_dir():
        return []
    manifest = _location(str(book.manifest), root)
    return [Problem("diagrams", f"{message} (render with `handbookforge diagrams`)", Severity.ERROR,
                    file=manifest) for message in check_manifest(book)]


# --- upgrade -------------------------------------------------------------------------------


def upgrade(root: Path, *, to: str | None = None, write: bool = True, runner: Runner = _git) -> Result:
    """Move ``requirements.txt`` and ``book.yaml`` to a HandbookForge release (latest by default)."""

    result = Result(command="upgrade", product=PRODUCT)
    req = root / REQUIREMENTS_FILE
    book_path = root / "book.yaml"
    if not req.is_file() or not book_path.is_file():
        result.add("not-a-book", "needs book.yaml and requirements.txt")
        return result
    try:
        tags = remote_tags(FORGE_URL, runner)
    except (OSError, subprocess.SubprocessError) as exc:
        result.add("offline", f"cannot list HandbookForge releases: {exc}")
        return result
    if to is None:
        stable = [name for name in tags if re.fullmatch(r"v\d+\.\d+\.\d+", name)]
        if not stable:
            result.add("no-release", "HandbookForge has no vX.Y.Z release")
            return result
        to = max(stable, key=lambda name: _version_key(name[1:]))
    tag = to if to.startswith("v") else f"v{to}"
    if tag not in tags:
        result.add("tag-unknown", f"{tag} is not a HandbookForge release")
        return result
    commit, version = tags[tag], tag[1:]
    result.data.update({"tag": tag, "commit": commit})
    text = req.read_text(encoding="utf-8")
    match = PIN_LINE.search(text)
    if match is None:
        result.add("pin-missing", "no HandbookForge pin found", file=REQUIREMENTS_FILE)
        return result
    new_line = f"{PRODUCT} @ git+{FORGE_URL}@{commit}"
    new_text = text[: match.start()] + new_line + text[match.end():]
    new_text = re.sub(r"^(#[^\n]*?)HandbookForge v\d+\.\d+\.\d+ \([0-9a-f]{7}",
                      lambda m: f"{m.group(1)}HandbookForge {tag} ({commit[:7]}", new_text, count=1,
                      flags=re.MULTILINE)
    book_text = book_path.read_text(encoding="utf-8")
    new_book = TOOLKIT_LINE.sub(f'toolkit: "{version}"', book_text, count=1)
    changed = [name for name, old, new in ((REQUIREMENTS_FILE, text, new_text), ("book.yaml", book_text, new_book))
               if old != new]
    result.data["changed"] = changed
    if not changed:
        result.add("up-to-date", f"already on {tag}", Severity.INFO)
    elif write:
        req.write_text(new_text, encoding="utf-8")
        book_path.write_text(new_book, encoding="utf-8")
        result.add("upgraded", f"pinned {tag} ({commit[:7]}) in {', '.join(changed)}; next: "
                   "`pip install -r requirements.txt`, `make check`, then a pull request", Severity.INFO)
    else:
        result.add("would-upgrade", f"would pin {tag} ({commit[:7]}) in {', '.join(changed)}", Severity.INFO)
    _old_names(root, result)
    return result


# --- output --------------------------------------------------------------------------------


def summary_lines(result: Result) -> list[str]:
    """A few facts for people before the problem lines (``--json`` has them all)."""

    data = result.data
    lines: list[str] = []
    if result.command == "status":
        lines.append(f"installed: handbookforge {data.get('installed')}")
        book = data.get("book") or {}
        if book:
            lines.append(f"book: {book.get('id')} edition {book.get('edition')}, toolkit {book.get('toolkit')}")
        pin = data.get("pin")
        if pin:
            lines.append(f"pin: {pin.get('name')} {pin.get('tag') or '(no tag)'} at {str(pin.get('commit'))[:12]}")
        latest = data.get("latest")
        if latest:
            lines.append(f"latest release: {latest.get('tag')}")
    elif result.command == "doctor":
        for name, tool in sorted((data.get("tools") or {}).items()):
            state = tool.get("version") or ("found" if tool.get("found") else "missing")
            lines.append(f"{name}: {state}")
    elif result.command == "check":
        for step in data.get("checks", []):
            counts = step["counts"]
            lines.append(f"{step['command']}: {'OK' if step['ok'] else 'FAILED'} "
                         f"({counts['error']} error(s), {counts['warning']} warning(s))")
    elif result.command in {"release", "release-check"}:
        lines.append(f"release {data.get('tag')} of {data.get('repository')} ({data.get('branch')})")
    return lines


def emit(result: Result, *, as_json: bool = False, github: bool = False, verbose: bool = True,
         steps: list[Result] | None = None) -> int:
    """Print a result the CoreForge way and return its exit code (0 ok, 1 errors).

    With ``github``, the job summary gets one table row per step (``steps``, or the result itself)
    and at most the first twenty problems; every problem is also an annotation.
    """

    if as_json:
        print(result.to_json())
    else:
        for line in summary_lines(result):
            print(line)
        print(render_text(result, verbose=verbose), end="")
    if github:
        import sys

        report(steps or [result], stream=sys.stdout)
    return 0 if result.ok else 1
