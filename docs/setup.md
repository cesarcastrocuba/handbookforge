# Setup and local checks

This guide is for people who want to run HandbookForge's checks or work on an independent book. Reading a
published handbook needs no installation.

## 1. Who needs what

| Role | Needs | Does not need |
| --- | --- | --- |
| Reader of a published handbook | A browser and the book's reading site or release downloads | Python, Git, Quarto |
| Contributor to HandbookForge | Git, Python 3.11+, pip, venv; `make` unless using the no-make path | Quarto, Poppler, PDF/DOCX tools |
| HandbookForge maintainer | The contributor setup plus CI and toolkit knowledge | A local publication toolchain |
| Independent book author | Python, venv, Git and the pinned `handbookforge` | A HandbookForge checkout, copied toolkit code or schemas |

The current validators check contracts, catalog/profile/book descriptors and repository files. The
render toolchain (Quarto, Typst for PDF, Pandoc for DOCX, Poppler `pdfinfo`, qpdf and LibreOffice
Writer for the Word page-number probe) is the optional build described in section 7. It is not
required for validator-only work. When Quarto is installed, the unit suite runs its real renderer
tests instead of skipping them.

## 2. Tested platforms and prerequisites

| Item | Tested state |
| --- | --- |
| OS | Ubuntu 24.04 (GitHub Actions `ubuntu-24.04`) and a Linux workstation |
| Python | 3.14 (required by the toolkit; CoreForge `CF-DEC-009`) |
| Git | 2.43+ |
| pip | Installed with the Python environment |
| venv | Python's `venv` module; `ensurepip` must be available |
| make | GNU make; optional if using the no-make path |

macOS and native Windows are **not tested**. The POSIX shell commands below work on Linux. If you
use PowerShell on Windows, the venv activation command is:

```powershell
.venv\Scripts\Activate.ps1
```

That activation line is provided for accuracy only; no native Windows command sequence is claimed as
tested. Use WSL or a Linux environment if you need the tested path.

## 3. Prerequisites on Debian/Ubuntu

```bash
sudo apt update
sudo apt install -y git python3 python3-pip python3-venv make
```

Ubuntu 24.04's `python3` is 3.12; the toolkit needs Python 3.14. Install it alongside, for example
with `uv python install 3.14` or the deadsnakes PPA (`python3.14`, `python3.14-venv`), and create
`.venv` with that interpreter.

If `python3 -m venv` reports that `ensurepip` is missing, install the venv package for the exact
Python minor version, for example:

```bash
sudo apt install -y python3.14-venv
```

Substitute your installed version. Then delete and recreate `.venv`.

Verify the basics:

```bash
git --version
python3 --version
python3 -m pip --version
make --version
```

## 4. HandbookForge contributor or maintainer quickstart

These are the exact commands in the README quickstart. They create `.venv` **inside the clone**, not
in an external temporary directory.

```bash
git clone https://github.com/cesarcastrocuba/handbookforge.git
cd handbookforge
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements-dev.txt
make check
make full
```

`requirements-dev.txt` installs the editable local toolkit (`-e ./tools`) with its
`jsonschema`/`PyYAML`/`segno` dependencies, plus `fonttools`, `brotli` and `tinycss2` for the font, archive
and reading-site CSS tests.

- `make check` runs the unit tests and the fast validators.
- `make full` runs the same checks plus documentation-link, documentation-currency and full
  template checks.
- `.venv/` is ignored by Git. HandbookForge's checks do not scan it.

The critical path note: an **external** temporary venv is not proof that this in-repo `.venv`
quickstart works. Test the commands above in the clone, or use CI, which creates `.venv` in the
checkout.

## 5. No-make path

Use this when GNU make is unavailable. It is the same environment and the same checks.

```bash
git clone https://github.com/cesarcastrocuba/handbookforge.git
cd handbookforge
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements-dev.txt

PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m handbookforge --root . verify
PYTHONPATH=src python3 -m handbookforge --root . verify --full
```

The last command is the full current-scope check. It does not build HTML, PDF or DOCX.

## 6. Troubleshooting

### `No module named venv` or `ensurepip is not available`

Install the distro venv package for your Python version, then recreate the environment:

```bash
sudo apt install -y python3-venv
rm -rf .venv
python3 -m venv .venv
```

If a version-specific package is required, use `python3.14-venv` or the matching minor version.

### `pip: command not found`

Use the interpreter-bound form inside the activated environment:

```bash
python3 -m pip --version
```

If that fails, install `python3-pip`, activate the venv and try:

```bash
python3 -m ensurepip --upgrade
```

If `ensurepip` is still unavailable, install the distro venv package and recreate `.venv`.

### `externally-managed-environment` when installing

The system Python refuses global installs. Activate the venv and install there:

```bash
source .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
```

### `make: command not found`

