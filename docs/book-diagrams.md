# Book diagrams: `handbookforge diagrams`

**Status:** Implemented in the next release (DiagramForge `0.2.0`, `DG-DEC-002`).

Books draw their figures with Graphviz. One renderer, `diagramforge.graphviz`, replaces the copies
of `scripts/render_diagrams.py` that each book carried; HandbookForge installs it (pinned to a
DiagramForge release) and runs it as `handbookforge diagrams`.

## Layout

| Path | What it holds |
| --- | --- |
| `assets/diagrams/src/*.dot` | The sources: structure only (nodes, edges, clusters, labels). No colours, fonts or sizes; at most one node per figure with `class="focal"` for the accent. |
| `assets/diagrams/rendered/*.png` | The renders, committed: 200 dpi, at most 2000 px wide (1700 px target), with a pHYs chunk. |
| `assets/diagrams/render-manifest.json` | The house style and, per figure, the hashes of the source, the styled source and the PNG. |

The house style adds the look at render time, so a source never repeats it.

## Commands

```bash
handbookforge diagrams                     # render every figure (needs Graphviz `dot`)
handbookforge diagrams ch06-token-flow     # render the named figures only
handbookforge diagrams --check             # verify sources, renders and manifest; no Graphviz needed
handbookforge diagrams --style transparent # switch the house style and render every figure
```

`handbookforge check` (and so `make check`) runs the same verification as `--check` as its
`diagrams` step: an edited source without a fresh render, a render without a source, or a manifest
from another style fails the gate. A book without `assets/diagrams/src` has nothing to check.

## Styles

| Style | Use |
| --- | --- |
| `transparent` | The default for a new book. The PNG has an alpha channel: text sits only on light, opaque shapes (nodes, cluster panels and a box behind each edge label) and the lines are middle grey, so the figure reads on the light and dark site themes (the `handbook-raster` rules) and on the cream PDF page. |
| `classic` | White background. It renders byte for byte what the old `render_diagrams.py` rendered, so the Solutions, Software and Enterprise Architecture handbooks keep their committed renders and manifests when they delete the script. |

The manifest records the style, so a book renders the same way on every machine. Switching style
renders every figure again; review the result before committing it.

## Moving a book off `render_diagrams.py`

1. `handbookforge upgrade` to the release that has `diagrams`.
2. In the `Makefile` and CI, replace `python scripts/render_diagrams.py --check` (if present) with
   nothing: `make check` already runs the `diagrams` step.
3. Delete `scripts/render_diagrams.py` and any helper that only it used.
4. Run `handbookforge diagrams --check`: the existing manifest must pass unchanged.
