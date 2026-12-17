"""Catalog validation: schema plus release invariants."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any

# Canonical payload file name of each downloadable artifact role, in display order.
ASSET_FILES = {
    "pdf": "book.pdf",
    "html": "book-html.zip",
    "docx": "book.docx",
    "epub": "book.epub",
    "markdown": "book.md",
    "source": "book-source.zip",
}

# Optional book-owned extras pair. It stays outside ``assets``: those roles are the fixed
# publication payloads, and a book may publish extras only as this pair.
EXTRAS_ARCHIVE = "book-extras.zip"
EXTRAS_CHECKSUMS = "EXTRAS-SHA256SUMS.txt"

from .validation import (  # noqa: E402 - kept after the constants above
    CheckResult,
    DocumentError,
    Issue,
    load_document,
    schema_issues,
)


def _series_issues(data: dict[str, Any], label: str) -> list[Issue]:
    """A series has one title, and each position is used once (schema 1.3)."""

    issues: list[Issue] = []
    titles: dict[str, str] = {}
    positions: dict[tuple[str, int], str] = {}
    for index, book in enumerate(data["books"]):
        series = book.get("series")
        if series is None:
            continue
        location = f"{label}:books[{index}].series"
        if data["schema_version"] not in ("1.3", "1.4"):
            issues.append(Issue(location, "series require catalog schema_version 1.3 or later"))
        title = titles.setdefault(series["id"], series["title"])
        if title != series["title"]:
            issues.append(Issue(location, f"series {series['id']!r} is titled {title!r} elsewhere"))
        key = (series["id"], series["position"])
        if key in positions:
            issues.append(Issue(location, f"position {series['position']} of {series['id']!r} is also "
                                          f"{positions[key]!r}"))
        positions.setdefault(key, book["slug"])
    return issues


def _case_site_issues(data: dict[str, Any], label: str) -> list[Issue]:
    """Each case site (schema 1.4) accompanies a listed book and names its own release."""

    issues: list[Issue] = []
    sites = data.get("case_sites")
    if sites is None:
        return issues
    if data["schema_version"] != "1.4":
        issues.append(Issue(f"{label}:case_sites", "case sites require catalog schema_version 1.4"))
    books = {book["slug"] for book in data["books"]}
    seen: set[str] = set()
    for index, site in enumerate(sites):
        location = f"{label}:case_sites[{index}]"
        if site["slug"] in seen:
            issues.append(Issue(location, f"duplicate case site {site['slug']!r}"))
        seen.add(site["slug"])
        if site["companion_of"] not in books:
            issues.append(Issue(f"{location}.companion_of", f"{site['companion_of']!r} is not a listed book"))
        release = site["latest_release"]
        if release["tag"] != f"v{release['version']}":
            issues.append(Issue(f"{location}.latest_release", f"tag {release['tag']!r} must be 'v{release['version']}'"))
        if release["url"] != f"{site['repository']}/releases/tag/{release['tag']}":
            issues.append(Issue(f"{location}.latest_release.url", "must be the repository's release of that tag"))
        try:
            date.fromisoformat(release["published_at"])
        except ValueError:
            issues.append(Issue(f"{location}.latest_release.published_at", "published_at must be a real ISO date"))
    slugs = [site["slug"] for site in sites]
    if slugs != sorted(slugs):
        issues.append(Issue(f"{label}:case_sites", "case sites must be sorted by slug for deterministic output"))
    return issues


def validate_catalog(path: Path, schema: dict[str, Any]) -> CheckResult:
    """Validate a catalog document against its schema and release invariants."""

    label = str(path)
    try:
        data = load_document(path)
    except DocumentError as exc:
        return CheckResult(label, (Issue(label, str(exc)),))

    issues = schema_issues(data, schema, label)
    if issues:
        return CheckResult(label, tuple(issues))

    books = data["books"]
    seen_ids: dict[str, int] = {}
    seen_slugs: dict[str, int] = {}
    seen_urls: dict[str, int] = {}

    for index, book in enumerate(books):
        location = f"{label}:books[{index}]"
        try:
            reading = urlsplit(book["reading_url"])
            if reading.query or reading.username is not None or reading.password is not None or reading.port not in (None, 443):
                issues.append(Issue(f"{location}.reading_url", "reading site URLs must use HTTPS/443 without queries or credentials"))
            if not reading.hostname or reading.hostname.lower() in {"github.com", "www.github.com", "gitlab.com", "bitbucket.org"} or reading.hostname.lower().endswith("githubusercontent.com"):
                issues.append(Issue(f"{location}.reading_url", "use a Pages/custom-domain reading site, not a repository, branch, PR or build URL"))
        except ValueError:
            issues.append(Issue(f"{location}.reading_url", "reading URL is malformed"))
        book_id = book["id"]
        slug = book["slug"]

        if book_id in seen_ids:
            issues.append(
                Issue(location, f"duplicate book id {book_id!r}; first used at books[{seen_ids[book_id]}]")
            )
        else:
            seen_ids[book_id] = index

        if slug in seen_slugs:
            issues.append(
                Issue(location, f"duplicate slug {slug!r}; first used at books[{seen_slugs[slug]}]")
            )
        else:
            seen_slugs[slug] = index

        release = book["latest_release"]
        version = release["version"]
        tag = release["tag"]
        if tag != f"v{version}":
            issues.append(Issue(f"{location}.latest_release", f"tag {tag!r} must be 'v{version}'"))

        for field in ("url", "manifest_url", "checksums_url"):
            url = release[field]
            if url in seen_urls:
                issues.append(
                    Issue(
                        f"{location}.latest_release.{field}",
                        f"duplicate release URL; first used at books[{seen_urls[url]}].latest_release",
                    )
                )
            else:
                seen_urls[url] = index

        if not release["url"].rstrip("/").endswith(f"/{tag}"):
            issues.append(
                Issue(
                    f"{location}.latest_release.url",
                    f"release URL must end with the immutable tag /{tag}",
                )
            )
        for field in ("manifest_url", "checksums_url"):
            if f"/{tag}/" not in release[field]:
                issues.append(
                    Issue(
                        f"{location}.latest_release.{field}",
                        f"asset URL must contain the immutable tag segment /{tag}/",
                    )
                )

        assets = release.get("assets")
        if assets is not None:
            if data["schema_version"] == "1.0":
                issues.append(Issue(f"{location}.latest_release.assets", "assets require catalog schema_version 1.1"))
            base = release["manifest_url"].rsplit("/", 1)[0] + "/"
            for role, url in assets.items():
                if url != base + ASSET_FILES[role]:
                    issues.append(
                        Issue(
                            f"{location}.latest_release.assets.{role}",
                            f"asset URL must be the release's own {ASSET_FILES[role]}",
                        )
                    )

        browse = release.get("browse_url")
        if browse is not None and browse != book["reading_url"].rstrip("/") + "/browse/":
            issues.append(
                Issue(
                    f"{location}.latest_release.browse_url",
                    "browse URL must be the book site's own browse/ page",
                )
            )

        extras = release.get("extras")
        if extras is not None:
            base = release["manifest_url"].rsplit("/", 1)[0] + "/"
            for field, name in (
                ("archive", EXTRAS_ARCHIVE),
                ("checksums_url", EXTRAS_CHECKSUMS),
            ):
                if extras[field] != base + name:
                    issues.append(
                        Issue(
                            f"{location}.latest_release.extras.{field}",
                            f"extras URL must be the release's own {name}",
                        )
                    )

        try:
            date.fromisoformat(release["published_at"])
        except ValueError:
            issues.append(
                Issue(
                    f"{location}.latest_release.published_at",
                    "published_at must be a real ISO date (YYYY-MM-DD)",
                )
            )

    issues.extend(_series_issues(data, label))
    issues.extend(_case_site_issues(data, label))

    slugs = [book["slug"] for book in books]
    if slugs != sorted(slugs):
        issues.append(Issue(f"{label}:books", "books must be sorted by slug for deterministic output"))

    return CheckResult(label, tuple(issues))
