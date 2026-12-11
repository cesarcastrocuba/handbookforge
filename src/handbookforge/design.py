"""The Handbook look, from DesignForge.

The tokens, stylesheets, scripts, fonts, DOCX and Typst references moved to DesignForge with their
history (CoreForge ``CF-DEC-005``); HandbookForge installs a released DesignForge and keeps only
this module, so existing ``handbookforge.design`` callers keep working. The books use the default
``handbook`` theme. Only the template artwork below is HandbookForge's own: it is book content.
"""

from __future__ import annotations

from importlib.resources import files as resource_files

from designforge.assets import asset_bytes, asset_dir, asset_text
from designforge.design import (
    BOOK_METRICS,
    BOOTSTRAP_ALIASES,
    LEGACY_ALIASES,
    MINIMUM_TEXT_CONTRAST,
    PORTAL_METRICS,
    READING_METRICS,
    SCALE,
    SCHEMES,
    TOKENS_SCHEMA,
    WEB_FONTS,
    book_layout_css,
    book_scss,
    book_theme_css,
    contrast_ratio,
    css_variables,
    docx_callout_styles,
    docx_values,
    favicon_svg,
    font_assets,
    font_face_css,
    font_licenses,
    load_tokens,
    page_transition_js,
    portal_layout_css,
    portal_theme_css,
    reading_css,
    relative_luminance,
    scale_css,
    table_scrollers_js,
    theme_transition_js,
    typst_preamble,
    validate_tokens,
)

__all__ = [
    "BOOK_METRICS",
    "BOOTSTRAP_ALIASES",
    "LEGACY_ALIASES",
    "MINIMUM_TEXT_CONTRAST",
    "PORTAL_METRICS",
    "READING_METRICS",
    "SCALE",
    "SCHEMES",
    "TOKENS_SCHEMA",
    "WEB_FONTS",
    "asset_bytes",
    "asset_dir",
    "asset_text",
    "book_layout_css",
    "book_scss",
    "book_theme_css",
    "contrast_ratio",
    "css_variables",
    "docx_callout_styles",
    "docx_values",
    "example_figure_svg",
    "favicon_svg",
    "font_assets",
    "font_face_css",
    "font_licenses",
    "load_tokens",
    "page_transition_js",
    "portal_layout_css",
    "portal_theme_css",
    "reading_css",
    "relative_luminance",
    "scale_css",
    "table_scrollers_js",
    "theme_transition_js",
    "typst_preamble",
    "validate_tokens",
]


def example_figure_svg() -> str:
    """Generate original template artwork with portable, token-derived print colors."""
    svg = resource_files("handbookforge").joinpath("render_data/figures/section-structure.svg").read_text()
    for role in ("canvas", "text"):
        svg = svg.replace("{{" + role + "}}", load_tokens()["color"][role]["print"])
    return svg
