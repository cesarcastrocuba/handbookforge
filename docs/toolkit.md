# `handbookforge`

The shared, versioned Python package for handbook repositories. It validates the contracts that
books and the catalog must honour. It contains no book prose. Only `xref lock`, `xref check --online`,
`status --online`, `release-check`, `release`, `upgrade` and `new-book --create` reach the network.

## Install

```bash
python3 -m pip install -e .
```

Books install a published release at an exact version. They do not import this checkout or copy its
source.

## Commands

```bash
handbookforge version
handbookforge --root . verify
handbookforge --root . verify --full
handbookforge validate-catalog tests/fixtures/catalog.json
handbookforge validate-profile profiles/standard/profile.yaml
handbookforge --root . validate-manuscript manuscript/chapters/pilot.qmd --mode section-pilot --profile profiles/standard/profile.yaml
handbookforge --root . validate-manuscript manuscript/chapters/ch01.qmd --mode chapter --profile profiles/standard/profile.yaml
# from a book repository root:
handbookforge validate-book --full
# from the HandbookForge checkout:
handbookforge validate-book template/book/book.yaml --full
# cross-book references, from a book repository root (see cross-book-references.md):
handbookforge --root . xref refs
handbookforge --root . xref lock
handbookforge --root . xref check --online
# forge commands (see forge-commands.md):
handbookforge check --github
handbookforge doctor --build
handbookforge status --online
handbookforge release-check 1.2.0
handbookforge upgrade --dry-run
handbookforge --root ../handbooks-hub retire-book my-handbook --reason "Superseded." --dry-run
# Graphviz figures (see book-diagrams.md):
handbookforge diagrams
handbookforge diagrams --check
# book card and chapter summaries (see book-context.md):
handbookforge context book
handbookforge context library --site _site --catalog catalog/catalog.json --registry catalog/xref-books.yaml
# local publication build; does not publish
handbookforge build-book --repo /path/to/book --commit <FULL_SHA> --output /external/release --mode chapter
```

`validate-book` defaults to `book.yaml` in the repository root, so a book can run it with no path.
`validate-manuscript` requires an explicit `--profile` until packaged profile resolution is
implemented. Its `--mode` is `section-pilot` or `chapter`. The profile path is resolved relative to
`--root`; use an absolute path when the profile lives outside the book checkout.

Schemas are bundled inside the installed package. `--schemas` optionally overrides them with a
local directory; a book does not need a HandbookForge checkout or a vendored `schemas/` copy.

## Current scope

Version `0.5.0` validates:

- catalog schema, unique ids/slugs, exact tag/version agreement, immutable release URLs and real dates;
- profile schema, unique element ids, closing-order consistency, label style and figure/table
  constraints;
- book descriptor schema, pinned toolkit version and path safety;
- reading-order existence, duplicates and, in full mode, completeness against every `.qmd` file;
- manuscript structure against an explicit profile:
  - `section-pilot`: required unit labels, closing element order and actual bold-paragraph/callout
    forms;
  - `chapter`: opening callouts, worked example, review checklist placement and final Further Reading,
    plus the section/unit rules for each ordinary content section; Worked Example and Further Reading
    are special sections and are exempt from the ordinary section shape;
  - fenced code is excluded with delimiter-length-aware fences; unclosed/malformed callouts,
    duplicates, missing body text and misordering/wrong forms are reported;
- repository-required files and, in full mode, relative documentation links and documentation
  currency: the toolkit, template and catalog versions stated in `README.md` and `STATUS.md` must
  match the files that own them.

The manuscript validator checks **structure only**. It does not judge meaning, factual accuracy, prose
quality or whether a diagram/table is useful, and it never requires visuals. The local publication build supplies the packaged reference gate and render resources, requires the book toolkit pin to match the builder (use `--preview` only for an explicit non-release preview), validates staged manuscript structure with the book profile (packaged by default, explicit override available), renders only HTML/Typst/DOCX with `--no-execute`, and uses the shared publication/artifact modules. It stages only tracked files from an exact clean commit, renders HTML/Typst/DOCX once, inspects all payloads, writes and verifies the manifest/checksums, then atomically exposes the final directory. It does not publish. See [`docs/publication-build.md`](../docs/publication-build.md). The reference resolver and portal generator remain separate work.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Tests use only the standard library runner and cover both accepted and rejected input. They also
parse every documented `handbookforge` example, so a doc example with global options after the
subcommand fails the suite.

GitHub Actions additionally builds a wheel, verifies that the three schemas are inside it, installs
the wheel in an isolated virtual environment and validates a copy of the template book outside the
HandbookForge checkout. That job is not a publication step.

## Reading-site internals

Toolkit 0.10.0 generates same-base light/dark Sass from the design tokens, stages the packaged
HTML stylesheet, and creates nonempty table/figure/listing pages before Quarto renders HTML.
The native pages provide search, sidebar and breadcrumbs. build.py retains the public build API;
build_staging, build_identity, build_html and build_markdown own the separate pipeline concerns.
