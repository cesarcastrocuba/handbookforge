"""The HandbookForge documentation site on the common template of the forge sites.

The pages come from four places:

* the guides and contracts under ``docs/``, placed in the site's sections by :data:`MOVED`;
* ``docs/setup.md``, cut by its ``##`` headings into Install, a contributor guide and
  Troubleshooting;
* the portal guides packaged in ``render_data/portal/`` (how it works, create a handbook, agents,
  publishing, contributing, under the hood, questions and answers), until the hub's portal moves too;
* the package and the data at build time: the commands from the CLI's parser, the standard profile
  from ``profiles/standard/profile.yaml``, the Python API from the docstrings, the books from the
  library's catalog; Project comes from ``coreforge.projectsite``.

``python -m docsite fetch-project`` gathers the Project facts and the catalog, ``build`` writes the
Quarto project into ``_docsite``, ``check`` checks its links, ``quarto render _docsite`` renders it
and the post-render step (``chrome.py``) adds the chrome.
"""

from __future__ import annotations

import ast
import json
import posixpath
import re
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any

import yaml
from coreforge import projectsite as ps
from coreforge import quartosite as qs
from coreforge import sitebuild as sb
from coreforge.site import Link as LlmsLink
from coreforge.site import llms_txt, robots_txt
from coreforge.sitebuild import demote, header, page_description, slug

REPO = Path(__file__).resolve().parents[1]
DOCS = REPO / "docs"
OUT = REPO / "_docsite"
SITE_URL = "https://cesarcastrocuba.github.io/handbookforge/"
LIBRARY_URL = "https://cesarcastrocuba.github.io/handbooks-hub/"
DESIGNFORGE_LOOK = "https://cesarcastrocuba.github.io/designforge/look/index.html"
OWNER_REPO = "cesarcastrocuba/handbookforge"
REPOSITORY = f"https://github.com/{OWNER_REPO}"
RAW = f"https://raw.githubusercontent.com/{OWNER_REPO}/main/"
CATALOG_URL = "https://raw.githubusercontent.com/cesarcastrocuba/handbooks-hub/main/catalog/catalog.json"
CATALOG = "catalog.json"
SAMPLE_URL = "https://cesarcastrocuba.github.io/handbook-sample-01/"
SAMPLE_SOURCE = "https://github.com/cesarcastrocuba/handbook-sample-01"
TEMPLATE_SOURCE = "https://github.com/cesarcastrocuba/handbooks-template"
THEME = "_theme"
LAYER = "handbookforge.css"
SOCIAL = "og-image.png"
DESCRIPTION = (
    "HandbookForge: the toolkit, profile and template that build verified technical handbooks. "
    "Markdown and Quarto in, a checked reading site, PDF, Word and Markdown edition out."
)
SETUP = "docs/setup.md"
OVERVIEW = "get-started/index.md"
PORTAL = REPO / "src" / "handbookforge" / "render_data" / "portal"
PROFILE = REPO / "profiles" / "standard" / "profile.yaml"

PROJECT = ps.Project(
    repo="handbookforge",
    title="HandbookForge",
    root=REPO,
    package="handbookforge",
    stack_page="../get-started/what-is-handbookforge.md#tech-stack",
)

ROOT_PAGES = {"README.md": OVERVIEW, "CONTRIBUTING.md": "contributing.md"}
GENERATED = {
    "docs/decisions.md": "project/decisions.qmd",
    "STATUS.md": "project/status.qmd",
    "CHANGELOG.md": "project/changelog.qmd",
    "SECURITY.md": "project/security.qmd",
    SETUP: "get-started/install.qmd",
}
GUIDE_DOCS = (
    "author-guide",
    "publication-build",
    "book-upgrade",
    "cross-book-references",
    "book-context",
    "book-diagrams",
    "book-catalogs",
    "book-study",
    "book-media",
    "releasing",
    "clean-clone",
    "artifact-inspection",
)
CONTRACT_DOCS = (
    "editorial-contract",
    "publication-contract",
    "publication-integrity",
    "reference-validation",
    "adapter-contract",
    "profile-distribution",
    "template-distribution",
    "shared-rendering",
    "design",
)
MOVED = {
    **{f"{name}.md": f"guides/{name}.md" for name in GUIDE_DOCS},
    **{f"{name}.md": f"contracts/{name}.md" for name in CONTRACT_DOCS},
    "forge-commands.md": "reference/forge-commands.md",
    "toolkit.md": "reference/toolkit.md",
}

