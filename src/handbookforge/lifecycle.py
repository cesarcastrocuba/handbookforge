"""Start and retire books: ``new-book`` and ``retire-book`` (HF-DEC-004).

``new-book`` creates a book repository from the template mirror, starts its ``initialize-book``
workflow and registers its cross-book key as a draft in the hub's registry. ``retire-book`` runs in a
hub checkout: it removes a book's catalog entry, keeps its cross-book key resolvable at its last
release, and writes the change record. Both report CoreForge results like the forge commands.
"""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re
import time
from typing import Any, Callable
import urllib.error

from coreforge.result import Result, Severity

from .crossbook import KEY
from .forge import PRODUCT, GitHub

TEMPLATE_REPO = "cesarcastrocuba/handbooks-template"
CATEGORIES = ("architecture", "authoring", "cloud", "data", "engineering", "governance", "publishing", "security")
IDENTIFIER = re.compile(r"[a-z][a-z0-9-]{1,63}")
REGISTRY = "catalog/xref-books.yaml"
CATALOG = "catalog/catalog.json"
CHANGES = "sdd/changes"
SUMMARY_MAX = 280
SUMMARY_META = 160


def book_identifier(title: str) -> str:
    """The catalog slug and book id from the title, in natural word order."""

    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def repository_name(identifier: str) -> str:
    """``handbook-<topic>`` (``HUB-DEC-043``): the id without a trailing ``-handbook``."""

    topic = identifier.removesuffix("-handbook").removeprefix("handbook-")
    return f"handbook-{topic}"


def registry_keys(text: str) -> dict[str, str]:
    """``{key: block}`` of a registry file, read textually so comments survive edits."""

    blocks: dict[str, str] = {}
    for match in re.finditer(rf"^  ({KEY}):\n((?:    .*\n)*)", text, flags=re.MULTILINE):
        blocks[match.group(1)] = match.group(0)
    return blocks


def draft_block(key: str, repository: str, ref: str, reading_url: str, extra: dict[str, str] | None = None) -> str:
    lines = [f"  {key}:", f"    repository: {repository}", f"    ref: {ref}", f"    reading_url: {reading_url}"]
    lines += [f"    {name}: {value}" for name, value in (extra or {}).items()]
    return "\n".join(lines) + "\n"


def add_registry_entry(text: str, key: str, block: str) -> str:
    if key in registry_keys(text):
        raise ValueError(f"key {key} is already registered")
    return text.rstrip("\n") + "\n" + block


# --- new-book ------------------------------------------------------------------------------


def new_book(
    *,
    title: str,
    author: str,
    summary: str,
    category: str,
    key: str,
    owner: str = "cesarcastrocuba",
    repo: str | None = None,
    private: bool = False,
    create: bool = False,
    hub: Path | None = None,
    github: GitHub | None = None,
    sleep: Callable[[float], None] = time.sleep,
    attempts: int = 20,
) -> Result:
    result = Result(command="new-book", product=PRODUCT)
    identifier = book_identifier(title)
    name = repo or repository_name(identifier)
    repository = f"https://github.com/{owner}/{name}"
    reading_url = f"https://{owner.lower()}.github.io/{name}/"
    block = draft_block(key, repository, "main", reading_url)
    result.data.update({"id": identifier, "repository": repository, "reading_url": reading_url, "key": key,
                        "registry_entry": block})
    if not IDENTIFIER.fullmatch(identifier):
        result.add("id-invalid", f"{identifier!r} from the title is not a valid book identifier")
    if not re.fullmatch(KEY, key):
        result.add("key-invalid", f"{key!r} is not 1-8 capital letters or digits starting with a letter")
    if category not in CATEGORIES:
        result.add("category-invalid", f"{category!r} is not one of {', '.join(CATEGORIES)}")
    if not summary.strip() or len(summary) > SUMMARY_MAX:
        result.add("summary-invalid", f"the summary needs 1-{SUMMARY_MAX} characters, it has {len(summary)}")
    elif len(summary) > SUMMARY_META:
        result.add("summary-long", f"{len(summary)} characters; the library home shows at most {SUMMARY_META}",
                   Severity.WARNING)
    if not author.strip():
        result.add("author-missing", "an author or copyright holder is required")
    registry_path = hub / REGISTRY if hub else None
    if registry_path is not None:
        if not registry_path.is_file():
            result.add("hub-invalid", f"{registry_path} not found; pass a handbooks-hub checkout")
        else:
            text = registry_path.read_text(encoding="utf-8")
            if key in registry_keys(text):
                result.add("key-taken", f"key {key} is already registered; keys are never reused", file=REGISTRY)
            catalog = hub / CATALOG
            if catalog.is_file():
                slugs = {b.get("slug") for b in json.loads(catalog.read_text(encoding="utf-8")).get("books", [])}
                if identifier in slugs:
                    result.add("slug-taken", f"{identifier} is already in the catalog", file=CATALOG)
    if not result.ok:
        return result
    steps = [
        f"create {owner}/{name} from {TEMPLATE_REPO} ({'private' if private else 'public'})",
        f"run initialize-book there (title, id {identifier}, author, summary, category {category})",
        f"add {key} to the hub's {REGISTRY} as a draft (repository, ref main, reading site)",
        "turn on GitHub Pages (GitHub Actions) and run CoreForge's repo-settings.sh for the new repository",
    ]
    result.data["steps"] = steps
    if not create:
        result.add("dry-run", "checks passed; add --create to: " + "; ".join(steps[:2]), Severity.INFO)
    else:
        github = github or GitHub()
        try:
            github.request("POST", f"/repos/{TEMPLATE_REPO}/generate", {
                "owner": owner, "name": name, "description": summary[:SUMMARY_META], "private": private,
            })
        except (RuntimeError, urllib.error.URLError) as exc:
            result.add("create-failed", f"cannot create {owner}/{name}: {exc}")
            return result
        result.add("created", f"{repository} created from {TEMPLATE_REPO}", Severity.INFO)
        inputs = {"title": title, "id": identifier, "author": author, "summary": summary, "category": category}
        for attempt in range(attempts):
            try:
                github.dispatch(f"{owner}/{name}", "initialize-book.yml", "main", inputs)
                break
            except (RuntimeError, urllib.error.URLError) as exc:
                if attempt == attempts - 1:
                    result.add("initialize-failed", f"cannot start initialize-book (the new repository may "
                               f"still be copying): {exc}; run it from the Actions tab")
                    return result
                sleep(3.0)
        result.add("initialize-dispatched", "initialize-book started; it opens the book's first commit",
                   Severity.INFO)
    if registry_path is not None and create:
        registry_path.write_text(add_registry_entry(registry_path.read_text(encoding="utf-8"), key, block),
                                 encoding="utf-8")
        result.artifacts.append(REGISTRY)
        result.add("registered", f"{key} added to {REGISTRY} as a draft; open a hub pull request", Severity.INFO)
    else:
        result.add("register", f"add this to the hub's {REGISTRY}:\n{block}", Severity.INFO)
    for step in steps[3:]:
        result.add("next", step, Severity.INFO)
    return result


