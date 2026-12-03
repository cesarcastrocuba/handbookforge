"""The packaged semantic design tokens that every renderer must consume.

Colour, type, spacing and contrast rules live in ``design/tokens.json`` so the portal, the book
HTML, the Typst/PDF edition and the DOCX edition cannot drift into separate visual systems. The
module only reads and validates data: it renders nothing, so a caller can adopt the contract
without changing any output.
"""

from __future__ import annotations

from importlib.resources import files as resource_files
import json
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator

from .validation import Issue, load_packaged_schema

SCHEMES: tuple[str, ...] = ("light", "dark", "print")
"""Every surface family a colour role must serve."""

MINIMUM_TEXT_CONTRAST = 4.5
"""WCAG 2.2 AA floor for normal text; token pairs may not declare a lower bound."""

TOKENS_SCHEMA = "design-tokens.schema.json"


def load_tokens(path: Path | None = None) -> dict[str, Any]:
    """Load the packaged tokens, or an explicit file for tests and tooling."""

    if path is None:
        resource = resource_files("handbook_toolkit").joinpath("design", "tokens.json")
        try:
            text = resource.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError(f"packaged design tokens are unreadable: {exc}") from exc
        label = "packaged design tokens"
    else:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"cannot read design tokens {path}: {exc}") from exc
        label = str(path)

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"cannot parse {label}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{label} are not a JSON object")
    return data


def validate_tokens(
    tokens: dict[str, Any], schema: dict[str, Any] | None = None
) -> list[Issue]:
    """Return deterministic issues for a token document; an empty list means valid.

    Validation covers shape, colour syntax, role references and the declared contrast floors. It
    does not inspect rendered output: phase 1 conformance tests compare generated resources with
    these values.
    """

    schema = schema if schema is not None else load_packaged_schema(TOKENS_SCHEMA)
    validator = Draft202012Validator(schema)
    issues = [
        Issue(_pointer(error.absolute_path), error.message)
        for error in sorted(
            validator.iter_errors(tokens),
            key=lambda error: (list(error.absolute_path), error.message),
        )
    ]
    if issues:
        return sorted(issues)
    issues.extend(_reference_issues(tokens))
    issues.extend(_contrast_issues(tokens))
    issues.extend(_callout_contrast_issues(tokens))
    issues.extend(_motion_highlight_issues(tokens))
    motion = tokens["motion"]
    if motion["reveal_ms"] + motion["stagger_ms"] * motion["stagger_limit"] > 300:
        issues.append(Issue("$.motion", "card stagger exceeds the 300 ms budget"))
    return sorted(issues)