Page = tuple[str, str, str]


# --------------------------------------------------------------------------- the setup guide, cut


def headings(source: str) -> list[tuple[str, str]]:
    """The ``##`` headings of ``source`` with their text up to the next one; the text before the
    first is ``("", intro)``."""
    text = (REPO / source).read_text(encoding="utf-8")
    found: list[tuple[str, list[str]]] = [("", [])]
    fence = ""
    for line in text.splitlines(keepends=True)[1:]:
        match = re.match(r"\s*(`{3,}|~{3,})", line)
        if match:
            fence = "" if fence and line.strip() == fence else (fence or match.group(1))
        heading = None if fence else re.match(r"## (.+)", line)
        if heading:
            found.append((heading.group(1).strip(), []))
            continue
        found[-1][1].append(line)
    return [(title, "".join(body)) for title, body in found]


def section(source: str, heading: str) -> str:
    for title, body in headings(source):
        if title == heading:
            return body
    raise KeyError(f"{source}: no heading {heading!r}")


@dataclass(frozen=True)
class Cut:
    """A page cut from the setup guide: its site path, title and the headings it holds; ``intro``
    adds the text before the guide's first heading."""

    path: str
    title: str
    parts: tuple[str, ...]
    intro: bool = False


CUTS = (
    Cut(
        "get-started/install.qmd",
        "Install",
        (
            "1. Who needs what",
            "2. Tested platforms and prerequisites",
            "3. Prerequisites on Debian/Ubuntu",
            "7. Independent book authors and the pinned toolkit",
            "9. Where to go next",
        ),
        intro=True,
    ),
    Cut(
        "guides/develop-handbookforge.qmd",
        "Develop HandbookForge",
        (
            "4. HandbookForge contributor or maintainer quickstart",
            "5. No-make path",
            "8. Portal and design preview",
        ),
    ),
    Cut("get-started/troubleshooting.qmd", "Troubleshooting", ("6. Troubleshooting",)),
)
PLACES = {slug(heading): cut.path for cut in CUTS for heading in cut.parts}


def target(path: str, anchor: str) -> tuple[str | None, str] | None:
    """A link to the setup guide goes to the page cut from that heading."""
    if path == SETUP:
        return (PLACES.get(anchor, "get-started/install.qmd"), "")
    return None


def special(relative: str) -> str | None:
    return MOVED.get(relative)


# --------------------------------------------------------------------------- the portal guides


@dataclass(frozen=True)
class Guide:
    """A guide packaged for the portal: its resource name and its page on this site."""

    name: str
    path: str


GUIDES_FROM_PORTAL = (
    Guide("how-it-works", "get-started/how-it-works.qmd"),
    Guide("create", "get-started/quickstart.qmd"),
    Guide("stack", "get-started/under-the-hood.qmd"),
    Guide("faq", "get-started/faq.qmd"),
    Guide("agents", "guides/agents.qmd"),
    Guide("publishing", "guides/publishing.qmd"),
    Guide("contribute", "guides/contribute.qmd"),
)
PORTAL_PLACES = {guide.name: guide.path for guide in GUIDES_FROM_PORTAL} | {
    "examples": "examples/index.qmd",
    "design": "contracts/design.md",
}


def portal_guide(guide: Guide) -> str:
    """A portal guide as a page of this site: its own title and description, its links to the other
    guides pointed at their new pages and ``{{library}}`` at the library."""
    from handbookforge.portal_markup import resource

    raw = resource(f"{guide.name}.qmd")
    match = re.match(r"---\n(.*?)\n---\n", raw, flags=re.DOTALL)
    meta = yaml.safe_load(match.group(1)) if match else {}
    body = raw[match.end() :] if match else raw
    here = posixpath.dirname(guide.path)

    def local(found: re.Match[str]) -> str:
        page = PORTAL_PLACES.get(found.group(2))
        if page is None:
            return found.group(0)
        new = posixpath.relpath(page, here).rsplit(".", 1)[0] + ".html"
        return f'{found.group(1)}"{new}{found.group(3) or ""}"'

    body = re.sub(r'(href=)"([a-z-]+)\.html(#[^"]*)?"', local, body)
    body = body.replace("{{library}}", LIBRARY_URL)
    title = str(meta.get("title", guide.name))
    description = str(meta.get("description", ""))
    return header(title, description) + body.strip() + "\n"


# --------------------------------------------------------------------------- page lists

