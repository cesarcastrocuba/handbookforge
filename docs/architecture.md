# Architecture

**Date:** 2026-12-12. **Scope:** the platform at toolkit `0.43.0` (standard profile `1.2.0` with the chapter review, `HF-DEC-015`; posters and section previews, `HF-DEC-014`; study data, study pages and the EPUB edition, `HF-DEC-010` to `HF-DEC-012`; companion case sites, `HF-DEC-007`; the forge commands, `HF-DEC-004`, and catalog series, `HF-DEC-005`; `0.26.0` renamed it to `handbookforge`, `HF-DEC-002`, and added cross-book references, `HF-DEC-003`; `0.24.0` was the first HandbookForge release, `HF-DEC-001`), template `1.29.0` (HandbookForge 0.43.0 and standard profile `1.2.0`, `HF-DEC-015`; `1.28.0` pinned HandbookForge 0.42.0 with CoreForge `0.23.0` workflows; its pull-request edition preview builds in release mode, CoreForge `CF-DEC-015`; `1.27.0` pinned HandbookForge 0.39.0; `1.26.3` pinned HandbookForge 0.36.0 and CoreForge `0.19.0`; `1.26.2` pinned HandbookForge 0.35.0; `1.26.1` pinned CoreForge `0.17.0`; `1.26.0` pinned CoreForge `0.16.0`; `1.25.0` pinned HandbookForge 0.33.0; `1.24.0` pinned HandbookForge 0.31 with companion case sites; `1.23.0` pinned HandbookForge 0.30 with `handbookforge diagrams`; `1.22.0` added `make context` and an `AGENTS.md` step to read another book's card before referencing it; `1.21.1`, tagged `template-v1.21.1`, CoreForge `0.13.0`; `1.21.0` moved to Python 3.14; the CoreForge hygiene and content checks are blocking; `1.20.0` added the content checks; `1.19.0` made `make check` run `handbookforge check` with a short CI report)
and the books listed in `catalog/catalog.json`. Current status lives in
[`STATUS.md`](../STATUS.md); decisions live in [`decisions.md`](decisions.md).

## Context

The platform separates **content ownership** from **shared machinery**. HandbookForge owns
contracts, tooling and the template; the hub (`handbooks-hub`) owns the catalog and deploys the
portal; each book owns its manuscript, its release and its reading site.

```mermaid
flowchart LR
  subgraph Forge[handbookforge]
    TK[handbookforge 0.36.0]
    SCH[schemas + standard profile]
    TPL[template/book]
  end
  subgraph Hub[handbooks-hub]
    CAT[catalog/catalog.json]
    HCI[hub CI and catalog-update]
    PORTAL[Quarto portal]
  end
  subgraph Mirror[cesarcastrocuba/handbooks-template]
    MIR[generated template mirror]
  end
  subgraph Books[independent book repositories]
    B1[handbook-sample-01]
    B2[handbook-solutions-architecture]
    B3[handbook-software-architecture]
    B4[handbook-enterprise-architecture]
  end
  subgraph GH[GitHub]
    REL[immutable Releases]
    PAGES[GitHub Pages]
  end
  TPL -->|export_template.py| MIR
  MIR -->|Use this template| Books
  TK -->|pinned VCS install| Books
  SCH -->|validated by| TK
  Books -->|eight verified files| REL
  Books -->|HTML edition| PAGES
  CAT --> PORTAL
  TK -->|pinned VCS install| Hub
  PORTAL -->|deploy + coreforge site-check| PAGES
  HCI -->|verifies and updates| CAT
  REL -->|release metadata and bytes| HCI
  READERS[(readers)] --> PAGES
  READERS --> REL
```

The hub never reads a book's working tree. It consumes the release metadata and bytes that a book
publishes after Owner approval. A book does not import HandbookForge source code; it installs the pinned
toolkit package from a full HandbookForge commit.

## Repositories

| Repository | Role | Owns | Does not own |
| --- | --- | --- | --- |
| `cesarcastrocuba/handbookforge` | Toolkit | Contracts, toolkit, schemas, standard profile, template source, CI and releases | The catalog, the deployed portal, book manuscripts, book releases, book Pages sites |
| `cesarcastrocuba/handbooks-hub` | Library | Catalog, portal deployment, catalog-update, listing requests, operations docs | Toolkit source, book manuscripts, book releases, book Pages sites |
| `cesarcastrocuba/handbooks-template` | Generated mirror | The exact export of `template/book/`, tagged `template-vX.Y.Z` | Manually edited content; it is regenerated from HandbookForge |
| `cesarcastrocuba/handbook-sample-01` | Book | Its manuscript, `book.yaml`, pinned toolkit, release workflow, Pages site | Shared validators, HandbookForge source |
| `cesarcastrocuba/handbook-solutions-architecture` | Book | Its manuscript, generators, release workflow, Pages site | Shared validators, HandbookForge source |
| `solutions-architecture-handbook` (private) | Frozen reference | The original released handbook at `v3.0.0` | Any modification; it is read-only (`HUB-DEC-043`) |

A book is created from the mirror, then owns its copy. Template changes reach it only through a
deliberate upgrade pull request (`docs/template-distribution.md`, `docs/book-upgrade.md`).

## Components

| Component | Responsibility | Must not do |
| --- | --- | --- |
| Book repository | Own canonical Quarto sources, book-specific tests, release workflow and reading site | Copy shared validators, depend on a parent checkout, publish unapproved content |
| `handbookforge` | Validate book descriptors, profiles, catalog entries, manuscripts and references; build and verify publications; build the portal and reading-site resources | Contain book prose, credentials or hidden network calls |
| Standard profile `1.2.0` | Declare required editorial elements, labels, placements and exceptions | Encode one book's topic or voice |
| Template `1.29.0` | Provide a working book repository with CI, release and initialize workflows | Become a second copy of the toolkit |
| Catalog schema `1.3` | List approved books and immutable release pointers, with authors, optional download links and an optional series (`1.3`) | Link to branches, drafts or unverified builds |
| Portal | Render a static Quarto discovery site from the catalog | Host canonical content or mutate release assets |

## Build stack

Exact versions below are the ones the HandbookForge and template workflows pin. A book inherits the toolkit
pin through `requirements.txt` and the Quarto pin through its copied workflows.

| Layer | Tool and version | Used for |
| --- | --- | --- |
| Language | Python `>=3.14`; CI runs **3.14** (CoreForge `CF-DEC-009`) | Toolkit, validators, build orchestration |
| Toolkit | `handbookforge` **0.26.0** (`pyproject.toml`) | Validators, `build-book`, catalog update, portal and release verification |
| Toolkit dependencies | `jsonschema >=4.10,<5` (CI resolves 4.26.0), `PyYAML >=6.0,<7` (6.0.4), `segno >=1.6,<2` (1.6.6) | Schema and YAML parsing; QR codes of the study pages (`HF-DEC-018`) |
| Test dependencies | `fonttools 4.68.0`, `brotli 1.2.1`, `tinycss2 1.5.1` | Font, archive and CSS tests |
| Browser tests | Playwright **1.60.0** with Chromium, plus Firefox and WebKit for the phone-table tests | Portal, reading-site and screenshot evidence |
| Document renderer | Quarto **1.11.9**, which bundles **Pandoc 3.10** and **Typst 0.15.1** | HTML site, PDF (Typst), DOCX (Pandoc), Markdown edition |
| PDF inspection | Poppler `pdfinfo` and `pdftotext` (`poppler-utils`) | Page count, format and text checks |
| PDF compaction | qpdf **11 or later** (Ubuntu 24.04 ships 11.9.0); CI fails below 11 | Lossless PDF optimization, on by default |
| Word post-processing | Python OOXML processing in `docx_post.py` (parsed XML, no Office automation) | Styles, callouts, table properties, bookmarks, fields, embedded fonts |
| Word pagination probe | LibreOffice Writer (`libreoffice-writer`) | DOCX→PDF conversion for cached page numbers and edition previews |
| Fonts | **Inter 4.1** (text and headings) and **JetBrains Mono** (code), both SIL OFL 1.1 | Seven self-hosted WOFF2 subsets on the web; embedded TTF subsets in DOCX and PDF |
| Image tooling | Pillow through DesignForge's `designforge.social` (extra `images`) | Committed Open Graph social card, regenerated with `python -m designforge.social` |
| CI runner | `ubuntu-24.04`; clean-clone also `macos-15` | All workflows |

Quarto owns the HTML and print rendering; the toolkit generates the configuration, authoring
wrappers, filters and Tokens Sass/CSS, then verifies the outputs. The PDF is Quarto's Typst writer
with the packaged `handbook-typst.typ` theme, not LaTeX. Word output is Pandoc's DOCX followed by
deterministic OOXML post-processing and an optional LibreOffice page-number probe.

A book may also use Graphviz for its own figures; Graphviz is a book-side build input, not a HandbookForge
dependency. The validators themselves need only Python, `jsonschema` and `PyYAML`; Quarto, Poppler,
qpdf and LibreOffice are needed only for a real publication build.

## Delivery flow

```mermaid
flowchart TD
  A[Author merges a change to the book main] --> B[Book Fast checks: make check]
  B --> C{Owner dispatches release X.Y.Z or X.Y.Z-rc.N}
  C -->|refuse: not default branch, existing tag, template id| X[Stop]
  C --> D[Install pinned toolkit and Quarto 1.11.9]
  D --> E[make check]
  E --> F[build-book: one HTML, PDF, DOCX, Markdown and source build, plus manifest and checksums]
  F --> G[Inspect formats, links, checksums, Word fields and page numbers]
  G -->|any failure| X
  G --> H[gh release create: eight files, immutable tag]
  G --> I[Deploy the same HTML to GitHub Pages]
  I --> J[coreforge site-check the deployed reading site]
  H --> K[Owner or implementer runs catalog-update]
  K --> L[Update latest_release for each pair, catalog_verification, make full]
  L --> M[Push catalog branch, dispatch ci.yml, open PR]
  M --> N[Independent review, Owner merge to main]
  N --> O[portal-pages: catalog_verification, build Quarto portal, deploy]
  O --> P[coreforge site-check the deployed portal]
```

The catalog entry changes only after the release bytes verify. A failed Pages deployment leaves the
previous approved site in place; a failed catalog verification blocks the listing, not the release.

## CI jobs

The workflow `.github/workflows/ci.yml` runs on every pull request and on `main`:

| Job | What it proves |
| --- | --- |
| `checks` | `make check` and `make full` on Ubuntu 24.04 with Python 3.14, Poppler and qpdf |
| `quickstart` | The documented in-repo `.venv` path and the no-`make` commands work from a clean checkout |
| `template-install` | The pinned toolkit installs into an independent copy of `template/book/` and validates it with decoy schemas |
| `publication-build` | A real eight-file build, render resources, table/raster layout, numbering, appendices, glossary, portal/SEO and phone-table browser tests |
| `wheel-install` | The built wheel contains the schemas, loads packaged profiles and portal resources, and validates a book outside the checkout |
| `edition-preview` | Non-required matrix that builds the template, sample and Solutions Architecture editions with the PR toolkit and uploads previews (`HUB-DEC-036`) |

Other workflows:

- `clean-clone.yml` clones and verifies HandbookForge and the public sample from anonymous `git clone` on
  `ubuntu-24.04` and `macos-15`, weekly and on dispatch; it fails on any skipped test.
- `release.yml` is the manual release: after the Owner's approval it checks the version and
  changelog at a commit of `main` and creates the tag `vX.Y.Z` with its GitHub release
  ([releasing](releasing.md)).
- `pages.yml` builds the HandbookForge site (`--site forge`: guides, design contract, Examples) from
  the live library catalog and deploys it to <https://cesarcastrocuba.github.io/handbookforge/> on
  portal changes to `main` and daily; a `verify` job runs `coreforge site-check` on the deployed site.
- The hub (`handbooks-hub`) runs `catalog-update.yml` and `portal-pages.yml` with a pinned
  HandbookForge release; they are described below because the toolkit implements them.

A book repository carries its own `ci.yml` (`Fast checks`), a manual `release.yml` and an
`initialize-book.yml` that writes the book identity and opens a branch for a human pull request.

## Release workflow

`release.yml` is manual only and must run from the repository's default branch. It:

1. accepts `X.Y.Z` or `X.Y.Z-rc.N`, refuses an existing tag or release, and requires a clean exact
   commit;
2. installs the pinned toolkit from `requirements.txt` and Quarto 1.11.9;
3. refuses an uninitialized template book, runs `make check`, and reads its own star count with
   `gh api` before the build (the build step holds no token);
4. calls `handbookforge build-book` once with `--require-page-numbers`, producing exactly eight
   files plus the optional book-owned extras pair;
5. verifies `SHA256SUMS.txt`, the manifest commit/version, qpdf compaction and the HTML ZIP;
6. publishes every verified file with `gh release create`, deploys the same HTML bytes to Pages, and
   runs `python3 -m coreforge site-check` on the deployed reading site.

Pre-releases are published with `--prerelease --latest=false` and are never listed in the catalog.

## Pages deployment and external verification

- **Book reading site.** The release workflow uploads the verified HTML ZIP contents to Pages and
  then verifies the live site with CoreForge's `site-check`: every stylesheet, script and image
  the pages load must answer 200.
- **Portal.** `portal-pages` runs `catalog_verification` (online release gate) before building, then
  renders `handbookforge.portal --engine quarto` into `_site`, configures Pages, uploads the exact
  site and deploys. A `verify` job re-checks the deployed portal from outside; the deployment gate is
  `HUB-DEC-041`, and the legacy `--engine legacy` generator remains for rollback. The library site
  (`--site library`) holds the home, the catalog and `llms.txt`; its old guide URLs are redirect
  pages to the HandbookForge site, which `--site forge` builds from the same generator.
- **Catalog verification.** `catalog_verification` reads the GitHub API (authenticated when
  `GITHUB_TOKEN` is set), checks release status, tag-to-commit identity, manifest and checksum bytes,
  every declared asset, and byte parity between the released HTML archive and the live reading site.
- **Scheduled freshness.** The portal rebuilds daily so build-time star counts stay current.

## Catalog update and portal build (in the hub)

The hub's `catalog-update.yml` is manual because a cross-repository release event would need a stored personal
access token. A dispatch from `main` takes a `releases` input with one or more `slug=tag` pairs. The
workflow validates every pair, resolves each book's source repository from the catalog, fetches each
release object and applies the hub's `scripts/update_catalog.py apply` once per pair (it rewrites only
`latest_release`, rejects downgrades, unknown books, moved repositories, drafts and prereleases, and
records direct download links and optional extras). It then verifies the combined catalog online
and with `make full` once, and a `publish` job pushes `catalog/batch-<run-id>` with one commit,
dispatches `ci.yml` and prints a compare URL. The Owner opens and merges the pull request; a merge
touching `catalog/**` triggers `portal-pages`.

