"""Build html."""

from __future__ import annotations
from pathlib import Path
import shutil

from coreforge.reproducible import zip_tree

from . import design
from .book_seo import BookSeoContext, apply_book_seo
from .docx_post import (
    prepare_docx,
)
from .artifacts import omit_sitemap_times

from .build_types import BuildError, PAYLOADS
from .render_resources import RENDER_DIRECTORY

def _one_file(directory: Path, suffix: str) -> Path:
    matches = sorted(directory.rglob(f"*{suffix}"))
    if len(matches) != 1:
        raise BuildError(
            f"expected exactly one {suffix} output under {directory}, found {len(matches)}"
        )
    return matches[0]

def _payload_paths(
    workspace: Path,
    dist: Path,
    epoch: int,
    compresslevel: int | None = 9,
    *,
    seo: BookSeoContext | None = None,
) -> dict[str, Path]:
    output = workspace / "_output"
    if not (output / "index.html").is_file():
        raise BuildError("Quarto did not produce _output/index.html")
    site = dist.parent / "site"
    shutil.copytree(
        output,
        site,
        ignore=shutil.ignore_patterns("*.pdf", "*.docx", "*.epub", "*.typst"),
    )
    # Quarto copies only the font files referenced by the stylesheet. The OFL
    # notices must travel with them, so they are added explicitly before the
    # exact tree is archived and deployed.
    for relative, data in design.font_licenses().items():
        target = site / RENDER_DIRECTORY / "fonts" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    pdf = _one_file(output, ".pdf")
    if seo is not None:
        # The first pages of the PDF edition in the browser (HF-DEC-010): site/browse/.
        from .browse import write_browse

        write_browse(site, pdf, title=str(seo.book.get("title") or "Handbook"), language=seo.language)
    if seo is not None:
        apply_book_seo(site, seo)
    else:
        # Quarto stamps the sitemap with render times; without this the archive differs per build.
        try:
            omit_sitemap_times(site)
        except ValueError as exc:
            raise BuildError(str(exc)) from exc
    zip_tree(site, dist / PAYLOADS["html"], epoch, compresslevel=compresslevel)
    docx = _one_file(output, ".docx")
    shutil.copy2(_one_file(output, ".epub"), dist / PAYLOADS["epub"])
    shutil.copy2(pdf, dist / PAYLOADS["pdf"])
    shutil.copy2(docx, dist / PAYLOADS["docx"])
    prepare_docx(dist / PAYLOADS["docx"], compresslevel=compresslevel)
    return {
        "html": dist / PAYLOADS["html"],
        "pdf": dist / PAYLOADS["pdf"],
        "docx": dist / PAYLOADS["docx"],
        "epub": dist / PAYLOADS["epub"],
        "source": dist / PAYLOADS["source"],
    }
