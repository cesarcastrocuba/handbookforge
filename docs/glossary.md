# Glossary

Terms as HandbookForge's code, contracts and records use them.

## Platform and repositories

| Term | Meaning |
| --- | --- |
| **HandbookForge** | This repository: toolkit, profile, template and their contracts. It holds no book content. |
| **Hub** | The library repository `handbooks-hub`: the catalog of approved releases and the deployed portal. Until 2026-12-10 it also held the toolkit (`HUB-DEC-066`). |
| **Book repository** | An independent repository created from the template that owns one handbook's manuscript, release and reading site. |
| **Toolkit** | The `handbookforge` Python package of HandbookForge, tagged `vX.Y.Z` (`toolkit-vX.Y.Z` in the hub up to 0.23.1). Books install the exact tag their `book.yaml` pins. |
| **Template** | `template/book/`, a complete starter book repository, versioned and tagged `template-vX.Y.Z`. |
| **Template mirror** | The `handbooks-template` repository, generated from `template/book/` by `scripts/export_template.py` and marked as a GitHub template. |
| **Sample book** | `handbook-sample-01`, the book that exercises every feature of the template. |
| **Portal** | The static library website generated from the catalog and deployed by `portal-pages`. |
| **Reading site** | A book's HTML edition, deployed to GitHub Pages by the book's release workflow. |

## Books and editions

| Term | Meaning |
| --- | --- |
| **Book descriptor** | `book.yaml`: identity, exact toolkit and profile pins, licences, manuscript, publication options and catalog metadata. Schema `book.schema.json`. |
| **Reading order** | `manuscript/book.yml`: the ordered front matter, chapters, appendices and back matter. |
| **Manuscript** | The book's canonical Quarto (`.qmd`) sources. |
| **Edition** | One published version of a book, numbered with semantic versioning in `publishing/metadata.yaml` and tagged `vX.Y.Z`. |
| **Pre-release** | A tag `vX.Y.Z-rc.N`, built and published like an edition but not listed in the catalog. |
| **Seven-file publication** | The output of `build-book`: HTML archive, PDF, DOCX, Markdown edition, source archive, publication manifest and SHA-256 checksums. |
| **Publication manifest** | `publication-manifest.json`: the source commit, tool versions and the hash of every payload. |
| **Extras** | Optional book-owned release assets, such as `book-extras.zip`, beside the seven files. |
| **Edition preview** | A CI build of a book with the toolkit or template under review, attached to the pull request. |
| **Document Control** | The book-owned version-history table that the build validates and places in every edition. |
| **Cross-reference links** | Opt-in prose links that the build adds to section, figure and table references. |
| **Glossary pointers** and **analytic Index** | Opt-in generated navigation from terms to their glossary definitions and to an Index. |

## Editorial profile

| Term | Meaning |
| --- | --- |
| **Profile** | The versioned editorial rules a book follows (`profiles/standard/profile.yaml`), each rule classified by how it is validated. |
| **Section pilot** | A first section written to the profile and validated with `validate-manuscript --mode section-pilot` before a whole chapter. |
| **Callout** | A titled box in the manuscript, such as Common Pitfall, Decision & Trade-off or Key Takeaway, written as a Quarto `:::` block. |

## Catalog and release gate

| Term | Meaning |
| --- | --- |
| **Catalog** | `catalog/catalog.json`: one entry per listed book, naming an immutable release and its download links. |
| **Catalog update** | The manual `catalog-update` workflow that moves an already listed book to a newer verified release. |
| **Catalog verification** | `catalog_verification.py`: downloads the published bytes and checks them against the manifest and checksums before a catalog change ships. |
| **Site check** | `coreforge site-check` (from CoreForge; HandbookForge's own forwarder was removed in 0.32.0): requests every local stylesheet, script and image of a deployed site. |
| **Documentation currency** | `doc_currency.py`: versions stated in current-state documents must match their source of truth. |

## Governance

| Term | Meaning |
| --- | --- |
| **Owner** | Approves editorial gates, licences, profile changes, releases and merges to `main`. |
| **Implementer** | Makes one scoped change in an exclusive write set and records evidence. |
| **Reviewer** | A different person or agent who reviews the exact commit and re-runs the checks. |
| **Change record** | `sdd/changes/NNNN-slug/`: proposal, specification, tasks and evidence of one substantive change. Closed records are history. |
| **HF-DEC** | An owner decision recorded in [`decisions.md`](decisions.md), numbered `HF-DEC-NNN`. |
| **HUB-DEC** | An owner decision recorded in the hub's register. Up to `HUB-DEC-065` they include the toolkit's; from `HUB-DEC-066` only the catalog and the library. A book's own decisions are `DEC-NNN`. |
| **Write set** | The files one implementer may change in a change; one writer per file at a time. |
| **Adapter** | A tool-specific projection of `AGENTS.md`, such as `CLAUDE.md`, that may add no rules of its own. |

## Abbreviations

| Abbreviation | Expansion |
| --- | --- |
| **SDD** | Specification-driven delivery (`sdd/`) |
| **DOCX** | Office Open XML word-processing document (the Word edition) |
| **OOXML** | Office Open XML |
| **GFM** | GitHub-flavoured Markdown (the Markdown edition) |
| **OFL** | SIL Open Font License, the licence of the bundled fonts |
| **SA, SW, EA** | The Solutions, Software and Enterprise Architecture handbooks |
