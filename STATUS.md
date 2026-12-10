# Status

**This file is the single source of current status for HandbookForge.** Decisions and their
rationale live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-10

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`HUB-DEC-066`, `HF-DEC-001`). `main` was seeded once with the history of the hub's `tools/`, `profiles/`, `template/` and tool documentation, filtered from hub merge `e2c99eb` (toolkit 0.23.1); the code moved from `tools/` to the root |
| Toolkit | `0.24.0` is prepared: the code of 0.23.1 at the new paths, with no behaviour change. Its tag `v0.24.0` follows the merge, through the `release` workflow, after the Owner's approval. Releases up to `toolkit-v0.23.1` are tagged in the hub |
| Template | `1.16.0` is the source in `template/book/`, published as `template-v1.16.0` in `handbooks-template`; it still pins toolkit 0.23.0 from the hub. The next template release will pin HandbookForge |
| Library | The catalog and the deployed portal stay in [`handbooks-hub`](https://github.com/cesarcastrocuba/handbooks-hub) at <https://cesarcastrocuba.github.io/handbooks-hub/>; until the hub pins HandbookForge it still builds the portal from its own `tools/` |
| Site | Not deployed yet. The portal guide pages move to this repository's own site in `0.25.0`, with an Examples page whose main example is the sample handbook (`handbook-sample-01`), which leaves the library catalog |

## Next actions

The split plan is the hub's change `0163`:

1. Merge this import and tag `v0.24.0`, with the evidence that the sample builds identically on
   0.23.1 and 0.24.0.
2. HandbookForge site with the guides, reference and Examples; the hub portal keeps the library and
   redirects the old guide URLs (`0.25.0`).
3. Repin the hub, the template and the four books.

## Blockers and open owner decisions

- Every tag needs the Owner's approval, and every DOCX change the Owner's desktop Word check.
- The Owner sets GitHub Pages to "GitHub Actions" and protects `main` as in the hub.