def relative_luminance(value: str) -> float:
    """Return the WCAG relative luminance of a ``#RRGGBB`` colour."""

    digits = value.strip().lstrip("#")
    if len(digits) != 6:
        raise ValueError(f"expected a #RRGGBB colour, got {value!r}")
    try:
        channels = [int(digits[index:index + 2], 16) / 255 for index in (0, 2, 4)]
    except ValueError as exc:
        raise ValueError(f"expected a #RRGGBB colour, got {value!r}") from exc
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(foreground: str, background: str) -> float:
    """Return the WCAG contrast ratio between two ``#RRGGBB`` colours."""

    lighter, darker = sorted(
        (relative_luminance(foreground), relative_luminance(background)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


def _pointer(parts: Iterable[Any]) -> str:
    rendered = "$"
    for part in parts:
        rendered += f"[{part}]" if isinstance(part, int) else f".{part}"
    return rendered


def _reference_issues(tokens: dict[str, Any]) -> list[Issue]:
    roles = set(tokens["color"])
    issues = []
    for index, pair in enumerate(tokens["contrast"]):
        for field in ("foreground", "background"):
            if pair[field] not in roles:
                issues.append(
                    Issue(
                        f"$.contrast[{index}].{field}",
                        f"unknown colour role: {pair[field]}",
                    )
                )
    return issues


def _contrast_issues(tokens: dict[str, Any]) -> list[Issue]:
    issues = []
    colours = tokens["color"]
    for index, pair in enumerate(tokens["contrast"]):
        minimum = pair["minimum"]
        if minimum < MINIMUM_TEXT_CONTRAST:
            issues.append(
                Issue(
                    f"$.contrast[{index}].minimum",
                    f"{minimum}:1 is below the {MINIMUM_TEXT_CONTRAST}:1 text floor",
                )
            )
        foreground = colours.get(pair["foreground"], {})
        background = colours.get(pair["background"], {})
        for scheme in pair["schemes"]:
            if scheme not in foreground or scheme not in background:
                continue
            ratio = contrast_ratio(foreground[scheme], background[scheme])
            if ratio + 1e-9 < minimum:
                issues.append(
                    Issue(
                        f"$.contrast[{index}].{scheme}",
                        f"{pair['name']} is {ratio:.2f}:1, below the required {minimum}:1",
                    )
                )
    return issues


def _motion_highlight_issues(tokens: dict[str, Any]) -> list[Issue]:
    """The cover's brightest sweep frame must still meet the text contrast floor."""
    issues = []
    alpha = tokens["motion"]["highlight_percent"] / 100
    for scheme in ("light", "dark"):
        foreground = tokens["color"]["on_solid"][scheme]
        background = tokens["color"]["accent_solid"][scheme]
        # The CSS gradient uses an sRGB white/text-color overlay, not a linear-light mix.
        mixed = "#" + "".join(f"{round(int(background[i:i + 2], 16) * (1 - alpha) + int(foreground[i:i + 2], 16) * alpha):02X}"
                             for i in (1, 3, 5))
        ratio = contrast_ratio(foreground, mixed)
        if ratio < MINIMUM_TEXT_CONTRAST:
            issues.append(Issue("$.motion.highlight_percent",
                                f"{scheme} cover highlight is {ratio:.2f}:1, below {MINIMUM_TEXT_CONTRAST}:1"))
    return issues


# Web font assets, relative to ``render_data/fonts``. Each tuple is
# (CSS family, relative path, weight, style).
WEB_FONTS: tuple[tuple[str, str, int, str], ...] = (
    ("Inter", "inter/Inter-Regular.woff2", 400, "normal"),
    ("Inter", "inter/Inter-SemiBold.woff2", 600, "normal"),
    ("Inter", "inter/Inter-Bold.woff2", 700, "normal"),
    ("Inter", "inter/Inter-Italic.woff2", 400, "italic"),
    ("Inter", "inter/Inter-BoldItalic.woff2", 700, "italic"),
    ("Handbook Mono", "jetbrains-mono/HandbookMono-Regular.woff2", 400, "normal"),
    ("Handbook Mono", "jetbrains-mono/HandbookMono-Bold.woff2", 700, "normal"),
    ("Handbook Mono", "jetbrains-mono/HandbookMono-Italic.woff2", 400, "italic"),
)

LEGACY_ALIASES = (
    "--paper: var(--canvas);",
    "--ink: var(--text);",
    "--line: var(--border);",
    "--accent-ink: var(--on-solid);",
    "--soft: var(--surface);",
    "--shelf: var(--border);",
    "--warn: {warn};",
)
"""Portal variable names kept during the migration to semantic roles."""

BOOTSTRAP_ALIASES = (
    "--bs-body-bg: var(--canvas);",
    "--bs-body-color: var(--text);",
    "--bs-heading-color: var(--heading);",
    "--bs-link-color: var(--accent);",
    "--bs-link-hover-color: var(--accent);",
    "--bs-link-color-rgb: var(--accent-rgb);",
    "--bs-link-hover-color-rgb: var(--accent-rgb);",
    "--bs-border-color: var(--border);",
    "--bs-body-font-family: var(--font-sans);",
    "--bs-body-font-size: var(--body-size);",
    "--bs-body-line-height: var(--body-line);",
)
"""Quarto's Bootstrap layer reads these names; mapping them keeps its chrome on brand."""


def font_assets() -> dict[str, bytes]:
    """Return the packaged WOFF2 files keyed by their path below ``render_data/fonts``."""

    package = resource_files("handbook_toolkit").joinpath("render_data", "fonts")
    return {relative: package.joinpath(*relative.split("/")).read_bytes()
            for _family, relative, _weight, _style in WEB_FONTS}


def font_licenses() -> dict[str, bytes]:
    """Return the OFL license files that must travel with the web fonts."""

    package = resource_files("handbook_toolkit").joinpath("render_data", "fonts")
    return {
        "inter/OFL.txt": package.joinpath("inter", "OFL.txt").read_bytes(),
        "jetbrains-mono/OFL.txt": package.joinpath("jetbrains-mono", "OFL.txt").read_bytes(),
    }


def font_face_css(prefix: str) -> str:
    """Return ``@font-face`` rules whose URLs are relative to *prefix* (same origin only)."""

    comment = (
        "/* Web fonts: Inter (Inter 4.1 subset, SIL OFL 1.1, "
        f"{prefix}inter/OFL.txt); Handbook Mono (JetBrains Mono subset, SIL OFL 1.1, "
        f"{prefix}jetbrains-mono/OFL.txt). */"
    )
    rules = []
    for family, relative, weight, style in WEB_FONTS:
        rules.append(
            '@font-face{font-family:"%s";src:url("%s%s") format("woff2");'
            "font-weight:%d;font-style:%s;font-display:swap}"
            % (family, prefix, relative, weight, style)
        )
    return comment + "\n" + "\n".join(rules)


def css_variables(scheme: str) -> str:
    """Return the semantic custom properties for one scheme."""

    tokens = load_tokens()
    declarations = [f"--{role.replace('_', '-')}: {values[scheme]};"
                    for role, values in tokens["color"].items()]
    for name, callout in tokens.get("callout", {}).items():
        for part in ("accent", "tint"):
            declarations.append(
                f"--callout-{name}-{part}: {callout[part][scheme]};"
            )
    body = tokens["type"]["body"]
    code = tokens["type"]["code"]
    def rgb(value: str) -> str:
        value = value.lstrip("#")
        return f"{int(value[0:2], 16)}, {int(value[2:4], 16)}, {int(value[4:6], 16)}"

    declarations += [
        f"--font-sans: {body['web_family']};",
        f"--font-display: {tokens['type']['display']['web_family']};",
        f"--font-mono: {code['web_family']};",
        f"--accent-rgb: {rgb(tokens['color']['accent'][scheme])};",
        f"--accent-solid-rgb: {rgb(tokens['color']['accent_solid'][scheme])};",
        f"--body-size: {body['web_size_px']}px;",
        f"--body-line: {body['line_height']};",
        f"--display-size: {tokens['type']['display']['web_size_px']}px;",
        f"--code-size: {code['web_size_px']}px;",
        f"--measure: {body['measure_ch']}ch;",
        f"--space-unit: {tokens['space']['unit_px']}px;",
        f"--section: {tokens['space']['section_px']}px;",
        f"--control-radius: {tokens['radius']['control_px']}px;",
        f"--card-radius: {tokens['radius']['card_px']}px;",
    ]
    declarations += [f"--web-{name.replace('_', '-')}: {value}{'px' if name.endswith('_px') else 'rem' if name.endswith('_rem') else 'vw' if name.endswith('_vw') else 'ch' if name.endswith('_ch') else ''};"
                     for name, value in tokens["web"].items()]
    declarations += [f"--{name.replace('_', '-')}: {value}px;"
                     for name, value in tokens["radius"].items() if name not in {"control_px", "card_px"}]
    return "\n".join(declarations)


# The shared scale (change 0129, docs/design.md "Shared scale"). Rules written from change 0129 on use
# these custom properties; the role names in BOOK_METRICS and READING_METRICS are the released
# geometry and move onto the scale when their component is redesigned.
SCALE = {
    "space-1": ".25rem", "space-2": ".5rem", "space-3": ".75rem", "space-4": "1rem",
    "space-5": "1.25rem", "space-6": "1.5rem", "space-8": "2rem", "space-10": "2.5rem",
    "text-xs": ".75rem", "text-sm": ".8125rem", "text-base": ".9375rem", "text-md": "1rem",
    "text-lg": "1.125rem", "text-xl": "1.375rem",
    "weight-regular": "400", "weight-medium": "600", "weight-bold": "700",
    "z-raised": "1", "z-drawer-backdrop": "1050", "z-drawer": "1055", "z-bar": "1100",
    "z-progress": "2000", "z-dialog": "3000",
}


def scale_css() -> str:
    """The scheme-independent scale as custom properties on the root."""

    return ":root{" + "".join(f"--{name}:{value};" for name, value in SCALE.items()) + "}"


def _aliases(scheme: str) -> str:
    warn = {"light": "#8A4B12", "dark": "#E7B071", "print": "#8A4B12"}[scheme]
    return "\n".join(alias.format(warn=warn) for alias in LEGACY_ALIASES)


# Geometry inherited from the released book layout, named by role (change 0129). Palette and type
# roles remain tokens. New rules use the scale in SCALE_CSS instead of adding a name here.
BOOK_METRICS = {
    'gap-md': '1rem',
    'gap-lg': '1.25rem',
    'gap-xs': '0.45rem',
    'text-caption': '0.9rem',
    'rule': '1px',
    'pad-tight': '0.55rem',
    'pad-cell-x': '0.75rem',
    'gap-sm': '0.5rem',
    'list-indent': '1.1rem',
    'pad-phone-cell-y': '0.4rem',
    'navbar-max': '1300px',
    'navbar-height': '56px',
    'text-brand': '1.02rem',
    'tracking-brand': '-.01em',
    'gap-2xs': '.2rem',
    'nav-link-pad': '.55rem',
    'text-nav': '.84rem',
    'text-small': '.8rem',
    'title-block-top': '1.4rem',
    'title-block-bottom': '1.2rem',
    'heading-min': 'var(--web-heading-min-rem)',
    'heading-fluid': 'var(--web-heading-fluid-vw)',
    'heading-max': 'var(--web-heading-max-rem)',
    'subtitle-measure': '62ch',
    'text-min': '.75rem',
    'touch-target-min': '24px',
    'underline-offset': '.2em',
    'tracking-label': '.1em',
    'text-sidebar': '.82rem',
    'rule-strong': '2px',
    'caption-gap': '.45rem',
    'edge': '4px',
    'text-list-heading': '1.35rem',
    'pad-code-y': '.7rem',
    'list-column': '22rem',
    'gap-3xs': '.35rem',
    'gap-xl': '1.5rem',
    'bp-phone': '600px',
    'touch-target': '44px',
    'touch-target-overhang': '-4px',
    'bp-navbar-collapse': '991.98px',
    'bp-navbar-wide': '992px',
    'phone-cell-min': '5.25em',
    'icon-sm': '14px',
    'phone-row-label-min': '7em',
    'palette-width': '46rem',
    'palette-max-height': '70vh',
    'viewport-height': '100dvh',
    'chapter-rail-width': '250px',
    'bp-chapter-stack': '860px',
}


def book_layout_css() -> str:
    """Expand the packaged layout using central design measurements."""
    css = resource_files("handbook_toolkit").joinpath("render_data/html/handbook.css").read_text()
    for name, value in BOOK_METRICS.items():
        css = css.replace("{{" + name + "}}", value)
    return scale_css() + "\n" + css


def portal_theme_css() -> str:
    """Return the portal stylesheet preamble: same-origin fonts plus both schemes."""

    light = (
        f":root{{\n{css_variables('light')}\n{_aliases('light')}\n}}\n"
        "body{font-family:var(--font-sans);font-size:var(--body-size);color:var(--text);"
        "background:var(--canvas);line-height:var(--body-line)}"
    )
    dark = f":root{{\n{css_variables('dark')}\n{_aliases('dark')}\n}}"
    return (
        font_face_css("fonts/")
        + "\n"
        + light
        + "\n@media(prefers-color-scheme:dark){\n"
        + dark
        + "\n}"
    )


def book_theme_css() -> str:
    """Return the book stylesheet preamble for Quarto's light/dark toggle.

    Quarto puts ``quarto-light``/``quarto-dark`` on ``<body>``; the media query keeps a
    no-JavaScript reader on the operating-system preference.
    """

    light = f":root{{\n{css_variables('light')}\n{chr(10).join(BOOTSTRAP_ALIASES)}\n}}"
    return (
        font_face_css("../fonts/")
        + "\n"
        + light
        + "\nbody.quarto-dark{\n"
        + css_variables("dark")
        + "\n"
        + "\n".join(BOOTSTRAP_ALIASES)
        + "\n}\n@media(prefers-color-scheme:dark){body:not(.quarto-light){\n"
        + css_variables("dark")
        + "\n"
        + "\n".join(BOOTSTRAP_ALIASES)
        + "\n}}"
    )


def typst_preamble() -> str:
    """Return Typst constants for the print scheme; included before the theme file."""

    tokens = load_tokens()
    colour = {role: values["print"] for role, values in tokens["color"].items()}
    lines = [
        '// Generated from design/tokens.json. Do not edit.',
        f'#let hb-font = ("{tokens["type"]["brand"]["text_family"]}",)',
        f'#let hb-display-font = ("{tokens["type"]["brand"]["display_family"]}",)',
        f'#let hb-code-font = ("{tokens["type"]["code"]["print_family"]}",)',
    ]
    lines.append(f'#let hb-body-size = {tokens["type"]["body"]["print_size_pt"]:g}pt')
    lines.append(f'#let hb-card-radius = {tokens["radius"]["card_px"] * 0.75:g}pt')
    for role, value in colour.items():
        name = role.replace("_", "-")
        lines.append(f'#let hb-{name} = rgb("{value}")')
    for name, callout in tokens.get("callout", {}).items():
        for part in ("accent", "tint"):
            lines.append(
                f'#let hb-callout-{name}-{part} = rgb("{callout[part]["print"]}")'
            )
    return "\n".join(lines) + "\n"


def docx_values() -> dict[str, str]:
    """Return the DOCX style values: metric-compatible family names and print colours."""

    tokens = load_tokens()
    brand = tokens["type"]["brand"]
    colour = {role: values["print"] for role, values in tokens["color"].items()}
    return {
        "body_font": brand["docx_text_family"],
        "display_font": brand["docx_display_family"],
        "code_font": tokens["type"]["code"]["print_family"],
        "ink": colour["text"],
        "muted": colour["muted"],
        "accent": colour["accent"],
        "rule": colour["border"],
        "heading": colour["heading"],
        "canvas": colour["canvas"],
        "surface": colour["surface"],
        "on_solid": colour["on_solid"],
        "accent_solid": colour["accent_solid"],
        **{f"callout_{kind}_{part}": values[part]["print"]
           for kind, values in tokens["callout"].items() for part in ("accent", "tint")},
    }



def docx_callout_styles() -> dict[str, dict[str, str]]:
    """Names shared by the reference generator and staged Pandoc filter."""
    return {kind: {part: f"Callout {kind.title()} {part.title()}"
                   for part in ("title", "body")}
            for kind in load_tokens()["callout"]}


def book_scss(scheme: str) -> str:
    """Generate deterministic Bootstrap/Quarto defaults for the same base theme."""
    tokens = load_tokens()
    colors = {name: values[scheme] for name, values in tokens["color"].items()}
    variables = {"web-font-path": "false",
                 "navbar-padding-y": "0.5rem",
                 "border-color": colors["chrome_rule"],
                 "body-bg": colors["canvas"], "body-color": colors["text"],
                 "code-bg": colors["code"], "code-color": colors["text"],
                 "code-block-bg": colors["code"],
                 "link-color": colors["accent"], "navbar-bg": colors["canvas"],
                 "navbar-fg": colors["text"], "sidebar-bg": colors["canvas"],
                 "sidebar-fg": colors["text"], "headings-color": colors["heading"],
                 "font-family-sans-serif": '"Inter"',
                 "font-family-monospace": '"Handbook Mono"',
                 "headings-font-family": '"Inter"'}
    for kind, roles in tokens["callout"].items():
        if kind != "review":
            variables["callout-color-" + kind] = roles["accent"][scheme]
    web = tokens["web"]
    variables.update({
        "enable-rounded": "true",
        "font-size-root": f"{web['root_px']}px",
        "btn-border-radius": f"{tokens['radius']['control_px']}px",
        "btn-border-radius-sm": f"{tokens['radius']['control_px']}px",
        "btn-border-radius-lg": f"{tokens['radius']['card_px']}px",
        "border-radius": f"{tokens['radius']['control_px']}px",
        "border-radius-sm": f"{tokens['radius']['control_px']}px",
        "border-radius-lg": f"{tokens['radius']['card_px']}px",
        "font-size-base": f"{tokens['type']['body']['web_size_px'] / web['root_px']}rem",
        "line-height-base": tokens["type"]["body"]["line_height"],
        "h1-font-size": f"clamp({web['heading_min_rem']}rem, {web['heading_fluid_vw']}vw, {web['heading_max_rem']}rem)",
        "h2-font-size": f"{web['section_px']}px",
        "h3-font-size": f"{web['card_title_px']}px",
        "btn-font-size": f"{web['button_px']}px",
        "btn-font-weight": web["button_weight"],
        "btn-padding-y": f"{web['button_y_px']}px",
        "btn-padding-x": f"{web['button_x_px']}px",
    })
    return ("/*-- scss:defaults --*/\n" +
            "\n".join(f"${name}: {value};" for name, value in sorted(variables.items())) +
            "\n/*-- scss:rules --*/\n")


READING_METRICS = {"focus-width": "3px", "focus-offset": "3px", "progress-height": "3px",
                   "cover-space": "1rem", "cover-radius": "var(--control-radius)",
                   "favicon-viewbox": "0 0 64 64",
                   "nav-phone-max": "768px", "nav-phone-bar": "48px",
                   "nav-phone-line": "2px", "nav-phone-top": "50px",
                   "nav-phone-pad": "10px", "nav-phone-target": "44px",
                   "nav-phone-title": "13px", "nav-phone-font": "13px",
                   "nav-phone-icon": "18px", "nav-phone-bottom": "64px",
                   "nav-phone-blur": "6px",
                   "nav-dots-height": "28px", "nav-dots-pad": "6px", "nav-dots-font": "12px",
                   "nav-target-min": "24px", "nav-site-icon": "16px", "nav-tool-overhang": "-4px", "underline-offset": ".2em",
                   "nav-sidebar-mark-w": "14px", "nav-sidebar-mark-h": "12px",
                   "nav-sidebar-radius": "3px", "nav-sidebar-gap": "6px",
                   "nav-sidebar-count": "12px", "nav-sidebar-number": ".75rem",
                   "nav-sidebar-dot": "8px", "nav-sidebar-dot-border": "1.5px", "nav-sidebar-check": "14px", "nav-sidebar-tick-w": "4px", "nav-sidebar-tick-h": "7px", "nav-sidebar-count-w": "3ch",
                   "nav-sidebar-current": "3px", "nav-sidebar-progress": "6px",
                   "nav-sidebar-progress-radius": "3px",
                   "nav-sidebar-progress-pad": "10px",
                   "nav-sidebar-progress-font": "12.5px",
                   "nav-sidebar-box": "8px", "nav-phone-border": "1px",
                   "nav-sidebar-indent": "22px", "nav-sidebar-pad": "10px",
                   "guide-sidebar": "240px", "guide-gap": "32px",
                   "guide-top": "84px", "guide-max": "1320px",
                   "guide-phone": "280px", "guide-heading": "12px",
                   "guide-title": "13px", "guide-sub": "12.5px",
                   "guide-item-pad": "6px", "guide-sub-pad": "4px",
                   "guide-indent": "14px", "guide-sub-indent": "18px",
                   "guide-pad": "10px", "guide-tracking": ".06em",
                   "guide-phone-width": "86vw",
                   "guide-tablet-min": "769px", "guide-tablet-max": "991.98px",
                   "guide-wide": "992px"}


def table_scrollers_js() -> str:
    """The reading-site script that keeps only overflowing table wrappers in the tab order."""
    return resource_files("handbook_toolkit").joinpath(
        "render_data/html/table-scrollers.js").read_text()

def theme_transition_js() -> str:
    """The reading-site and portal script that reveals a theme change in a circle."""
    return resource_files("handbook_toolkit").joinpath(
        "render_data/html/theme-transition.js").read_text()

def page_transition_js() -> str:
    """The reading-site and portal script that skips transitions for canonicalized hash links."""
    return resource_files("handbook_toolkit").joinpath(
        "render_data/html/page-transition.js").read_text()


def reading_css() -> str:
    """Expand the packaged reading controls from central geometry and motion tokens."""
    css = resource_files("handbook_toolkit").joinpath("render_data/html/reading.css").read_text()
    tokens = load_tokens()
    values = dict(READING_METRICS)
    for name, value in tokens["motion"].items():
        if isinstance(value, dict):
            continue
        key = "motion-" + name.replace("_", "-")
        values[key] = str(value) + ("ms" if name.endswith("_ms") else "px" if name.endswith("_px") else "")
    shadow = tokens["motion"]["shadow"]
    red, green, blue = (int(shadow["color"][offset:offset + 2], 16) for offset in (1, 3, 5))
    geometry = " ".join(str(shadow[name]) + "px" for name in ("x_px", "y_px", "blur_px", "spread_px"))
    values["motion-shadow"] = geometry + f" rgb({red} {green} {blue} / {shadow['alpha']})"
    for name, value in values.items():
        css = css.replace("{{" + name + "}}", value)
    return scale_css() + "\n" + css


def favicon_svg() -> str:
    """Render the toolkit's original book mark from approved light palette roles."""
    svg = resource_files("handbook_toolkit").joinpath("render_data/html/favicon.svg").read_text()
    colors = load_tokens()["color"]
    for role in ("accent_solid", "on_solid"):
        svg = svg.replace("{{" + role + "}}", colors[role]["light"])
    return svg.replace("{{viewbox}}", READING_METRICS["favicon-viewbox"])


def example_figure_svg() -> str:
    """Generate original template artwork with portable, token-derived print colors."""
    svg = resource_files("handbook_toolkit").joinpath("render_data/figures/section-structure.svg").read_text()
    for role in ("canvas", "text"):
        svg = svg.replace("{{" + role + "}}", load_tokens()["color"][role]["print"])
    return svg


def _callout_contrast_issues(tokens: dict[str, Any]) -> list[Issue]:
    """Callout titles use their accent on their tint, including small web titles."""
    issues = []
    for name, role in tokens["callout"].items():
        for scheme in SCHEMES:
            ratio = contrast_ratio(role["accent"][scheme], role["tint"][scheme])
            if ratio < MINIMUM_TEXT_CONTRAST:
                issues.append(Issue(f"$.callout.{name}.{scheme}",
                                    f"title contrast {ratio:.2f}:1 is below the required {MINIMUM_TEXT_CONTRAST}:1"))
    return issues


PORTAL_METRICS = {'rule': '1px', 'column': '1180px', 'gutter': '24px', 'gap': '20px',
                  'cover': '130px', 'cover-small': '104px', 'cover-padding': '14px 12px', 'cover-padding-small': '12px 8px',
                  'card-padding': '20px', 'card-min': '30rem', 'control': '28px',
                  'phone': '600px', 'cover-title': '14px',
                  'tracking': '.12em', 'eyebrow-tracking': '.14em', 'title-top': '10px', 'chip-gap': '6px', 'rhythm': '12px', 'link-gap': '14px', 'toolbar-space': '16px', 'inset': '8px', 'control-inset': '3px', 'target': '24px', 'tag-inset': '2px', 'guide-min': '18rem', 'guide-space': '28px',
                  'action-gap': '10px', 'action-height': '44px', 'icon-shift': '-4px', 'rule-strong': '3px', 'star-gap': '6px',
                  'tag-inset-x': '6px', 'feature-min': '10.5rem', 'owner-min': '10rem', 'edition-min': '8rem',
                  'step-min': '8rem', 'mark': '32px', 'lead': '17px', 'star-icon': '14px', 'navbar-collapse': '991.98px',
                  'columns-three': '880px', 'columns-four': '1140px', 'band-wide': '900px',
                  'journey-wide': '1100px',
                  'wide': '992px', 'stack': '700px', 'tight': '4px', 'rule-thin': '2px',
                  'transit-track-top': '27px', 'transit-track': '6px', 'transit-track-radius': '3px',
                  'transit-dot': '60px', 'transit-dot-border': '5px', 'transit-dot-gap': '10px',
                  'transit-icon': '26px', 'transit-dot-phone': '40px', 'transit-line-phone': '17px',
                  'transit-dot-border-phone': '4px', 'transit-icon-phone': '18px',
                  'edition-source': '180px', 'edition-indent': '46px', 'edition-badge': '44px',
                  'edition-badge-height': '52px', 'edition-badge-notch': '14px',
                  'edition-line': '40px', 'check-column': '22px', 'check-box': '20px',
                  'check-radius': '5px', 'check-tick': '9px', 'check-tick-short': '5px',
                  'check-tick-stroke': '2.5px', 'tree-gap': '18px', 'tree-marker': '20px',
                  'tree-marker-font': '11px',
                  'hero-top': '56px', 'hero-bottom': '40px', 'hero-gap': '40px', 'hero-split': '860px',
                  'hero-title-min': '2rem', 'hero-title-fluid': '3.75vw', 'hero-title-max': '3rem',
                  'hero-title-tracking': '-.025em', 'hero-space': '28px', 'hero-fact': '1.25rem',
                  'hero-fact-phone': '1.05rem', 'hero-fact-gap': '28px', 'shelf-height': '340px',
                  'shelf-book': '190px', 'shelf-drop': '34px', 'shelf-lift': '60px', 'shelf-shadow-y': '18px',
                  'shelf-shadow-blur': '28px', 'shelf-cover-padding': '18px 16px', 'shelf-title': '1.05rem',
                  'path-icon': '24px', 'path-padding': '20px 22px', 'path-nudge': '3px',
                  'kicker-tracking': '.06em', 'underline-offset': '.2em', 'path-motion': '.2s', 'hero-lede-measure': '46ch',
                  'focus-width': '3px', 'focus-offset': '3px'}


def portal_layout_css() -> str:
    """Expand portal-only geometry; the shared book theme supplies type and palette."""
    css=resource_files('handbook_toolkit').joinpath('render_data/portal/portal.css').read_text()
    for name,value in PORTAL_METRICS.items():
        css=css.replace('{{'+name+'}}',value)
    return css
