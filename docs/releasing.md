# Releasing HandbookForge

How a HandbookForge release is previewed, approved, tagged and taken up by a book. The library
operations (catalog updates, rollback of a catalog entry, withdrawal, incidents) stay in the hub's
[operations runbook](https://github.com/cesarcastrocuba/handbooks-hub/blob/main/docs/operations-runbook.md).

## Preview and approval


Neither gate above shows what a reader will see. A release is immutable, so the editions are
inspected before anything is tagged (`HUB-DEC-036`).

Every pull request runs the `edition-preview` job of `ci.yml`. It builds the template book, the
sample book and the Solutions Architecture Handbook (the platform's first full-size book, Phase 6)
with the pull request's toolkit, as a `--preview` build that cannot pass for a release, and uploads
one artifact per book, `edition-preview-template`, `edition-preview-sample` and
`edition-preview-solutions-architecture`, kept for 14 days:

| Path in the artifact | What it is |
| --- | --- |
| `PREVIEW.md` | Source commit, preview version, file list and any step that was not run |
| `edition/` | The eight files `build-book` produces, including `book.pdf`, `book.docx` and `book-html.zip` |
| `libreoffice/book-docx-as-libreoffice.pdf` | The DOCX as LibreOffice renders it: what a viewer other than Word shows |
| `screenshots/` | The reading site's top-level pages and its largest page, at 1440 px and 390 px, light and dark |
| `visual-audit/` | Sample artifact only: the design-contract capture of change `0127`, described below |

The job is not a required check. A failed sample preview means the pull request's toolkit cannot
build the published sample as it is; say so in the pull request, with the reason.

The same preview runs locally:

```bash
python3 -m pip install -r requirements-dev.txt -r scripts/requirements-edition-preview.txt
python3 -m playwright install chromium
python3 scripts/edition_preview.py --template --output /tmp/edition-preview
python3 scripts/edition_preview.py --repo PATH_TO_BOOK --output /tmp/edition-preview-book
```

Without LibreOffice or Playwright the script still builds the editions and records the skipped step
in `PREVIEW.md`; `--require-tools` turns a missing tool into a failure, as in CI.

**Design-contract capture.** The sample preview also builds the Quarto portal and runs
`scripts/visual_audit.py capture`. It serves the sample site and the portal from one local
origin and writes to `visual-audit/`:

- `screenshots/`, with these captures:
  - the portal home, a portal guide, the book home and two consecutive chapters, at 1440x900 and
    390x844, light and dark;
  - the chapter and the guide without JavaScript;
  - the search palette with a real query;
  - a contact sheet of a native chapter-to-chapter navigation at both widths;
- `checks.json`, the measured checks. Each check is named after the finding of the 2026-12-02
  design audit that it guards, for example `C1-rail-title-size` or `A4-hub-link-on-phone`.

`KNOWN_GAPS` in the script lists the checks that the toolkit fails today. With `--strict`, which CI
uses, the step fails when another check fails. It also fails when a listed gap now passes, so the
change that fixes a gap removes its id in the same pull request.

A pull request that changes the reading site or the portal shows its before and after. Capture `main`
and the branch, then pair them:

```bash
python3 scripts/visual_audit.py capture --book SITE --portal PORTAL --output /tmp/va-after
python3 scripts/visual_audit.py compare --before /tmp/va-main --after /tmp/va-after --output /tmp/va-compare
```

`compare` writes a side-by-side sheet and the changed-pixel ratio for every screenshot that both
captures share. `SITE` is the unpacked `book-html.zip`. `PORTAL` is the output of
`python -m handbookforge.portal catalog/catalog.json --output PORTAL --engine quarto`.

**Owner acceptance checklist.** Before tagging a toolkit or template release, or dispatching a book
release, the Owner downloads the artifact of the pull request that is about to merge
(`gh run download RUN_ID -n edition-preview-sample`) and checks:

1. **Word.** Open `edition/book.docx` in desktop Word: indexes must be populated without an update prompt.
   - Callout titles are bold and carry their role colour.
   - "Contents" lists the headings with cached page numbers on open.
   - Each list (tables, figures) shows its entries with page numbers, and an entry jumps to its
     target.
   - Captioned tables show their banding; tables inside callouts do not.
   - Click each of Contents, List of Tables and List of Figures and press F9 (Update entire table).
     Each must regenerate correctly. The initial cached numbers use LibreOffice pagination with
     packaged fonts; F9 gives desktop Word's pagination. Verify both states before tagging.
   - Text and headings use Inter and code uses JetBrains Mono; both are embedded in the DOCX.
2. **Other viewers.** `libreoffice/book-docx-as-libreoffice.pdf` shows "Contents" and the lists with
   entries, not empty headings.
3. **PDF.** `edition/book.pdf` has the cover, contents, lists and running headers in place.
4. **Reading site.** The screenshots are legible in light and dark at both widths: no overflow, no
   doubled rules, no unreadable contrast.

A defect found here is fixed in the same pull request or the next one. Visual corrections are
grouped into one release per round instead of one release per correction.

## Tag and release

The `release` workflow creates the tag `vX.Y.Z` and its GitHub release, so the tag needs no
local `git push`. Dispatch it from `main` only after the Owner has approved the tag (an `HF-DEC`
entry) and the release pull request has merged:

```bash
gh workflow run release.yml --ref main -f version=0.24.0 -f sha=<full commit of main> -f dry_run=false
```

It refuses to run when the commit is not on `main`, when `pyproject.toml` or
`handbookforge.__version__` at that commit name another version, when `CHANGELOG.md` has no
section for the version, or when the tag already exists; a tag is never moved. The release notes
are that changelog section. Leave `dry_run` at its default (`true`) to run the checks alone.
Releases up to `0.23.1` were tagged `toolkit-vX.Y.Z` in `handbooks-hub`; those tags stay there.

The template tag `template-vX.Y.Z` lives in `cesarcastrocuba/handbooks-template`, which this repository's
token cannot write to. The mirror's own `template-release` workflow creates it (see
[Template distribution](template-distribution.md)).

---

## Origin seal

A book's `release.yml` (template) signs a GitHub build-provenance attestation for every file it
publishes (`HF-DEC-023`): the PDF, Word, EPUB and Markdown editions, the HTML and source archives,
`publication-manifest.json`, `SHA256SUMS.txt` and, when present, the extras. The seal records the
repository, the workflow and the commit that built each file, and it is stored with GitHub's
attestations for the repository, so the files themselves do not change. It needs no key or
certificate: the run's OpenID Connect identity signs it through Sigstore, which is why the `build`
job has `id-token: write` and `attestations: write`.

A reader checks a downloaded file with the GitHub CLI:

```bash
gh attestation verify book.pdf --repo cesarcastrocuba/handbook-security-architecture
```

The command fails when the file was changed or did not come from that repository's workflow. The
seal proves origin and integrity; it is not an approval or a legal signature, and it does not stop
copying, which the CC BY-SA licence allows. Checksums in `SHA256SUMS.txt` stay: they let a reader
check the bytes without the GitHub CLI.

---

## Take a release into a book

Books pin exact versions of `handbookforge` and editorial profiles. Upgrades are deliberate,
reviewed changes; nothing upgrades automatically.

### Order of operations

```text
[Implementer] Review changes & create branch
      │
[Implementer] Bump pins in book.yaml & requirements.txt
      │
[Implementer] Reinstall in .venv & run checks (check, full, build)
      │
[Implementer] Inspect rendered artifacts & open PR
      │
[Reviewer]    Independently reproduce checks & review diff
      │
[Owner]       Approve & merge PR to main
```

### Step-by-step instructions

1. **Review release notes [Implementer]**:
   Read the HandbookForge `CHANGELOG.md` and [`docs/book-upgrade.md`](book-upgrade.md) for the target toolkit
   version and all intermediate versions. Identify any changes in build commands, manifest fields,
   or packaged render assets.

2. **Create a working branch [Implementer]**:
   In the book repository clone:
   ```bash
   git switch -c chore/upgrade-toolkit-<target-version>
   ```

3. **Update version pins [Implementer]**:
   Edit `book.yaml` to update the toolkit version and, if approved, the profile version:
   ```bash
   sed -i 's/^toolkit: .*/toolkit: "<target-version>"/' book.yaml
   # Only if adopting a new approved profile version:
   sed -i 's/^  version: .*/  version: "<profile-version>"/' book.yaml
   ```

4. **Update dependency commit [Implementer]**:
   Update `requirements.txt` to reference the exact reviewed HandbookForge commit SHA for the target toolkit:
   ```text
   handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge.git@<reviewed-commit-sha>
   ```

5. **Reinstall toolkit [Implementer]**:
   ```bash
   source .venv/bin/activate
   python3 -m pip install --upgrade -r requirements.txt
   handbookforge version
   ```

6. **Execute local verification and artifact build [Implementer]**:
   ```bash
   make check
   make full
   ```
   *(Note: `make full` builds artifacts only in books whose Makefile runs the build, such as those
   using `template/book/Makefile`, which writes to `$(OUTPUT)`. `build-book` refuses to overwrite
   existing output, so remove the configured output directory before building again. A book whose
   `make full` runs no build, such as `handbook-sample-01`, must run `handbookforge build-book`
   directly before step 7; its publication workflow does the same.)*

7. **Inspect rendered outputs [Implementer]**:
   Examine generated HTML, PDF, and DOCX files in the staging directory. Verify font rendering
   (Inter for text and headings and JetBrains Mono for code in every edition), heading layout, table column widths, and page
   breaks.

8. **Submit pull request [Implementer]**:
   Push the branch and open a pull request against `main`. Record the exact commit SHA, updated
   pins, and verification results in the PR description.

9. **Independent review [Reviewer]**:
   Check out the pull-request branch in an isolated clone. Run `make check`, `make full` and
   the book's artifact build as described in step 6. Confirm artifacts meet profile standards. Approve the PR with
   recorded findings.

10. **Authorize and merge [Owner]**:
    Owner verifies that any profile change is intentional, confirms green CI, and merges the pull
    request into `main`.

---

