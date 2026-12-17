"""The first pages of the PDF edition, to browse in the browser (``HF-DEC-010``).

At each build the book site gets ``browse/``: DesignForge's viewer (``DF-DEC-007``, mode
``pages``) with the first ``PAGES`` pages of the PDF edition (cover, contents and the start of the
book) as pictures, and each page's words for search and screen readers. The rest of the book is on
the site itself and in the downloads; the library links each edition's ``browse/`` (owner decision
2026-12-17: thirty pages keep each edition light).

Poppler (``pdftoppm``, ``pdftotext``) draws and reads the pages, as it already checks the PDF.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any

BROWSE_DIR = "browse"
PAGES = 30
WIDTH = 900  # px: a 6 x 9 in page at 150 dpi, readable on screen
QUALITY = 60  # JPEG: text pages stay readable at about 150 KB each (about 4 MB for thirty pages)
_TIMEOUT = 300

_LABELS = {
    "en": {"page": "Page", "title": "{title}: first pages"},
    "es": {"page": "Página", "title": "{title}: primeras páginas"},
}


def _labels(language: str) -> dict[str, str]:
    return _LABELS["es"] if str(language or "").lower().startswith("es") else _LABELS["en"]


def _jpeg_size(path: Path) -> tuple[int, int]:
    """Width and height from a JPEG's start-of-frame marker."""

    data = path.read_bytes()
    at = 2
    while at + 9 < len(data):
        if data[at] != 0xFF:
            at += 1
            continue
        marker = data[at + 1]
        length = int.from_bytes(data[at + 2:at + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[at + 7:at + 9], "big"), int.from_bytes(data[at + 5:at + 7], "big")
        at += 2 + length
    raise ValueError(f"{path}: no JPEG frame size")


def _page_words(pdf: Path, last: int) -> list[str]:
    tool = shutil.which("pdftotext")
    if tool is None:
        return []
    words = []
    for number in range(1, last + 1):
        result = subprocess.run([tool, "-f", str(number), "-l", str(number), "-layout", str(pdf), "-"],
                                capture_output=True, text=True, timeout=_TIMEOUT, check=False)
        words.append(" ".join(result.stdout.split()) if result.returncode == 0 else "")
    return words


def browse_manifest(pictures: list[Path], out: Path, words: list[str], *, title: str, language: str,
                    downloads: list[dict[str, str]] | None = None) -> dict[str, Any]:
    labels = _labels(language)
    if len(words) != len(pictures):
        words = ["" for _ in pictures]
    items = []
    for number, (picture, text) in enumerate(zip(pictures, words, strict=True), start=1):
        width, height = _jpeg_size(picture)
        item: dict[str, Any] = {"image": picture.relative_to(out).as_posix(), "width": width, "height": height,
                                "title": f"{labels['page']} {number}"}
        if text:
            item["text"] = text
        items.append(item)
    width, height = items[0]["width"], items[0]["height"]
    manifest: dict[str, Any] = {
        "schema": "designforge.viewer/1",
        "mode": "pages",
        "title": labels["title"].format(title=title),
        "language": (language or "en").replace("_", "-"),
        "aspect": f"{width}:{height}",
        "generator": "HandbookForge",
        "items": items,
    }
    if downloads:
        manifest["downloads"] = downloads
    return manifest


def write_browse(site: Path, pdf: Path, *, title: str, language: str = "en", pages: int = PAGES,
                 downloads: list[dict[str, str]] | None = None) -> int:
    """Write ``browse/`` into the site with the first ``pages`` pages of ``pdf``; return how many.

    Returns 0 and writes nothing when poppler is missing or the PDF has no pages.
    """

    from designforge import viewer

    tool = shutil.which("pdftoppm")
    if tool is None or not pdf.is_file():
        return 0
    out = site / BROWSE_DIR
    if out.exists():
        shutil.rmtree(out)
    with tempfile.TemporaryDirectory(prefix="handbookforge-browse-") as tmp:
        subprocess.run([tool, "-jpeg", "-jpegopt", f"quality={QUALITY}", "-f", "1", "-l", str(pages), "-scale-to-x", str(WIDTH), "-scale-to-y", "-1",
                        str(pdf), str(Path(tmp) / "page")], capture_output=True, check=True, timeout=_TIMEOUT)
        found = sorted(Path(tmp).glob("page-*.jpg"), key=lambda p: int(p.stem.rsplit("-", 1)[1]))
        if not found:
            return 0
        (out / "pages").mkdir(parents=True)
        pictures = []
        for number, path in enumerate(found, start=1):
            target = out / "pages" / f"page-{number:02d}.jpg"
            shutil.move(str(path), str(target))
            pictures.append(target)
    manifest = browse_manifest(pictures, out, _page_words(pdf, len(pictures)), title=title, language=language,
                               downloads=downloads)
    viewer.write_viewer(out, manifest)
    return len(pictures)
