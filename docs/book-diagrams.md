# Book diagrams: `handbookforge diagrams`

**Status:** Implemented in `0.30.0` (DiagramForge `0.2.0`, `DG-DEC-002`).

Books draw their figures with Graphviz and, from `0.54.0` (DiagramForge `0.13.0`, `DG-DEC-014`),
with DiagramForge's diagram types: a timeline, a pyramid, bars against a threshold, a swimlane. One renderer, `diagramforge.graphviz`, replaces the copies
of `scripts/render_diagrams.py` that each book carried; HandbookForge installs it (pinned to a
DiagramForge release) and runs it as `handbookforge diagrams`.

## Layout

| Path | What it holds |
| --- | --- |
| `assets/diagrams/src/*.dot` | The Graphviz sources: structure only (nodes, edges, clusters, labels). No colours, fonts or sizes; at most one node per figure with `class="focal"` for the accent. |
| `assets/diagrams/src/*.yaml` | DiagramForge sources, for figures a diagram type draws better, written as in [DiagramForge's diagram types](https://cesarcastrocuba.github.io/diagramforge/). No colours; the YAML `title` is not drawn, because the caption lives in the manuscript. A name has one source only. |
| `assets/diagrams/rendered/*.png` | The renders, committed: 200 dpi, at most 2000 px wide (1700 px target), with a pHYs chunk. |
| `assets/diagrams/render-manifest.json` | The house style and, per figure, the hashes of the source, the styled source and the PNG. |

The house style adds the look at render time, so a source never repeats it.

## Commands

```bash
handbookforge diagrams                     # render every figure (needs Graphviz `dot`; YAML needs WeasyPrint and pdftocairo)
handbookforge diagrams ch06-token-flow     # render the named figures only
handbookforge diagrams --check             # verify sources, renders and manifest; no Graphviz needed
handbookforge diagrams --style book        # switch the house style and render every figure
```

`handbookforge check` (and so `make check`) runs the same verification as `--check` as its
`diagrams` step: an edited source without a fresh render, a render without a source, or a manifest
from another style fails the gate. A book without `assets/diagrams/src` has nothing to check.

## Styles

| Style | Use |
| --- | --- |
| `book` | The look of the books from `0.54.0`, shared by the Graphviz and the YAML figures: transparent like `transparent`, with near-white nodes, slate lines and text, one blue accent for the focal node and four light tints for the types that colour their parts. |
| `transparent` | The default for a new book. The PNG has an alpha channel: text sits only on light, opaque shapes (nodes, cluster panels and a box behind each edge label) and the lines are middle grey, so the figure reads on the light and dark site themes (the `handbook-raster` rules) and on the cream PDF page. |
| `classic` | White background. It renders byte for byte what the old `render_diagrams.py` rendered, so the Solutions, Software and Enterprise Architecture handbooks keep their committed renders and manifests when they delete the script. |

The manifest records the style, so a book renders the same way on every machine. Switching style
renders every figure again; review the result before committing it. Drawing a YAML figure needs
WeasyPrint (`pip install weasyprint`) and Poppler's `pdftocairo` on the author's machine; the check
needs neither.

## Moving a book off `render_diagrams.py`

1. `handbookforge upgrade` to the release that has `diagrams`.
2. In the `Makefile` and CI, replace `python scripts/render_diagrams.py --check` (if present) with
   nothing: `make check` already runs the `diagrams` step.
3. Delete `scripts/render_diagrams.py` and any helper that only it used.
4. Run `handbookforge diagrams --check`: the existing manifest must pass unchanged.
