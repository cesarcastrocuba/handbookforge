"""The GitHub edition: one GitHub-flavoured Markdown file per manuscript file, with its figures.

The Markdown payload (``book.md``) is one file and shows figures as captions only. The GitHub
edition is for reading the book on github.com: it keeps the source layout, so
``manuscript/chapters/ch01.qmd`` becomes ``manuscript/chapters/ch01.md`` and the figure paths of
the manuscript keep working once the figures are copied beside it. Callouts arrive from Quarto's
gfm writer as GitHub alerts. Every heading, figure and table keeps its identifier as an
``<a id>`` anchor, so a cross-reference becomes a link to the right file and anchor, and a link to
another handbook's reading site becomes a link to that book's GitHub edition.

The edition is built from the same staged sources as the other editions; it is not a release
payload and is published on a branch of the book repository by the release workflow.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
import posixpath
import re
import shutil

from .build_types import BuildError
from .print_layout import document_control_table

EDITION_BRANCH = "read"
ENTRY_MARKER = "github-edition-entry:"
ENTRY_COMMENT = re.compile(r"^<!-- github-edition-entry: (\S+) -->\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
HEADING_ID = re.compile(r"\{[^}]*#([A-Za-z][\w:.-]*)[^}]*\}\s*$")
# A reading-site page of a toolkit book: https://<owner>.github.io/<repo>/manuscript/<path>.html
SITE_PAGE = re.compile(
    r"https://([A-Za-z0-9-]+)\.github\.io/([A-Za-z0-9._-]+)/(manuscript/[^\s\"')#]+?)\.html(#[^\s\"')]*)?"
)
IMAGE_SOURCE = re.compile(r"""(?:src="|\]\()([^"\s)]+\.(?:png|svg|jpg|jpeg|gif|webp))""", re.IGNORECASE)
EDITION_NOTE = (
    "> GitHub edition: generated from commit `{commit}` by the release workflow. Each file is one "
    "part of the book in reading order, with its figures. The reading site, PDF and Word editions "
    "are linked from the repository's README."
)


@dataclass(frozen=True)
class GitHubEdition:
    """The files written by :func:`write_github_edition`."""

    output: Path
    pages: tuple[str, ...]
    figures: tuple[str, ...]


def mark_entries(workspace: Path, entries: list[str]) -> None:
    """Put a marker comment at the top of each staged entry, after its front matter."""

    for entry in entries:
        path = workspace / entry
        text = path.read_text(encoding="utf-8")
        marker = f"<!-- {ENTRY_MARKER} {entry} -->\n\n"
        if text.startswith("---"):
            end = text.find("\n---", 3)
            if end != -1:
                close = text.find("\n", end + 4)
                close = len(text) if close == -1 else close + 1
                path.write_text(text[:close] + "\n" + marker + text[close:], encoding="utf-8")
                continue
        path.write_text(marker + text, encoding="utf-8")


def place_markers(source: str) -> str:
    """Move each entry marker above its entry's title heading.

    Staging moves an entry's first heading to its top, above the marker that followed the front
    matter; the marker must open the entry so that the split keeps the title with its page.
    """

    lines: list[str] = []
    fenced = False
    last_marker = -1
    for line in source.splitlines():
        if FENCE.match(line):
            fenced = not fenced
        if not fenced and ENTRY_COMMENT.match(line.strip()):
            title = next(
                (index for index in range(len(lines) - 1, last_marker, -1)
                 if lines[index].startswith("# ")),
                None,
            )
            if title is not None:
                lines[title:title] = [line.strip(), ""]
                last_marker = title
                continue
            last_marker = len(lines)
        lines.append(line)
    return "\n".join(lines) + "\n"


def anchor_headings(source: str) -> str:
    """Put an ``<a id>`` anchor before every heading that carries an explicit identifier.

    GitHub derives heading anchors from the heading text, so a link to ``#sec-x`` only works
    through an explicit anchor. Headings inside fenced code are left alone.
    """

    lines: list[str] = []
    fenced = False
    for line in source.splitlines():
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced and HEADING.match(line):
            identity = HEADING_ID.search(line)
            if identity:
                lines.extend([f'<a id="{identity.group(1)}"></a>', ""])
        lines.append(line)
    return "\n".join(lines) + "\n"


class _GitHubHTML(HTMLParser):
    """Turn Quarto's figure and table containers into anchors GitHub keeps."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.output: list[str] = []
        self.divs: list[str] = []
        self.figure: list[str] | None = None
        self.figure_id = ""

    def append(self, text: str) -> None:
        (self.figure if self.figure is not None else self.output).append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "div":
            identity = attributes.get("id") or ""
            if identity.startswith("fig-") and self.figure is None:
                self.divs.append("figure")
                self.figure, self.figure_id = [], identity
                return
            if identity.startswith(("tbl-", "lst-")):
                self.divs.append("anchor")
                self.append(f'<a id="{identity}"></a>\n\n')
                return
            self.divs.append("")
        if tag == "a" and "handbook-xref" in (attributes.get("class") or "").split():
            self.append(f'<a href="{attributes.get("href") or ""}">')
            return
        self.append(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self.divs:
            kind = self.divs.pop()
            if kind == "figure" and self.figure is not None:
                body, identity = "".join(self.figure), self.figure_id
                self.figure, self.figure_id = None, ""
                self.output.append("\n\n" + _figure_markdown(identity, body) + "\n\n")
                return
            if kind == "anchor":
                return
        self.append(f"</{tag}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.append(self.get_starttag_text() or "")

    def handle_comment(self, data: str) -> None:
        if "quarto-file-metadata:" in data:
            return
        self.append("<!--" + data + "-->")

    def handle_decl(self, decl: str) -> None:
        self.append("<!" + decl + ">")

    def handle_data(self, data: str) -> None:
        self.append(data)

    def handle_entityref(self, name: str) -> None:
        self.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.append(f"&#{name};")


def _figure_markdown(identity: str, body: str) -> str:
    """One figure as an anchor, a Markdown image with its caption as alternative text, and the caption."""

    sources = IMAGE_SOURCE.findall(body)
    caption = ""
    for line in body.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith(("<img", "![")):
            caption = stripped
    alternative = caption.split(":", 1)[1].strip() if ":" in caption else caption
    alternative = alternative.replace("[", "(").replace("]", ")")
    parts = [f'<a id="{identity}"></a>']
    parts.extend(f"![{alternative}]({source})" for source in sources)
    if caption:
        parts.append(f"*{caption}*")
    return "\n\n".join(parts)


def _split(markdown: str) -> list[tuple[str, str]]:
    """Split the rendered edition at the entry markers into ``(entry, text)`` pairs."""

    pages: list[tuple[str, list[str]]] = []
    for line in markdown.splitlines():
        match = ENTRY_COMMENT.match(line.strip())
        if match:
            pages.append((match.group(1), []))
        elif pages:
            pages[-1][1].append(line)
    if not pages:
        raise BuildError("the GitHub edition has no entry markers; the reading order is empty")
    return [(entry, "\n".join(lines).strip() + "\n") for entry, lines in pages]


def _page_path(entry: str) -> str:
    return posixpath.splitext(entry)[0] + ".md"


def _anchor_owners(pages: list[tuple[str, str]]) -> dict[str, str]:
    owners: dict[str, str] = {}
    for entry, text in pages:
        for identity in re.findall(r'<a id="([^"]+)"></a>', text):
            owners.setdefault(identity, _page_path(entry))
    return owners


def _relative(from_page: str, to_page: str) -> str:
    return posixpath.relpath(to_page, posixpath.dirname(from_page) or ".")


def rewrite_links(text: str, page: str, owners: dict[str, str], branch: str = EDITION_BRANCH) -> str:
    """Point fragment links at the page that holds the anchor and reading-site links at GitHub."""

    def fragment(match: re.Match[str]) -> str:
        prefix, identity, suffix = match.group(1), match.group(2), match.group(3)
        owner = owners.get(identity)
        if owner is None or owner == page:
            return match.group(0)
        return f"{prefix}{_relative(page, owner)}#{identity}{suffix}"

    text = re.sub(r'(href="|\]\()#([^"\s)]+)("|\))', fragment, text)

    def site(match: re.Match[str]) -> str:
        owner, repository, path, anchor = match.groups()
        return f"https://github.com/{owner}/{repository}/blob/{branch}/{path}.md{anchor or ''}"

    return SITE_PAGE.sub(site, text)


def _title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        heading = HEADING.match(line)
        if heading and len(heading.group(1)) == 1:
            return heading.group(2).strip()
    return fallback


def _navigation(index: int, paths: list[str], titles: list[str]) -> str:
    page = paths[index]
    links = [f"[Contents]({_relative(page, 'README.md')})"]
    if index > 0:
        links.insert(0, f"← [{titles[index - 1]}]({_relative(page, paths[index - 1])})")
    if index + 1 < len(paths):
        links.append(f"[{titles[index + 1]}]({_relative(page, paths[index + 1])}) →")
    return " · ".join(links)


def write_github_edition(
    rendered: str,
    workspace: Path,
    output: Path,
    *,
    title: str,
    fields: list[tuple[str, str]],
    commit: str,
    branch: str = EDITION_BRANCH,
) -> GitHubEdition:
    """Write the GitHub edition from Quarto's gfm render of the marked, anchored sources."""

    parser = _GitHubHTML()
    parser.feed(rendered.replace("\r\n", "\n"))
    parser.close()
    pages = [(entry, text) for entry, text in _split("".join(parser.output)) if text.strip()]
    owners = _anchor_owners(pages)
    paths = [_page_path(entry) for entry, _ in pages]
    titles = [_title(text, posixpath.basename(path)) for (_, text), path in zip(pages, paths)]
    output.mkdir(parents=True, exist_ok=True)
    figures: set[str] = set()
    for index, ((entry, text), page) in enumerate(zip(pages, paths)):
        body = rewrite_links(text, page, owners, branch)
        for source in IMAGE_SOURCE.findall(body):
            if "://" in source:
                continue
            figure = posixpath.normpath(posixpath.join(posixpath.dirname(entry), source))
            if figure.startswith("../"):
                raise BuildError(f"{entry}: figure {source} lies outside the repository")
            figures.add(figure)
        navigation = _navigation(index, paths, titles)
        target = output / page
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"{navigation}\n\n{body}\n---\n\n{navigation}\n", encoding="utf-8")
    for figure in sorted(figures):
        source = workspace / figure
        if not source.is_file():
            raise BuildError(f"the GitHub edition references a missing figure: {figure}")
        target = output / figure
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    # Bullets, not a numbered list: chapter titles carry their own numbers (owner review, 2026-12-09).
    contents = "\n".join(f"- [{name}]({path})" for name, path in zip(titles, paths))
    readme = (
        f"# {title}\n\n{document_control_table([*fields, ('Commit', commit)])}\n\n"
        f"{EDITION_NOTE.format(commit=commit[:7])}\n\n## Contents\n\n{contents}\n"
    )
    (output / "README.md").write_text(readme, encoding="utf-8")
    return GitHubEdition(output=output, pages=tuple(paths), figures=tuple(sorted(figures)))