Install `make` or use the [no-make path](#5-no-make-path).

### `python3` is too old

The toolkit requires Python 3.14 or newer. Check `python3 --version`; install or select a supported
interpreter and recreate `.venv` with that interpreter.

### The environment or scanner rejects an in-repo `.venv`

The repository's `.gitignore` excludes `.venv/` and the checks do not scan it. A different tool may
still scan ignored directories. If that tool is part of your workflow, configure its exclusion or
use its documented external-environment mode; that is a different setup path and does not establish
that the in-repo quickstart above works. Do not describe an external temp venv as proof of the
in-repo path.

## 7. Independent book authors and the pinned toolkit

A book repository owns its manuscript and installs the shared toolkit from a pinned HandbookForge commit. It
must not import a parent checkout or copy HandbookForge's source, schemas or scripts.

The template contains a `requirements.txt` with a direct, non-editable VCS pin:

```text
handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge.git@<FULL_COMMIT_SHA>
```

Use a full 40-character commit SHA, never a branch name or a range. The template's committed value
is a working example; replace it with the HandbookForge commit the book has reviewed.

```bash
git clone https://github.com/OWNER/BOOK.git
cd BOOK
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
handbookforge --root . validate-book
```

After the reading order and pilot exist, run the full descriptor/reading-order check:

```bash
handbookforge --root . validate-book --full
```

Structural manuscript validation through the standalone `validate-manuscript` command requires an
explicit reviewed profile path:

```bash
handbookforge --root . validate-manuscript manuscript/chapters/pilot.qmd --mode section-pilot --profile /path/to/standard-profile.yaml

handbookforge --root . validate-manuscript manuscript/chapters/ch01.qmd --mode chapter --profile /path/to/standard-profile.yaml
```

The validator checks structure only: labels, opening callouts, worked example, review checklist
placement, closing order, actual paragraph/callout forms, non-empty bodies, duplicates, malformed or
unclosed callouts, and delimiter-length-aware fenced-code exclusion. In chapter mode it applies the
section/unit rules to each ordinary content section; Worked Example and Further Reading are exempt. It
does not judge meaning, factual accuracy, prose quality or visual usefulness, and it never requires a
diagram or table.

The explicit `--profile` path is a limitation of the standalone command. `build-book` does resolve the
exact `book.yaml` profile pin from the installed package (`profile_resources.load_profile`) and accepts
`--profile` only as an explicit override; `validate-manuscript` does not use packaged resolution yet.
For an independent book an absolute profile path is simplest. Do not silently substitute a different
profile.

The toolkit validates descriptor, catalog/profile/book schema, reading-order and structural
manuscript form. Chapter mode applies the section/unit rules to each ordinary content section;
Worked Example and Further Reading are special sections. Prose quality, factual accuracy and visual
usefulness remain review responsibilities.

### Optional publication build

The separate `handbookforge build-book` command renders HTML/Typst/DOCX, creates source and HTML
ZIPs, inspects payloads, writes the manifest/checksums and atomically exposes a verified eight-file
directory. It requires Quarto `1.11.9`, Poppler `pdfinfo`, qpdf 11 or later and, for
`--require-page-numbers` release builds, LibreOffice Writer; the profile resolves from the installed
package by default, with `--profile` as an explicit override. None of that is installed by
`requirements-dev.txt` or `requirements.txt` and none is required for the checks above. See
[`publication-build.md`](publication-build.md). It does not publish, deploy or release anything.

## 8. Portal and design preview

The deployed portal is the Quarto website (`HUB-DEC-041`); the legacy single-page generator remains in
the toolkit for rollback. Building either needs only the toolkit, and the Quarto website and the living
Design page additionally require Quarto **1.11.9**. No PDF or Word tool is needed for the portal
itself. Use new output directories:

```sh
handbookforge build-portal --catalog tests/fixtures/catalog.json --output /tmp/hub-portal-quarto --engine quarto
handbookforge build-portal --catalog tests/fixtures/catalog.json --output /tmp/hub-portal-legacy --engine legacy
handbookforge design-preview --output /tmp/hub-design
```

For screenshots, activate the contributor venv, then:

```sh
python3 -m pip install -r scripts/requirements-edition-preview.txt
python3 -m playwright install chromium
python3 scripts/portal_preview.py --output /tmp/hub-portal-preview
```

On a machine missing browser system libraries, Playwright's `install --with-deps chromium` installs
those operating-system dependencies too. The preview uses a temporary loopback HTTP server and
rejects external browser resources. See [portal.md](https://github.com/cesarcastrocuba/handbooks-hub/blob/main/docs/portal.md) for the parity/deployment gate and
online catalog verification. Neither preview command deploys or releases anything.

## 9. Where to go next

- HandbookForge contributors: [`../CONTRIBUTING.md`](../CONTRIBUTING.md), [`../AGENTS.md`](../AGENTS.md)
- Book authors: [`../template/book/README.md`](../template/book/README.md)
- Current status and approvals: [`../STATUS.md`](../STATUS.md)