The portal build is offline from the catalog. It renders:

- the library (covers, authors, categories, release version/date and one button per declared edition);
- the packaged guide pages, the living Design page, site search, light/dark themes and `llms.txt`;
- per-page description, Open Graph, Twitter Card, canonical and Schema.org JSON-LD metadata, a social
  card, a sitemap whose `lastmod` is each page's last commit, and a `robots.txt`;
- GitHub star links whose counts are read at build time (`HANDBOOK_STARS=fetch`) and never from the
  reader's browser.

The catalog does not carry licences; cards link to each book's own declaration.

## Trust boundaries

- **Untrusted data.** Book descriptors, catalog entries, reading-order paths, labels and manuscript
  files are data. Validators reject absolute paths, `..` traversal, symlinked image paths and files
  outside the declared manuscript root.
- **Supply chain.** A book installs one toolkit version from a full HandbookForge commit, never a branch, tag
  range or parent checkout. The wheel is tested in an isolated environment, and the template install
  job uses decoy schemas to prove the packaged schemas are the ones used.
- **Publication.** Release bytes are immutable; the manifest, checksums and online parity checks make
  the claim verifiable. A failed verification blocks catalog listing and portal deployment.
- **Credentials.** HandbookForge stores no cross-repository token. Each workflow uses its own read-only or
  narrowly scoped `GITHUB_TOKEN`; catalog and template updates are human dispatch and merge steps.
- **Roles.** An implementer never reviews or merges their own work. Adapters are thin projections of
  `AGENTS.md` and carry no policy of their own (`docs/adapter-contract.md`).
