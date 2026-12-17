"""Search-engine and social metadata for book reading sites (change 0099).

Enriches the rendered HTML ``<head>`` and ``sitemap.xml`` of a book's reading site
without altering ``<body>`` markup, stylesheets, or print/Markdown/source payloads:

* Per-page ``description``, ``og:description`` and ``twitter:description``: an explicit
  ``description:`` in a page's YAML front matter wins; otherwise the first real body
  paragraph (skipping callouts, captions, lists, tables and headings) is converted to
  plain text and trimmed at a word boundary to at most 160 characters with ``…``. The
  book home keeps the book description.
* Stable per-book share image (an authored cover asset when configured, otherwise a
  deterministic ``1200x630`` PNG book card rendered with packaged Inter and design
  tokens), with ``og:image:width``, ``og:image:height``, ``og:image:alt`` and
  ``twitter:card="summary_large_image"``; ``og:type`` is ``book`` on the home page and
  ``article`` on subpages, alongside ``og:site_name`` and ``og:locale``.
* Schema.org JSON-LD: ``Book`` on the home page (never inventing ``publisher``), and
  ``Chapter`` or ``WebPage`` (with ``isPartOf``) plus ``BreadcrumbList`` on subpages,
  escaped safely for HTML ``<script>`` blocks.
* Reproducible ``sitemap.xml`` ``<lastmod>`` timestamps from each source file's last Git
  commit at the build commit (falling back to ``SOURCE_DATE_EPOCH`` / build epoch), plus
  any ``downloads.html`` or ``llms.html`` page present in the reading site.
"""

from __future__ import annotations

import os
import posixpath
import re
import struct
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import quote
from xml.etree import ElementTree

import yaml
from coreforge.site import HeadTag, serialize_json_ld, set_head_tags, stamp_sitemap
from designforge.social import typst_card

from .artifact_optimize import PNG_SIGNATURE, png_recompress
from .books import _resolve_inside
from .build_staging import _strip_heading_number
from .build_types import BuildError, _run
from .print_layout import license_label
from .render_resources import RENDER_DIRECTORY

MAX_DESCRIPTION_CHARS = 160
SOCIAL_CARD_WIDTH = 1200
SOCIAL_CARD_HEIGHT = 630
SOCIAL_CARD_FILENAME = "social-card.png"

LICENSE_URLS: dict[str, str] = {
    "CC-BY-SA-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-NC-SA-4.0": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "MIT": "https://opensource.org/license/mit",
    "Apache-2.0": "https://www.apache.org/licenses/LICENSE-2.0",
}

DEFAULT_LOCALES: dict[str, str] = {
    "en": "en_US",
    "es": "es_ES",
    "pt": "pt_BR",
    "fr": "fr_FR",
    "de": "de_DE",
}

FRONT_MATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.DOTALL)
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
DIV_FENCE_RE = re.compile(r"^\s{0,3}(:{3,})(.*)$")
HEADING_RE = re.compile(r"^#{1,6}\s+(.*?)\s*$")
HEADING_ATTRS_RE = re.compile(r"\s*\{[^{}]*\}\s*$")
LIST_ITEM_RE = re.compile(
    r"^\s*(?:[-*+]|☐|☑|\d{1,3}[.)]|[A-Za-z][.)])\s+"
)
CAPTION_LINE_RE = re.compile(r"^\s*(?::|Table:)\s+\S")
STANDALONE_IMAGE_RE = re.compile(
    r"^\s*!\[[^\]]*\]\([^)]*\)(?:\{[^{}]*\})?\s*$"
)
STANDALONE_BOLD_LABEL_RE = re.compile(r"^\s*\*\*[^*\n]+\*\*\s*$")
HORIZONTAL_RULE_RE = re.compile(r"^\s*(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$")
SHORTCODE_LINE_RE = re.compile(r"^\s*\{\{<.*?>\}\}\s*$")
RAW_HTML_BLOCK_RE = re.compile(
    r"^\s*</?(?:div|table|thead|tbody|tr|td|th|figure|figcaption|section|aside|nav|header|footer|script|style|ul|ol|li|dl|dt|dd|blockquote|hr)\b",
    re.IGNORECASE,
)
TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")


@dataclass(frozen=True)
class ShareImage:
    """Published share-card metadata relative to the site root."""

    rel_path: str
    alt: str
    width: int | None = None
    height: int | None = None


@dataclass(frozen=True)
class PageSpec:
    """SEO inputs for one rendered HTML page relative to the site root."""

    rel_html: str
    kind: str  # 'home', 'chapter', 'appendix', 'webpage'
    title: str
    description: str
    source_paths: tuple[str, ...] = ()
    position: int | None = None


@dataclass
class BookSeoContext:
    """Inputs collected during book staging and applied to the HTML site."""

    repo: Path | None
    commit: str | None
    source_epoch: int
    quarto: str | None
    workspace: Path
    book: dict[str, Any]
    metadata: dict[str, Any]
    config: dict[str, Any]
    book_version: str
    author: str
    language: str
    site_url: str | None
    preview: bool
    optimize: bool = True
    pages: dict[str, PageSpec] = field(default_factory=dict)


