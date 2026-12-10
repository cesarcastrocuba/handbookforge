# Contributing

Open an issue or a pull request against `main`. Keep one concern per pull request; the
Owner reviews and merges. See [`AGENTS.md`](AGENTS.md) for roles and rules.

## Repository checks

Besides this repository's own checks, every pull request runs the `hygiene` workflow, the common
tier of the [SDLC baseline](https://github.com/cesarcastrocuba/handbookforge/blob/main/sdlc/README.md)
shipped by HandbookForge:

- the branch is named `<type>/<topic>` (for example `fix/broken-link` or `content/chapter-5`) and the
  pull request title is a Conventional Commit (for example `fix(ch05): correct the latency figure`);
  `main` takes squash merges only, so the title becomes the commit;
- workflow lint (actionlint) and workflow security (zizmor);
- a secret scan of the whole history (gitleaks);
- spelling (typos), with this repository's exceptions in `_typos.toml`.

The workflow reports findings as warnings until it is switched to `enforce: true`. Dependabot keeps
the pinned actions current, and [`SECURITY.md`](SECURITY.md) explains how to report a
vulnerability.
