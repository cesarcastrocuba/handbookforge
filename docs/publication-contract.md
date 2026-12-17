# Publication contract

> **Status: in force.** `handbookforge build-book` produces and verifies the artifact set below,
> and the sample book is published under it. This document fixes the contract that the toolkit,
> template, book repositories and catalog follow.

## Artifact set

Each approved book release produces exactly these assets:

| Asset | Purpose | Required |
| --- | --- | --- |
| HTML site bundle (`.zip`) | Offline reading and archival copy of the Pages site | Yes |
| PDF | Print and review | Yes |
| DOCX | Editable derivative for accessibility and review | Yes |
| EPUB (`book.epub`) | Reflowable e-book for e-readers and phones, with the handbook look, a generated cover and the Inter fonts embedded (`HF-DEC-011`) | Yes from toolkit `0.38.0` |
| Markdown edition (`book.md`) | One file in reading order for search, diffing and AI tools; figures appear as captions | Yes from toolkit `0.6.0` |
| Source bundle (`.zip`) | Canonical sources and build inputs at the release commit | Yes |
| `publication-manifest.json` | Identity, provenance, artifact hashes and tool versions | Yes |
| `SHA256SUMS.txt` | Human- and machine-checkable checksums | Yes |

A release may also carry the optional book-owned pair `book-extras.zip` and `EXTRAS-SHA256SUMS.txt`; catalog verification accepts those two only alongside the required assets, checks the extras checksum and requires a valid ZIP. Extras are not catalog asset roles.

Float caption labels and their cross-reference texts in `book.md` match the reading site, PDF
and DOCX of the same build, including numbered chapters, unnumbered front matter and appendices.
Quarto resolves those labels from the shared staged manuscript; the single-file Markdown edition
does not assign an independent sequential numbering scheme.

The book's GitHub Pages site serves the HTML reading experience. The release holds the downloadable
assets. The catalog links to the release, not to a branch.

## Build once, publish the same bytes

1. The owner approves a commit on `main` and authorizes a release.
2. CI checks out that exact commit, with a clean environment.
3. CI builds HTML, PDF, DOCX, the Markdown edition and the source bundle once.
4. CI runs structural, link, artifact and rendering checks.
5. CI writes the manifest and checksums over the verified artifacts.
6. CI attaches those exact files to the release and publishes the same HTML to Pages.
7. The catalog entry is updated only after the release assets verify.

No artifact is rebuilt between verification and publication. A failed check blocks the release; it
does not produce a partial catalog entry.

## Reproducibility

- Pin Quarto, Pandoc, Python and Python dependencies, and record the resolved versions in the
  manifest. A book that generates figures with Graphviz pins that tool in its own repository.
- Set a fixed `SOURCE_DATE_EPOCH` for reproducible builds where the toolchain supports it.
- Record the source commit SHA, book version, profile version, toolkit version and build command.
- Normalize archive timestamps and ordering where practical.
- A rebuild may differ in non-semantic metadata; the manifest must state which artifacts are
  bit-identical and which are semantically verified.

## Manifest shape

```json
{
  "schema_version": "1.2",
  "book": { "id": "example-book", "version": "1.0.0", "commit": "<40-hex>" },
  "toolkit": "0.6.0",
  "profile": { "id": "standard", "version": "0.2.0" },
  "build": {
    "command": "handbookforge build-book --commit <40-hex>",
    "source_date_epoch": 1761868800,
    "tool_versions": {
      "quarto": "1.11.9",
      "pandoc": "3.10",
      "typst": "0.15.1",
      "python": "3.12",
      "zlib": "1.3",
      "qpdf": "11.9.0"
    },
    "optimization": {
      "pdf": {
        "tool": "qpdf", "version": "11.9.0", "status": "optimized",
        "before": 21360875, "after": 15416076, "saved": 5944799
      }
    }
  },
  "artifacts": [
    { "role": "pdf", "path": "book.pdf", "sha256": "<64-hex>", "bytes": 123456,
      "media_type": "application/pdf" },
    { "role": "markdown", "path": "book.md", "sha256": "<64-hex>", "bytes": 234567,
      "media_type": "text/markdown; charset=utf-8" }
  ]
}
```

The manifest schema and verifier are bundled with the toolkit. The local build writes this identity
only in a private staging directory and exposes the final directory after verification. The example
is illustrative, not a released format. Schema `1.2` requires the six payloads; schema `1.1`
(five payloads, without `epub`) remains valid for releases published before toolkit `0.38.0`, and
schema `1.0` (four payloads, without `markdown`) for releases published before toolkit `0.6.0`.

## Quality gates

| Gate | Check | Failure behavior |
| --- | --- | --- |
| Source | Reading order covers every manuscript file exactly once | Block |
| Structure | Profile skeleton, section closure and required labels | Block |
| References | Section, figure, table, citation and URL targets resolve | Block |
| Artifacts | PDF/DOCX open, minimum size, page count and expected format markers | Block |
| Links | Internal HTML fragments and cross-file links resolve | Block |
| Checksums | Every published asset is listed and hashes match | Block |
| Visual | Sampled pages and every figure inspected at print size | Block |

## Access, retention and rollback

- Release assets are immutable. A correction is a new version, never an in-place replacement.
- Keep the manifest and checksums with the release so a later audit can verify the bytes.
- If a published artifact is wrong, withdraw the catalog entry first, then publish a corrected
  version. Never silently replace assets.
- A newer approved release does not withdraw the previous one: published releases stay published as
  previous editions, and a release is withdrawn only for a recorded reason and by an explicit Owner
  decision (`HUB-DEC-031`).
- Pages is a projection of an approved release. A failed Pages deployment leaves the previous
  approved site in place.

## Prohibited

- Committing generated artifacts to the book source repository.
- Publishing from an unmerged branch, a dirty worktree or an untagged commit.
- Linking the catalog to a mutable URL.
- Publishing without a license and notice review.