def trim_description(text: str, limit: int = MAX_DESCRIPTION_CHARS) -> str:
    """Collapse whitespace and trim at a word boundary to at most *limit* characters."""

    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= limit:
        return clean
    if limit <= 1:
        return "…"[:limit]
    budget = limit - 1
    window = clean[: budget + 1]
    if " " in window:
        cut = window.rsplit(" ", 1)[0]
    else:
        cut = clean[:budget]
    cut = cut.rstrip(" ,;:-–—.")
    if not cut:
        cut = clean[:budget].rstrip()
    return cut + "…"


def _format_crossref(match: re.Match[str]) -> str:
    kind = match.group(1).lower()
    rest = match.group(2)
    word = {"fig": "Figure", "tbl": "Table", "sec": "Section", "lst": "Listing"}.get(
        kind, kind.title()
    )
    numbered = re.fullmatch(r"([A-Za-z0-9]+)-(\d+(?:-\d+)*)", rest)
    if numbered:
        prefix = numbered.group(1)
        if prefix.isalpha():
            prefix = prefix.upper()
        suffix = numbered.group(2).replace("-", ".")
        return f"{word} {prefix}.{suffix}"
    return word


def _plain_inline(text: str) -> str:
    """Convert inline Markdown / Pandoc constructs to plain readable text."""

    cleaned = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    # Images -> alt text
    cleaned = re.sub(
        r"!\[([^\]]*)\]\([^)]*\)(?:\{[^{}]*\})?", r"\1", cleaned
    )
    # Links [label](url){attrs} -> label
    cleaned = re.sub(
        r"\[([^\]]+)\]\([^)]*\)(?:\{[^{}]*\})?", r"\1", cleaned
    )
    # Bracketed spans [label]{.class} -> label
    cleaned = re.sub(r"\[([^\]]+)\]\{[^{}]*\}", r"\1", cleaned)
    # Autolinks <https://...> -> https://...
    cleaned = re.sub(r"<(https?://[^>\s]+)>", r"\1", cleaned)
    # Quarto cross-references @fig-1-1, @tbl-a-2, @sec-1-2
    cleaned = re.sub(
        r"(?<![\w@])@(fig|tbl|sec|lst)-([A-Za-z0-9_-]+)",
        _format_crossref,
        cleaned,
    )
    # Inline code `...` -> ...
    cleaned = re.sub(r"(`+)(.+?)\1", r"\2", cleaned)
    # Attribute blocks {#id .class}
    cleaned = re.sub(r"\{#[A-Za-z0-9:._-]+(?:\s+[^{}]*)?\}", "", cleaned)
    # Strong and emphasis
    cleaned = re.sub(r"\*\*\*(.+?)\*\*\*", r"\1", cleaned)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"(?<!\w)__(.+?)__(?!\w)", r"\1", cleaned)
    cleaned = re.sub(r"\*([^*\n]+)\*", r"\1", cleaned)
    cleaned = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", cleaned)
    # Remaining inline HTML tags
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = unescape(cleaned).replace("\xa0", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def _split_front_matter(qmd_text: str) -> tuple[dict[str, Any], str]:
    match = FRONT_MATTER_RE.match(qmd_text)
    if not match:
        return {}, qmd_text
    try:
        loaded = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return {}, qmd_text[match.end() :]
    return (loaded if isinstance(loaded, dict) else {}), qmd_text[match.end() :]


def extract_heading_title(
    qmd_text: str, *, chapter_number: int | None = None, appendix_letter: str | None = None
) -> str:
    """Extract a clean human page title from canonical or staged QMD content."""

    front, body = _split_front_matter(qmd_text)
    in_fence = ""
    for line in body.splitlines():
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence = marker
            elif marker[0] == in_fence[0] and len(marker) >= len(in_fence):
                in_fence = ""
            continue
        if in_fence:
            continue
        heading = HEADING_RE.match(line)
        if heading:
            raw = HEADING_ATTRS_RE.sub("", heading.group(1)).strip()
            clean = _plain_inline(raw)
            if appendix_letter:
                stripped = _strip_heading_number(clean)
                return f"Appendix {appendix_letter} — {stripped}"
            if chapter_number is not None:
                stripped = _strip_heading_number(clean)
                return f"{chapter_number}. {stripped}"
            return clean
    if isinstance(front.get("title"), str) and front["title"].strip():
        raw_front = HEADING_ATTRS_RE.sub("", front["title"]).lstrip("#").strip()
        return _plain_inline(raw_front)
    return "Section"


def first_body_paragraph(qmd_text: str) -> str | None:
    """Return the first real prose paragraph as plain text, or None if none exists."""

    _, body = _split_front_matter(qmd_text)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)

    in_fence = ""
    div_stack: list[int] = []
    in_list = False
    in_blockquote = False
    paragraph: list[str] = []

    def flush() -> str | None:
        if not paragraph:
            return None
        joined = " ".join(part.strip() for part in paragraph if part.strip())
        paragraph.clear()
        if STANDALONE_BOLD_LABEL_RE.match(joined) or STANDALONE_IMAGE_RE.match(joined):
            return None
        if joined.startswith("**Table ") and " — " in joined[:48]:
            return None
        plain = _plain_inline(joined)
        if len(re.findall(r"[A-Za-z]", plain)) < 3:
            return None
        return plain

    for line in body.splitlines():
        fence = FENCE_RE.match(line)
        if fence:
            candidate = flush()
            if candidate:
                return candidate
            in_list = False
            in_blockquote = False
            marker = fence.group(1)
            if not in_fence:
                in_fence = marker
            elif marker[0] == in_fence[0] and len(marker) >= len(in_fence):
                in_fence = ""
            continue
        if in_fence:
            continue

        div_match = DIV_FENCE_RE.match(line)
        if div_match:
            candidate = flush()
            if candidate:
                return candidate
            in_list = False
            in_blockquote = False
            colons, rest = div_match.group(1), div_match.group(2).strip()
            if rest:
                div_stack.append(len(colons))
            elif div_stack:
                div_stack.pop()
            continue
        if div_stack:
            continue

        stripped = line.strip()
        if not stripped:
            candidate = flush()
            if candidate:
                return candidate
            in_list = False
            in_blockquote = False
            continue

        if in_list or in_blockquote:
            continue

        if LIST_ITEM_RE.match(line) or (stripped.startswith(": ") and not paragraph):
            candidate = flush()
            if candidate:
                return candidate
            in_list = True
            continue

        if stripped.startswith(">"):
            candidate = flush()
            if candidate:
                return candidate
            in_blockquote = True
            continue

        if (
            HEADING_RE.match(line)
            or stripped.startswith("|")
            or TABLE_SEPARATOR_RE.match(line)
            or CAPTION_LINE_RE.match(line)
            or STANDALONE_IMAGE_RE.match(line)
            or STANDALONE_BOLD_LABEL_RE.match(line)
            or HORIZONTAL_RULE_RE.match(line)
            or SHORTCODE_LINE_RE.match(line)
            or RAW_HTML_BLOCK_RE.match(line)
        ):
            candidate = flush()
            if candidate:
                return candidate
            continue

        paragraph.append(stripped)

    return flush()


