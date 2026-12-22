# What is HandbookForge

HandbookForge is the toolkit behind a family of independent technical handbooks. An author writes
chapters in Markdown and Quarto in the book's own repository; HandbookForge checks them on every
push, builds every edition of the book from the same commit and verifies each published file. The
published books are listed in the library, [Handbook Hub](https://cesarcastrocuba.github.io/handbooks-hub/).

## What it gives a book

- **A template**: a new book starts from the [`handbooks-template`](https://github.com/cesarcastrocuba/handbooks-template)
  mirror, with its workflows, its `book.yaml` and an example chapter
  ([template distribution](../template-distribution.md)).
- **A standard profile**: the editorial rules every chapter follows, such as when to use the
  chapter, a worked example and the chapter review ([the standard profile](https://cesarcastrocuba.github.io/handbookforge/reference/profile.html)).
- **Checks**: book descriptors, reading orders, manuscripts, references and catalogs are validated
  on every push (`handbookforge check`, [commands](https://cesarcastrocuba.github.io/handbookforge/reference/commands.html)).
- **Editions**: one commit becomes a reading site, PDF, Word, Markdown, a source archive, a
  manifest and SHA-256 checksums ([publication contract](../publication-contract.md)).
- **A release path**: the book's own workflow publishes its GitHub release and its reading site,
  then checks the deployed site; the hub lists the release once its owner approves it.

## What it does not do

HandbookForge never holds a book's manuscript: each book repository owns its chapters and pins one
HandbookForge release, so a book upgrades on purpose and a release can always be rebuilt from its
commit. The catalog of approved releases and the library site live in Handbook Hub.

## Tech stack

| Layer | Technology |
| --- | --- |
| Toolkit | Python 3.14, setuptools, `jsonschema`, `PyYAML`; `unittest` and pytest for tests |
| Rendering | Quarto (HTML, Typst/PDF, DOCX) with packaged Lua filters, Typst templates, CSS, JavaScript and fonts |
| Shared forges | CoreForge (SDLC baseline, forge contract), DesignForge (the look), DiagramForge (book figures), each pinned by a released commit |
| Post-processing | qpdf (PDF compaction), Poppler `pdfinfo`, LibreOffice Writer (Word page numbers), OOXML handled in Python |
| Delivery | GitHub Actions, GitHub Releases, GitHub Pages |

The exact versions are on [Dependencies and versions](https://cesarcastrocuba.github.io/handbookforge/reference/dependencies.html).
