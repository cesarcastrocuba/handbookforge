# HandbookForge

Markdown and Quarto in, verified handbooks out. HandbookForge is the shared, versioned toolkit,
standard editorial profile and book template behind a family of independent technical handbooks.
Each book repository pins one release, owns its manuscript and publishes its own reading site and
downloads. The published books are listed in the library,
[Handbook Hub](https://cesarcastrocuba.github.io/handbooks-hub/).

**Site:** <https://cesarcastrocuba.github.io/handbookforge/> ·
**Library:** <https://cesarcastrocuba.github.io/handbooks-hub/> ·
**Template:** [`handbooks-template`](https://github.com/cesarcastrocuba/handbooks-template) ·
**Documentation:** [docs/](docs/codebase-guide.md)

Current versions: toolkit `0.54.2` (tag `v0.54.2`: a cross-book reference reads the whole paragraph before it, so a sentence wrapped over two lines does not name the book twice, and an underscore inside a word is kept by the quote check; `0.54.1`: the video copy of a chapter sheet is the classic wide card again, with the parts the chapter videos reveal; a pitfall's name keeps the chapter's punctuation (`HF-DEC-017`)), `0.54.0` (tag `v0.54.0`: book figures in one book look from Graphviz and DiagramForge YAML, full-page chapter sheets, `tables` and `figures` check steps, review dates of library records and an origin seal on every release file (`HF-DEC-017`, `HF-DEC-023`; DiagramForge `0.13.0`, DesignForge `0.23.2`)), `0.53.0` (tag `v0.53.0`: shared library records cited by key, with generated references, Further Reading and glossary (`HF-DEC-022`, [library](docs/library.md))), `0.52.2` (tag `v0.52.2`: the library's release check accepts the narrated videos, posters, captions and MP3s that MediaForge adds to a book's release (`HF-DEC-021`)), `0.52.1` (tag `v0.52.1`: a video's YouTube link only once the book lists its playlist, so private uploads are never linked), `0.52.0` (tag `v0.52.0`: Watch and Listen buttons on the web edition for the videos and audio that MediaForge publishes, read from the book's `media.lock.json`, `HF-DEC-021`; DiagramForge `0.11.0`), `0.51.1` (tag `v0.51.1`: the online release check of the catalog works on GitHub runners that send `api.github.com` through their own proxy), `0.51.0` (tag `v0.51.0`: Reference Cards right after the Overview in "Study this book", a box on the Overview, links to each chapter's card from the study pages, an index and a full-screen button per card, `HF-DEC-017`), `0.50.0` (tag `v0.50.0`: reference cards gathered on one Reference Cards page at the end of the book, under "Study this book" on the web, instead of inside the Introduction and each chapter, `HF-DEC-017`), `0.49.0` (tag `v0.49.0`: the mind map on the study page gets a control bar like the viewers' (branch walk, branches explored, zoom, main branches only, search, SVG download, full screen), its panel lists subsections and the cards and questions that cite them, and each part offers its chapter's files: flashcards Anki and CSV, quiz CSV, tour Markdown, map SVG, `HF-DEC-020`; DesignForge `0.20.0`), `0.48.0` (tag `v0.48.0`: reference cards drawn upright with their boxes as text in every edition, in Word as native shapes and text boxes laid out as the PDF, the book card at full width, an animable copy for videos, `HF-DEC-017`; DiagramForge `0.9.0`, `DG-DEC-010`), `0.47.1` (tag `v0.47.1`: study pages read like the book's pages: leads in body colour, Contents in the right column, "This chapter" first in More to study, handbook names in "In other books", menu order Overview, Practice by chapter, Paths by role, Final exam, Downloads, and a "Your exam" panel; owner choice of 2026-12-24 under `HF-DEC-019`), `0.47.0` (tag `v0.47.0`: "Study this book" as a sidebar section with Overview, Paths by role, Practice by chapter, Final exam and Downloads, chapter and path study pages inside the book frame with tabs, a full-screen mind map, a final exam and path certificates, `HF-DEC-019`; DesignForge `0.19.0`, `DF-DEC-016`: spaced repetition of the flashcards and a review of the missed questions), `0.46.0` (tag `v0.46.0`: learning inside the book, `HF-DEC-018`: a "Practice this chapter" box with a QR code in print, a "Study this book" page with Anki and CSV downloads, paths by role and a checked answers appendix; a guided tour per chapter and study progress kept in the browser on DesignForge `0.18.0`, `DF-DEC-015`; web reference cards without a white background), `0.45.0` (tag `v0.45.0`: reference cards for a book and each of its chapters, drawn by DiagramForge `0.8.0`, `HF-DEC-017`), `0.44.1` (tag `v0.44.1`: Word page numbers settle when placeholders push an entry across a digit boundary), `0.44.0` (tag `v0.44.0`: the HandbookForge site on the common template of the forge sites, `HF-DEC-016`; CoreForge `0.25.1`, DesignForge `0.16.2`, so the portal phone drawer opens on the left, `DF-DEC-013`), `0.43.0` (tag `v0.43.0`: standard profile `1.2.0` with the chapter review, Key Takeaways and Review Questions before Further Reading, `HF-DEC-015`), `0.42.0` (tag `v0.42.0`: posters in five models on the study page and section previews in its flashcards and quiz, `HF-DEC-014`, DesignForge `0.14.0`), `0.41.0` (tag `v0.41.0`: the portal phone menu opens on the right with the Forges menu in its drawer, DesignForge `0.13.2`; CoreForge `0.23.0`, DiagramForge `0.7.0`), `0.40.0` (tag `v0.40.0`: the common top bar with Get started, Project and Forges menus, a 404 page and its own `llms.txt` on both sites, trilogies in one row of the library, DesignForge `0.12.1`), `0.39.0` (tag `v0.39.0`: no `browse/`, no catalog `browse_url`; "Read handbook" is the book's web page, `HF-DEC-012`; DesignForge `0.11.0`), `0.38.0` (tag `v0.38.0`: study data, a study page per chapter, `browse/` and the EPUB edition, `HF-DEC-010`, `HF-DEC-011`; DesignForge `0.10.0`, DiagramForge `0.6.0`), `0.37.0` (catalog schema `1.4` with case sites, `HF-DEC-009`, and one Examples card per series), `0.36.0` (the shared full-width hero on a book's web home and the portals, DesignForge `0.9.1`), `0.35.0` (CoreForge `0.19.0`, whose package ships
`coreforge.site.HeadTag` again, and the blocking architecture and coverage checks), `0.34.0` (`handbookforge catalogs`, documentation
currency, book SEO and preview evidence on CoreForge `0.16.0`), `0.33.0` (the Quarto theme staged by DesignForge
`0.7.0`'s `designforge.quarto`), `0.32.0` (shared Word fonts, archives and generators
from DesignForge and CoreForge, `site_check` forwarder removed), `0.31.0` (books link their worked
examples to their companion case sites, `HF-DEC-007`), `0.30.0` ( `handbookforge diagrams` and the `diagrams` check
step on DiagramForge `0.2.0`, CoreForge `0.13.1`), `0.29.0` ( Python 3.14, CoreForge `0.12.1` and DesignForge
`0.4.3`, the shared stack of CoreForge `CF-DEC-008`/`CF-DEC-009`), `0.28.0` ( the book card and chapter summaries, `HF-DEC-006`),
`0.27.0` (the `doctor`, `status`, `release-check`, `release`
and `upgrade` commands on CoreForge, `HF-DEC-004`, and catalog series, `HF-DEC-005`), `0.26.0` (the package, command and
module renamed to `handbookforge`; `0.24.0` was the first release from this repository, `HF-DEC-001`) and
template `1.29.0`. Current status is in [`STATUS.md`](STATUS.md); decisions are in
[`docs/decisions.md`](docs/decisions.md).

HandbookForge was split from `handbooks-hub` on 2026-12-10 (`HUB-DEC-066`). Its history up to
toolkit 0.23.1 is the hub's history of `tools/`, `profiles/` and `template/`; the hub's change
records and earlier decisions stay in the
[hub repository](https://github.com/cesarcastrocuba/handbooks-hub/tree/main/sdd/changes). Since 0.26.0
the Python distribution, the command and the module are all `handbookforge` (`HF-DEC-002`); the old
`handbook-toolkit` command and `handbook_toolkit` module remain as deprecated aliases until 1.0.0.

## Why it exists

Several handbooks share one way of writing, building, checking and publishing. Keeping that machinery
in each book would let the books drift apart. HandbookForge keeps it in one tested, versioned package
that every book pins exactly, so a book upgrades on purpose and a release can always be rebuilt from
its commit. Authors start from one template; readers find the books through the library.

## What it does

- **Validates** book descriptors, reading orders, manuscripts, editorial profiles and catalogs
  (`handbookforge verify`, `validate-*`).
- **Builds** a book commit into seven verified files: HTML reading site, PDF, Word, Markdown, source
  archive, manifest and SHA-256 checksums (`handbookforge build-book`), and the GitHub edition
  for a book's `read` branch.
- **Generates** cross-reference links, glossary pointers, an analytic Index, Document Control, cover
  pages, search and social metadata, when a book opts in.
- **Publishes** through the book's own release workflow from the template: GitHub Release assets and
  a GitHub Pages reading site, then checks the deployed site.
- **Renders the library portal** from a catalog (`handbookforge build-portal`); the hub runs it
  with a pinned release.

## Technology stack

| Layer | Technology |
| --- | --- |
| Toolkit | Python 3.11 or later, setuptools, `jsonschema`, `PyYAML`; `unittest` for tests |
| Rendering | Quarto (HTML, Typst/PDF, DOCX) with packaged Lua filters, Typst templates, CSS, JavaScript and fonts |
| Post-processing | qpdf (PDF compaction), Poppler `pdfinfo`, LibreOffice Writer (Word page numbers), OOXML handled in Python |
| Delivery | GitHub Actions, GitHub Releases, GitHub Pages |

## Repository structure

| Path | Purpose |
| --- | --- |
| `src/handbookforge/` | The `handbookforge` package |
| `tests/` | Unit and build tests; `tests/fixtures/catalog.json` is a snapshot of the library catalog |
| `scripts/` | Maintainer scripts: edition preview, template export, visual audit |
| `template/book/` | The book template, exported to the `handbooks-template` mirror |
| `profiles/standard/` | The standard editorial profile |
| `docs/` | Guides, contracts, architecture and decisions |
| `.github/workflows/` | `ci`, `clean-clone` and `release` |

## Install in a book

A book pins one commit of a release in its `requirements.txt`:

```text
handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge.git@<full commit of vX.Y.Z>
```

Earlier pins on `handbooks-hub.git@<commit>#subdirectory=tools` keep installing: the hub's history
and its `toolkit-v*` tags are never rewritten.

## Quick start

Tested on Ubuntu 24.04 with Python 3.12.

```bash
git clone https://github.com/cesarcastrocuba/handbookforge.git
cd handbookforge
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements-dev.txt
make check    # unit tests and fast validators
make full     # plus documentation links and documentation currency
```

The checks need no renderer. Building a book needs Quarto, Poppler `pdfinfo` and qpdf 11 or later;
see [`docs/setup.md`](docs/setup.md) for platforms, the no-`make` path and troubleshooting.

## Typical workflows

| You want to | Start with |
| --- | --- |
| Read a published handbook | The [library](https://cesarcastrocuba.github.io/handbooks-hub/) or a book's reading site |
| Write a new book | [`docs/author-guide.md`](docs/author-guide.md) and the `handbooks-template` mirror |
| Build a book locally | [`docs/publication-build.md`](docs/publication-build.md) |
| Upgrade a book's toolkit or profile | [`docs/book-upgrade.md`](docs/book-upgrade.md) |
| Change the toolkit or a contract | [`docs/onboarding.md`](docs/onboarding.md), then [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Release HandbookForge | [`docs/releasing.md`](docs/releasing.md) |
| List a book in the library | The hub's [listing request](https://github.com/cesarcastrocuba/handbooks-hub/issues/new?template=request-listing.yml) |

## Documentation

Start here:
[codebase guide](docs/codebase-guide.md) ·
[onboarding](docs/onboarding.md) ·
[architecture](docs/architecture.md) ·
[glossary](docs/glossary.md) ·
[toolkit reference](docs/toolkit.md)

Contracts: [publication](docs/publication-contract.md) ·
[editorial](docs/editorial-contract.md) ·
[design](docs/design.md) ·
[agent adapters](docs/adapter-contract.md) ·
[catalog (in the hub)](https://github.com/cesarcastrocuba/handbooks-hub/blob/main/docs/catalog-contract.md)

Guides: [setup](docs/setup.md) ·
[author guide](docs/author-guide.md) ·
[publication build](docs/publication-build.md) ·
[book upgrade](docs/book-upgrade.md) ·
[cross-book references](docs/cross-book-references.md) ·
[book card and chapter summaries](docs/book-context.md) ·
[book diagrams](docs/book-diagrams.md) ·
[book catalogs](docs/book-catalogs.md) ·
[book study data](docs/book-study.md) ·
[book media](docs/book-media.md) ·
[forge commands](docs/forge-commands.md) ·
[template distribution](docs/template-distribution.md) ·
[profile distribution](docs/profile-distribution.md) ·
[shared rendering](docs/shared-rendering.md) ·
[releasing](docs/releasing.md)

Verification: [reference validation](docs/reference-validation.md) ·
[artifact inspection](docs/artifact-inspection.md) ·
[publication integrity](docs/publication-integrity.md) ·
[clean-clone matrix](docs/clean-clone.md)

Governance: [decisions](docs/decisions.md) ·
[status](STATUS.md) ·
[changelog](CHANGELOG.md)

## Known limitations

- Native Windows is not tested; Linux and macOS are (`clean-clone`).
- The Markdown edition (`book.md`) is one file and shows figures as their captions only; the GitHub
  edition on a book's `read` branch carries the figures.
- The portal guides still ship in `render_data/portal/`; the site reads them as pages
  (`HF-DEC-016`) until the hub's portal moves to the common template.

## Licensing

Documentation and editorial material are licensed under CC BY-SA 4.0 ([`LICENSE`](LICENSE)); software
under the MIT License ([`LICENSE-CODE`](LICENSE-CODE)). Scope and attribution are in
[`NOTICE.md`](NOTICE.md).

## Contributing

Read [`AGENTS.md`](AGENTS.md) first; it applies to every contributor, human or AI.
[`CONTRIBUTING.md`](CONTRIBUTING.md) describes the checks and the pull-request workflow.