def first_table_caption(qmd_text: str) -> str | None:
    """Return the first Pandoc table caption as plain text, or None."""

    _, body = _split_front_matter(qmd_text)
    in_fence = ""
    for line in body.splitlines():
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence = marker
            elif marker[0] == in_fence[0] and len(marker) >= len(in_fence):
                in_fence = ""
            continue
        if in_fence:
            continue
        match = CAPTION_LINE_RE.match(line)
        if match:
            caption = _plain_inline(re.sub(r"^\s*(?::|Table:)\s*", "", line))
            if len(re.findall(r"[A-Za-z]", caption)) >= 3:
                return caption
    return None


def first_list_item(qmd_text: str) -> str | None:
    """Return the first list item's text as plain prose, or None."""

    _, body = _split_front_matter(qmd_text)
    in_fence = ""
    for line in body.splitlines():
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence = marker
            elif marker[0] == in_fence[0] and len(marker) >= len(in_fence):
                in_fence = ""
            continue
        if in_fence:
            continue
        match = LIST_ITEM_RE.match(line)
        if match:
            item = _plain_inline(line[match.end():])
            if len(re.findall(r"[A-Za-z]", item)) >= 3:
                return item
    return None


def extract_page_description(
    qmd_text: str,
    *,
    page_title: str,
    book_title: str,
    generated_role: str | None = None,
    book_summary: str = "",
    limit: int = MAX_DESCRIPTION_CHARS,
) -> str:
    """Resolve a page's meta description from real page text, never a title restatement."""

    front, _ = _split_front_matter(qmd_text)
    explicit = front.get("description")
    if isinstance(explicit, str) and explicit.strip():
        return trim_description(_plain_inline(explicit), limit=limit)

    paragraph = first_body_paragraph(qmd_text)
    if paragraph:
        return trim_description(paragraph, limit=limit)

    fallbacks = {
        "document-control": f"Document control and edition metadata for {book_title}.",
        "tables": f"List of numbered tables in {book_title}, linked to their sections.",
        "figures": f"List of numbered figures and diagrams in {book_title}, linked to their sections.",
        "listings": f"List of numbered code and configuration listings in {book_title}, linked to their sections.",
        "index": f"Analytic subject index for {book_title}, linking defined terms and concepts to their sections.",
    }
    if generated_role in fallbacks:
        return trim_description(fallbacks[generated_role], limit=limit)

    caption = first_table_caption(qmd_text)
    if caption:
        return trim_description(caption, limit=limit)
    item = first_list_item(qmd_text)
    if item:
        return trim_description(item, limit=limit)
    if book_summary.strip():
        return trim_description(book_summary, limit=limit)
    return trim_description(book_title, limit=limit)



