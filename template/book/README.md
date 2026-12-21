# Book template 1.29.0

A starting point for an independent handbook repository. Copy this directory into a new repository,
then replace the identifiers and content. The copy is owned by the book; HandbookForge does not
update it in place.

**New to the platform? Start with [`docs/AUTHOR_QUICKSTART.md`](docs/AUTHOR_QUICKSTART.md).** It
covers creating the repository from the template, the one-time repository settings, the Initialize
book workflow, the first release and the catalog listing request, with no prior knowledge assumed.

The template pins HandbookForge toolkit `0.43.0` and standard profile `1.2.0`. It contains no copied
toolkit source and never imports a parent HandbookForge checkout.

## Reading the book on GitHub

From toolkit 0.23.0, every final release also replaces the repository's `read` branch with the
GitHub edition: one Markdown file per manuscript file with its figures, callouts as GitHub alerts and
working cross-references, starting at the branch's `README.md`. Link it from the book's README as
`https://github.com/<owner>/<repo>/tree/read`. The branch is generated; never edit it.

## What is included

| Path | Purpose |
| --- | --- |
| `book.yaml` | Book descriptor, exact toolkit/profile pins, licenses and catalog metadata |
| `manuscript/book.yml` | Reading order |
| `manuscript/chapters/01-example.qmd` | Replaceable chapter that passes the standard profile |
| `publishing/_quarto.yml` | Quarto project configuration for HTML, Typst/PDF and DOCX; book search, repository edit/issue actions, a library link and a light/dark theme |
| `publishing/metadata.yaml` | Book version and status consumed by the build |
| `Makefile` | `check`, `build` and `full` targets |
| `LICENSE`, `LICENSE-CODE`, `NOTICE.md` | Licensing and attribution |
| `AGENTS.md`, `CONTRIBUTING.md` | Book-owned contributor rules and the repository checks |
| `SECURITY.md`, `_typos.toml` | Vulnerability reporting policy and spelling exceptions of the SDLC baseline |
| `.github/workflows/` | `ci.yml` (fast checks), `release.yml` (guarded release and Pages), `initialize-book.yml` (one-time identity rewrite), `template-release.yml` (tags the template mirror; does nothing in a book), `hygiene.yml` (common checks of the SDLC baseline, blocking), `content.yml` (content checks of the SDLC baseline: documentation lint, offline link checks and an edition preview build, blocking) |
| `.github/dependabot.yml` | Weekly grouped updates of the pinned actions |
| `.github/ISSUE_TEMPLATE/` | Plain-language forms for a content correction and a content proposal |
| `.github/scripts/initialize_book.py` | Book-owned bootstrap rewrite used by `initialize-book.yml` |
| `.gitignore` | Ignores build output, Quarto caches, Python caches and virtualenvs |
| `docs/AUTHOR_QUICKSTART.md` | Step-by-step author onboarding |

## Reader navigation and contributions

- The reading site has full-book search and a light/dark toggle that follows the reader's preference.
- `repo-url` and `repo-actions: [issue]` add **Report an issue** to every page. The navbar links to
  the manuscript source and to the repository's releases page, so no edit link points at a generated
  file. The Initialize book workflow replaces the `OWNER/REPOSITORY` placeholder.
- The navbar's Source link carries the repository's GitHub star count (from toolkit 0.20.0 it is the
  only repository link: no separate star or GitHub icon). `release.yml` reads the count
  before the build, so it is part of the released pages and readers' browsers make no request to
  GitHub; without a count the link is shown alone.
- Two issue forms ask for the page or section, the problem and the evidence, so a report is
  actionable without knowing the internal review process.

The release workflow checks the deployed reading site's local stylesheets, scripts and images
with CoreForge's `site-check` command (installed with the pinned toolkit) after Pages deployment. A missing asset fails the
workflow; publication and deployment alone do not count as a successful release check.

## Install the pinned toolkit

The book installs `handbookforge` from a full HandbookForge commit, not from a parent checkout and
not from copied HandbookForge files. `requirements.txt` contains the pin:

```text
handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge.git@<FULL_COMMIT_SHA>
```