# --- retire-book ---------------------------------------------------------------------------


def _next_change(hub: Path) -> int:
    numbers = [int(m.group(1)) for p in (hub / CHANGES).glob("*") if (m := re.match(r"(\d{4})-", p.name))]
    return max(numbers, default=0) + 1


def retire_book(hub: Path, slug: str, *, reason: str, write: bool = True, today: date | None = None) -> Result:
    """Remove ``slug`` from the catalog, keep its key resolvable and write the change record."""

    result = Result(command="retire-book", product=PRODUCT)
    catalog_path = hub / CATALOG
    if not catalog_path.is_file():
        result.add("hub-invalid", f"{CATALOG} not found; run this in a handbooks-hub checkout")
        return result
    if not reason.strip():
        result.add("reason-missing", "a withdrawal needs a reason; it is recorded in the change record")
    document = json.loads(catalog_path.read_text(encoding="utf-8"))
    books = document.get("books", [])
    entry = next((book for book in books if book.get("slug") == slug), None)
    if entry is None:
        result.add("slug-unknown", f"{slug} is not in the catalog", file=CATALOG)
        return result
    if not result.ok:
        return result
    release: dict[str, Any] = entry.get("latest_release") or {}
    repository = str(release.get("url", "")).split("/releases/", 1)[0]
    result.data.update({"slug": slug, "last_release": release.get("tag"), "repository": repository})
    document["books"] = [book for book in books if book.get("slug") != slug]
    new_catalog = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    registry_path = hub / REGISTRY
    new_registry = None
    if registry_path.is_file():
        text = registry_path.read_text(encoding="utf-8")
        for key, block in registry_keys(text).items():
            if re.search(rf"^    slug: {re.escape(slug)}\s*$", block, flags=re.MULTILINE):
                source = (release.get("assets") or {}).get("source")
                kept = draft_block(key, repository, str(release.get("tag")), str(entry.get("reading_url")),
                                   {"source": str(source), "retired": f'"{(today or date.today()).isoformat()}"'})
                new_registry = text.replace(block, kept)
                result.data["key"] = key
                result.add("key-kept", f"{key} now points at {release.get('tag')} so books that cite it keep "
                           "resolving; keys are never reused", Severity.INFO, file=REGISTRY)
    number = _next_change(hub)
    record_dir = hub / CHANGES / f"{number:04d}-retire-{slug}"
    record = (
        f"# Change {number:04d} — {entry.get('title', slug)} leaves the catalog\n\n"
        "Status: **Proposed** (needs the Owner's approval). Implementer: see the pull request. Reviewer: see\n"
        "the pull request.\n\n"
        "## What changes\n\n"
        f"- `{CATALOG}`: the `{slug}` entry is removed.\n"
        + (f"- `{REGISTRY}`: key `{result.data['key']}` stays and points at `{release.get('tag')}`, so books that\n"
           "  cite it keep resolving.\n" if new_registry else "")
        + "\n## Why\n\n"
        f"{reason.strip()}\n\n"
        "## Effect on readers\n\n"
        f"The library no longer lists the book. Its reading site and every published release (latest\n"
        f"`{release.get('tag')}`) stay available unless the Owner withdraws them too: a defective or infringing\n"
        "release is removed from the catalog first, then its files (the tag stays as a record).\n\n"
        "## Evidence\n\nIn the pull request: the commands run and the CI results.\n"
    )
    result.data["change"] = f"{CHANGES}/{record_dir.name}/record.md"
    if write:
        catalog_path.write_text(new_catalog, encoding="utf-8")
        if new_registry is not None:
            registry_path.write_text(new_registry, encoding="utf-8")
        record_dir.mkdir(parents=True, exist_ok=False)
        (record_dir / "record.md").write_text(record, encoding="utf-8")
        result.artifacts.extend([CATALOG, *([REGISTRY] if new_registry else []), result.data["change"]])
        result.add("retired", f"{slug} removed from the catalog; record {result.data['change']}. Update STATUS "
                   "and CHANGELOG, then open a hub pull request", Severity.INFO)
    else:
        result.add("would-retire", f"would remove {slug} and write {result.data['change']}", Severity.INFO)
    return result