def _image_dimensions(data: bytes, suffix: str) -> tuple[int | None, int | None]:
    """Read pixel/viewBox width and height for PNG, JPEG or SVG images."""

    if suffix == ".png" and len(data) >= 24 and data[:8] == PNG_SIGNATURE:
        width, height = struct.unpack(">II", data[16:24])
        return int(width), int(height)
    if suffix in {".jpg", ".jpeg"} and data[:2] == b"\xff\xd8":
        index = 2
        while index + 9 < len(data):
            if data[index] != 0xFF:
                index += 1
                continue
            marker = data[index + 1]
            while marker == 0xFF and index + 2 < len(data):
                index += 1
                marker = data[index + 1]
            if marker in {0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
                index += 2
                continue
            if index + 4 > len(data):
                break
            length = struct.unpack(">H", data[index + 2 : index + 4])[0]
            if length < 2 or index + 2 + length > len(data):
                break
            if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                if index + 9 <= len(data):
                    height, width = struct.unpack(">HH", data[index + 5 : index + 9])
                    return int(width), int(height)
                break
            index += 2 + length
    if suffix == ".svg":
        try:
            root = ElementTree.fromstring(data.decode("utf-8"))
        except (UnicodeDecodeError, ElementTree.ParseError):
            return None, None
        viewbox = root.get("viewBox") or ""
        parts = re.split(r"[\s,]+", viewbox.strip())
        if len(parts) == 4:
            try:
                w = round(float(parts[2]))
                h = round(float(parts[3]))
                if w > 0 and h > 0:
                    return w, h
            except ValueError:
                pass
    return None, None


def resolve_or_render_share_image(
    site: Path, seo: BookSeoContext
) -> ShareImage | None:
    """Stage an explicit book cover asset or generate a deterministic 1200x630 PNG card."""

    title = str(seo.book.get("title") or "")
    subtitle = str(seo.metadata.get("subtitle") or "").strip()
    summary = str(seo.book.get("catalog", {}).get("summary") or "").strip()
    blurb = subtitle or summary
    alt = trim_description(f"{title} — {blurb}" if blurb else title, limit=200)

    configured = seo.metadata.get("cover_image") or seo.config.get("book", {}).get("cover-image")
    if configured is not None:
        if not isinstance(configured, str) or not configured.strip():
            raise BuildError("cover_image must be a non-empty relative file path")
        source = _resolve_inside(seo.workspace, configured.strip())
        if source is None or source.is_symlink() or not source.is_file():
            raise BuildError(f"configured cover image does not exist inside workspace: {configured}")
        suffix = source.suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".svg"}:
            raise BuildError(f"unsupported cover image format: {suffix}")
        data = source.read_bytes()
        if suffix == ".png" and seo.optimize:
            data = png_recompress(data)
        rel_path = f"{RENDER_DIRECTORY}/html/cover{suffix}"
        target = site / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        width, height = _image_dimensions(data, suffix)
        return ShareImage(rel_path=rel_path, alt=alt, width=width, height=height)

    if not seo.quarto:
        return None

    font_dir = seo.workspace / RENDER_DIRECTORY / "fonts" / "inter"
    if not font_dir.is_dir():
        return None

    license_id = str(seo.book.get("license", {}).get("content") or "")
    series_label = str(seo.metadata.get("series_label") or "")
    typ_source = typst_card(
        title=title,
        summary=trim_description(blurb, limit=200),
        footer=(seo.author, f"Edition {seo.book_version}", license_label(license_id)),
        kicker=series_label or "Handbooks Hub",
    )
    rel_path = f"{RENDER_DIRECTORY}/html/{SOCIAL_CARD_FILENAME}"
    target = site / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="handbook-card-") as tmp:
        typ_path = Path(tmp) / "social-card.typ"
        raw_png = Path(tmp) / "social-card.png"
        typ_path.write_text(typ_source, encoding="utf-8")
        _run(
            [
                seo.quarto,
                "typst",
                "compile",
                str(typ_path),
                str(raw_png),
                "--ppi",
                "72",
                "--font-path",
                str(font_dir),
            ]
        )
        data = raw_png.read_bytes()
    if seo.optimize:
        data = png_recompress(data)
    target.write_bytes(data)
    width, height = _image_dimensions(data, ".png")
    return ShareImage(rel_path=rel_path, alt=alt, width=width, height=height)


def resolve_locale(language: str, metadata: dict[str, Any]) -> str:
    explicit = metadata.get("locale")
    if isinstance(explicit, str) and re.fullmatch(r"[a-z]{2}_[A-Z]{2}", explicit.strip()):
        return explicit.strip()
    normalized = language.strip().replace("-", "_")
    if re.fullmatch(r"[a-z]{2}_[A-Z]{2}", normalized):
        return normalized
    short = normalized.split("_", 1)[0].lower()
    return DEFAULT_LOCALES.get(short, f"{short}_{short.upper()}" if len(short) == 2 else "en_US")


def page_canonical_url(site_url: str | None, rel_html: str) -> str | None:
    if not site_url:
        return None
    base = site_url.rstrip("/") + "/"
    if rel_html == "index.html":
        return base
    return base + quote(rel_html, safe="/")


