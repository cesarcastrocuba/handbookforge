# Handbook Hub

A reusable, agent-neutral platform for publishing independent technical handbooks. The hub owns the
shared contracts, the versioned Python toolkit, the standard editorial profile, the book template,
the catalog of approved releases and the static portal. Each book repository owns its canonical
manuscript and publishes its own reading site and release downloads.

Current versions: toolkit `0.23.1` (change `0162`; tag `toolkit-v0.23.1` follows the merge) and template `1.16.0`
(release prepared; `1.15.1` tagged `template-v1.15.1`). Current status is in [`STATUS.md`](STATUS.md); decisions are in
[`docs/decisions.md`](docs/decisions.md).

## Why it exists

Several handbooks share one way of writing, building, checking and publishing. Keeping that machinery
in each book would let the books drift apart. The hub keeps it in one tested, versioned package that
every book pins exactly, so a book upgrades on purpose and a release can always be rebuilt from its
commit. Readers find the books through one portal; authors start from one template.

## What it does

- **Validates** book descriptors, reading orders, manuscripts, editorial profiles, the catalog and the
  hub's own documentation (`handbook-toolkit verify`, `validate-*`).
- **Builds** a book commit into seven verified files: HTML reading site, PDF, Word, Markdown, source
  archive, manifest and SHA-256 checksums (`handbook-toolkit build-book`).
- **Generates** cross-reference links, glossary pointers, an analytic Index, Document Control, cover
  pages, search and social metadata, when a book opts in.
- **Publishes** through the book's own release workflow from the template: GitHub Release assets and
  a GitHub Pages reading site, then checks the deployed site.
- **Lists** approved releases in `catalog/catalog.json`, verifies their published bytes and deploys the
  portal.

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
| `tools/` | The `handbook-toolkit` package, its maintainer scripts and its tests |
| `template/book/` | The book template, exported to the `handbooks-template` mirror |
| `profiles/standard/` | The standard editorial profile |
| `catalog/catalog.json` | Approved release of each listed book |
| `docs/` | Guides, contracts, architecture and decisions ([index below](#documentation)) |
| `sdd/` | Change records (specification-driven delivery) |
| `.github/workflows/` | `ci`, `clean-clone`, `catalog-update`, `portal-pages` and `toolkit-release` |

## Quick start

Tested on Ubuntu 24.04 with Python 3.12.

```bash
git clone https://github.com/cesarcastrocuba/handbooks-hub.git
cd handbooks-hub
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
| Read a published handbook | The portal or a book's reading site; no installation |
| Write a new book | [`docs/author-guide.md`](docs/author-guide.md) and the `handbooks-template` mirror |
| Build a book locally | [`docs/publication-build.md`](docs/publication-build.md) |
| Upgrade a book's toolkit or profile | [`docs/book-upgrade.md`](docs/book-upgrade.md) |
| Change the toolkit or a contract | [`docs/onboarding.md`](docs/onboarding.md), then [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Release, roll back or withdraw | [`docs/operations-runbook.md`](docs/operations-runbook.md) |
| Move a listed book to a new release | [`docs/catalog-automation.md`](docs/catalog-automation.md) |

## Documentation

Start here:
[codebase guide](docs/codebase-guide.md) ·
[onboarding](docs/onboarding.md) ·
[architecture](docs/architecture.md) ·
[glossary](docs/glossary.md)

Contracts: [publication](docs/publication-contract.md) ·
[catalog](docs/catalog-contract.md) ·
[editorial](docs/editorial-contract.md) ·
[design](docs/design.md) ·
[agent adapters](docs/adapter-contract.md)

Guides: [setup](docs/setup.md) ·
[author guide](docs/author-guide.md) ·
[publication build](docs/publication-build.md) ·
[book upgrade](docs/book-upgrade.md) ·
[template distribution](docs/template-distribution.md) ·
[profile distribution](docs/profile-distribution.md) ·
[shared rendering](docs/shared-rendering.md) ·
[portal](docs/portal.md) ·
[catalog automation](docs/catalog-automation.md) ·
[operations runbook](docs/operations-runbook.md)

Verification: [reference validation](docs/reference-validation.md) ·
[artifact inspection](docs/artifact-inspection.md) ·
[publication integrity](docs/publication-integrity.md) ·
[clean-clone matrix](docs/clean-clone.md)

History and governance: [decisions](docs/decisions.md) ·
[assumptions](docs/assumptions.md) ·
[implementation plan](docs/implementation-plan.md) ·
[change records](sdd/README.md) ·
[status](STATUS.md) ·
[changelog](CHANGELOG.md)

## Known limitations

- Native Windows is not tested; Linux and macOS are (`clean-clone`).
- `catalog-update` cannot open its pull request: it pushes a `catalog/batch-<run-id>` branch and the
  Owner opens and merges the pull request. The first listing of a book is always a manual pull
  request.
- The Markdown edition (`book.md`) is one file and shows figures as their captions only.

## Licensing

Documentation and editorial material are licensed under CC BY-SA 4.0 ([`LICENSE`](LICENSE)); software
under the MIT License ([`LICENSE-CODE`](LICENSE-CODE)). Scope and attribution are in
[`NOTICE.md`](NOTICE.md).

## Contributing

Read [`AGENTS.md`](AGENTS.md) first; it applies to every contributor, human or AI.
[`CONTRIBUTING.md`](CONTRIBUTING.md) describes the checks and the pull-request workflow.
