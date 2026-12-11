"""Stage installed Quarto resources into a private build workspace."""

from importlib.resources import files
from pathlib import Path
import shutil
import json
from .design import asset_bytes, docx_callout_styles, book_layout_css, reading_css, favicon_svg

# The look (stylesheets, scripts, fonts, DOCX and Typst references) comes from DesignForge; the
# Lua filters are HandbookForge's own.
DESIGNFORGE_FOLDERS = ("html/", "fonts/", "docx/", "typst/")

# The staged resources sit inside the rendered project, and the stylesheets, fonts and favicon
# are served from this directory. Its name must not start with a dot: static hosts (GitHub Pages
# among them) do not publish hidden paths, and the site would load without styles.
RENDER_DIRECTORY = "handbook-render"

RESOURCE_NAMES = (
    "filters/index-resources.lua",
    "filters/table-layout.lua",
    "filters/float-leadins.lua",
    "filters/task-checkbox.lua",
    "filters/docx-callouts.lua",
    "filters/front-crossrefs.lua",
    "typst/callout-breakable.typ",
    "typst/table-fit.typ",
    "typst/handbook-typst.typ",
    "typst/typst-show.typ",
    "docx/reference.docx",
    "html/handbook.css",
    "html/reading.css",
    "html/table-scrollers.js",
    "html/reading-nav.js",
    "html/search-palette.js",
    "html/chapter-header.js",
    "html/theme-transition.js",
    "html/page-transition.js",
    "html/favicon.svg",
    "fonts/inter/Inter-Regular.ttf",
    "fonts/inter/Inter-Bold.ttf",
    "fonts/inter/Inter-Italic.ttf",
    "fonts/inter/Inter-BoldItalic.ttf",
    "fonts/inter/Inter-Regular.woff2",
    "fonts/inter/Inter-SemiBold.woff2",
    "fonts/inter/Inter-Bold.woff2",
    "fonts/inter/Inter-Italic.woff2",
    "fonts/inter/Inter-BoldItalic.woff2",
    "fonts/inter/OFL.txt",
    "fonts/jetbrains-mono/JetBrainsMono-Regular.ttf",
    "fonts/jetbrains-mono/JetBrainsMono-Bold.ttf",
    "fonts/jetbrains-mono/JetBrainsMono-Italic.ttf",
    "fonts/jetbrains-mono/OFL.txt",
    "fonts/jetbrains-mono/HandbookMono-Regular.woff2",
    "fonts/jetbrains-mono/HandbookMono-Bold.woff2",
    "fonts/jetbrains-mono/HandbookMono-Italic.woff2",
)


def stage_render_resources(destination: Path) -> dict[str, Path]:
    """Copy packaged resources to a new directory, including from zip installs.

    The caller owns a private build workspace. Existing paths are never replaced;
    a failed copy removes only the directory created by this call.
    """
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.mkdir(parents=True)
    try:
        package = files("handbookforge").joinpath("render_data")
        staged = {}
        for name in RESOURCE_NAMES:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if name.startswith(DESIGNFORGE_FOLDERS):
                target.write_bytes(asset_bytes(name))
            else:
                target.write_bytes(package.joinpath(*name.split("/")).read_bytes())
            if name == "filters/docx-callouts.lua":
                entries = ",\n".join(
                    "  [%s] = {title = %s, body = %s}" % (json.dumps(kind), json.dumps(names["title"]), json.dumps(names["body"]))
                    for kind, names in docx_callout_styles().items()
                )
                target.write_text(target.read_text().replace("local styles = {}", "local styles = {\n" + entries + "\n}"))
            if name == "html/handbook.css":
                target.write_text(book_layout_css(), encoding="utf-8")
            if name == "html/reading.css":
                target.write_text(reading_css(), encoding="utf-8")
            if name == "html/favicon.svg":
                target.write_text(favicon_svg(), encoding="utf-8")
            staged[name] = target
        return staged
    except Exception:
        shutil.rmtree(destination)
        raise