Create a venv inside the book clone and install it:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

The `.venv` lives inside the book clone and must be ignored by the book's `.gitignore`.

Tested on Linux (Ubuntu 24.04) with Python 3.14. Native Windows commands are not tested; see the
HandbookForge [`docs/setup.md`](https://github.com/cesarcastrocuba/handbookforge/blob/main/docs/setup.md) for
prerequisites, no-make guidance and troubleshooting.

## Check and build

```bash
make check
```

`make check` (`handbookforge check`) validates the descriptor and reading order, runs the
cross-reference/label/local image gate and checks the cross-book lock, with one line per step. It is
the fast check suitable for every commit; in CI it also writes annotations and a short job summary.
`make doctor` lists the tools this machine has and `make status` compares the pinned, installed and
latest HandbookForge. `make context` writes the book card and chapter summaries into `_build/context/`
(see [book card and chapter summaries](https://github.com/cesarcastrocuba/handbookforge/blob/main/docs/book-context.md)).

```bash
make build
make full
```

`make build` requires a clean git commit, Quarto `1.11.9`, Poppler `pdfinfo` and qpdf 11 or later. It validates every
chapter against the profile, renders a single-file Markdown edition and renders HTML, Typst/PDF and
DOCX and EPUB once with `--no-execute`, inspects the payloads and atomically creates an eight-file directory in
`../dist`:

- `book-html.zip`
- `book.pdf`
- `book.docx`
- `book.epub`
- `book.md`
- `book-source.zip`
- `publication-manifest.json`
- `SHA256SUMS.txt`

`make full` runs `check` and then `build`. The build does not publish or deploy. Override the output
with `make build OUTPUT=/external/path`.

### Extra release deliverables (optional)

If the book produces additional release deliverables (such as checklist exports, templates or data files), the book can opt in by adding a `release-assets` target to its `Makefile`:

<!-- markdownlint-disable MD010 - a Makefile recipe needs tab indentation -->

```makefile
release-assets:
	mkdir -p "$(RELEASE_ASSETS_DIR)"
	cp _build/exports/* "$(RELEASE_ASSETS_DIR)/"
```

<!-- markdownlint-enable MD010 -->

When present, `release.yml` runs `make release-assets RELEASE_ASSETS_DIR="$RUNNER_TEMP/extra-assets"`, validates file constraints (regular files, safe names, size caps, no collisions with core payloads), confirms the working tree stays clean, packages them deterministically into `book-extras.zip`, and writes `EXTRAS-SHA256SUMS.txt`. Books without this target publish only the standard seven files.

Without `make`, run the same commands directly:

```bash
handbookforge --root . check
handbookforge build-book --repo . --commit "$(git rev-parse HEAD)" --output ../dist --mode chapter
```

## Before the first commit

1. Run the Initialize book workflow, or replace `id`, `title`, `catalog.slug` and `catalog.summary`
   in `book.yaml` by hand. The workflow also rewrites the Quarto metadata, the notices and the README
   title.
2. Replace `publishing/metadata.yaml` with the real version and status.
3. Keep the `toolkit` and `profile.version` pins exact; never use a range.
4. Replace the HandbookForge commit SHA in `requirements.txt` with the reviewed commit.
5. Replace `01-example.qmd` with the approved brief and outline.
6. Replace the copyright and attribution in `NOTICE.md` with the book's own.
7. Add the book's own `AGENTS.md` rules without copying HandbookForge source code.
8. Run `make check` and the book's own reviews.

## Upgrade the book

Books upgrade deliberately, not automatically. Follow HandbookForge's
[`docs/book-upgrade.md`](https://github.com/cesarcastrocuba/handbookforge/blob/main/docs/book-upgrade.md):
read the changelog, update the toolkit commit and the profile pin together, reinstall, run
`make check` and `make full`, and review the rendered HTML/PDF/DOCX before merging.

## Rules

- Canonical content lives in `manuscript/`.
- Generated artifacts are never committed.
- The book pins the toolkit; it does not import a parent checkout or copy `tools/`, schemas or
  shared scripts.
- The book requests catalog listing only after an approved release.