GET_STARTED: list[tuple[str, list[Page]]] = [
    ("", [(OVERVIEW, "Overview", "signpost")]),
    (
        "First steps",
        [
            (
                "get-started/what-is-handbookforge.md",
                "What is HandbookForge",
                "info-circle",
            ),
            ("get-started/install.qmd", "Install", "download"),
            ("get-started/quickstart.qmd", "Create your handbook", "lightning"),
        ],
    ),
    (
        "How it works",
        [
            ("get-started/how-it-works.qmd", "How the platform works", "diagram-3"),
            ("get-started/under-the-hood.qmd", "Under the hood", "gear"),
        ],
    ),
    (
        "Help",
        [
            ("get-started/faq.qmd", "Questions and answers", "question-circle"),
            ("get-started/troubleshooting.qmd", "Troubleshooting", "wrench"),
        ],
    ),
]
GUIDES: list[tuple[str, list[Page]]] = [
    (
        "Write a handbook",
        [
            ("guides/author-guide.md", "Author guide", "pencil-square"),
            ("guides/agents.qmd", "Work with AI agents", "robot"),
            ("guides/book-context.md", "Book card and chapter summaries", "card-text"),
            ("guides/cross-book-references.md", "Cross-book references", "link-45deg"),
            ("guides/book-diagrams.md", "Book diagrams", "diagram-2"),
            ("guides/book-study.md", "Study data", "mortarboard"),
            ("guides/book-media.md", "Videos and audio", "play-circle"),
        ],
    ),
    (
        "Build and publish",
        [
            ("guides/publication-build.md", "Local publication build", "hammer"),
            ("guides/artifact-inspection.md", "Inspect the formats", "search"),
            ("guides/publishing.qmd", "Publishing and withdrawal", "cloud-upload"),
            ("guides/book-catalogs.md", "Book catalogs", "collection"),
            ("guides/book-upgrade.md", "Upgrade a book", "arrow-up-circle"),
        ],
    ),
    (
        "Contribute",
        [
            ("guides/contribute.qmd", "Contribute to a handbook", "people"),
            (
                "guides/develop-handbookforge.qmd",
                "Develop HandbookForge",
                "code-square",
            ),
            ("guides/clean-clone.md", "Clean-clone matrix", "pc-display"),
            ("guides/releasing.md", "Release HandbookForge", "tag"),
        ],
    ),
]
CONTRACTS: list[Page] = [
    ("contracts/editorial-contract.md", "Editorial contract", "journal-check"),
    ("contracts/publication-contract.md", "Publication contract", "file-earmark-check"),
    ("contracts/publication-integrity.md", "Publication integrity", "shield-check"),
    ("contracts/reference-validation.md", "Reference validation", "patch-check"),
    ("contracts/adapter-contract.md", "Agent adapters", "plug"),
    ("contracts/profile-distribution.md", "Profile distribution", "box-seam"),
    ("contracts/template-distribution.md", "Template distribution", "files"),
    ("contracts/shared-rendering.md", "Shared rendering", "brush"),
    ("contracts/design.md", "Design contract", "palette"),
]
EXAMPLES: list[Page] = [("examples/index.qmd", "Published handbooks", "book")]
REFERENCE: list[Page] = [
    ("reference/commands.qmd", "Commands", "terminal"),
    ("reference/forge-commands.md", "Forge commands", "terminal-split"),
    ("reference/toolkit.md", "The toolkit", "tools"),
    ("reference/profile.qmd", "The standard profile", "list-check"),
    ("reference/python-api.qmd", "Python API", "code-slash"),
    (ps.DEPENDENCIES, "Dependencies and versions", "diagram-3"),
    ("glossary.md", "Glossary", "alphabet"),
]
GENERATED_PAGES = frozenset(
    {
        *(c.path for c in CUTS),
        *(g.path for g in GUIDES_FROM_PORTAL),
        "examples/index.qmd",
        "reference/commands.qmd",
        "reference/profile.qmd",
        "reference/python-api.qmd",
        ps.DEPENDENCIES,
        *(
            f"project/{name}.qmd"
            for name in (
                "status",
                "roadmap",
                "releases",
                "changelog",
                "decisions",
                "security",
                "licences",
            )
        ),
    }
)

SITE = sb.Docs(
    root=REPO,
    repository=REPOSITORY,
    root_pages=ROOT_PAGES,
    generated=GENERATED,
    generated_pages=GENERATED_PAGES,
    special=special,
)


