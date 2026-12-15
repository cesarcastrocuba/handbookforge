# Status

**This file is the single source of current status for HandbookForge.** Decisions and their
rationale live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-10

## Current facts

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner on 2026-12-10 (`HUB-DEC-066`, `HF-DEC-001`). `main` was seeded once with the history of the hub's `tools/`, `profiles/`, `template/` and tool documentation, filtered from hub merge `e2c99eb` (toolkit 0.23.1); the code moved from `tools/` to the root |
| Toolkit | `0.34.0` (tag `v0.34.0`) adds `handbookforge catalogs` (`HF-DEC-008`) and runs documentation currency, the book SEO's head and sitemap work and the preview evidence on CoreForge `0.16.0`, the social card on DesignForge `0.8.0`. `0.33.0` stages the Quarto theme of books and portal through DesignForge `0.7.0` (`designforge.quarto`). `0.32.0` uses DesignForge `0.6.0` and CoreForge `0.14.0` for Word fonts, archives and generators and drops the `site_check` forwarder. `0.24.0` (tag `v0.24.0`) is the code of 0.23.1 at the new paths, with no behaviour change; the sample built identically on both. `0.25.0` adds the HandbookForge site; its tag `v0.25.0` follows the merge through the `release` workflow (Owner approval of 2026-12-10 covers the split chain). Releases up to `toolkit-v0.23.1` are tagged in the hub. `0.26.0` (tag `v0.26.0`, `HF-DEC-002`) renames the package, command and module to `handbookforge`, with the old names as deprecated aliases until `1.0.0`, and adds cross-book references (`HF-DEC-003`): keyed `{SA:5.1}` references, a per-book `xrefs.lock.json` and an offline check in `validate-book --full`. The hub's registry `catalog/xref-books.yaml` is merged (hub change `0166`), and the hub, the four books and DocForge pin `0.26.0`. `0.27.0` (tag `v0.27.0`, `HF-DEC-004`, `HF-DEC-005`) adds `check`, `doctor`, `status`, `release-check`, `release`, `upgrade`, `new-book` and `retire-book` on CoreForge `v0.4.0`, and catalog schema `1.3` with series. `0.28.0` (tag `v0.28.0`, `HF-DEC-006`) adds the book card and chapter summaries: `context book` and `context library`, and a `context` warning step in `check` `0.29.0` (tag `v0.29.0`) moves to Python 3.14, CoreForge `0.12.1` and DesignForge `0.4.3` (the shared stack, CoreForge `CF-DEC-008`/`CF-DEC-009`). |
| Template | `1.26.2` is the source in `template/book/`: its hygiene and content workflows pin CoreForge `v0.19.0` (`c4ab4f0`, the documentation checks, report-only, and the security and blocking testing checks) and it ships `doc-currency.toml`. `1.26.1` (`template-v1.26.1`) pinned CoreForge `v0.17.0` (`5e2e9eb`, the platform testing strategy). `1.26.0` (`template-v1.26.0`) pins HandbookForge `v0.34.0` (`21db683`: `handbookforge catalogs`, documentation currency, book SEO and preview evidence on CoreForge `0.16.0`) and CoreForge `v0.16.0`. `1.25.0` (`template-v1.25.0`) pins HandbookForge `v0.33.0` (`86db879`: CoreForge `site-check` in the release verify step, Quarto theme from DesignForge, companions from the CoreForge registry) and CoreForge `0.15.0` in its workflows. `1.24.0` (`template-v1.24.0`) pins HandbookForge `v0.31.0` (`f354fc8`, companion case sites, `HF-DEC-007`). `1.23.0` (`template-v1.23.0`) pins HandbookForge `v0.30.0` (`971f562`, `handbookforge diagrams` and the `diagrams` step in `make check`) and CoreForge `0.13.1` in its workflows. `1.22.0` (`template-v1.22.0`) adds `make context` (book card and chapter summaries in `_build/context/`, `HF-DEC-006`) and an `AGENTS.md` step to read another book's card before writing a reference to it. `1.21.1` (`template-v1.21.1`): its `hygiene` and `content` workflows are blocking (`enforce: true`), and `initialize-book.yml` keeps its checkout credentials explicitly for the push; published as `template-v1.21.0`. `1.20.0` (`template-v1.20.0`) adds `content.yml`, the content tier of the SDLC baseline from CoreForge `v0.6.0` (documentation lint, offline link checks and an edition preview build, report-only, plus a weekly external link check). `1.19.0` (`template-v1.19.0`) pins HandbookForge `v0.27.0` (`edcdb42`), and `make check` runs `handbookforge check` (CI adds `--github` for annotations and a short job summary), with `make doctor` and `make status`. `1.18.0` (`template-v1.18.0`) installs `handbookforge` `v0.26.0` (`5a0bf66`) by its new name (command, module, `make` variable), calls the CoreForge hygiene workflow (`v0.3.0`) and is published as `template-v1.18.0` in `handbooks-template` through the mirror's `template-release` workflow. `1.17.0` (`template-v1.17.0`) was the first to pin HandbookForge (`v0.25.0`); `1.16.0` pinned toolkit 0.23.0 from the hub |
| Library | The catalog and the deployed portal stay in [`handbooks-hub`](https://github.com/cesarcastrocuba/handbooks-hub) at <https://cesarcastrocuba.github.io/handbooks-hub/>; the hub pins HandbookForge `0.25.0` (hub change `0164`) |
| Site | <https://cesarcastrocuba.github.io/handbookforge/>, deployed by the `pages` workflow from `main`: guides, design contract and an Examples page whose main example is the sample handbook (`handbook-sample-01`), which leaves the library catalog. The library redirects its old guide URLs here once the hub pins `0.25.0` |

## Next actions

The split plan is the hub's change `0163`:

1. Merge `0.25.0`, tag `v0.25.0` and deploy the site.
2. Repin the hub (which then redirects the old guide URLs), the template and the four books; withdraw
   the sample handbook from the library catalog.

## Blockers and open owner decisions

- Every tag needs the Owner's approval, and every DOCX change the Owner's desktop Word check.
- The Owner protects `main` as in the hub. GitHub Pages is set to "GitHub Actions" (2026-12-10).
