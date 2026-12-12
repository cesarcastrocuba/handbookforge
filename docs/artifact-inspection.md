# Inspect rendered formats before publication

The toolkit's `artifacts` module complements publication byte integrity.
`inspect_payload(path, role, source_commit=..., version=...)` returns structural issues for:

- PDF: signature plus successful `pdfinfo` inspection and at least one page.
- DOCX: ZIP/CRC, required package parts, Word XML root and nonempty document text; unique style
  IDs and correctly typed definitions for used paragraph/run/table styles; valid children, order
  and uniqueness in the property containers authored by the toolkit; balanced nested complex fields;
  unique Word-compatible bookmarks (ASCII letter first, at most 40 letters/digits/underscores);
  and existing bookmark targets for internal hyperlinks and REF/PAGEREF fields.
- HTML site ZIP: root index, ZIP/CRC and local page, fragment and asset targets.
- Markdown edition: float captions and their cross-reference texts use the same labels as HTML,
  PDF and DOCX, including chapters, unnumbered front matter and appendices. A real-build parity
  test compares parsed captions and reference sentences. Structural inspection checks valid UTF-8 and non-empty, opened by a level-one heading and the
  document-control table, with a `Version` field matching the manifest version and a
  `Commit` field matching the source commit. A raw `<script` in prose is rejected, because
  it would render as HTML. Fenced code blocks and inline code spans are documentation and
  are not inspected, so a handbook may show any markup, path or URL in an example: `/tmp/`,
  `/home/`, `/Users/` and `file://` are legitimate book content.
- Source ZIP: canonical Quarto input, descriptor, licenses/notices and a ZIP comment
  matching the independently expected full source commit (as written by `git archive`).
  Its declared reading-order file must exist and cover every canonical chapter once.

Archives reject unsafe paths, duplicates and symlinks. The source bundle also
rejects Git metadata and dependency-cache directories. External URLs are not
fetched by this offline gate; online checking is a separate review/build step.
Archives are bounded to 20,000 members, 1 GiB total uncompressed size and 128 MiB
per member, with a maximum 1000:1 compression ratio. Encrypted members fail.

PDF inspection requires Poppler's `pdfinfo` (`poppler-utils` on Debian/Ubuntu).
Missing inspection tools are failures, not skipped successes. These structural
checks do not replace visual review of figures, tables, layout or factual accuracy.

CoreForge's `coreforge.reproducible.zip_tree(source, output, epoch)` writes a fresh ZIP with sorted entries,
fixed UTC timestamps and normalized permissions. Its output must be outside the
input tree. Source archives should instead come from the approved Git commit.
Byte reproducibility is bounded to the pinned Python/zlib toolchain; their exact
runtime versions belong in the manifest. No cross-toolchain byte identity is claimed.

Verification: `python3 -m unittest discover -s tests -p test_artifacts.py`.
The runtime harness also inspects actual Quarto-generated PDF/DOCX/HTML and a
Git source archive. Rollback removes this module, its tests and this guide without
changing publication identity or existing validators.

The Markdown edition is not checked for portable text by the shared inspector. The build
itself rejects a leak of its own absolute paths (the staging workspace, the output directory,
the source repository and the home directory) before writing `book.md`, which catches the
real defect without rejecting content. Paths with fewer than three components (`/tmp`,
`/home`) are never used as needles, so a shared system directory cannot reject a book. The online release gate still passes the source
commit, so a changed header fails.

The local runtime proof passed for Quarto 1.11.9 / Pandoc 3.10 / Typst 0.15.1
pilot outputs and a Git archive of the reviewed sample commit. That proof covered
the four original payload inspectors and six-file manifest/checksum verification.
Toolkit `0.6.0` adds the Markdown inspector as a fifth payload; the regression that
covers it is `make check` and the real build in `test_build.py`. Its version is
`0.0.0-test`: it is a build-boundary proof, not an approved book release.


The DOCX gate is a bounded structural validator, not a complete implementation of ISO/IEC 29500.
It covers paragraph/run/table/row/cell properties and settings written by the toolkit. It does not
claim full schema validation of arbitrary external Word extensions. Development evidence can add
the Open XML SDK OpenXmlValidator with the Office 2019 profile; the SDK is not a build dependency.

The real-build fixture generates an original PNG and checks the PDF List of Figures, DOCX image
part, and HTML image asset. Its smoke test converts the DOCX to PDF and checks that Contents, List of Tables and List of
Figures each show their cached entries and that fresh named destinations match their numbers.
Publication-build CI installs LibreOffice and Poppler; the conversion test skips only when
soffice is absent locally (the real build itself requires Quarto and Poppler). This does not replace opening the document in desktop Word.

Toolkit 0.10.2 also rejects every w:dirty attribute, field runs formatted as hidden text, TC
result separators, empty/non-numeric
PAGEREF caches in indexes, table cells whose last block is not a paragraph, and w:updateFields.
Each invariant has passing and failing XML fixtures. A multi-page real-build fixture compares
cached numbers against a fresh LibreOffice PDF's named destinations, not a caption-text search.
Strict release builds require LibreOffice Writer and pdfinfo. Optional local builds report
unavailable/failed probes on stderr and in the manifest and keep linked titles only. All builds
reject nonconvergent caches. Decimal section restarts are mapped to logical pages; unsupported
formats cannot produce guessed numbers. The Owner checks populated indexes without a prompt,
F9 regeneration of all three, and uniform surface table bodies with horizontal rules in desktop Word before tagging. These caches
reflect LibreOffice pagination, and F9 replaces them with Word's pagination.

## Two gates: build invariants and the published-release gate

`inspect_payload(..., build_invariants=True)` is the build gate. Besides format, it enforces what
this toolkit version guarantees about its own output: the Word structure rules of
`docx_validation` and a reading site without hidden paths. `build-book` always uses it.

`catalog_verification` passes `build_invariants=False`. A published release was accepted by the
gate of the toolkit that built it; the release gate proves that its bytes are the manifest's
bytes, that each payload is the format it claims and that the site's local targets resolve. A rule
added in a later toolkit version does not reject an edition that was valid when it was published.
Without this, `portal-pages` could not deploy for any catalog change until every listed book had
been released again with the newest toolkit (run 43666966237 failed that way on `v0.5.0`).