def rewrite(text: str, source: str, here: str) -> str:
    return SITE.rewrite(text, source, here, target)


# --------------------------------------------------------------------------- page parts


def docs_page(title: str, body: str, source: str, *, raw: str) -> str:
    """A docs page: the header, the metadata line, the body, the tools."""
    from designforge.quartosite import last_changed, page_meta, page_tools

    meta = page_meta(RAW + source, raw, last_changed(REPO, source))
    tools = page_tools(REPOSITORY, source, title)
    return (
        header(title, page_description(body))
        + sb.html_block(meta)
        + "\n"
        + body.strip()
        + "\n\n"
        + sb.html_block(tools)
    )


def generated_page(title: str, description: str, body: str, source: str = "") -> str:
    """A page drawn from the package or its data: the header, where it comes from, the body."""
    where = (
        f'<p class="site-generated-note">Read from <a href="{REPOSITORY}/blob/main/{source}">'
        f"<code>{escape(source)}</code></a> when the site is built.</p>"
        if source
        else ""
    )
    return (
        header(title, description)
        + (sb.html_block(where) + "\n" if where else "")
        + body.strip()
        + "\n"
    )


def cut_page(cut: Cut) -> str:
    chunks = []
    if cut.intro:
        chunks.append(headings(SETUP)[0][1])
    for heading in cut.parts:
        body = section(SETUP, heading)
        if len(cut.parts) == 1:
            chunks.append(demote(body))
        else:
            chunks.append(
                f"## {re.sub(r'^\d+\. ', '', heading)} {{#{slug(heading)}}}\n{body}"
            )
    raw = "".join(chunks)
    body = rewrite(raw, SETUP, cut.path)

    def local(match: re.Match[str]) -> str:
        # A link to another heading of the guide goes to the page that now holds it.
        page = PLACES.get(match.group(2))
        if page is None or page == cut.path:
            return match.group(0)
        return f"[{match.group(1)}]({posixpath.relpath(page, posixpath.dirname(cut.path))}#{match.group(2)})"

    body = re.sub(r"\[([^\]]+)\]\(#([^)]+)\)", local, body)
    return docs_page(cut.title, body, SETUP, raw=raw)


# --------------------------------------------------------------------------- generated pages