def resolve_license_url(book: dict[str, Any], metadata: dict[str, Any]) -> str | None:
    explicit = metadata.get("license_url")
    if isinstance(explicit, str) and explicit.startswith("https://") and not any(c.isspace() for c in explicit):
        return explicit
    content = str(book.get("license", {}).get("content") or "")
    return LICENSE_URLS.get(content)


def _author_jsonld(metadata: dict[str, Any], fallback_author: str) -> Any | None:
    authors = metadata.get("authors")
    if isinstance(authors, list):
        cleaned = [str(item).strip() for item in authors if isinstance(item, str) and item.strip()]
        if len(cleaned) == 1:
            return {"@type": "Person", "name": cleaned[0]}
        if len(cleaned) > 1:
            return [{"@type": "Person", "name": name} for name in cleaned]
    if fallback_author.strip():
        return {"@type": "Person", "name": fallback_author.strip()}
    return None


def _publisher_jsonld(metadata: dict[str, Any]) -> dict[str, Any] | None:
    """Include publisher ONLY when explicitly provided in metadata; never invent."""

    raw = metadata.get("publisher")
    if isinstance(raw, str) and raw.strip():
        return {"@type": "Organization", "name": raw.strip()}
    if isinstance(raw, dict) and isinstance(raw.get("name"), str) and raw["name"].strip():
        out: dict[str, Any] = {
            "@type": str(raw.get("@type") or raw.get("type") or "Organization"),
            "name": raw["name"].strip(),
        }
        if isinstance(raw.get("url"), str) and raw["url"].startswith("https://"):
            out["url"] = raw["url"]
        return out
    return None


def _date_published(metadata: dict[str, Any]) -> str | None:
    """Return only an explicit published/release date; never the build or commit clock."""

    for key in ("date_published", "published_at"):
        val = metadata.get(key)
        if isinstance(val, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", val.strip()):
            return val.strip()
        if isinstance(val, datetime):
            return val.date().isoformat()
        if isinstance(val, date):
            return val.isoformat()
    return None


def serialize_jsonld(payload: dict[str, Any]) -> str:
    """Serialize JSON-LD safely for embedding inside an HTML <script> element (CoreForge)."""

    return serialize_json_ld(payload)


def build_jsonld_blocks(
    page: PageSpec,
    *,
    book: dict[str, Any],
    metadata: dict[str, Any],
    book_version: str,
    author: str,
    language: str,
    site_url: str | None,
    share_image_url: str | None,
) -> list[dict[str, Any]]:
    """Return Schema.org JSON-LD objects for the book home or a reading-site page."""

    book_title = str(book.get("title") or "")
    book_summary = str(book.get("catalog", {}).get("summary") or "")
    home_url = page_canonical_url(site_url, "index.html")
    page_url = page_canonical_url(site_url, page.rel_html)
    license_url = resolve_license_url(book, metadata)
    author_obj = _author_jsonld(metadata, author)
    publisher_obj = _publisher_jsonld(metadata)
    published = _date_published(metadata)

    if page.kind == "home":
        entity: dict[str, Any] = {
            "@context": "https://schema.org",
            "@type": "Book",
            "name": book_title,
            "description": book_summary,
        }
        if author_obj is not None:
            entity["author"] = author_obj
        if language:
            entity["inLanguage"] = language
        if license_url:
            entity["license"] = license_url
        if home_url:
            entity["url"] = home_url
        entity["bookEdition"] = book_version
        entity["version"] = book_version
        if published:
            entity["datePublished"] = published
        if publisher_obj is not None:
            entity["publisher"] = publisher_obj
        if share_image_url and share_image_url.startswith("https://"):
            entity["image"] = share_image_url
        return [entity]

    part_of: dict[str, Any] = {
        "@type": "Book",
        "name": book_title,
        "bookEdition": book_version,
    }
    if author_obj is not None:
        part_of["author"] = author_obj
    if home_url:
        part_of["url"] = home_url
    if license_url:
        part_of["license"] = license_url
    if publisher_obj is not None:
        part_of["publisher"] = publisher_obj

    schema_type = "Chapter" if page.kind in {"chapter", "appendix"} else "WebPage"
    page_entity: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": page.title,
        "description": page.description,
    }
    if page.position is not None and schema_type == "Chapter":
        page_entity["position"] = page.position
    if language:
        page_entity["inLanguage"] = language
    if page_url:
        page_entity["url"] = page_url
    if license_url:
        page_entity["license"] = license_url
    page_entity["isPartOf"] = part_of

    crumb_home: dict[str, Any] = {
        "@type": "ListItem",
        "position": 1,
        "name": book_title,
    }
    if home_url:
        crumb_home["item"] = home_url
    crumb_page: dict[str, Any] = {
        "@type": "ListItem",
        "position": 2,
        "name": page.title,
    }
    if page_url:
        crumb_page["item"] = page_url
    breadcrumbs: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [crumb_home, crumb_page],
    }
    return [page_entity, breadcrumbs]


