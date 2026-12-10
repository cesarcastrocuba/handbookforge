# Onboarding

A first day on HandbookForge, for a person or an agent. It assumes you will change the toolkit, the
template, the profile or the documentation. To write a book instead, start from the
[author guide](author-guide.md).

## What you are joining

HandbookForge is the shared machinery of a family of independent handbooks. Each book lives in its
own repository, owns its manuscript and publishes its own reading site and release. HandbookForge
owns the `handbook-toolkit` Python package that validates and builds every book, the standard
editorial profile and the book template. The catalog of approved releases and the deployed portal
live in the library repository, [`handbooks-hub`](https://github.com/cesarcastrocuba/handbooks-hub).
[`codebase-guide.md`](codebase-guide.md) maps the code; [`architecture.md`](architecture.md) shows how
the parts and the book repositories fit together.

## Prerequisites

| For | You need |
| --- | --- |
| The checks (`make check`, `make full`) | Git, Python 3.11 or later with `venv` and `pip`, `make` |
| Building a book edition (`build-book`) | Also Quarto at the version the template pins, Poppler `pdfinfo` and qpdf 11 or later; LibreOffice Writer for `--require-page-numbers` |
| The portal | Quarto |

Ubuntu 24.04 with Python 3.12 is the tested platform; macOS runs in the weekly `clean-clone` matrix.
Platform notes are in [`setup.md`](setup.md).

## Local setup and checks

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

To run one test module while you work:

```bash
python -m unittest discover -s tests -p "test_catalog.py" -v
```

To build a book locally, from a clean commit of a book checkout, with the output outside it:

```bash
handbook-toolkit build-book --repo ../handbook-sample-01 --commit "$(git -C ../handbook-sample-01 rev-parse HEAD)" --output /tmp/sample-build
```

## How work flows

1. Read [`STATUS.md`](../STATUS.md), [`decisions.md`](decisions.md) and the change record you are
   working on under `sdd/changes/`.
2. Branch from `main` as `<type>/<topic>`.
3. Change only the files in your write set. A change to documented behaviour updates its
   documentation in the same pull request.
4. Record commands and results in the change record or the pull request; mark what you did not run.
5. A different person or agent reviews. The Owner merges and approves every release and tag.

`main` is protected: every change arrives by pull request with passing CI and an up-to-date branch.

## Debugging tips

- `handbook-toolkit verify` prints one line per check; the failing line names the file and the issue.
- A build failure names the payload and the inspection that failed. The staging directory sits next
  to `--output` and is always removed; rerun with a new `--output` path.
- `--preview` builds with a toolkit that differs from the book's pin; never use it for a release.
- A CI failure in `edition-preview` or `publication-build` is a real rendering of a book: reproduce it
  with `build-book` on the same book commit.

## Conventions observed in the code

- Python 3.11 with `from __future__ import annotations`, type hints and frozen dataclasses for
  results (`CheckResult`, `Issue`, `BuildResult`).
- Validators return a `CheckResult` with its issues instead of raising; the build raises
  `BuildError` (and `ConvergenceError` for Word page caching), and loading a bad file raises
  `DocumentError`.
- Deterministic output: fixed epochs, sorted entries and byte-reproducible archives.
- Schemas, profiles, fonts and render data ship inside the package; nothing is read from a parent
  checkout.
- Tests use `unittest`, not pytest, and live in `tests/test_<module>.py`.
- Commits follow conventional commits (`feat(toolkit): …`, `fix: …`, `docs: …`) and may carry a
  `Co-Authored-By` trailer for provenance.

## Good first tasks

- Run `make full` and read the output of each check against `repository.py`.
- Read one decision end to end in [`decisions.md`](decisions.md) and follow its pull request; the
  change records up to the split are in the hub's `sdd/changes/`.
- Add a test for an untested branch of a small module such as `books.py` or `catalog.py`.

## Common pitfalls

- Global options go before the subcommand: `handbook-toolkit --root . verify`, not after it.
- A version written in prose goes stale: the documentation-currency check rejects a current-state
  document whose toolkit or template version differs from its source.
- Books must never import a HandbookForge checkout or copy toolkit code; they install the pinned tag.
- The hub's catalog lists approved releases only. The first listing of a book is a manual pull
  request there; its `catalog-update` workflow only moves an already listed book.
- The template mirror (`handbooks-template`) is generated by `scripts/export_template.py`; edit
  `template/book/` here, never the mirror.
