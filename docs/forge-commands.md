# Forge commands: `check`, `doctor`, `status`, `release-check`, `release` and `upgrade`

**Status:** Implemented in `0.27.0` (`HF-DEC-004`), on CoreForge `v0.4.0`
([forge contract](https://github.com/cesarcastrocuba/coreforge/blob/main/docs/contract.md)).

These commands answer the questions every forge answers the same way: can this machine build, what
is pinned here, is this commit ready to release, and how do I move to a newer release. The shared
parts (the `Problem`/`Result` model, the doctor probes, tags and pins, the CI report) come from
CoreForge; HandbookForge adds what is about books (the descriptor, the pin in `requirements.txt`, the
edition in `publishing/metadata.yaml`, the cross-book lock and the book's `release` workflow).

Run them from a book repository root, or pass `--root`:

```bash
handbookforge check --github
handbookforge doctor
handbookforge doctor --build
handbookforge status --online
handbookforge release-check 1.2.0
handbookforge release 1.2.0
handbookforge release 1.2.0 --dispatch --catalog
handbookforge upgrade --dry-run
handbookforge upgrade --to v0.27.0
```

## Output and exit codes

Every command prints a few facts, one line per problem (`file:line: severity[code]: message`) and a
summary line, `handbookforge <command>: OK` or `FAILED`. `--json` prints one
`coreforge.result/v1` document instead, and `--github` adds GitHub annotations and a short table to
the job summary. The exit code is `0` without errors and `1` with at least one error; warnings and
notes never fail a command.

## `check`

The book's fast gate in one command and one short report: `validate-book --full`,
`validate-references` (skipped when the descriptor or reading order already has errors) and the
cross-book lock. With `--github`, the job summary gets one row per step and at most twenty problem
lines, and each problem is an annotation on its file. It checks the same things as the template's
`make check`.

## `doctor`

Checks the tools: `git`, PyYAML and jsonschema are required; Quarto (1.11.9 or later) and qpdf (11 or
later) are required with `--build` and reported as missing-optional otherwise; `pdfinfo`, LibreOffice
(`soffice`, for Word page numbers) and Graphviz (`dot`) are optional. `data.tools` lists each version.

## `status`

Reports the installed HandbookForge, the book's edition and descriptor versions, and the pin in
`requirements.txt` with its tag (from a `# vX.Y.Z` comment on the pin line or the
`# HandbookForge vX.Y.Z (...)` line above it). It flags:

| Code | Severity | Meaning |
| --- | --- | --- |
| `pin-missing`, `pin-not-exact` | error | no HandbookForge pin, or not a full 40-character commit |
| `toolkit-mismatch` | error | `book.yaml` `toolkit` differs from the pinned tag |
| `old-package-name`, `old-name` | warning | the pin, Makefile or a workflow still uses `handbook-toolkit` |
| `installed-differs` | warning | the installed version is not the pinned one |
| `xref` | error | a keyed cross-book reference is missing from `xrefs.lock.json` |
| `newer-release` | note | with `--online`, a newer HandbookForge release exists |

## `release-check VERSION`

What must hold before the book's `release` workflow tags `vVERSION`: the version is `X.Y.Z` or
`X.Y.Z-rc.N`; `publishing/metadata.yaml` states `X.Y.Z` (the base version for a pre-release); the
working tree is clean; `validate-book --full` and the cross-book lock pass; and the tag does not
exist in the book's repository (`repository.url` in `book.yaml`). A `CHANGELOG.md`, when the book has
one, should have a `## [X.Y.Z]` section, and HEAD should be the tip of the default branch, because the
workflow builds that tip. `--offline` skips the two remote checks.

## `release VERSION`

Runs `release-check`, then:

- without `--dispatch`, prints the steps it would take (the release workflow, then the hub's
  `catalog-update` for a final release) and changes nothing;
- with `--dispatch`, starts the book's `release` workflow from the default branch, using `GH_TOKEN`
  or `GITHUB_TOKEN`;
- with `--wait`, waits for that run and reports its result;
- with `--catalog` (implies waiting), after a successful final release, starts the hub's
  `catalog-update` for `<catalog slug>=vX.Y.Z`. That workflow verifies the published files and opens a
  hub pull request; the owner still reviews and merges it. Pre-releases are never listed.

The owner's approval of a release is still required (book `AGENTS.md`); the command only replaces
the manual steps once that approval exists.

## `upgrade`

Moves the book to a HandbookForge release, the latest by default or `--to vX.Y.Z`: it rewrites the
pin line (also from the old `handbook-toolkit` name), the `HandbookForge vX.Y.Z (abc1234...)` comment
above it and `toolkit:` in `book.yaml`. `--dry-run` reports the change without writing it. It does not
install anything or change workflows: install the new pin, run `make check`, compare with the
template's release notes in [book-upgrade.md](book-upgrade.md) and open a pull request.
