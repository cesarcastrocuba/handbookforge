# Cross-book references

**Status:** Implemented in `0.26.0` (`HF-DEC-003`).

A book links to a section of another book in the library by writing a short key instead of a URL.
The build turns the key into a link; a check in the book's own `make check` fails when a key points
to a section that does not exist. Books that are already published are never edited to make this
work, and a new book (or a new series of books) is added once, in the library's registry.

## Writing a reference

| In the manuscript | Rendered as |
| --- | --- |
| `{SA:5.1}` | A link with the text "Section 5.1" to `…/ch05-architecture-documentation.html#sec_5_1` |
| `{SA:5}` | "Chapter 5", to `…#sec_ch_5` |
| `{SW:A.1}`, `{SW:A}` | "Section A.1", "Appendix A" |
| `{EA:#sec-governance-structures}` | "Section 18.1", to `…#sec-governance-structures`: the number is looked up from the id |
| A Markdown link whose target is a key, such as `[the review checklist]` followed by `({SA:6.2})` | Only the URL is replaced; the link text stays yours |

Write the sentence as the editorial rule asks: own content first, then a pointer such as "The
*Solutions Architecture Handbook* covers … in {SA:5.1}." References inside code spans, fenced
blocks and HTML comments are left alone. A reference by id (`#…`) survives a renumbering of the
target book; a reference by number reads better in the source. Both are checked.

Since 0.54.1 a reference names its book when its sentence does not: `{SA:5.1}` alone renders
"Section 5.1 of the *Solutions Architecture Handbook*", while in "The *Solutions Architecture
Handbook* covers … in {SA:5.1}" it stays "Section 5.1", and so does a second reference to the same
book in one sentence. The name counts as given when the sentence before the reference holds the
book's title, with or without "Handbook". The title comes from the lock, so run
`handbookforge xref lock` once with 0.54.1 (an earlier lock has no titles and keeps the number
alone). The study data and the reference cards read references the same way.

## Keys and the registry

The library (`handbooks-hub`) keeps the registry in `catalog/xref-books.yaml`:

```yaml
schema_version: "1.0"
books:
  SA:
    slug: solutions-architecture-handbook        # a catalog slug: its latest approved release
  SEC1:                                          # a book not in the catalog yet
    repository: https://github.com/OWNER/handbook-security-architecture
    ref: main
    reading_url: https://OWNER.github.io/handbook-security-architecture/
```

A key is one to eight capital letters or digits, starting with a letter. A catalog entry resolves to
the release the catalog lists, and its section index is read from that release's
`book-source.zip`, so the anchors are exactly those of the deployed reading site. A draft entry
reads the repository at `ref` until the book is listed; then its entry becomes a `slug`.

The target book must enable `publication.cross_reference_links` or a glossary: that is what makes
the build give every numbered heading a stable anchor (an explicit `{#id}`, otherwise `sec_N_M`).

## The lock

```bash
handbookforge --root . xref refs     # list the references the manuscript uses
handbookforge --root . xref lock     # resolve them and write xrefs.lock.json
handbookforge --root . xref check    # offline: every reference is in the lock
handbookforge --root . xref check --online   # also report targets that moved
handbookforge --root . xref index    # the section index of this book, as JSON
```

`xref lock` writes `xrefs.lock.json` at the book root with the edition and source checksum of each
target book and only the targets the manuscript uses. Commit it. It refuses to write when a key is
not registered or a section does not exist, and names every place that uses it. `--registry` and
`--catalog` take another URL or a local path.

The build reads only the lock, never the network, so a rebuild of the same commit gives the same
links. `validate-book --full` (the first step of the template's `make check`) runs the offline
check, so a reference added without refreshing the lock fails the book's CI.

## When a target book publishes a new edition

Nothing changes in the citing book until it chooses to. Its links point to the target's reading
site, which always shows the newest edition, so a renumbered or retitled section can leave a link on
an older anchor. `xref check --online` lists what moved
(`SA: locked 6.1.2, registry now names 6.2.0`, `SA:5.1: now 5.1 'New title'`); run `xref lock`
again in the next edition of the citing book and review the diff of `xrefs.lock.json`.

Links back from an earlier book to a later one are added only in a deliberate review edition of the
earlier book, never by editing a published edition.

## Companion case sites

A worked example can be developed in full as a case on a companion site built with DocForge: the
brief and every architecture document it calls for. The book links each such example to its case
without any change to the manuscript (`HF-DEC-007`).

The library's catalog lists the published case sites (`case_sites`, catalog schema `1.4`,
`HF-DEC-009`): each with its slug, title, the catalog slug of the book it accompanies
(`companion_of`), its site, its repository and its latest release. The catalog is the one record of
what is published, books and case sites alike, and the hub's `catalog-update` lists a new case-site
release the same way as a book's. The book is found by the `slug` of its key, so the hub's
`xref-books.yaml` needs no list of sites. A catalog written before `1.4` falls back to CoreForge's
repository registry (a case site's `companion_of`).
A book registry may still list them itself; its `companions` then win:

```yaml
companions:
  SW:
    - title: DocForge software architecture examples
      site: https://OWNER.github.io/docforge-software-architecture/
      repository: https://github.com/OWNER/docforge-software-architecture
      # index: optional URL or path; default: the latest release's cases-index.json
```

Each site's release publishes `cases-index.json` (DocForge `site build`): every case with its page
and the sections of the book it develops, from the `source.section` of the case's `case.md`.
`xref lock` reads the latest index of each companion of the book being locked (the book is found in
the registry by its catalog slug) and stores in `xrefs.lock.json` the cases whose sections the
manuscript has; a case that names a section the book lacks stops the lock and is named. The build
then adds, from the lock alone:

- a **Worked cases** button on the reading site's cover and an item in its header;
- at the end of each section a case develops, the line *Developed as a case:* followed by the
  case's title linked to its page (several cases share one line);
- in every case index table, a table whose first header is `Case` and whose rows all start with a
  section number, a **Worked case** column with the link where a row's section has a case.

The source archive keeps the manuscript as written, and every edition (HTML, PDF, DOCX, Markdown
and the GitHub edition) gets the same links. `xref check` fails when the manuscript drops or
renumbers a section a locked case develops, and `xref check --online` lists cases added, removed or
moved on the site since the lock. Refresh the lock in the book's next edition, as for references.
The library's portal reads the same catalog and registry (`python -m handbookforge.portal ...
--registry catalog/xref-books.yaml`) and gives each book's card a "Worked cases" link.

## Finding the target

Before writing a reference, read the other book's card and chapter summaries rather than the whole
book: they list its key, its chapters, every numbered section with its anchor and the terms each
chapter defines. The library publishes them for every released book (`context/<slug>/` on the
library site, listed in its `llms.txt`), and `handbookforge context book` writes them for the book
you are in. See [book card and chapter summaries](book-context.md).

