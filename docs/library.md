# Library records

Sources, terms and products are written once in the hub and cited by key in the books
(`HF-DEC-022`). The reader sees the same words as before; the key ties them to one record, so a
change of edition, title or status shows which books and sections need a look.

## Records in the hub

`handbooks-hub/library/` holds three files, each a mapping from key to record. A key is lowercase
letters, digits and hyphens and is never reused.

| File | Required fields | Optional fields |
| :--- | :--- | :--- |
| `sources.yaml` | `kind`, `citation` | `label`, `aliases`, `title`, `year`, `edition`, `url`, `accessed`, `status`, `superseded_by`, `reviewed`, `review_every` |
| `terms.yaml` | `term`, `definition` | `source` (`book:KEY:N.M` or a source key), `book_definitions` (`{KEY: text}`), `related` |
| `products.yaml` | `name`, `url` | `licence`, `status` (`active`, `archived`, `discontinued`), `reviewed`, `notes` |

A source's `kind` is one of `book`, `article`, `report`, `web`, `documentation`, `standard`,
`framework`, `law`, `guideline`, `specification`, `talk`, `dataset`. `citation` is the entry as the
references print it; `label` and `aliases` are the names the prose may use. `reviewed` is set only
by a person who checked the record against its source.

## A book that uses them

`library.yaml` at the book's root:

```yaml
hub: https://raw.githubusercontent.com/cesarcastrocuba/handbooks-hub/main/library
book: AIG                        # its key in catalog/xref-books.yaml
references:
  groups:
    governance-risk-and-regulation: [iso-iec-42001, eu-regulation-2024-1689]
further_reading:
  groups:
    ch01: [iso-iec-42001, {eu-regulation-2024-1689: Article 3.}]
glossary:
  groups:
    terms:
      columns: [Term, Meaning, Defined in]
      terms: {agent: "1.2.4, 19.1.1"}
```

Each group is filled between markers wherever it stands in the manuscript:

```markdown
<!-- library:further-reading ch01 -->
<!-- /library -->
```

Prose cites a record as a span: `[ISO/IEC 42001]{source=iso-iec-42001}`, `[agent]{term=agent}`,
`[Name]{product=key}`. The words should be the record's `label`, `term`, `name` or an alias;
`library check` warns otherwise.

## Commands

| Command | What it does |
| :--- | :--- |
| `handbookforge library lock [--hub DIR-or-URL]` | Copies the records the book uses into `library.lock.json`; fails on a key the hub lacks |
| `handbookforge library generate` | Writes every marked region from the lock |
| `handbookforge library check` | Offline: keys in the lock, regions up to date, Further Reading in the references, span words, withdrawn sources |
| `handbookforge library status [--hub ...] [--json]` | Records changed in the hub since the lock, with each section that cites them: the review list of the next edition |

`handbookforge check` runs `library check` when `library.yaml` exists. A book updates its data by
running `lock` and `generate` in the pull request of its next edition.

## First conversion

`handbookforge.library.import_book(root, hub, KEY, references_file, glossary_file)` turns a book's
hand-written references and glossary tables into records and markers. Kinds and labels are first
guesses to review; nothing is marked as reviewed. Regenerated lists keep the same words; only line
breaks may move.
