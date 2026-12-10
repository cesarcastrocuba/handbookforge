# Status

**This file is the single source of current status for HandbookForge.** Decisions and their
rationale live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-10

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`HUB-DEC-066`, `HF-DEC-001`). `main` was seeded once with the history of the hub's `tools/`, `profiles/`, `template/` and tool documentation, filtered from hub merge `e2c99eb` (toolkit 0.23.1); the code moved from `tools/` to the root |
| Toolkit | `0.24.0` (tag `v0.24.0`) is the code of 0.23.1 at the new paths, with no behaviour change; the sample built identically on both. `0.25.0` adds the HandbookForge site; its tag `v0.25.0` follows the merge through the `release` workflow (Owner approval of 2026-12-10 covers the split chain). Releases up to `toolkit-v0.23.1` are tagged in the hub |
| Template | `1.16.0` is the source in `template/book/`, published as `template-v1.16.0` in `handbooks-template`; it still pins toolkit 0.23.0 from the hub. The next template release will pin HandbookForge |
| Library | The catalog and the deployed portal stay in [`handbooks-hub`](https://github.com/cesarcastrocuba/handbooks-hub) at <https://cesarcastrocuba.github.io/handbooks-hub/>; until the hub pins HandbookForge it still builds the portal from its own `tools/` |
| Site | <https://cesarcastrocuba.github.io/handbookforge/>, deployed by the `pages` workflow from `main`: guides, design contract and an Examples page whose main example is the sample handbook (`handbook-sample-01`), which leaves the library catalog. The library redirects its old guide URLs here once the hub pins `0.25.0` |

## Next actions

The split plan is the hub's change `0163`:

1. Merge `0.25.0`, tag `v0.25.0` and deploy the site.
2. Repin the hub (which then redirects the old guide URLs), the template and the four books; withdraw
   the sample handbook from the library catalog.

## Blockers and open owner decisions

- Every tag needs the Owner's approval, and every DOCX change the Owner's desktop Word check.
- The Owner protects `main` as in the hub. GitHub Pages is set to "GitHub Actions" (2026-12-10).
