#!/usr/bin/env python3
"""Generate the portal's 1200 x 630 Open Graph image from the packaged design.

The image is committed at ``tools/src/handbook_toolkit/render_data/portal/og-image.png`` and
copied into every portal build; this script is the source of truth for it. It uses only the
packaged Inter typeface and the semantic colour tokens, so there is no third-party asset.

Run from the repository root after ``pip install -e tools`` and
``pip install -r tools/scripts/requirements-image.txt``:

    python tools/scripts/generate_portal_og_image.py

Pillow 11.3.0 is pinned in ``tools/scripts/requirements-image.txt``; it is only needed to regenerate
the committed image.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from handbook_toolkit import design

WIDTH, HEIGHT = 1200, 630
MARGIN = 80


def main() -> Path:
    tokens = design.load_tokens()
    colour = tokens["color"]
    fonts = Path(design.__file__).parent / "render_data" / "fonts" / "inter"

    image = Image.new("RGB", (WIDTH, HEIGHT), colour["canvas"]["light"])
    draw = ImageDraw.Draw(image)

    # The accent band and rule use the same solid accent as the portal chrome.
    draw.rectangle((0, 0, WIDTH, 14), fill=colour["accent_solid"]["light"])
    title_font = ImageFont.truetype(fonts / "Inter-Bold.ttf", 104)
    body_font = ImageFont.truetype(fonts / "Inter-Regular.ttf", 36)
    small_font = ImageFont.truetype(fonts / "Inter-Regular.ttf", 26)

    draw.text((MARGIN, 150), "Handbook Hub", font=title_font, fill=colour["heading"]["light"])
    draw.rectangle((MARGIN, 316, MARGIN + 132, 324), fill=colour["accent_solid"]["light"])
    draw.text((MARGIN, 356), "Independent technical handbooks", font=body_font,
              fill=colour["muted"]["light"])
    draw.text((MARGIN, 408), "published as verified releases.", font=body_font,
              fill=colour["muted"]["light"])
    draw.text((MARGIN, 520), "cesarcastrocuba.github.io/handbooks-hub", font=small_font,
              fill=colour["accent"]["light"])

    target = Path(design.__file__).parent / "render_data" / "portal" / "og-image.png"
    image.save(target, format="PNG", optimize=True)
    return target


if __name__ == "__main__":
    print(main())