class _MetaReader(HTMLParser):
    """The ``content`` of each ``<meta property=...>`` in a ``<head>``."""

    def __init__(self, head: str) -> None:
        super().__init__(convert_charrefs=True)
        self.properties: dict[str, str] = {}
        self.feed(head)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "meta":
            values = {key.lower(): (value or "") for key, value in attrs}
            if values.get("property") and values.get("content"):
                self.properties[values["property"]] = values["content"]


def enrich_html_head(
    html_text: str,
    *,
    description: str,
    og_type: str,
    site_name: str,
    locale: str,
    canonical_url: str | None,
    share_image_url: str | None,
    share_image_alt: str | None,
    share_image_width: int | None,
    share_image_height: int | None,
    jsonld_blocks: list[dict[str, Any]],
) -> str:
    """Update SEO tags inside ``<head>`` only, keeping ``</head>`` onward byte-identical.

    The replacement itself is CoreForge's ``set_head_tags`` (``CF-DEC-010``); this function says
    which description, Open Graph and Twitter tags a book page carries.
    """

    close_match = re.search(r"</head\s*>", html_text, flags=re.IGNORECASE)
    if not close_match:
        raise BuildError("rendered HTML page has no closing </head> tag")
    existing_og_image = _MetaReader(html_text[: close_match.start()]).properties.get("og:image")
    effective_image = share_image_url or existing_og_image
    twitter_card = "summary_large_image" if effective_image else "summary"

    tags = [
        HeadTag("name", "description", description),
        HeadTag("property", "og:type", og_type),
        HeadTag("property", "og:site_name", site_name),
        HeadTag("property", "og:locale", locale),
    ]
    if canonical_url:
        tags.append(HeadTag("property", "og:url", canonical_url))
    tags.append(HeadTag("property", "og:description", description))
    remove: list[tuple[str, str]] = []
    if share_image_url:
        alt_text = share_image_alt or site_name
        tags.append(HeadTag("property", "og:image", share_image_url))
        if share_image_width is not None and share_image_height is not None:
            tags.append(HeadTag("property", "og:image:width", str(share_image_width)))
            tags.append(HeadTag("property", "og:image:height", str(share_image_height)))
        else:
            remove += [("property", "og:image:width"), ("property", "og:image:height")]
        tags.append(HeadTag("property", "og:image:alt", alt_text))
    tags.append(HeadTag("name", "twitter:card", twitter_card))
    tags.append(HeadTag("name", "twitter:description", description))
    if share_image_url:
        tags.append(HeadTag("name", "twitter:image", share_image_url))
        tags.append(HeadTag("name", "twitter:image:alt", share_image_alt or site_name))
    else:
        # Quarto's own image tags stay when the book stages no share card.
        pass
    enriched = set_head_tags(html_text, tags, remove=remove, json_ld=jsonld_blocks)
    return _ensure_canonical_link(enriched, canonical_url)


def _ensure_canonical_link(html_text: str, canonical_url: str | None) -> str:
    """Pages HandbookForge writes itself (browse, study) get the canonical link Quarto gives its own."""

    if not canonical_url:
        return html_text
    close_match = re.search(r"</head\s*>", html_text, flags=re.IGNORECASE)
    if close_match is None or re.search(r"<link[^>]*rel=[\"']canonical[\"']", html_text[: close_match.start()], re.IGNORECASE):
        return html_text
    link = f'  <link rel="canonical" href="{escape(canonical_url, quote=True)}">\n'
    return html_text[: close_match.start()] + link + html_text[close_match.start():]


def _share_image_url_for_page(
    share: ShareImage | None, site_url: str | None, rel_html: str
) -> str | None:
    if share is None:
        return None
    if site_url:
        return site_url.rstrip("/") + "/" + quote(share.rel_path, safe="/")
    page_dir = posixpath.dirname(rel_html) or "."
    return posixpath.relpath(share.rel_path, page_dir)


