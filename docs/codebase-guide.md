# Codebase guide

This guide describes HandbookForge as the code implements it today. It was written from the source
of `src/`, `template/book/`, `profiles/` and `.github/workflows/`. Where it and an older
document disagree, the code wins. Decisions and their reasons stay in [`decisions.md`](decisions.md);
current status stays in [`STATUS.md`](../STATUS.md).

## What the repository is

HandbookForge is a **multi-part publishing platform** with one Python package at its centre. The
library of published books (catalog and deployed portal) lives in
[`handbooks-hub`](https://github.com/cesarcastrocuba/handbooks-hub), which installs a pinned release:

| Part | Path | Kind |
| --- | --- | --- |
| `handbookforge` | `pyproject.toml`, `src/`, `tests/`, `scripts/` | Python library and CLI (setuptools, Python 3.14 or later, runtime dependencies `jsonschema`, `PyYAML` and `segno`) |
| Standard editorial profile | `profiles/standard/profile.yaml` | Data, validated by the toolkit and packaged inside it |
| Book template | `template/book/` | A complete book repository, exported to the `handbooks-template` mirror |
| Catalog format | `src/handbookforge/schemas/catalog.schema.json`, `catalog.py` | The schema and checks the hub's catalog follows; `tests/fixtures/catalog.json` is a snapshot for tests |
| Portal generator | `src/handbookforge/render_data/portal/` and `portal*.py` | Static Quarto website built from a catalog; the hub deploys it |
| Delivery records | `docs/decisions.md` | Owner decisions (`HF-DEC`); change records up to the split stay in the hub's `sdd/` |
| Automation | `.github/workflows/` | CI, clean-clone matrix and release |

HandbookForge never holds book content. A book repository pins an exact toolkit version in its
`book.yaml` and installs the commit of a HandbookForge tag (`vX.Y.Z`) as a normal package.

## Directory overview

```text
handbookforge/
  pyproject.toml              package metadata and the toolkit version
  src/handbookforge/       the package (about 60 modules)
    schemas/                  JSON Schemas: book, catalog, profile, design tokens,
                              publication manifest, index vocabulary
    profile_data/             packaged snapshots of approved profiles
    design/                   design tokens every renderer consumes
    render_data/              Lua filters, Typst, DOCX reference, HTML/CSS/JS,
                              fonts, figures and the portal pages
  scripts/                    maintainer scripts (template export, previews,
                              audits, font subsetting)
  tests/                      unittest suite and fixtures
  template/book/              the book template (exported to handbooks-template)
  profiles/standard/          the standard editorial profile
  docs/                       contracts, guides, architecture and decisions
  .github/workflows/          ci, clean-clone, release
  Makefile                    check, full, test, verify, verify-full
```

## The command-line interface

`handbookforge/cli.py` builds an `argparse` parser with two global options placed **before** the
subcommand, `--root` (repository root, default the current directory) and `--schemas` (schema
directory override, default the packaged schemas).

| Subcommand | Implemented in | What it does |
| --- | --- | --- |
| `verify` (`--full`) | `repository.py`, `validation.py`, `catalog.py`, `profiles.py`, `books.py`, `doc_currency.py` | Runs every repository check of HandbookForge or of the library hub (chosen by the tree at `--root`): required files, packaged schemas, catalog, profile, the template descriptor and, with `--full`, documentation links and documentation currency |
| `validate-catalog` | `catalog.py` | Schema plus release invariants of a catalog |
| `validate-profile` | `profiles.py` | Schema plus structural invariants of an editorial profile |
| `validate-book` (`--full`) | `books.py` | Book descriptor and reading order |
| `validate-manuscript` | `manuscript.py` | Structural rules of a section pilot, chapter or appendix against a profile |
| `validate-references` | `references.py` | Explicit labels, cross-references and local image paths across the reading order |
| `build-book` | `build.py` and the `build_*` modules | Builds the eight-file publication of one commit, without publishing it |
| `build-portal` | `portal.py`, `portal_quarto.py` | Builds the offline library portal from the catalog (`--engine legacy` or `quarto`) |
| `design-preview` | `design.py`, `portal_design.py` | Renders the living design contract |
| `version` | `__init__.py` | Prints the toolkit version |

Two modules are also run directly with `python -m`: `handbookforge.catalog_verification` (the
online release gate) and `handbookforge.portal`. Deployed sites are checked with CoreForge's
`python3 -m coreforge site-check` (requests every local asset of a deployed site); the
`handbookforge.site_check` forwarder was removed in 0.32.0. The portal's `llms.txt`, `robots.txt`, sitemap dates,
JSON-LD and `og:url`/`og:type` are written with `coreforge.site` (`CF-DEC-005`).

## Main execution flow: `build-book`

`build.build_book` is the core of the platform. It refuses to run unless the commit is clean and the
output directory is new and outside the repository. Then, in a private staging directory:

1. `git archive` writes `book-source.zip` for the exact commit; the archive comment must equal the
   commit, and the payload is inspected (`artifacts.py`).
2. The source is extracted into a workspace; PNGs are optimized losslessly (`artifact_optimize.py`).
3. `book.yaml` is validated; the profile is resolved from the packaged snapshots
   (`profile_resources.py`); the toolkit pin must equal the running toolkit unless `--preview`.
4. Staging (`build_staging.py`) reads the reading order, numbers chapters, appendices, figures and
   tables, and prepares figures (`figure_layout.py`, `print_figures.py`).
5. Opt-in generated sections: prose cross-reference links (`xref_links.py`) and glossary pointers
   with the analytic Index (`glossary_index.py`), switched on in `book.yaml`.
6. The Markdown edition is assembled from the same reading order (`build_markdown.py`).
7. Print layout inputs (`print_layout.py`, `page_geometry.py`): cover, Contents, Document Control.
8. Quarto renders HTML, Typst/PDF and DOCX with the packaged resources (`render_resources.py`,
   `render_data/`); the reading site gets its cover, navigation, chrome, search and social metadata
   (`reading_site.py`, `book_seo.py`, `web_lists.py`, `stars.py`; the chrome, icons and table
   wrappers come from DesignForge's `designforge.sitechrome`); chapters and the web home with a
   MediaForge video get *Watch* and *Listen* buttons (`media_site.py`, `HF-DEC-021`).
9. Word post-processing (`docx_post.py`, `docx_tables.py`, `docx_fields.py`, `docx_pages.py`,
   `docx_figure_place.py`; the fonts are embedded by DesignForge's `designforge.docx`) and validation
   (`docx_validation.py`); the PDF is
   compacted with qpdf.
10. Every payload is inspected, a manifest and `SHA256SUMS.txt` are written (`publication.py`,
    `build_identity.py`) and the staging directory is renamed into place in one step.

With `--github-edition DIR`, the same staged sources are rendered once more with an entry marker
and heading anchors, and `github_edition.py` writes the GitHub edition to `DIR`: one Markdown file
per manuscript file, its figures, and links rewritten to files, anchors and other books' GitHub
editions. It is not one of the eight files.

The eight files are `book-html.zip`, `book.pdf`, `book.docx`, `book.epub`, `book.md`, `book-source.zip`,
`publication-manifest.json` and `SHA256SUMS.txt` (`build_types.PAYLOADS`).

## Configuration model

| File | Owner | Read by |
| --- | --- | --- |
| `book.yaml` | each book | `books.py`, `build.py` (schema `book.schema.json`): identity, exact toolkit and profile pins, licences, manuscript root and reading order, opt-in generated sections, formats, catalog metadata, repository |
| `manuscript/book.yml` | each book | reading order: front matter, chapters, appendices, back matter |
| `publishing/metadata.yaml` | each book | edition version, status, author, language, banners |
| `publishing/_quarto.yml` | each book | Quarto project settings |
| `profiles/standard/profile.yaml` | HandbookForge | `profiles.py`; packaged under `profile_data/` |
| `catalog/catalog.json` | the library hub | `catalog.py`, `catalog_verification.py`, the portal |
| DesignForge `src/designforge/themes/handbook/` | DesignForge | `design.py` re-exports `designforge.design`: tokens every renderer consumes |

Environment variables the toolkit reads:

| Variable | Read by | Effect |
| --- | --- | --- |
| `SOURCE_DATE_EPOCH` | `build_identity.py`, `book_seo.py` | Fixes the build time when `--epoch` is not given, for reproducible payloads |
| `QPDF` | `artifact_optimize.py` | Path of the qpdf binary used to compact the PDF |
| `HANDBOOK_STARS` | `stars.py` | `fetch` reads the repository's GitHub star count at build time |
| `GITHUB_TOKEN` or `GH_TOKEN` | `stars.py`, `catalog_verification.py` | Authenticates GitHub API requests; its value is never written |

## Tests

`tests/` holds about 60 `unittest` modules. `make test` runs them all; `make verify` and
`make verify-full` run the CLI against this repository. Tests that need Quarto, LibreOffice, qpdf or
Playwright are run by the CI jobs that install them (`publication-build`, `clean-clone`).
`support.py` and `html_support.py` are shared fixtures.

## Extension points

- **A new check**: a function returning `CheckResult` (`validation.py`) wired into `verify` in
  `cli.py`.
- **A new generated section**: a staging step in `build_staging.py` or its own module, switched on by
  a `book.yaml` field declared in `book.schema.json`.
- **A new profile version**: a new snapshot under `profile_data/` and a validated profile under
  `profiles/`; books opt in by changing their pin.
- **A new portal page**: a `.qmd` under `render_data/portal/`, listed in the package data.

## Recommended reading order

1. [`AGENTS.md`](../AGENTS.md), then [`architecture.md`](architecture.md).
2. `src/handbookforge/cli.py`, then `build.py`.
3. The contracts: [`publication-contract.md`](publication-contract.md),
   [`catalog-contract.md`](https://github.com/cesarcastrocuba/handbooks-hub/blob/main/docs/catalog-contract.md), [`editorial-contract.md`](editorial-contract.md).
4. [`publication-build.md`](publication-build.md) and [`template-distribution.md`](template-distribution.md).
5. [`operations-runbook.md`](https://github.com/cesarcastrocuba/handbooks-hub/blob/main/docs/operations-runbook.md) before any release.
