# Contributing

Open an issue or a pull request against `main`. Keep one concern per pull request; the
Owner reviews and merges. See [`AGENTS.md`](AGENTS.md) for roles and rules.

## Repository checks

Besides this repository's own checks, every pull request runs the `hygiene` workflow, the common
tier of the [SDLC baseline](https://github.com/cesarcastrocuba/coreforge/blob/main/sdlc/README.md)
shipped by CoreForge:

- the branch is named `<type>/<topic>` (for example `fix/broken-link` or `content/chapter-5`) and the
  pull request title is a Conventional Commit (for example `fix(ch05): correct the latency figure`);
  `main` takes squash merges only, so the title becomes the commit;
- workflow lint (actionlint) and workflow security (zizmor);
- a secret scan of the whole history (gitleaks);
- spelling (typos), with this repository's exceptions in `_typos.toml`.

It also runs the `content` workflow, the content tier: Markdown lint (markdownlint-cli2) and an
offline link and anchor check (lychee) of the repository documentation, Ruff on helper scripts, and
a build of the edition preview whose HTML is link-checked offline and uploaded as the
`content-preview` artifact.

A weekly scheduled run of `content` also checks external URLs; list any that must be skipped in
`.lycheeignore`.

Both workflows are blocking (`enforce: true`): a finding fails the job and the pull request
cannot merge until it is fixed.
Dependabot keeps the pinned actions current, and [`SECURITY.md`](SECURITY.md) explains how to
report a vulnerability.
