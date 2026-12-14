# Contributing

Read [`AGENTS.md`](AGENTS.md) first. It applies to people and AI agents alike.

## Local setup

See [`docs/setup.md`](docs/setup.md) for supported platforms, prerequisites, troubleshooting and the
independent-book toolkit install.

```bash
git clone https://github.com/cesarcastrocuba/handbookforge.git
cd handbookforge
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements-dev.txt
```

The checks need Python and the packages in `requirements-dev.txt`: the toolkit with `jsonschema` and
`PyYAML`, plus `fonttools` and `brotli` for the font tests. Rendering runs through
`handbookforge build-book` and needs Quarto `1.11.9` and Poppler `pdfinfo`; the checks above do not
run it.

## Checks

```bash
make check    # unit tests + fast validators
make full     # fast checks + full repository validators
```

`make check` must pass before every commit. `make full` must pass before review. If a check cannot
run, say so in the change record; do not claim it passed.

Every pull request also runs the `hygiene` workflow, the common tier of the
[SDLC baseline](https://github.com/cesarcastrocuba/coreforge/blob/main/sdlc/README.md) shipped by
CoreForge: branch and title conventions, workflow lint, workflow security, secret scan, spelling
and `.editorconfig`. It is blocking (`enforce: true`): a finding fails the job and the pull
request cannot merge. Add a real word that `typos` flags to `_typos.toml`.

The `code` workflow, the code tier of the same baseline, runs Ruff (rules `E4,E7,E9,F`), a
known-vulnerability audit of the installed packages (pip-audit) and a license check
(`coreforge licenses`). It is blocking too. A few older test and evidence scripts keep compact
one-line statements through `per-file-ignores` in `pyproject.toml` until the planned `ruff format`
pull request; new code must not add any.

It also runs "Architecture" (`coreforge arch-check`, the platform's testing strategy,
forge-platform `PLAT-DEC-007`): HandbookForge imports only the forges CoreForge's registry lists
in its `uses` (CoreForge, DesignForge, DiagramForge), never a higher layer. It reports only until
the rollout makes it blocking. Coverage joins once the suite runs with its system tools in that
job.

## Pull requests and changes

- Keep one concern per change and one writer per file.
- Use conventional commits, for example `feat(toolkit): add catalog validator` or
  `docs(plan): record phase gates`.
- Substantive work records its scope and evidence in the pull request; an owner decision gets an
  `HF-DEC` row in [`docs/decisions.md`](docs/decisions.md). Small typo fixes need neither.
- The pull-request description states purpose, files, commands run with results, checks not run,
  licensing impact and open owner decisions.
- Reviewers post `APPROVE` or `CHANGES_REQUESTED` with findings classified Critical, Major, Minor or
  Optional. The reviewer must differ from the implementer.
- The owner merges after review. Do not merge your own pull request.
- `main` is protected (`HUB-DEC-018`, carried over by `HF-DEC-001`): every change arrives through a pull request with passing CI,
  and direct pushes are rejected, including for administrators. Branch protection enforces
  `HUB-DEC-026`: a branch must be up to date with `main` before merge; update it with
  `gh api -X PUT repos/<owner>/<repo>/pulls/<number>/update-branch` (or `gh pr update-branch`
  where the installed `gh` provides it) and let CI re-run. The update changes the head commit, so the merge command
  must name the new head.
- A trailer naming the contributing tool, such as `Co-Authored-By`, is allowed and records
  provenance only (`HUB-DEC-025`).
- Use a merge commit when a pinned commit lives on the branch; squashing would orphan the pin.

## Changing shared contracts

Changes to `src/handbookforge/schemas/`, `profiles/`, the toolkit CLI or the catalog schema affect every book. Treat them as
versioned API changes:

1. Record a proposal in the pull request and, when the Owner decides, in `docs/decisions.md`.
2. Keep backward compatibility or state the migration explicitly.
3. Update tests and fixtures for both accepted and rejected input.
4. Bump the toolkit and profile versions according to the compatibility rules in
   [`docs/releasing.md`](docs/releasing.md) and [`docs/book-upgrade.md`](docs/book-upgrade.md).
5. Obtain owner approval for profile or licensing changes.

## Adding a book

Books are independent public repositories created from `template/book/`. The generated mirror
`cesarcastrocuba/handbooks-template` provides **Use this template**, and
[`docs/author-guide.md`](docs/author-guide.md) describes the whole path from creation to listing. The
template copy is owned by the book: it pins an exact `handbookforge` version, keeps its tests with
its content, and runs its own `make check` and release workflows.

A book is listed only after an approved release. The first listing and every withdrawal are manual
catalog pull requests in `handbooks-hub`, reviewed and merged by the Owner; the hub's `catalog-update` workflow only moves an
already listed book to a newer release. Do not add a book entry as part of implementing a book
repository.

## Technical stack

The versions below are the ones this repository uses. CoreForge's registry
(`sdlc/repos.json`) sets them for every product, and the hygiene check fails when they
or this table drift.

<!-- coreforge:stack:begin -->
<!-- Generated by `coreforge stack-docs --write` from CoreForge's registry; do not edit. -->

| Component | Version |
| --- | --- |
| Python supported | 3.14 or later |
| Python in CI | 3.14 |
| Quarto | 1.11.9 |
| Runner | ubuntu-24.04 |
| CoreForge | v0.17.0 |
| DesignForge | v0.8.0 |
| DiagramForge | v0.3.0 |
<!-- coreforge:stack:end -->