def collect_book_seo_context(
    *,
    repo: Path | None,
    commit: str | None,
    source_epoch: int,
    quarto: str | None,
    workspace: Path,
    book: dict[str, Any],
    metadata: dict[str, Any],
    config: dict[str, Any],
    book_version: str,
    author: str,
    language: str,
    site_url: str | None,
    preview: bool,
    optimize: bool,
    canonical_groups: dict[str, list[str]],
    canonical_sources: dict[str, str],
    source_alias: str | None,
    lists: list[str],
    index_entry: str | None,
) -> BookSeoContext:
    """Build per-page SEO metadata from canonical manuscript sources before HTML packaging."""

    book_title = str(book.get("title") or "")
    book_summary = str(book.get("catalog", {}).get("summary") or "")
    reading_order_path = str(book.get("manuscript", {}).get("reading_order") or "manuscript/book.yml")

    all_canonical_paths = tuple(
        entry
        for group in ("front", "chapters", "back", "appendices", "references")
        for entry in canonical_groups.get(group, [])
    )
    descriptor_paths = tuple(
        path
        for path in ("book.yaml", "publishing/metadata.yaml", "publishing/_quarto.yml", reading_order_path)
        if (workspace / path).is_file()
    )

    pages: dict[str, PageSpec] = {
        "index.html": PageSpec(
            rel_html="index.html",
            kind="home",
            title=book_title,
            description=book_summary,
            source_paths=descriptor_paths + all_canonical_paths,
        )
    }

    chapter_pos = 0
    appendix_idx = 0
    for group in ("front", "chapters", "back", "appendices", "references"):
        for canonical_entry in canonical_groups.get(group, []):
            staged_entry = canonical_entry
            source_path = canonical_entry
            if source_alias and canonical_entry == source_alias:
                # restore_first_source renamed the book's root index; git still knows it as index.qmd.
                source_path = "index.qmd"
            rel_html = staged_entry.removesuffix(".qmd") + ".html"
            raw_qmd = canonical_sources[canonical_entry]
            if group == "chapters":
                chapter_pos += 1
                title = extract_heading_title(raw_qmd)
                if not re.match(r"^\d+(?:\.\d+)*[ .]", title):
                    title = f"{chapter_pos}. {title}"
                kind = "chapter"
                pos: int | None = chapter_pos
            elif group == "appendices":
                appendix_idx += 1
                letter = ""
                idx = appendix_idx
                while idx > 0:
                    idx -= 1
                    letter = chr(ord("A") + (idx % 26)) + letter
                    idx //= 26
                title = extract_heading_title(raw_qmd)
                if not re.match(r"^Appendix\s+[A-Za-z0-9]", title, flags=re.IGNORECASE):
                    title = f"Appendix {letter} — {title}"
                kind = "appendix"
                pos = None
            else:
                title = extract_heading_title(raw_qmd)
                kind = "webpage"
                pos = None

            desc = extract_page_description(
                raw_qmd,
                page_title=title,
                book_title=book_title,
                book_summary=book_summary,
            )
            pages[rel_html] = PageSpec(
                rel_html=rel_html,
                kind=kind,
                title=title,
                description=desc,
                source_paths=(source_path,),
                position=pos,
            )

    if "document-control.html" not in pages and (workspace / "document-control.qmd").is_file():
        qmd_text = (workspace / "document-control.qmd").read_text(encoding="utf-8")
        pages["document-control.html"] = PageSpec(
            rel_html="document-control.html",
            kind="webpage",
            title="Document Control",
            description=extract_page_description(
                qmd_text,
                page_title="Document Control",
                book_title=book_title,
                book_summary=book_summary,
                generated_role="document-control",
            ),
            source_paths=descriptor_paths or all_canonical_paths,
        )

    list_titles = {
        "tables.qmd": ("tables", "List of Tables"),
        "figures.qmd": ("figures", "List of Figures"),
        "listings.qmd": ("listings", "List of Listings"),
    }
    for list_qmd in lists:
        role, default_title = list_titles.get(list_qmd, ("webpage", list_qmd.removesuffix(".qmd").title()))
        rel_html = list_qmd.removesuffix(".qmd") + ".html"
        qmd_text = (workspace / list_qmd).read_text(encoding="utf-8") if (workspace / list_qmd).is_file() else ""
        pages[rel_html] = PageSpec(
            rel_html=rel_html,
            kind="webpage",
            title=default_title,
            description=extract_page_description(
                qmd_text,
                page_title=default_title,
                book_title=book_title,
                book_summary=book_summary,
                generated_role=role,
            ),
            source_paths=all_canonical_paths,
        )

    if index_entry:
        rel_html = index_entry.removesuffix(".qmd") + ".html"
        qmd_text = (workspace / index_entry).read_text(encoding="utf-8") if (workspace / index_entry).is_file() else ""
        glossary_rel = book.get("manuscript", {}).get("glossary")
        manuscript_root = str(book.get("manuscript", {}).get("root") or "manuscript")
        index_sources = list(all_canonical_paths)
        if isinstance(glossary_rel, str):
            cand = f"{manuscript_root}/{glossary_rel}"
            if cand not in index_sources:
                index_sources.append(cand)
        vocab_rel = book.get("publication", {}).get("index_vocabulary")
        if isinstance(vocab_rel, str) and (workspace / vocab_rel).is_file():
            index_sources.append(vocab_rel)
        pages[rel_html] = PageSpec(
            rel_html=rel_html,
            kind="webpage",
            title="Index",
            description=extract_page_description(
                qmd_text,
                page_title="Index",
                book_title=book_title,
                book_summary=book_summary,
                generated_role="index",
            ),
            source_paths=tuple(index_sources),
        )

    return BookSeoContext(
        repo=repo,
        commit=commit,
        source_epoch=source_epoch,
        quarto=quarto,
        workspace=workspace,
        book=book,
        metadata=metadata,
        config=config,
        book_version=book_version,
        author=author,
        language=language,
        site_url=site_url,
        preview=preview,
        optimize=optimize,
        pages=pages,
    )


