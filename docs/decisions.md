# Decisions

Owner decisions for HandbookForge, numbered `HF-DEC-NNN`. Decisions up to the split, including every
toolkit, profile and template decision, are `HUB-DEC-001` to `HUB-DEC-065` in the hub's
[register](https://github.com/cesarcastrocuba/handbooks-hub/blob/main/docs/decisions.md); they still
apply here unless a row below supersedes one.

| ID | Status | Decision | Rationale |
| --- | --- | --- | --- |
| HF-DEC-001 | Approved | Owner decision 2026-12-10 (`HUB-DEC-066`, hub change `0163`): the toolkit, the standard profile, the template source and the tool documentation move with their history from `handbooks-hub` to this repository; the hub stays as the library. The Owner chose all recommended options: two repositories and two sites (D1); the distribution, command and module keep their names `handbook-toolkit` and `handbook_toolkit` in the first release (D2); the code sits at the repository root and the pin has no `#subdirectory` (D3); this register starts at `HF-DEC-001` (D4); one push of the import to the empty `main` (D5); the first release is `0.24.0`, tagged `v0.24.0`, with no behaviour change (D6); books change only their pin and take the release in their next edition (D7). The same day the Owner added that the sample handbook (`handbook-sample-01`) becomes HandbookForge's example and manual on this repository's site and leaves the library catalog, which lists the architecture handbooks only. | Every published edition links to the library, so the hub keeps its URL; the toolkit gets its own release line and site, as DocForge has. The hub keeps its history and `toolkit-v*` tags, so earlier pins keep installing. |
| HF-DEC-002 | Approved | Owner request 2026-12-10, approved with the `0.26.0` release the same day: the toolkit itself takes the HandbookForge name. From `0.26.0` the Python distribution, the console command and the import package are `handbookforge`; `handbook-toolkit` (command) and `handbook_toolkit` (module, including `python -m handbook_toolkit.X`) stay as deprecated aliases until `1.0.0`. The `toolkit` field of `book.yaml`, the manifest's `toolkit` key and the font identifiers in DOCX output keep their names, so descriptors stay valid and editions stay byte-comparable. Supersedes D2 of `HF-DEC-001`. | One name for the repository, the site, the package and the command. Published editions pin an exact earlier commit and never install the new name; repinned books keep working before they copy the template's new workflows. |
| HF-DEC-003 | Approved | Owner decision 2026-12-10: cross-book references are automated. Prose uses keyed references (`{SA:5.1}`, `{SA:#id}`) that the build resolves to URLs; the library keeps a book registry (`catalog/xref-books.yaml`, key to catalog slug or draft repository) where each new book is registered once; each book commits `xrefs.lock.json` and its fast checks fail on a reference to a missing book or section. Published editions are never edited for this; links back from earlier books are added only in deliberate review editions. See [cross-book references](cross-book-references.md). | The library will grow by several series of books (security, data, AI, platform, reliability, the pragmatic architect). Hand-written URLs broke when anchors differed between books (11 broken links fixed on 2026-12-08); a lock keeps builds offline and reproducible while the online check reports drift. |

## Recording a decision

1. Add the proposal in a pull request with context, alternatives and consequences.
2. Keep the status **Proposed** until the owner confirms it.
3. Do not rewrite an approved decision; supersede it with a new row that references the old ID.
4. Update `STATUS.md` only when the decision changes current status, and link the decision ID.