def _cell(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        value = ", ".join(str(v) for v in value)
    elif isinstance(value, dict):
        value = "; ".join(f"{k}: {v}" for k, v in value.items())
    return " ".join(str(value).split()).replace("|", "\\|")


def _table(rows: list[dict[str, Any]]) -> str:
    keys: list[str] = []
    for row in rows:
        keys += [k for k in row if k not in keys]
    lines = [
        "| " + " | ".join(keys) + " |",
        "| " + " | ".join("---" for _ in keys) + " |",
    ]
    lines += [
        "| " + " | ".join(_cell(row.get(k, "")) for k in keys) + " |" for row in rows
    ]
    return "\n".join(lines) + "\n"


def _profile_part(name: str, value: Any, level: int, anchor: str = "") -> str:
    """One part of the profile: a table of its rules, then its nested parts one level down."""
    title = name.replace("_", " ").capitalize()
    anchor = anchor or slug(name)
    mark = "#" * level
    heading = f"\n{mark} {title} {{#{anchor}}}\n\n"
    if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
        return heading + _table(value)
    if not isinstance(value, dict):
        return heading + f"{_cell(value)}\n"

    def nested(item: Any) -> bool:
        return isinstance(item, dict) or (
            isinstance(item, list) and bool(item) and isinstance(item[0], dict)
        )

    scalars = {k: v for k, v in value.items() if not nested(v)}
    text = heading
    if scalars:
        text += "| Rule | Value |\n| --- | --- |\n" + "".join(
            f"| `{k}` | {_cell(v)} |\n" for k, v in scalars.items()
        )
    for key, sub in value.items():
        if nested(sub):
            text += _profile_part(key, sub, min(level + 1, 4), f"{anchor}-{slug(key)}")
    return text


def profile_page() -> str:
    data = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    intro = (
        f"The standard profile, version `{data['version']}` ({data['status']}), is the default "
        "editorial profile of a new book: the elements every chapter, section and unit must carry, "
        "what figures and tables need, how cross-references are written and what the validator "
        "checks. A book names its profile and version in `book.yaml`; "
        "[profile distribution](../contracts/profile-distribution.md) explains how versions are "
        "installed.\n\n" + " ".join(str(data.get("description", "")).split()) + "\n"
    )
    skip = {
        "schema_version",
        "id",
        "version",
        "status",
        "title",
        "description",
        "provenance",
    }
    parts = [intro] + [_profile_part(k, v, 2) for k, v in data.items() if k not in skip]
    return generated_page(
        "The standard profile",
        f"Every rule of the standard handbook profile {data['version']}, read from its YAML.",
        "".join(parts),
        "profiles/standard/profile.yaml",
    )


def commands_page() -> str:
    from handbookforge import cli

    intro = (
        "Every command of `handbookforge` and its options, read from the command's own parser. A "
        "book installs one pinned release; the [forge commands](forge-commands.md) and "
        "[the toolkit](toolkit.md) pages explain how they are used together.\n"
    )
    return sb.commands_page(cli.build_parser(), "handbookforge", intro)


def _first_line(node: ast.AST) -> str:
    doc = (
        ast.get_docstring(node)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
        else None
    )
    return " ".join((doc or "").strip().split("\n\n")[0].split())


def _signature(node: ast.FunctionDef) -> str:
    args = [a.arg for a in node.args.posonlyargs + node.args.args]
    if node.args.vararg:
        args.append("*" + node.args.vararg.arg)
    elif node.args.kwonlyargs:
        args.append("*")
    args += [a.arg for a in node.args.kwonlyargs]
    if node.args.kwarg:
        args.append("**" + node.args.kwarg.arg)
    return f"{node.name}({', '.join(args)})"


def python_api_page() -> str:
    intro = (
        "Every module of the package and its public classes and functions, with the first paragraph of "
        "each docstring, read from the source of this release. The command line is the supported "
        "interface; these are for contributors.\n"
    )
    parts = [intro]
    for source in sorted((REPO / "src" / "handbookforge").glob("*.py")):
        if source.name == "__main__.py":
            continue
        name = source.stem
        tree = ast.parse(source.read_text(encoding="utf-8"))
        module = "handbookforge" if name == "__init__" else f"handbookforge.{name}"
        parts.append(f"\n## `{module}` {{#{slug(module)}}}\n\n{_first_line(tree)}\n")
        rows = []
        for node in tree.body:
            if isinstance(
                node, (ast.FunctionDef, ast.ClassDef)
            ) and not node.name.startswith("_"):
                shown = (
                    _signature(node)
                    if isinstance(node, ast.FunctionDef)
                    else f"class {node.name}"
                )
                rows.append(f"| `{shown}` | {_cell(_first_line(node))} |")
        if rows:
            parts.append(
                "| Name | What it does |\n| --- | --- |\n" + "\n".join(rows) + "\n"
            )
    return generated_page(
        "Python API",
        "The modules and functions of the package, from their docstrings.",
        "".join(parts),
        "src/handbookforge/",
    )


# --------------------------------------------------------------------------- examples


def load_catalog(out: Path) -> list[dict[str, Any]]:
    """The books of the library's catalog, as ``fetch-project`` saved it; none without it."""
    path = Path(out) / CATALOG
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    books = data.get("books", []) if isinstance(data, dict) else data
    return [
        book
        for book in books
        if book.get("status", "published") == "published"
        and book.get("reading_url") != SAMPLE_URL
    ]


def book_card(book: dict[str, Any], hue: int = 0) -> str:
    from designforge.quartosite import cover_hue, shelf_card

    series = book.get("series") or {}
    release = book.get("latest_release") or {}
    position = series.get("position")
    kicker = f"Book {position}" if position else "Handbook"
    links = [("Read", book["reading_url"])]
    if release.get("url"):
        links.append((f"Release {release.get('version', '')}".strip(), release["url"]))
    links.append(("In the library", LIBRARY_URL + "#library"))
    chips = [
        series.get("title", ""),
        *[c.title() for c in book.get("categories", [])[:1]],
    ]
    return shelf_card(
        href=book["reading_url"],
        kicker=kicker,
        title=book["title"].replace(" Handbook", ""),
        heading=book["title"],
        chips=chips,
        text_line=book.get("summary", ""),
        links=links,
        colour=cover_hue(hue),
    )


def examples_page(books: list[dict[str, Any]]) -> str:
    from designforge.quartosite import cover_hue, shelf, shelf_card

    groups: dict[str, tuple[str, list[dict[str, Any]]]] = {}
    for book in books:
        info = book.get("series") or {}
        groups.setdefault(
            str(info.get("id", "")), (str(info.get("title", "Other handbooks")), [])
        )[1].append(book)
    intro = (
        "Every handbook below is an independent repository built with HandbookForge: it pins one "
        "release, follows the standard profile and publishes its own reading site and downloads. "
        f"The [library]({LIBRARY_URL}) lists every approved release with its formats.\n"
    )
    parts = [intro]
    sample = shelf_card(
        href=SAMPLE_URL,
        kicker="Sample",
        title="Authoring and Publishing",
        heading="Handbook Authoring and Publishing",
        chips=["Sample handbook", "Template"],
        text_line="The platform's own manual and working example: built from the template, it exercises "
        "every feature and documents how a handbook is written, reviewed and released.",
        links=[
            ("Read", SAMPLE_URL),
            ("Source", SAMPLE_SOURCE),
            ("The template", TEMPLATE_SOURCE),
        ],
        colour=cover_hue(5),
    )
    parts.append("\n## The sample handbook {#the-sample-handbook}\n")
    parts.append(sb.html_block(shelf([sample])))
    if not books:
        parts.append(
            "\nThe catalog could not be read when this page was built; the [library]("
            + LIBRARY_URL
            + ") lists the books.\n"
        )
    for hue, key in enumerate(sorted(groups, key=lambda k: (k == "", groups[k][0]))):
        title, members = groups[key]
        members.sort(
            key=lambda b: ((b.get("series") or {}).get("position", 99), b["title"])
        )
        parts.append(f"\n## {title} {{#{slug(title)}}}\n")
        parts.append(sb.html_block(shelf(book_card(b, hue) for b in members)))
    return generated_page(
        "Published handbooks",
        "The handbooks built with HandbookForge, read from the library's catalog.",
        "".join(parts),
    )


# --------------------------------------------------------------------------- home


def home_page(books: list[dict[str, Any]]) -> str:
    from designforge.quartosite import (
        Cover,
        Door,
        cover_hue,
        doors,
        feature_cards,
        front_matter,
        site_hero,
    )

    from handbookforge import __version__, cli

    parser = cli.build_parser()
    commands = sum(
        len(a.choices)
        for a in parser._subparsers._actions
        if getattr(a, "choices", None)
    )  # type: ignore[union-attr]
    profile = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    covers = [
        Cover(
            str((b.get("series") or {}).get("title", "Handbook")).split()[0],
            b["title"].replace(" Handbook", "").split(" and ")[0],
            f"v{(b.get('latest_release') or {}).get('version', '')}",
            cover_hue(i),
        )
        for i, b in enumerate(books[:3])
    ] or [Cover("Handbook", "Your book", "v1.0.0", cover_hue(0))]
    top = site_hero(
        pill=f"toolkit {__version__} · profile {profile['version']} · {len(books)} handbooks",
        title="Verified handbooks",
        accent="from Markdown.",
        lede="Write chapters in your own repository. One pinned toolkit checks them on every push, "
        "builds every edition from the same commit and verifies each published file.",
        actions=[
            ("Create your handbook", "get-started/quickstart.html"),
            ("How it works", "get-started/how-it-works.html"),
        ],
        facts=[
            (str(commands), "commands"),
            ("5", "editions per release"),
            ("SHA-256", "every file verified"),
        ],
        covers=covers,
    )
    routes = doors(
        [
            Door(
                "get-started/quickstart.html",
                "Authors",
                "Create your handbook",
                "Template, write, release, request a listing.",
                "Quickstart",
                "pencil",
            ),
            Door(
                "examples/index.html",
                "Readers",
                "Read a handbook",
                "The books built with HandbookForge.",
                "Examples",
                "chapter",
            ),
            Door(
                "guides/develop-handbookforge.html",
                "Contributors",
                "Improve the toolkit",
                "Checks, tests and releases.",
                "The guide",
                "people",
            ),
        ]
    )
    band = feature_cards(
        "Verified",
        "What every handbook gets",
        [
            (
                "chapter",
                "One manuscript, five editions",
                "Reading site, PDF, Word, Markdown and sources from one commit.",
            ),
            (
                "check",
                "Checked on every push",
                "Structure, references, profile and catalog, before a release.",
            ),
            (
                "shield",
                "Verified releases",
                "A manifest and SHA-256 checksums for every published file.",
            ),
            (
                "door",
                "Free and open",
                "Your repository, your licence, your release; the library lists it.",
            ),
        ],
    )
    return "\n".join(
        [
            front_matter(
                "HandbookForge", DESCRIPTION, body_classes="portal-home site-portal"
            ),
            sb.html_block(top + routes),
            sb.html_block(band),
        ]
    )


# --------------------------------------------------------------------------- sections and config


def _have(path: str) -> bool:
    return (
        path.endswith(".qmd")
        or (DOCS / path).is_file()
        or path in ROOT_PAGES.values()
        or path in MOVED.values()
    )


def _links(pages: Sequence[Page]) -> tuple[qs.Link, ...]:
    return tuple(qs.Link(path, text, icon) for path, text, icon in pages if _have(path))


def sections() -> list[qs.Section]:
    get_started = qs.Section(
        "Get started",
        "rocket-takeoff",
        tuple(qs.Group(title, _links(pages)) for title, pages in GET_STARTED),
    )
    guides = qs.Section(
        "Guides",
        "book",
        tuple(qs.Group(title, _links(pages)) for title, pages in GUIDES),
    )
    contracts = qs.Section(
        "Contracts", "file-earmark-ruled", (qs.Group("", _links(CONTRACTS)),)
    )
    examples = qs.Section("Examples", "collection", (qs.Group("", _links(EXAMPLES)),))
    reference = qs.Section(
        "Reference", "journal-code", (qs.Group("", _links(REFERENCE)),)
    )
    project = qs.project_section(lambda p: p if _have(p) else None)
    return [get_started, guides, contracts, examples, reference, project]


def footer() -> str:
    from designforge.sitechrome import family_footer

    from handbookforge import __version__

    fonts = (
        '<a href="https://github.com/rsms/inter/blob/master/LICENSE.txt">Inter OFL</a>, '
        '<a href="https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt">JetBrains Mono OFL</a>'
    )
    links = [
        f"HandbookForge {escape(__version__)}",
        "Content: CC BY-SA 4.0",
        "Code: MIT",
        f"Fonts: {fonts}",
        f'<a href="{LIBRARY_URL}">Library</a>',
        f'<a href="{REPOSITORY}">Source</a>',
        f'<a href="{REPOSITORY}/issues">Report an issue</a>',
    ]
    return (
        '<strong class="footer-lead">HandbookForge: the open toolkit behind the Handbook Hub library.</strong><br>'
        + " · ".join(links)
        + family_footer(SITE_URL)
    )


def site_config(facts: dict[str, Any]) -> str:
    from designforge.quartosite import theme_format, theme_resources
    from designforge.sitechrome import family_menu, source_item

    html = theme_format(THEME, layer_name=LAYER)
    html.update(ps.giscus(PROJECT, facts))
    site = qs.Site(
        title="HandbookForge",
        url=SITE_URL,
        description=DESCRIPTION,
        repository=REPOSITORY,
        favicon=f"{THEME}/favicon.svg",
        social_image=f"{THEME}/{SOCIAL}",
        footer=footer(),
        post_render=("chrome.py",),
    )
    config = qs.quarto_config(
        site,
        sections(),
        html=html,
        after=[family_menu(), source_item(REPOSITORY)],
        resources=[*theme_resources(THEME), "robots.txt", "llms.txt", *redirects()],
    )
    return qs.to_yaml(config)


# --------------------------------------------------------------------------- old addresses

DESIGN_REDIRECT = (
    '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>Moved to DesignForge</title>\n'
    f'<link rel="canonical" href="{DESIGNFORGE_LOOK}">\n<meta name="robots" content="noindex">\n'
    f'<meta http-equiv="refresh" content="0; url={DESIGNFORGE_LOOK}">\n</head>\n<body>\n'
    f'<p>The design page moved to DesignForge: <a href="{DESIGNFORGE_LOOK}">{DESIGNFORGE_LOOK}</a>.</p>\n'
    "</body>\n</html>\n"
)


def redirects() -> dict[str, str]:
    """A page at each address of the site before the template (the portal's ``--site forge``)."""
    table: dict[str, tuple[str, dict[str, str]]] = {
        f"{guide.name}.html": (guide.path.replace(".qmd", ".html"), {})
        for guide in GUIDES_FROM_PORTAL
    }
    table["examples.html"] = ("examples/index.html", {})
    pages = sb.redirect_pages(SITE_URL, table)
    pages["design.html"] = DESIGN_REDIRECT
    return pages


# --------------------------------------------------------------------------- the build

LAYER_CSS = """/* HandbookForge's layer on the template. */
.site-generated-note { color: var(--muted); font-size: var(--web-small-px); }
"""
CHROME = sb.chrome_script("docsite.build")
NOT_FOUND = sb.not_found_page("HandbookForge")


def _has_hero(html: str) -> bool:
    return "portal-home" not in html


def apply_chrome(site: Path) -> int:
    from designforge.quartosite import apply_chrome as chrome

    return int(chrome(Path(site), hero=_has_hero))


def llms() -> str:
    base = SITE_URL.rstrip("/")

    def link(path: str, text: str) -> LlmsLink:
        return LlmsLink(text, f"{base}/{path.rsplit('.', 1)[0]}.html")

    def links(groups: list[tuple[str, list[Page]]]) -> list[LlmsLink]:
        return [link(p, t) for _, pages in groups for p, t, _ in pages if _have(p)]

    return llms_txt(
        "HandbookForge",
        DESCRIPTION,
        [
            ("Start", links(GET_STARTED)),
            ("Guides", links(GUIDES)),
            ("Contracts", [link(p, t) for p, t, _ in CONTRACTS if _have(p)]),
            ("Reference", [link(p, t) for p, t, _ in REFERENCE if _have(p)]),
            (
                "Optional",
                [
                    LlmsLink("Handbook Hub library", LIBRARY_URL),
                    LlmsLink("Source", REPOSITORY),
                ],
            ),
        ],
    )


def build_site(out: Path = OUT, log: Callable[[str], None] = print) -> dict[str, int]:
    from designforge.design import favicon_svg
    from designforge.quartosite import write_theme

    out = Path(out)
    write_theme(
        out / THEME, layer=LAYER_CSS, layer_name=LAYER, images=[PORTAL / SOCIAL]
    )
    (out / THEME / "favicon.svg").write_text(favicon_svg(), encoding="utf-8")
    books = load_catalog(out)
    pages: dict[str, str] = {}
    for path, target_path in SITE.pages():
        raw = (REPO / path).read_text(encoding="utf-8")
        title, _, _ = sb.split_sections(raw)
        body = re.sub(r"\A#\s+.+?\n+", "", raw)
        if path == "README.md":
            title = "Overview"
        pages[target_path] = docs_page(
            title or "HandbookForge", rewrite(body, path, target_path), path, raw=raw
        )
    for cut in CUTS:
        pages[cut.path] = cut_page(cut)
    for guide in GUIDES_FROM_PORTAL:
        pages[guide.path] = portal_guide(guide)
    pages["examples/index.qmd"] = examples_page(books)
    pages["reference/commands.qmd"] = commands_page()
    pages["reference/profile.qmd"] = profile_page()
    pages["reference/python-api.qmd"] = python_api_page()
    pages["index.qmd"] = home_page(books)
    pages["404.qmd"] = NOT_FOUND
    project = {
        p.relative_to(out).as_posix(): text
        for p, text in ps.project_pages(PROJECT, out).items()
    }
    for name, source in (("decisions", "docs/decisions.md"), ("licences", "README.md")):
        key = f"project/{name}.qmd"
        project[key] = rewrite(project[key], source, key)
    pages.update(project)
    pages.update(redirects())
    pages["_quarto.yml"] = site_config(ps.load_facts(out))
    pages["chrome.py"] = CHROME
    pages["robots.txt"] = robots_txt(SITE_URL)
    pages["llms.txt"] = llms()
    count = sb.write_files(out, pages)
    log(f"Wrote {count} files in {out}")
    return {"pages": count}


def check_site(out: Path = OUT) -> list[str]:
    """Every relative link of the generated pages resolves, and every heading of the setup guide is
    on a page."""
    problems = sb.check_links(Path(out))
    for heading, _ in headings(SETUP)[1:]:
        if slug(heading) not in PLACES:
            problems.append(f"{SETUP}: the heading {heading!r} is on no page")
    return problems


def fetch_catalog(out: Path) -> bool:
    """Save the library's catalog for the Examples page; a failure leaves the page saying so."""
    try:
        with urllib.request.urlopen(CATALOG_URL, timeout=30) as response:
            data = response.read()
        json.loads(data)
    except OSError, ValueError:
        return False
    Path(out).mkdir(parents=True, exist_ok=True)
    (Path(out) / CATALOG).write_bytes(data)
    return True


def fetch_project(out: Path = OUT) -> dict[str, Any]:
    facts = dict(ps.fetch_project(PROJECT, out))
    facts["catalog"] = fetch_catalog(out)
    return facts