def _git_last_commit_epoch(repo: Path | None, commit: str | None, paths: tuple[str, ...]) -> int | None:
    if repo is None or not commit or not paths:
        return None
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%ct", commit, "--", *paths],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    output = result.stdout.strip()
    if result.returncode != 0 or not output.isdigit():
        return None
    return int(output)


def _fallback_epoch(default_epoch: int) -> int:
    env_val = os.environ.get("SOURCE_DATE_EPOCH")
    if env_val is not None and env_val.strip() != "":
        try:
            parsed = int(env_val)
            if parsed >= 0:
                return parsed
        except ValueError:
            pass
    return max(0, default_epoch)


def _format_lastmod(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def stamp_book_sitemap(
    site: Path,
    *,
    site_url: str | None,
    pages: dict[str, PageSpec],
    repo: Path | None,
    commit: str | None,
    default_epoch: int,
) -> None:
    """Write deterministic per-URL ``<lastmod>`` into ``sitemap.xml`` and list every page.

    CoreForge's ``stamp_sitemap`` (``CF-DEC-010``) canonicalises the URLs and adds the pages
    Quarto left out; the book supplies the dates: the last commit of each page's sources, or
    ``SOURCE_DATE_EPOCH``, never the build clock.
    """

    if not (site / "sitemap.xml").exists() or not site_url:
        return
    fallback = _fallback_epoch(default_epoch)
    cache: dict[tuple[str, ...], str] = {}

    def lastmod(rel: str) -> str:
        spec = pages.get(rel)
        if spec and spec.source_paths:
            source_paths = spec.source_paths
        else:
            stem = rel.removesuffix(".html")
            source_paths = (f"{stem}.qmd", f"{stem}.md", rel) if rel.endswith(".html") else (rel,)
        if source_paths not in cache:
            ts = _git_last_commit_epoch(repo, commit, source_paths)
            cache[source_paths] = _format_lastmod(ts if ts is not None else fallback)
        return cache[source_paths]

    try:
        stamp_sitemap(
            site,
            site_url=site_url,
            lastmod=lastmod,
            exclude=("404.html", "site_libs/", f"{RENDER_DIRECTORY}/"),
        )
    except ElementTree.ParseError as exc:
        raise ValueError(f"cannot parse Quarto sitemap: {exc}") from exc


def _fallback_page_spec(html_file: Path, rel_html: str, book_title: str) -> PageSpec:
    text = html_file.read_text(encoding="utf-8")
    title_match = re.search(r"<title>(.*?)</title>", text, flags=re.IGNORECASE | re.DOTALL)
    raw_title = unescape(title_match.group(1)).replace("\xa0", " ").strip() if title_match else rel_html
    suffix = f" – {book_title}"
    if raw_title.endswith(suffix):
        raw_title = raw_title[: -len(suffix)].strip()
    page_title = re.sub(r"\s+", " ", raw_title) or book_title
    desc = trim_description(f"{page_title} in {book_title}.")
    return PageSpec(rel_html=rel_html, kind="webpage", title=page_title, description=desc)


def apply_book_seo(site: Path, seo: BookSeoContext) -> None:
    """Enrich every HTML page's ``<head>``, stage share card, and stamp ``sitemap.xml``."""

    share = resolve_or_render_share_image(site, seo)
    book_title = str(seo.book.get("title") or "")
    locale = resolve_locale(seo.language, seo.metadata)
    abs_share_url = (
        seo.site_url.rstrip("/") + "/" + quote(share.rel_path, safe="/")
        if (share is not None and seo.site_url)
        else None
    )

    for html_path in sorted(site.rglob("*.html")):
        rel_html = html_path.relative_to(site).as_posix()
        if rel_html.startswith("site_libs/") or rel_html.startswith(f"{RENDER_DIRECTORY}/"):
            continue
        spec = seo.pages.get(rel_html) or _fallback_page_spec(html_path, rel_html, book_title)
        canonical = page_canonical_url(seo.site_url, rel_html)
        share_url = _share_image_url_for_page(share, seo.site_url, rel_html)
        jsonld_blocks = build_jsonld_blocks(
            spec,
            book=seo.book,
            metadata=seo.metadata,
            book_version=seo.book_version,
            author=seo.author,
            language=seo.language,
            site_url=seo.site_url,
            share_image_url=abs_share_url,
        )
        original = html_path.read_text(encoding="utf-8")
        enriched = enrich_html_head(
            original,
            description=spec.description,
            og_type="book" if spec.kind == "home" else "article",
            site_name=book_title,
            locale=locale,
            canonical_url=canonical,
            share_image_url=share_url,
            share_image_alt=share.alt if share else None,
            share_image_width=share.width if share else None,
            share_image_height=share.height if share else None,
            jsonld_blocks=jsonld_blocks,
        )
        html_path.write_text(enriched, encoding="utf-8")

    try:
        stamp_book_sitemap(
            site,
            site_url=seo.site_url,
            pages=seo.pages,
            repo=seo.repo,
            commit=seo.commit,
            default_epoch=seo.source_epoch,
        )
    except ValueError as exc:
        raise BuildError(str(exc)) from exc
