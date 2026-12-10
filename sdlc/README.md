# SDLC baseline

One way of working for every repository of the project: HandbookForge, the hub, the template,
the books, DocForge and the DocForge case sites. HandbookForge ships the shared pieces; each
repository pins them by commit, so nothing is copied by hand and an update is one Dependabot pull
request.

The baseline was approved by the Owner on 2026-12-10 (rollout in phases, shipped from
HandbookForge). It adds to each repository's own `make check` / `make full` gates; it does not
replace them.

## Tiers

| Tier | Repositories | Checks |
| --- | --- | --- |
| Common | all | Branch name and Conventional Commit title, workflow lint (actionlint), workflow security (zizmor), secret scan of the history (gitleaks), spelling (typos), `.editorconfig`; Dependabot; actions pinned by commit; `SECURITY.md`; repository settings below |
| Code | HandbookForge, hub, DocForge | Ruff lint and format, gradual type checks (mypy), coverage reported with a floor, CodeQL, dependency audit (pip-audit) |
| Content | template, books, case sites | Build of the HTML edition on every pull request, English spelling with a project word list, Markdown lint of repository documentation, Ruff on helper scripts; the weekly external link check comes from the HandbookForge link-check work |

## What HandbookForge provides

| File | Use |
| --- | --- |
| `.github/workflows/reusable-hygiene.yml` | The common tier, called with `uses:` and pinned by commit. `enforce: false` reports findings as warnings; `enforce: true` fails the job. |
| `sdlc/templates/hygiene.yml` | The caller workflow to copy into a repository; replace `COMMIT` and `vX.Y.Z`. |
| `sdlc/templates/dependabot-actions.yml` | Dependabot for content repositories (actions only). Code repositories add their package ecosystem. |
| `sdlc/templates/_typos.toml` | Shared spelling exceptions (commit hashes, RTO, PDF and PNG terms, cited authors). Copy as `_typos.toml` and add the repository's words. |
| `sdlc/templates/SECURITY.md` | The security policy: private reporting through the Security tab. |
| `sdlc/repo-settings.sh` | The repository settings, applied by the Owner (cloud agents cannot change settings). |

## Repository settings

`sdlc/repo-settings.sh` sets, on every repository:

- squash merge only, with the pull request title as the commit title, and branch deletion after
  merging;
- Dependabot alerts and security updates, secret scanning with push protection, and private
  vulnerability reporting;
- a `main` ruleset: pull request required, no force-push, no deletion, linear history;
- a `release-tags` ruleset: `v*`, `toolkit-v*` and `template-v*` tags cannot be moved or deleted,
  which also protects the hub's `toolkit-v*` tags that earlier pins install from.

- required status checks on `main`: each repository's own CI gate (for example `Fast checks` in
  the books, `checks` in HandbookForge and the hub, `tests` in DocForge, `documents` in the case
  sites), so a pull request cannot be merged while its CI is red or still running. The `hygiene`
  jobs join when a repository switches them to `enforce: true`.

The owner can bypass nothing: an emergency change goes through a pull request, or the ruleset is
disabled for the time it takes. Creating release tags stays open, because the release workflows
create them. `sdlc/repo-settings.sh --report` lists any classic branch protection left on `main`;
remove it so that the rulesets are the only source of protection.

## Rollout

1. Repository settings: the Owner runs `sdlc/repo-settings.sh --dry-run`, then without
   `--dry-run`.
2. Common tier in report-only mode: one pull request per repository adds `hygiene.yml`,
   Dependabot, `SECURITY.md` and `_typos.toml`.
3. Code tier: Ruff (one formatting pull request per repository, listed in
   `.git-blame-ignore-revs`), mypy on new and public modules first, CodeQL and pip-audit.
4. Content tier: HTML build on pull requests, spelling and Markdown lint.
5. Each repository switches to `enforce: true` once it is clean, and the Owner marks the checks
   as required in the `main` ruleset.

## Adopting the baseline in a repository

1. Copy `sdlc/templates/hygiene.yml` to `.github/workflows/hygiene.yml` and set the commit of the
   HandbookForge release it pins (and its version in the comment).
2. Copy `sdlc/templates/dependabot-actions.yml` to `.github/dependabot.yml`; a code repository
   adds its `pip` or `uv` entry.
3. Copy `sdlc/templates/SECURITY.md` and `sdlc/templates/_typos.toml` to the repository root.
4. Mention the `hygiene` check in the repository's `CONTRIBUTING.md` or `README.md`.

## From report-only to blocking

1. Open the latest `hygiene` run on `main` and read its job summary: each tool reports its count.
2. Fix the findings, or add genuine words to `_typos.toml`. Do not silence a secret finding:
   rotate the secret first, then record the false positive in `.gitleaksignore` with its
   fingerprint.
3. When the summary shows zero for every tool, set `enforce: true` in `hygiene.yml` in its own
   pull request.
4. After it is merged, the Owner adds the `hygiene` jobs to the required checks of the `main`
   ruleset.

## Branches, commits and pull requests

- **Branches** are short-lived and named `<type>/<topic>` in lower case with hyphens, such as
  `feat/xref-checker`, `fix/portal-search` or `content/chapter-12-review`. Types:
  `feat`, `fix`, `docs`, `content`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `release`,
  `revert`. Dependabot branches (`dependabot/...`) are accepted as they are. Agents follow the same rule (Owner
  decision 2026-12-10): no tool-specific prefixes such as `claude/`. A branch is deleted when its
  pull request merges.
- **Pull request titles** follow [Conventional Commits](https://www.conventionalcommits.org/):
  `<type>(<optional scope>): <summary>`, with `!` before the colon for a breaking change, such as
  `fix(portal): keep the search box visible`. Because `main` takes squash merges only, the title
  becomes the commit on `main`, and the changelog and version bump are read from it.
- **Commits on a branch** should follow the same format, but only the pull request title is
  checked: the branch's commits are squashed away.
- **Provenance:** a tool that contributed may be named in a `Co-Authored-By` trailer; it assigns no
  role.
- The `conventions` job of `reusable-hygiene.yml` checks the branch name and the title on every
  pull request. Its patterns are the inputs `branch-pattern` and `title-pattern`.

## Release conventions

- Semantic versions; tags `vX.Y.Z` (the hub keeps `toolkit-v*` and the template keeps
  `template-v*`).
- Releases run through `workflow_dispatch` with a dry run where offered, and publish checksums.
- Every pull request that changes behaviour updates `CHANGELOG.md` or the release notes.

## Updating a tool version

The tool versions are pinned in the `env` block of `reusable-hygiene.yml`. Bump them in one pull
request, run it on this repository, and record the change in `CHANGELOG.md`. The callers pick it
up through Dependabot.
