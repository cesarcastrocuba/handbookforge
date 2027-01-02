# Changelog

All notable changes to HandbookForge are recorded here; entries up to 0.23.1 were written in
`handbooks-hub`. The format follows Keep a Changelog; versions use
semantic versioning once the toolkit is published.

## [Unreleased]

### Changed

- Reference cards are text in every format (owner request 2027-01-02). This changes every published card. On the web a card is HTML with the printed page's header, blocks, columns and colours: it follows the light and dark schemes, reflows to one column on a phone, can be selected and searched and is read in order by a screen reader. Every decision, standard, other book and section is a link, and a chapter's card ends with links to all its sections. Only the small drawing stays inline SVG. A cycle's steps are text beside its circle, and under it on a phone. Before, it was two SVG pictures (`<object>`), whose text was tiny on a phone and not found by the search. Each block carries a stable `data-part` id, the same in every book (`header`, `main`, `panel-<kind>`, `decision-N`, `sections`, `footer`). The video copy for MediaForge does not change.
- Word: a card is paragraphs and tables laid out like the printed page, and fits one page (the 24 cards of Security Architecture and of Data Architecture, checked in LibreOffice). Word sets the text tighter than the drawing, so it keeps more of what the PDF cuts. Only the small drawing is Word shapes. Decisions link to their section, and other books to their site. Before, the whole card was one drawing of text boxes with no links.
- PDF: each link of a card's picture (a decision's section, another book) is laid over it as a link of the same place and size. The printed picture carried none. A link to a heading the book lacks is left out, so Typst never stops on it.

### Fixed

- A cycle's steps and a worked example's results no longer start in lowercase ("design controls in layers...", "requests for evidence..."), in every format. A leading "and" is dropped from a cycle's last step.
- A standard's number is no longer taken for a worked-example result (the "27001" of "ISO 27001").
- A figure or table number is no longer taken for a worked-example result: "(Figure 1.6)" gave a "1.6" tile in 12 chapters of Data Architecture. Values in seconds, milliseconds, minutes, years and instances keep their unit ("30 seconds", not "30").
- A sheet that has room after a cut gets back its pitfalls' fixes one by one, from the first, instead of all or none.

## [0.54.2] - 2027-01-01

### Fixed

- A cross-book reference looks for its book's name in the whole paragraph before it, not only its own source line. A sentence wrapped over two lines ("The *Software Architecture Handbook*" on one line, "({SW:10.1})" on the next) printed the name twice in 0.54.1: 22 times in Data Engineering, 63 in Data Architecture. List items, headings, table rows and callout lines still start a paragraph of their own, and a table cell is read on its own. Secure Software Delivery (15 duplicates) and Detection and Incident Response (9) also come out with none. Books rebuild with 0.54.2; their locks from 0.54.1 still work.
- The quote check of cards and study data no longer removes underscores inside a word when it cleans a text a second time. `prompt_v2_final_new.txt` in a code span became "promptv2finalnew.txt" and was reported as "card text not found in the manuscript" (AI Software Engineering). As in Pandoc, an underscore inside a word is not emphasis. The study data of ten books is unchanged.

## [0.54.1] - 2027-01-01

### Added

- `handbookforge check` (and so `make check`) has a `video-cards` step: every part a chapter video reveals (`- card: ch3` and `- reveal: ...` in `video/*/script.md`, as MediaForge reads them) must be on the video copy of that card, or the step fails with the script, the missing parts and the parts the card has. A book without video scripts that name a card has nothing to check. On the nine books with video scripts it finds no problem with this release and 23 in Security Architecture with 0.54.0.
- `handbookforge check`: the `tables` step also reads "Table N.M" written in the text against the numbers the build gives. A table number that chapter N lacks is an error. A sentence just before a table that names another number of the same chapter is a warning, because captions added before a table shift the numbers after it. On the Software Architecture branch from before its renumbering fix, it finds 36 problems, and none after the fix.

### Fixed

- Cross-book references name their book: `{SEC:22.5}` rendered "Section 22.5", which reads as a section of the same book (14 of 21 in an Enterprise AI Governance sample). It now renders "Section 22.5 of the *Security Architecture Handbook*" unless its sentence already names that book or cites it earlier. `xref lock` records each book's title, so a book runs `handbookforge xref lock` once with this version. Study data and cards use the same text. The quote check and the sheets still pass in SEC, AIG and SW.
- Chapter videos with full-page sheets (`HF-DEC-017`): with `cards.layout: sheet`, the video copy of each chapter card (`handbook-render/cards/web/<key>-landscape-light.svg`, for MediaForge) is again the classic wide card with its parts `main`, `panel-info`, `panel-takeaways`, `panel-when` and `sections`, in the shape the chapter had before. In 0.54.0 it was the sheet, whose parts differ, so every chapter video that reveals those parts stopped with "no part". Print, Word and web keep the sheet. Checked against the video scripts of six books (656 parts named, none missing).
- A full-page sheet no longer adds a full stop after a pitfall whose name ends in a quotation ("... shall display an order summary page."), which the quote check refused, so Solutions Architecture and Secure Software Delivery can use `layout: sheet`.

## [0.54.0] - 2027-01-01

### Added

- Full-page chapter sheets (`HF-DEC-017`, owner request 2027-01-01): `study.yaml` `cards.layout: sheet` draws each chapter card as a page in the book look (DiagramForge `look: book`, `DG-DEC-015`): Key Takeaway, the chapter's pyramid, timeline, figures or cycle when it has one, Remember, the decisions with their options, pitfalls with their fixes beside the review checklist, measures of the worked example, and the standards, cases and other books' sections it points to (`cards.chapter_sheet`, `cards.fit_sheet`). Every text is quoted and checked; the printed sheet fits its page by fixed cuts and gives back what fits. Books without `layout` are unchanged. Needs DiagramForge with `DG-DEC-015`.
- Review dates (owner decision 2027-01-01, books to be "systematized and up to date"): the `library` step of `handbookforge check` warns about every source, term and product the book uses whose hub record has no `reviewed` date or one older than its limit (products 3 months; documentation and web pages 6; standards, laws, frameworks, guidelines, specifications, reports and terms 12; books and articles 24; `library.yaml` `review:` may change them), naming the sections that cite it, and about every market table whose "as of" month is older than the product limit (`library.review_problems`). A market table is dated by its bold "Market examples (as of Month YYYY)." lead-in or by a caption `: Market examples of ... (Month YYYY)`; a record's `review_every` (months) overrides its kind's limit.
- `handbookforge check` gains a `figures` step: every number a figure source shows, and every standard, law, framework or product of the library it names, must appear in the section that holds the figure, or in sections that `assets/diagrams/facts.yaml` lists for it (`figure_facts`). Numbers written as words count; numeric YAML values that only draw a chart are not checked.
- `handbookforge check` gains a `tables` step (owner report 2027-01-01: chapter tables had no number and were missing from the list of tables): a pipe table outside a callout must be followed by a caption line (`: Caption`), because the build numbers and lists only captioned tables. Tables inside callouts, such as the Decision & Trade-off boxes, are titled by their box and stay unnumbered. This is an error: a book that moves to this release captions its tables in the same edition.
- Origin seal (`HF-DEC-023`): the template's `release.yml` signs a GitHub build-provenance
  attestation for every release file (PDF, Word, EPUB, Markdown, HTML and source archives, manifest,
  checksums and extras) and its release notes print the `gh attestation verify` command. The build
  job gains `id-token: write` and `attestations: write`. A book takes it by copying the template's
  `release.yml` in its next edition.
- Book figures in the book look: `handbookforge diagrams render|check --style book` draws a book's Graphviz and DiagramForge YAML figures (`assets/diagrams/src/*.yaml`) in one look (DiagramForge `DG-DEC-014`); `docs/book-diagrams.md` explains it.

### Changed

- `handbookforge check` gains a `study` step and `build-book` stops on an invalid `study.yaml`. Before, an invalid file was skipped and the build silently left out the reference cards and the study material (this is how Security Architecture 1.14.1 and 1.14.2 shipped without their cards).
- `catalogs`: an appendix may hold several `blocks` and an `outro` (`{next}` is its section number); callout tables can be grouped by `part`; `entry: name-rest` gives the name and the next sentence; pattern tables take an optional `solution` column and a comma-separated `section`; chapter anchors no longer leak into catalog headings.
- Pins DiagramForge `v0.13.0` (book figures from YAML types, the `book` style, full-page chapter cards) and DesignForge `v0.23.2` (scaled figures of Typst books centred).

## [0.53.0] - 2026-12-28

### Added

- Shared library records (`HF-DEC-022`): `handbookforge library lock|generate|check|status`. A book
  with `library.yaml` cites hub records as spans (`[EU AI Act]{source=...}`, `term=`, `product=`) and
  gets its references, Further Reading lists and glossary tables generated between
  `<!-- library:... -->` markers from `library.lock.json`; `handbookforge check` gains a `library`
  step; `library.import_book` performs a book's first conversion without changing its words.
- Study data, reference cards and the Markdown edition read library spans as their words.

## [0.52.2] - 2026-12-27

### Fixed

- `catalog_verification` accepts the files MediaForge uploads to a book's release (`HF-DEC-021`,
  MediaForge `MF-DEC-008`): `<lang>-overview.<ext>` and `<lang>-<chNN|appX>-<slug>.<ext>` with
  `mp4`, `mp3`, `vtt` or `jpg`. Before, a release with videos failed the library's portal check as
  having assets beyond the declared eight. Any other extra asset still fails.

## [0.52.1] - 2026-12-27

### Fixed

- A video's *Watch on YouTube* link appears only when the book's `media.lock.json` lists its
  playlist in `links.youtube` (`HF-DEC-021`). MediaForge uploads videos as private, and the link led
  readers to YouTube's "video unavailable" page until the owner made them public.

## [0.52.0] - 2026-12-26

### Added

- Videos and audio on the web edition (`HF-DEC-021`, guide `docs/book-media.md`): when a book
  has a `media.lock.json` from MediaForge, each chapter or appendix with a video gets *Watch* and
  *Listen* buttons; *Watch* opens the video in the page with captions, *Listen* a bar at the bottom
  that keeps playing while the reader scrolls, and the web home shows the overview video in its hero
  with *Listen* and the podcast links. Files play from the book's release; the committed captions
  are copied into the site. Books without the file build as before.

### Changed

- DiagramForge `0.11.0` (pinned through the CoreForge registry, from `0.9.0`).

## [0.51.1] - 2026-12-26

### Fixed

- The online check of the catalog's releases works on GitHub-hosted runners that send
  `api.github.com` through a proxy on the machine itself (it resolves to `127.0.0.2`): loopback is
  accepted for that host only, with its certificate still verified. The library's portal and catalog
  builds failed for every book on such a runner. A refused destination now names its host and address.

## [0.51.0] - 2026-12-25

### Changed

- "Study this book" lists the Reference Cards right after the Overview (owner request 2026-12-25):
  a summary of each chapter before its practice. The Overview opens with a box that leads to them.
- The Reference Cards page opens with an index that jumps to each card, and every card has a
  full-screen button; the page still reads as one scroll.
- The study pages link the cards: *Practice by chapter* has a *Reference card* link in each row,
  a chapter's practice page lists its card under *This chapter*, and each step of a path by role
  that is a chapter links its card.

## [0.50.0] - 2026-12-25

### Changed

- Reference cards no longer interrupt the Introduction and the chapters (owner request
  2026-12-24, `HF-DEC-017`): the build gathers them on one page of their own, **Reference Cards**
  (`reference-cards.qmd`), the book card first and then one card per chapter, each under its own
  heading. In the PDF and the Word file the page comes before the References, one card per printed
  page; on the web it is listed under "Study this book" after "Practice by chapter", or before the
  References in a book without a learning section.
- The book's cards leave out their text boxes (What it is, Key Takeaways, When to use this chapter;
  Objectives and Start with), which repeated the chapter and the Introduction. The wide video copy
  keeps them.

### Removed

- `panels_markdown` and the helpers that placed a card inside a chapter or the Introduction.

## [0.49.0] - 2026-12-24

### Added

- The mind map on a chapter's study page has its own control bar in the viewer's look (`HF-DEC-020`):
  walk the main branches one by one (the others dim), zoom, fit and drag, show the main branches
  only, search the boxes, download the map as SVG and full screen, with keys (←/→, +/−, 0, b, /, f).
  Each branch the reader opens is ticked and counted (*N of M branches explored*), kept in the
  browser like the study progress. The side panel lists the selected box's subsections and how
  many of the chapter's flashcards and questions cite it, with links to them.
- Per-chapter downloads on the study page's bars: the flashcards as an Anki import and as CSV, the
  quiz as CSV (question, options, answer, section, explanation), the guided tour as Markdown and the
  mind map as SVG. The whole book's flashcards stay on *Downloads*.

### Changed

- Paths by role read a part named in the "Start with" cell (`Part II`, `Part III and Part IV`) as its
  chapters, from the Introduction's outline (`- **Part II (Chapters 6–10)** ...`); before, a row
  naming only parts got no path.
- The guided tour leaves out table captions whose table it does not show.
- Requires DesignForge 0.20.0 (`viewer.icon`, file-type download icons).

## [0.48.0] - 2026-12-24

### Changed

- Reference cards (`HF-DEC-017`): in every edition the card is a picture (header, main shape and
  section chips, drawn upright) followed by its panels as text callouts, one under another: "What
  it is", "Key takeaways" and "When to use this chapter" (the book card: Objectives and "Start
  with"). The web no longer shows the wide three-column card, the printed card no longer leaves
  panels out, and Word carries the panels as text instead of inside the picture. A panel is never
  split across pages; one that does not fit moves whole to the next page.
- The printed card takes the full text width (it was a figure, printed at 85 %); the second box is
  titled "Key Takeaways", so it is green in every edition; the chapter text follows the last box
  instead of starting a new page, so no page is left nearly empty.
- Reference cards in Word are native Word content, not a picture: DiagramForge's
  `render_card_drawing` (`DG-DEC-010`) draws the card as the PDF prints it, as one Word drawing
  group of shapes and one text box per paragraph, so every word can be searched and edited.
  The drawing joins the Word file after Quarto (a marker paragraph stands in for it), so Quarto
  never holds it in memory.
- A card too tall to print at the full text width (the book's card) is laid out on a wider page
  until it fits, so it prints at the full width like every chapter card.
- Reference cards: the site also carries an animable copy of each card for videos,
  `handbook-render/cards/web/<key>-landscape-light.svg` (the wide card with its panels, each part a
  group `id="<key>-<part>"` with `data-part`: `header`, `main`, `panel-<kind>`, `sections`,
  `footer`). Readers never see it.

### Fixed

- A card that quotes a sentence with a reference to another book (`{SW:5.2}`) shows it as the reader sees it ("Section 5.2") instead of failing the build or dropping the words.
- A book's Quarto and Typst commands may run for 30 minutes instead of 15 (`HANDBOOKFORGE_COMMAND_TIMEOUT`
  overrides it): the Solutions Architecture HTML pass reached the old limit on CI runners.

## [0.47.1] - 2026-12-24

### Changed

- Study pages read like the book's pages (`HF-DEC-019`): their opening lines use the body text's
  colour and size, the chapter and path study pages lose the viewer's extra padding, and their
  tabs are listed in the right column as *Contents* (a bar of tabs stays on narrow screens).
  *Practice by chapter* comes before *Paths by role* in the sidebar, as on the Overview.
- *More to study* opens with *This chapter* (the link back to the chapter, which no longer sits at
  the top of the page), lists the other handbooks' sections under each handbook's name and says
  "1 reference".
- The final exam keeps *Your exam* in the right column (question, score, pass mark, last result)
  and shows each question's section only after it is answered.

## [0.47.0] - 2026-12-24

### Added

- "Study this book" as a sidebar section (`HF-DEC-019`), for a book with a `learning` block:
  Overview (where to continue and the reader's progress), Paths by role, Practice by chapter, Final
  exam and Downloads. These pages stay out of the reading progress (DesignForge
  `apply_book_site(..., practice=...)`). The chapter and path study pages are put inside the book's
  frame, with their parts as tabs, each with its own address; the mind map gets a full-screen
  button.
- Final exam and path certificates (`HF-DEC-019`): the Final exam page draws forty of the book's
  questions at random; the exam and each path quiz keep their last and best result in the browser,
  with a 70 % pass mark; each path page ends with a certificate the reader prints or saves as a PDF
  once every step is read and the path quiz is passed.

### Changed

- DesignForge `0.19.0` (`DF-DEC-016`): spaced repetition of the flashcards, a review of the missed
  questions, and a section anchor in the address now opens that part of a study page.

### Fixed

- Mind map nodes inside the book frame are focusable groups instead of SVG links, which Quarto's
  link script could not handle.

## [0.46.0] - 2026-12-23

### Added

- Learning inside the book (`HF-DEC-018`, `handbookforge.learning`), for a book that asks in
  `study.yaml` (`learning: {practice, page, paths, answers}`): a "Practice this chapter" box after
  each chapter's Review Questions (web: tiles to the chapter's flashcards, quiz, mind map and
  guided tour; PDF, Word and EPUB: the study page's address and a QR code); a "Study this book"
  page with a "Study" item in the top bar and the flashcards as an Anki import and as CSV; a path
  per reader of the Introduction's "Profile ... Start with" table, with a quiz of twenty questions
  drawn at random; and a checked answers appendix (one answer per review question). A book without
  a `learning` block builds as before.
- In such a book the chapter's study page shows a guided tour of the chapter (DesignForge viewer
  mode `tour`) instead of the posters, so it no longer repeats the reference card.
- In such a book the flashcards and quiz keep the reader's progress in the browser (DesignForge
  `DF-DEC-015`, viewer `store`), and the study page's chapter table shows it.

### Changed

- New runtime dependency `segno` (`>=1.6,<2`, BSD-3-Clause, pure Python) for the QR codes.
- DesignForge `0.18.0` (`DF-DEC-015`: viewer progress in the browser and the `tour` mode).

### Fixed

- Web reference cards are drawn without the white background rectangle, so the light card sits on the
  page colour like the printed one.
- Word edition: inline pictures get explicit zero text distances, so a picture inside a callout
  (such as the chapter's QR code) lines up with its text in LibreOffice as it does in Word.

## [0.45.0] - 2026-12-23

### Added

- Reference cards (`HF-DEC-017`, `handbookforge.cards`): a book that asks for them in `study.yaml`
  (`cards: {book, chapters, shapes}`) gets a card per chapter after its "When to Use This Chapter"
  box and a book card in the Introduction after the Objectives, drawn by DiagramForge
  (`DG-DEC-009`). Every text is quoted from the manuscript and checked; each chapter's main block
  (`levels`, `timeline`, `stats`, `cycle`, `compare`, `table`, `steps`, `checklist` or `case`) is
  chosen by fixed rules from what the chapter holds, never the shape of the three chapters before
  and the least used so far. Web: two linked SVG files, light and dark; PDF and Word: a
  page of its own for each card, sized to fit it (portrait SVG and PNG); EPUB: the PNG, drawn by
  Quarto's Typst.

### Changed

- DiagramForge `0.8.0` (`v0.8.0`, the cards); Quarto's HTML pass gets a 13 GB heap by default
  (`QUARTO_DENO_V8_OPTIONS`, `QUARTO_HEAP_MB`), since a long book with cards outgrew 11 GB.

## [0.44.1] - 2026-12-22

### Fixed

- Word edition: cached page numbers settle when wider placeholders push a table-of-contents or index
  entry across a digit boundary (page 99 to 100). Placeholder widths only grow and get up to three sized
  probes instead of one; the build still fails if they keep growing (`docx_pages.WIDTH_PASSES`).

## [0.44.0] - 2026-12-22

### Changed

- Site: the common template of the forge sites (`HF-DEC-016`): Quarto in three columns, built by
  `docsite/` (`python -m docsite fetch-project|build|check`, then `quarto render _docsite`) on
  CoreForge `v0.25.1` (`coreforge.sitebuild`) and DesignForge `v0.16.2`, instead of
  `handbookforge.portal --site forge`. Six sections: Get started (what HandbookForge is, install,
  create your handbook, how the platform works, under the hood, questions and answers,
  troubleshooting), Guides (writing, building and publishing, contributing), Contracts, Examples
  (the sample handbook and every series of the library, as Library cards), Reference (commands,
  forge commands, the toolkit, the standard profile, Python API, dependencies, glossary) and
  Project. The guides and contracts of `docs/` are pages; `docs/setup.md` is cut by its headings;
  the site rebuilds every six hours. The Design page moves to DesignForge; the old addresses
  redirect.
- CoreForge `v0.25.1` and DesignForge `v0.16.2` (the package, this repository's workflows and the
  template's workflows, which a template release ships).
- Template `1.29.0` pins HandbookForge `v0.43.0` (`7c4510f`; `book.yaml` toolkit `0.43.0`) and standard profile `1.2.0`: its example chapter closes with `1.3 Chapter Review` (Key Takeaways, Review Questions) before `1.4 Further Reading` (`HF-DEC-015`).

## [0.43.0] - 2026-12-21

### Added

- Standard profile `1.2.0` (`HF-DEC-015`): every chapter closes with a `Chapter Review` section between the worked example and Further Reading, with `Key Takeaways` (3–8 bullets) and then `Review Questions` (3–5 numbered questions). `validate-manuscript --mode chapter` checks its place, its two subsections, their order and their item counts, and leaves it out of the section and unit rules. Profile `1.1.0` is unchanged and stays resolvable; a book moves by pinning `1.2.0` in `book.yaml`.

## [0.42.0] - 2026-12-18

### Added

- Posters (`HF-DEC-014`, DesignForge `DF-DEC-012`): the study data gives each chapter `posters` in up to five models, `road` (default), `cycle` and `compare` from the callouts, `timeline` and `levels` from facts the book writes in `study.yaml` under `posters`, checked word for word against the cited section. `handbookforge.poster.poster_manifest` turns one into a `designforge.poster/1` manifest linked to the product's copy of the book.
- Each section of the study data carries `text`, its opening paragraphs as written; `handbookforge.study.section_previews` gives the viewer's section previews (`DF-DEC-011`).

### Changed

- Template `1.28.0` pins HandbookForge `v0.42.0` (`0281219`; `book.yaml` toolkit `0.42.0`) with CoreForge `v0.23.0` workflows, so a book created from it matches the CoreForge registry (`coreforge stack-audit`) and opens its phone menu on the right.
- The study page shows the chapter's default poster, with the other models a tab away, instead of the DiagramForge infographic figures; its flashcards and quiz open the cited sections in a preview, and the References links to the chapter's sections do too.
- DesignForge `0.14.0` (`84a4e68`): posters and viewer section previews.

## [0.41.0] - 2026-12-18

### Changed

- On a phone, the library's and the HandbookForge site's menu sits at the right edge of the phone bar and its drawer slides in from the right, as on the docs sites (DesignForge `0.13.2`, `DF-DEC-010`). A book built with this release opens its phone table of contents on the right too.
- The phone drawer repeats the desktop bar: Get started, the site's own links, Releases and Source, then the Forges menu (every other site of the family); it listed the old header links (Forge Platform, GitHub).
- CoreForge `v0.23.0` (`9d8ca76`) in the package, the workflows and the template's workflows, and DiagramForge `0.7.0`, so every pin matches the CoreForge registry (`coreforge stack-audit`). The template keeps HandbookForge `v0.39.0` until its next release.

## [0.40.0] - 2026-12-18

### Added

- The common top bar (`HF-DEC-013`, DesignForge `DF-DEC-009`) on the library and the HandbookForge site: Get started, Project (releases, decisions, status, changelog, contributing and security on GitHub), Forges (every site of the family) and Source; the navbar stays pinned instead of hiding on scroll, and the footer ends with the family line.
- `404.html` on both sites (search and home buttons), left out of the sitemap.
- HandbookForge's own `llms.txt` (its guides, the library and the source) instead of a link to the library's.
- The library shows each series of two or more books in one row (`series-row`); Sort by has "Series" first, and a title or date sort lays the cards out in one grid.

### Changed

- The portal names the publisher "Handbook Hub" (footer lead and cover line; it said "Handbooks Hub").
- DesignForge `0.12.1`.
- CoreForge `v0.21.0` (`58a448f`) in the package, the workflows and the template's workflows: the `pages` workflow now checks the built site, served under `/handbookforge/`, with `coreforge site-check --dir` before the upload (`CF-DEC-015`). The template keeps HandbookForge `v0.39.0` until the next release.
- Template `1.27.0` pins HandbookForge `v0.39.0` (`a1177a5`; `book.yaml` toolkit `0.39.0`), so a book created from it gets the EPUB edition and study pages its `release.yml` already expects; its workflows stay on CoreForge `v0.19.0`, the CoreForge that 0.39.0 installs. Its `content` workflow's edition preview, run on every pull request ("content / Preview build", already required), builds in release mode exactly as `release.yml` does: no `--preview` (the toolkit pin must match and qpdf compaction is required), `--require-page-numbers`, `--quarto` and `--github-edition`. A change that would fail the release build fails before the merge (CoreForge `CF-DEC-015`, forge-platform `PLAT-DEC-010`).
- The `pages` workflow also runs on pull requests, without deploying and without a `paths` filter, so "pages / Build the site" proves the site build before the merge (`CF-DEC-015`).

## [0.39.0] - 2026-12-17

### Changed

- DesignForge `0.11.0` (the viewer keeps slides, cards and quiz; `DF-DEC-008`).

### Removed

- `browse/` (`handbookforge.browse`), catalog `latest_release.browse_url` and the library's **Browse**
  button (`HF-DEC-012`, DesignForge `DF-DEC-008`): "Read handbook" opens the book's own web pages and
  the PDF stays a download. No published edition had `browse/`.

## [0.38.0] - 2026-12-17

### Added

- `browse/` on every book site: the first 30 pages of the PDF edition in DesignForge's viewer (`handbookforge.browse`). Catalog `latest_release.browse_url` (optional, the site's own `browse/`) and a **Browse** button on the library cards. See [book study data](docs/book-study.md#browse-the-first-pages).
- `handbookforge study [--edition V] [-o FILE] [--check]` (`HF-DEC-010`): the study data of an edition (`handbookforge.study/1`): each chapter's numbered sections and its standard callouts (When to Use This Chapter, Key Takeaway, Common Pitfall, Decision & Trade-off, Review Checklist) word for word, and the glossary table with each term assigned to its chapters. Each chapter also carries its flashcards and quiz questions (`handbookforge.practice`: `cards`, `questions` with context and the book's explanation, `--seed`), so every study product shows the same ones. The web build adds a study page per chapter (flashcards and quiz in DesignForge's viewer, linked from the chapter header) and `study-index.json` (`handbookforge.study-index/1`) listing every study product with its anchors, including those the book lists in `study.yaml`; `study --check` reports products that cite missing anchors or another edition. Each study page ends with "More to study": the study material, the chapter's sections, the chapters it links to, the other handbooks it cites and its worked cases, all read from the rendered chapter; the same links open from a References button in both viewers. The study page also draws the chapter's mind map (DiagramForge, from its headings) with each node's summary in a side panel (the Key Takeaway for the chapter node) and its References (anchored subsections, chapters, other handbooks and cases cited inside the section). Sections carry `summary` and each chapter carries `infographic` (`handbookforge.infographic`: steps, cycle and one compare per decision, items with `where`), drawn interactive on the study page and read by DocForge's `infographic` type. DiagramForge 0.6.0 (mind map, infographic pack) and DesignForge 0.10.0 (viewer with cards, quiz and pages modes). Flashcards, quizzes, learning reports and infographics are built from it with no AI. See [book study data](docs/book-study.md).
- EPUB edition (`HF-DEC-011`): `build-book` also writes `book.epub` (Quarto's `epub` format from the same sources, a stylesheet generated from DesignForge's tokens, Inter embedded, a portrait cover compiled with Typst from the title, author and edition). Manifest schema `1.2` requires six payloads (`epub` added); schemas `1.1` and `1.0` stay verifiable. `inspect_payload` checks the EPUB package (stored `mimetype` first, `META-INF/container.xml`, content documents). The catalog schema accepts an optional `epub` asset; the portal and the reading site label it "EPUB". Books get it on their next edition after they pin this release; their release workflows already publish every file in the release directory.

## [0.37.0] - 2026-12-16

### Added

- Catalog schema `1.4` (`HF-DEC-009`): optional `case_sites`, the published DocForge case sites with the book each accompanies and their latest release. `xref lock`, `xref check --online` and the portal's "Worked cases" links read companions from it; CoreForge's registry stays the fallback for an earlier catalog.

### Changed

- The HandbookForge site's Examples page shows the sample handbook and one card per catalog series (books named in series order), instead of the two newest books; each card opens the library on the series' topic, since the library now reads `?topic=<category>` on load.
- DesignForge `v0.9.3` (`896a8ec`, `DF-DEC-006`): the site moves like the Quarto sites (theme change revealed in a circle from the toggle, page transition, scroll reveals, link underline, button lift, CSS reading progress) and a `site-diagram` figure turns to light lines in dark mode.
- Template `1.26.3` pins HandbookForge `v0.36.0` (`bb6df58`: the shared hero on a book's web
  home, DesignForge `0.9.1`; CoreForge stays `0.19.0`); the book upgrade guide gains the 0.35.0 to
  0.36.0 step.

## [0.36.0] - 2026-12-15

### Added

- A book's web home page opens with the shared full-width hero of the product sites (owner
  decision 2026-12-15; DesignForge `DF-DEC-005`): breadcrumbs back to the library, the title, the
  subtitle, the author, date, edition, status and licence, and the Start reading and download
  buttons that were in the cover block; below it, one card per part of the book (front matter,
  chapters, appendices). Only the home page carries DesignForge's site components; chapters, the
  PDF and the Word edition are unchanged (checked on the sample handbook: PDF and DOCX
  byte-identical).
- The HandbookForge site and the library portal use DesignForge's shared site components
  (`DF-DEC-005`): a full-width hero on both homes (the library keeps its facts and cover shelf),
  three door cards and feature cards on the HandbookForge home, link cards for the guides, and a
  hero band with breadcrumbs on every guide page.

### Fixed

- The `clean-clone` workflow installs Graphviz on Linux and macOS, so the DiagramForge figure test runs instead of being skipped, which that workflow forbids.
- Two browser tests that failed on macOS and passed on Linux now test what they mean on every machine. The FAQ measure test loads the body font and expects 68 times its own `0` advance instead of a fixed 612 px, which was measured before the web font had loaded. The settled-callout test compares against the same reading layer with the callout's animation off, so the content group's view-transition isolation no longer counts as a difference, and it waits for the animations to finish instead of a fixed 350 ms.

### Changed

- Pins DesignForge `v0.9.1` (`fcd258c`, the shared site components).
- Template `1.26.2` pins HandbookForge `v0.35.0` (`43e9173`, on CoreForge `0.19.0`). The temporary `template-install` step that installed this checkout's CoreForge over 0.34.0's is removed. The book upgrade guide covers 0.34.0 to 0.35.0.

## [0.35.0] - 2026-12-15

### Changed

- Pins CoreForge v0.19.0 (`c4ab4f0`: security tests, blocking architecture and coverage checks, `PLAT-DEC-007`) where used; the generated blocks are refreshed. The code tier measures coverage of the package with Poppler and qpdf installed (floor 75 %); template 1.26.2 pins CoreForge v0.19.0. Temporarily, the `template-install` CI job installs this checkout's CoreForge over the one HandbookForge v0.34.0 brings (its 0.16.0 package lacks `coreforge.site.HeadTag`); it goes when the template pins HandbookForge 0.35.0.
- CoreForge `v0.18.0` (`10604bb`, the documentation checks, forge-platform `PLAT-DEC-008`) in every workflow and `pyproject.toml`; the hygiene "Documentation" job runs report-only (`docs-enforce: false`), `doc-currency.toml` and the PR template's Documentation section are added, and CONTRIBUTING gains the generated versions, links and testing blocks. Template `1.26.2` pins it and ships its own `doc-currency.toml`.
- CoreForge `v0.17.0` (`5e2e9eb`, the platform testing strategy, forge-platform `PLAT-DEC-007`) in every workflow and `pyproject.toml`; the code tier runs the report-only "Architecture" job (`coreforge arch-check`). Template `1.26.1` pins it in its hygiene and content workflows.
- Template `1.26.0` pins HandbookForge `v0.34.0` (`21db683`) and CoreForge `v0.16.0`: `handbookforge check` runs the `catalogs` step (nothing to do without a `catalogs.yaml`).

## [0.34.0] - 2026-12-12

### Added

- `handbookforge catalogs [--check]`: catalog appendices (callouts, pattern index) generated from the
  chapters per an opt-in `catalogs.yaml`; `handbookforge check` gains a `catalogs` step
  (`HF-DEC-008`, [book catalogs](docs/book-catalogs.md)).

### Changed

- Documentation currency runs on `coreforge.currency` (CoreForge v0.16.0); HandbookForge declares only
  its facts and statements.
- Book SEO replaces head tags with `coreforge.site.set_head_tags`, serialises JSON-LD with
  `serialize_json_ld` and stamps the sitemap with `coreforge.site.stamp_sitemap` (redirect pages and
  hidden paths are no longer added; the order of added pages is the file order). The social card's
  Typst source comes from DesignForge v0.8.0 (`designforge.social.typst_card`), byte-identical.
- `scripts/edition_preview.py`, `visual_audit.py` and `portal_preview.py` take their local server,
  screenshots and before/after comparison from `coreforge.evidence`; edition screenshots are taken
  over a local HTTP server instead of `file://` URLs.

- Depends on DiagramForge v0.3.0 (the stack's version); `handbookforge diagrams` output unchanged.
- Template `1.25.0` pins HandbookForge `v0.33.0` (`86db879`) and CoreForge `v0.15.0`: the release
  `verify` step calls `python3 -m coreforge site-check` (the toolkit's forwarder left in 0.32.0), the
  Quarto theme comes from DesignForge's `designforge.quarto`, and companion case sites come from
  CoreForge's registry.

## [0.33.0] - 2026-12-12

### Changed

- The Quarto theme of a book (`build_staging`) and of the portal (`portal_quarto.stage_theme`) is
  staged by DesignForge `0.7.0`'s `designforge.quarto` (`write_scss`, `write_styles`,
  `write_fonts`, `theme`, `metadata_header`, `script_includes`) instead of this toolkit's own code
  (Forge Platform extraction plan, wave 2). The staged files and the `format.html` keys are
  byte-identical to 0.32.0's.
- Pins DesignForge v0.7.0 (`f375aff`).
- Pins CoreForge v0.15.0 (`7151176`). A book's companion case sites come from CoreForge's packaged registry (`companion_of`) when the hub's `xref-books.yaml` lists none, so the hub stops repeating their addresses.

## [0.32.0] - 2026-12-12

### Removed

- `handbookforge.site_check` (and its `handbook_toolkit.site_check` alias): the template and the hub
  call CoreForge's `python3 -m coreforge site-check` directly (book upgrade: docs/book-upgrade.md).
- Copies of shared code that moved out (Forge Platform extraction clean-up, wave 1 of 2026-12-12):
  `docx_fonts.py` (now DesignForge's `designforge.docx`, called with this toolkit's font-key salt so
  the Word edition's bytes do not change), `artifacts.archive_tree` (now CoreForge's
  `coreforge.reproducible.zip_tree`, byte-identical), and the scripts
  `generate_reference_docx.py`, `generate_portal_og_image.py` (with `requirements-image.txt`) and
  `subset_web_fonts.py`, which now live in DesignForge as `designforge.reference_docx`,
  `designforge.social` and `scripts/subset_web_fonts.py`. The portal card is regenerated with
  `python -m designforge.social --title "Handbook Hub" --line "Independent technical handbooks"
  --line "published as verified releases." --url cesarcastrocuba.github.io/handbooks-hub --out
  src/handbookforge/render_data/portal/og-image.png`.

### Changed

- Dependencies: CoreForge `v0.14.0` and DesignForge `v0.6.0`.
- The `pages` workflow calls CoreForge's `reusable-pages.yml` (build, deploy, `site-check`).
- The template source (`template/book/`) calls CoreForge `v0.14.0` workflows and checks the deployed
  site with `python3 -m coreforge site-check`; it ships with template `1.25.0`.

- Template `1.24.0` pins HandbookForge `v0.31.0` (`f354fc8`): books created or upgraded from it
  link their worked examples to their companion case sites through `xref lock` (`HF-DEC-007`).

## [0.31.0] - 2026-12-12

### Added

- Companion case sites (`HF-DEC-007`): the hub's book registry can name each book's case sites
  (`companions`); `xref lock` reads each site's latest `cases-index.json` (DocForge `0.6.0`) and
  stores the book's cases in `xrefs.lock.json` (lock schema `1.1`, `1.0` still read). The build adds
  a "Worked cases" button on the reading site's cover and header, a "Developed as a case" line at
  the end of each section a case develops and a "Worked case" column in case index tables, with no
  manuscript change. `xref check` fails when a locked case's section is gone; `--online` reports
  cases added, removed or moved. `python -m handbookforge.portal --registry` links the sites from
  the library's cards ([docs/cross-book-references.md](docs/cross-book-references.md)).

### Changed

- Template `1.23.0` pins HandbookForge `v0.30.0` (`971f562`): books created or upgraded from it
  get `handbookforge diagrams` and the `diagrams` step in `make check`, and its workflows pin
  CoreForge `0.13.1`.

## [0.30.0] - 2026-12-12

### Added

- `handbookforge diagrams` renders a book's Graphviz figures (`assets/diagrams/src/*.dot`) with
  DiagramForge `0.2.0` (`1cbc147`, new dependency, `DG-DEC-002`), and `handbookforge check` gets a
  `diagrams` step that verifies them against `render-manifest.json` without Graphviz. A new book
  gets the `transparent` style (readable on the light and dark site themes and the PDF page); the
  existing books keep the `classic` style, byte-identical to their `scripts/render_diagrams.py`,
  which they can now delete ([docs/book-diagrams.md](docs/book-diagrams.md)).
- A "Forge Platform" link (DesignForge `sitechrome.PLATFORM_LINK`) in the header and phone drawer
  of the library and HandbookForge sites, and in every book's header at its next build: it goes
  right after "Handbook Hub", with no `_quarto.yml` change (`PLAT-DEC-006`).

### Changed

- HandbookForge and the template's workflows pin CoreForge `0.13.1` (`8b214ad`), whose registry
  lists DiagramForge `0.2.0` and HandbookForge's use of it; the stack blocks in `CONTRIBUTING.md`
  and the template's follow. The template becomes `1.23.0` once it pins this release.
- Template `1.22.0`: `make context` writes the book card and chapter summaries into
  `_build/context/` (`HF-DEC-006`), and `AGENTS.md` asks to read another book's card and summaries
  (from the library's `llms.txt`) before writing a reference to it.
- Template `1.21.1` and HandbookForge itself pin CoreForge `0.13.0` (`ad319ca`) and DesignForge
  `0.5.0` (`7505bc7`, no CoreForge commit of its own, DesignForge `DF-DEC-004`); the stack blocks
  in `CONTRIBUTING.md` and the template's follow.
- Template `1.21.0` pins HandbookForge `v0.29.0` (`9e67809`), the release with the shared stack, so
  books created or upgraded from it start on Python 3.14, CoreForge `0.12.1` and DesignForge `0.4.3`.

## [0.29.0] - 2026-12-11

### Changed

- Python 3.14 (CoreForge `CF-DEC-009`): `requires-python = ">=3.14"` and every workflow, the
  template's included, runs 3.14. Contributors and book authors need Python 3.14 locally
  (`docs/setup.md`).
- CoreForge `0.12.1` (package and every SDLC caller, the template's included) and DesignForge
  `0.4.2`: the hygiene check holds the repository to the shared stack (`CF-DEC-008`), and
  `CONTRIBUTING.md` (this repository's and the template's) carries the generated stack block
  (`coreforge stack-docs --write`). Dependabot leaves forge pins (`cesarcastrocuba/*`) to the
  alignment pull requests.
- Template `1.21.0` (source): Python 3.14, CoreForge `0.12.1` and the stack block.
- The SDLC baseline callers pinned CoreForge `0.11.0` on the way: the workflow lint job checks the technical stack (`CF-DEC-007`), and `code.yml` adds the "Minimum Python" job.
- The forges' common footer (DesignForge `0.4.1`, `DF-DEC-003`; pin moved from `0.3.0`; DesignForge
  `0.4.1` needs CoreForge `0.8.0`, so that pin moves from `0.7.0`). Every
  book, the library portal and this site now end with a full-width band in the navbar's surface
  tone, with a rule on top and the text centred on the navbar width. The portal and forge-site
  footer's first line is now a bold `.footer-lead`.
- The site chrome comes from DesignForge `0.3.0` (`designforge.sitechrome`, `DF-DEC-002`; pin
  moved from `0.2.0`): **removed** `site_chrome.py` and its tests, the portal `metadata.html`, the
  stroke icons in `portal_markup`, the table scroll wrappers in `reading_site` and the markup of
  `stars.source_item`/`compact` (`stars` keeps the star fetch and the display threshold). The
  generated HTML is unchanged.
- The generic web utilities come from CoreForge `v0.7.0` (`CF-DEC-005`; pin moved from `v0.4.0`)
  and the local copies are deleted: `handbookforge.site_check` only forwards to
  `coreforge site-check` (kept for pinned book and hub workflows; the HandbookForge site's own
  `verify` job calls `coreforge site-check`); the portal's `llms.txt` is written with
  `coreforge.site.llms_txt` (the Context links now carry a short note instead of a paragraph);
  `portal_seo` uses `coreforge.site` for JSON-LD, `og:url`/`og:type`, `robots.txt` and sitemap
  stamping (JSON-LD keys are now sorted and the sitemap is indented); `hidden_site_paths` comes
  from `coreforge.site`.
- The look comes from DesignForge `0.2.0` (`CF-DEC-005`): `handbookforge.design` re-exports
  `designforge.design`, and the staged render resources, the DOCX font embedding and the portal
  scripts read DesignForge's packaged assets. **Removed** from HandbookForge: `design/tokens.json`,
  `schemas/design-tokens.schema.json`, `render_data/html`, `render_data/fonts`,
  `render_data/docx`, `render_data/typst`, `render_data/portal/portal.css` and
  `tests/test_design.py` (DesignForge carries them with their history). The generated outputs are
  unchanged: the assets are byte-identical.
- The SDLC baseline is blocking here: `hygiene.yml` and `code.yml` run with `enforce: true`.
  Ruff findings are fixed (unused imports and variables, a duplicate constant); compact one-line
  statements in a few older test and evidence scripts are listed in `per-file-ignores` until the
  `ruff format` pull request. CONTRIBUTING says so.
- Template `1.20.1`: `hygiene.yml` and `content.yml` are blocking (`enforce: true`);
  `initialize-book.yml` sets `persist-credentials: true` for the push it makes (zizmor
  `artipacked`); the README marks its Makefile example for markdownlint (tabs are required there).

## [0.28.0] - 2026-12-11

The book card and chapter summaries (`HF-DEC-006`); templates `1.19.0` and `1.20.0`.

### Added

- Book card and chapter summaries (`HF-DEC-006`, [docs/book-context.md](docs/book-context.md)):
  `handbookforge context book` writes `book-card.md`, `chapter-summaries.md` and
  `chapter-summaries.json` into `_build/context/`, extracted from each chapter's introduction,
  "When to Use This Chapter", "Key Takeaway", numbered sections and the glossary's "Defined in";
  `handbookforge context library` builds them for every catalog book from its release source into
  a library site's `context/` and lists them in `llms.txt`. `check` gets a `context` step that
  only warns.

- Template `1.20.0`: `content.yml` calls the CoreForge content tier (`reusable-content.yml` at
  `v0.6.0`, report-only): Markdown lint and an offline link and anchor check of the documentation,
  Ruff on helper scripts, and an edition preview build (`build-book --preview`) whose HTML is
  link-checked offline and uploaded as `content-preview`. A weekly scheduled run also checks external URLs
  (`.lycheeignore` lists exceptions). The template's CONTRIBUTING describes it
  and links the SDLC baseline in CoreForge.

### Changed

- Template `1.19.0`: pins HandbookForge `v0.27.0` (`edcdb42`); `make check` runs
  `handbookforge check` (descriptor, reading order, references and the cross-book lock, one line
  per step), CI passes `CHECK_FLAGS=--github` for annotations and a short job summary, and new
  `make doctor` and `make status` targets. README and quickstart say so.

## [0.27.0] - 2026-12-11

The forge commands on CoreForge (`HF-DEC-004`) and series in the catalog (`HF-DEC-005`).

### Added

- Forge commands on CoreForge `v0.4.0` (`HF-DEC-004`, [docs/forge-commands.md](docs/forge-commands.md)):
  `check` (the book's fast gate with one short CI report: one summary row per step),
  `doctor` (tools to validate or, with `--build`, to build a book), `status` (pinned, installed and,
  with `--online`, latest HandbookForge; old names; cross-book lock), `release-check VERSION`,
  `release VERSION` (checks, then `--dispatch` the book's release workflow, `--wait`, and `--catalog`
  the hub's `catalog-update`) and `upgrade` (rewrites the pin and `book.yaml`, `--to`, `--dry-run`).
  `new-book` (repository from the template mirror, `initialize-book`, draft registry key; `--create`,
  `--hub`) and `retire-book` (in a hub checkout: catalog entry removed, key kept at the last release,
  change record written).
  Each has `--json` (`coreforge.result/v1`) and `--github` (annotations and a short job summary).
  `handbookforge` now depends on `coreforge` at its `v0.4.0` commit.
- Catalog schema `1.3` (`HF-DEC-005`): an optional `series` (`id`, `title`, `position`) per book. The
  validator checks that a series has one title and unique positions and that series use `1.3`; the
  library shows a series' books together in position order, each card with a line such as
  "Architecture trilogy · Book 2 of 3". Catalogs `1.0` to `1.2` are unchanged.

### Changed

- The SDLC baseline moved to [CoreForge](https://github.com/cesarcastrocuba/coreforge)
  (`CF-DEC-001`): `sdlc/` (templates, `repo-settings.sh`) and `reusable-hygiene.yml` are removed
  here, `sdlc/README.md` points to CoreForge, and this repository's `hygiene` workflow calls
  CoreForge `v0.3.0`. Callers pinned to `handbookforge@3906b02` keep working; the hub, the books,
  the case sites and DocForge already call CoreForge. The template moves in template `1.18.0`.
- The `code` workflow (CoreForge `v0.4.0` code tier, report-only): Ruff `E4,E7,E9,F` on `src`,
  `tests` and `scripts`, pip-audit and the license check.
- Template `1.18.0`: pins HandbookForge `v0.26.0` (`5a0bf66`) as `handbookforge`, and its Makefile
  (`TOOLKIT ?= handbookforge`), release workflow (`python3 -m handbookforge.site_check`, virtual
  environment `handbookforge-venv`), README, quickstart and NOTICE use the new names. The hygiene
  caller moves to the CoreForge reusable workflow (`v0.3.0`). No manuscript change. The guides show
  template `1.18.0` and toolkit `0.26.0`.

## [0.26.0] - 2026-12-10

The rename to `handbookforge` (`HF-DEC-002`) and cross-book references (`HF-DEC-003`).

### Added

- Template: SDLC baseline common tier for new books (`hygiene.yml` pinned to `3906b02`, Dependabot
  for actions, `SECURITY.md`, `_typos.toml` that also skips Graphviz sources, and `CONTRIBUTING.md`
  with the repository checks). Ships with the next template release.
- `sdlc/repo-settings.sh`: required status checks on `main` (each repository's CI gate) and a
  `--report` mode that lists classic branch protection left beside the rulesets.
- SDLC baseline, common tier (`sdlc/README.md`): reusable workflow `reusable-hygiene.yml`
  (branch name and Conventional Commit title, actionlint, zizmor, gitleaks, typos,
  editorconfig-checker; report-only unless `enforce: true`),
  this repository's `hygiene.yml` caller, Dependabot for actions and pip with a seven-day
  cooldown, `SECURITY.md`, `_typos.toml`, caller and policy templates under `sdlc/templates/`,
  and `sdlc/repo-settings.sh` for the Owner (squash only, branch deletion, security features,
  `main` and `release-tags` rulesets). `test_workflow_pins` accepts this repository's own
  reusable workflows, which run at the caller's commit.

### Changed

- `0.26.0` (`HF-DEC-002`): the Python distribution, the command and the module are renamed from
  `handbook-toolkit` / `handbook_toolkit` to `handbookforge`. The repository's workflows, scripts,
  tests and documentation use the new names. No builder output changes: the DOCX font identifiers,
  the `toolkit` field of `book.yaml` and the manifest key keep their names.

### Added

- Cross-book references (`HF-DEC-003`, [guide](docs/cross-book-references.md)): `{KEY:N.M}`,
  `{KEY:N}`, `{KEY:A.1}` and `{KEY:#id}` in prose, also as the target of a Markdown link, become links to another
  book's section. New `xref` command: `index`, `refs`, `lock` (resolves keys through the library's
  `catalog/xref-books.yaml` and each target's release `book-source.zip`, writes
  `xrefs.lock.json`) and `check` (offline; `--online` reports drift). `build-book` renders the
  references from the lock before any edition reads the text, and `validate-book --full` fails on
  a reference missing from the lock. Books without references are unaffected.

- The library home (`--site library`) is only the library: the path doors, the "What the platform
  does" band and the seven guide cards are gone; one sentence links HandbookForge. The HandbookForge
  Examples page shows the sample handbook and the two newest library books, with a link to the full
  library, instead of listing every book.

### Deprecated

- The `handbook-toolkit` command and the `handbook_toolkit` module (also `python -m
  handbook_toolkit.X`) remain as aliases of `handbookforge` and print a deprecation notice; they
  are removed in `1.0.0`. The template (`1.17.0`) still uses the old names until template `1.18.0`,
  which follows the `v0.26.0` tag.

### Changed (template)

- Template `1.17.0`: pins HandbookForge `v0.25.0` (`16bac1c`) without `#subdirectory`, and its
  README, quickstart, NOTICE and AGENTS point to HandbookForge for setup, authoring and upgrades.
  No workflow or manuscript change. The guides show template `1.17.0` and toolkit `0.25.0`; the
  book-upgrade guide has the 0.23.x to 0.25.0 move.

## [0.25.0] - 2026-12-10

The HandbookForge site (hub change `0163`, step 5).

### Added

- `build-portal --site forge` (and `python -m handbook_toolkit.portal --site forge`) builds the
  HandbookForge site: its own home, the seven guides, the design contract and a new Examples page
  that presents the sample handbook and lists the other books of the library catalog.
- `pages` workflow: builds the site from the live library catalog and deploys it to
  <https://cesarcastrocuba.github.io/handbookforge/> on every portal change and once a day.

### Changed

- The library (`--site library`, the default) keeps only its home, catalog and `llms.txt`. Its old
  guide URLs (`how-it-works`, `create`, `agents`, `publishing`, `contribute`, `stack`, `faq`,
  `design`) become redirect pages to the HandbookForge site, left out of the sitemap; the navbar
  links to HandbookForge.
- Guide links to the library, `llms.txt`, AGENTS.md, the adapter contract and the tool docs point
  to their new homes; the footer names the site it belongs to.
- The edition-preview portal checks and the visual audit read the guides from the HandbookForge
  site.

### Removed

- The one-off `split-parity` CI job and `scripts/compare_builds.py`, which proved that 0.24.0
  builds the sample identically to 0.23.1.

## [0.24.0] - 2026-12-10

First release from the HandbookForge repository (`HF-DEC-001`, hub `HUB-DEC-066`).

### Changed

- The package moved from `handbooks-hub/tools/` to the root of `handbookforge`: `src/`, `tests/`,
  `scripts/` and `pyproject.toml`. A book pins
  `handbook-toolkit @ git+https://github.com/cesarcastrocuba/handbookforge.git@<commit>`, with no
  `#subdirectory`. The distribution, command and module names are unchanged.
- `verify` recognises the tree at `--root`: HandbookForge (toolkit, profile, template) or the library
  hub (catalog). Documentation currency runs on HandbookForge only and checks catalog statements
  when a catalog is present.
- The tag is `vX.Y.Z`, created by the `release` workflow; `toolkit-vX.Y.Z` tags stay in the hub.
- No builder, validator or generated page changed: books, PDF, Word, Markdown, the GitHub edition
  and the portal build as with 0.23.1.

### Removed

- The hub's own catalog-update script, issue forms and portal-deployment workflow tests stay in
  `handbooks-hub`.

## [0.23.1] - 2026-12-09

Toolkit release prepared by change `0162` (`HUB-DEC-065`).

### Changed

- Change `0161` (owner review, 2026-12-09): the GitHub edition's contents list uses bullets, since the
  chapter titles carry their own numbers; a cover's hover ring takes the cover's own colour
  (`--cover`) instead of the site accent; the catalog takes an optional `github_edition` per book,
  and the portal card links it as "Read on GitHub". The four listed books have one.

### Fixed

- Change `0160`: `toolkit-release` and `template-release` failed with exit code 141 on their first
  run: `git show` piped into `head -1` was killed by SIGPIPE under `pipefail`. They now write each
  file at the commit to `$RUNNER_TEMP` and read it from there.

### Added

- Change `0158` (`HUB-DEC-064`): the manual `toolkit-release` workflow creates the tag
  `toolkit-vX.Y.Z` and its GitHub release on a commit of `main`, after checking the version in
  `pyproject.toml` and `handbook_toolkit.__version__`, the `CHANGELOG.md` section (which
  becomes the release notes) and that the tag does not exist. It defaults to a dry run.

## [1.16.0] - 2026-12-09

Template release prepared by change `0157` (`HUB-DEC-063`).

### Changed

- The template pins toolkit `0.23.0` (merge `7bbb285`).
- Change `0155`: the release workflow writes the GitHub edition and, with every final edition,
  replaces the book repository's `read` branch with it; the README explains the branch.

### Added

- Change `0159` (`HUB-DEC-064`): `template-release.yml` creates the tag `template-vX.Y.Z` and its
  GitHub release in the template mirror after checking the `README.md` heading; its job runs only
  in a repository marked as a GitHub template, so it does nothing in a book.

## [0.23.0] - 2026-12-09

Minor release prepared by change `0156` (`HUB-DEC-063`). It carries change `0155` (PR 237). The PDF,
Word, HTML and Markdown payloads are unchanged.

### Added

- Change `0155`: `build-book --github-edition DIR` writes the GitHub edition outside the seven
  payloads: one Markdown file per manuscript file at its source path, the figures it uses, GitHub
  alerts for callouts, `<a id>` anchors for every heading, figure and table, cross-references to the
  right file and links to other toolkit books' GitHub editions on their `read` branch. The template's
  release workflow publishes it on the `read` branch with every final edition when the pinned
  toolkit supports it.

## [0.22.2] - 2026-12-06

Patch release prepared by change `0151` (`HUB-DEC-061`). It carries change `0150` (PR 231, merge
`f515854`). The PDF and Word builders are unchanged.

### Fixed

- Change `0150`: read marks are stored per site, not per folder. A page read at the site root no
  longer shows as unread from a page in a subfolder (seen on DocForge's sites, where pages sit in
  `concepts/`, `packs/` and other folders). Marks saved under a folder key are merged on load.

## [1.15.1] - 2026-12-04

Template release prepared by change `0147`. Template `1.15.1` pins toolkit `0.22.1` (`toolkit-v0.22.1` at `e6b83b6`).
No other template file changes (`HUB-DEC-060`).

## [0.22.1] - 2026-12-04

Patch release prepared by change `0146` (`HUB-DEC-060`). It carries change `0145` (PR 224, merge
`8dbcaca`). The PDF and Word builders are unchanged.

### Fixed

- Change `0145`: a search result opened on a chapter page no longer breaks the "Use this chapter
  when" rail. The search highlight wraps the text around a match in a `span` (change `0139`), and
  the rail styled every `span` in its items as the square box, so a marked item shrank to one word
  per line and overlapped the next one. The box and the text are now named elements
  (`handbook-chapter-rail-box`, `handbook-chapter-rail-text`) and only the box is styled.

## [1.15.0] - 2026-12-03

Template release prepared by change `0144`. Template `1.15.0` pins toolkit `0.22.0` (`toolkit-v0.22.0` at `15146e1`).
No other template file changes (`HUB-DEC-059`).

## [0.22.0] - 2026-12-03

Minor release prepared by change `0143`. It carries change `0142` (PR 220, merge `d1d9545`,
`HUB-DEC-058`): the book card with the title as its link, a download icon and GitHub beside Release
details; Start reading at the first front page after Document Control; the phone section dots; and
no invisible section after a jump. The changes are HTML, CSS and JavaScript; the PDF and Word
builders are unchanged (`HUB-DEC-059`).

### Changed

- Change `0142` (`HUB-DEC-058`): reader polish after the 0.21.0 editions.
  - **Book card.** The title is the link to the book and the "Read handbook" button is gone; a
    download icon replaces the "Download" label before one line of formats (the group keeps the
    accessible name "Download"); the GitHub link sits beside "Release details", aligned with it.
  - **Start reading.** The cover's button opens the first front-matter page that is not Document
    Control (the Introduction in both books), not the first chapter.
  - **Section dots.** On a phone, once the "In this chapter" card has scrolled away, a row of
    numbered section dots stays under the top bar: current section filled, passed sections tinted,
    the current title beside them, a tap jumps below the row. Hidden without JavaScript.

### Fixed

- Change `0142`: on Chrome and Edge, a section link used after narrowing the window left the whole
  section invisible until the window was resized. The view-triggered reveal held the section at its
  transparent first frame because the jump never fired the trigger. Whole sections are no longer
  revealed, and after a jump, a resize or the end of a scroll the page script finishes every reveal
  in or above the viewport.

## [1.14.0] - 2026-12-03

Template release prepared by change `0141`. Template `1.14.0` pins toolkit `0.21.0` (`toolkit-v0.21.0` at `745a099`).
No other template file changes (`HUB-DEC-057`).

## [0.21.0] - 2026-12-03

Minor release prepared by change `0140`. It carries change `0139` (PR 216, merge `f195db9`,
`HUB-DEC-056`): whole search marks and excerpts, phone table scrollers that hug their table, the
cover opening the first sidebar section, less empty space at the end of pages and the compact book
card. The changes are HTML, CSS and JavaScript; the PDF and Word builders are unchanged.

### Fixed

- Change `0139`: the Owner's last details after the 0.20.0 editions (`HUB-DEC-056`).
  - **Search.** The page a result opens keeps a marked word whole: in a flex row (the questions and
    answers page) a `<mark>` split it with the row gap ("Licen   sing"). Marks have no inset, and
    palette excerpts start and end on whole words.
  - **Phone tables.** The scroller of a table scrolls only sideways and hugs the table: no empty
    band under the last row, and a table a few pixels too wide no longer has its last row cut under
    a scrollbar.
  - **Cover page.** A book's cover opens the first sidebar section (front matter), where its Next
    link leads, instead of the chapters.
  - **End of page.** The Back/Next row takes its content's height, empty footer columns are hidden,
    and phones drop Quarto's gap above the footer.

### Changed

- Change `0139`: compact book card. One line with the authors, version and date; "Read handbook"
  beside the GitHub link; one row of download links; Release, Manifest, Checksums and the licence
  note behind "Release details". The topic tags left the card. A card title has no anchor icon,
  which pushed short titles onto a second line.

## [1.13.0] - 2026-12-03

Template release prepared by change `0138`. Template `1.13.0` pins toolkit `0.20.0` (`toolkit-v0.20.0` at `3c2c872`).
No other template file changes (`HUB-DEC-055`).

## [0.20.0] - 2026-12-03

Minor release prepared by change `0137`. It carries change `0136` (PR 211, merge `7b44ba3`): the
usability and accessibility floor from the audit of the published sites (`HUB-DEC-053`) and the
Owner's second review (`HUB-DEC-054`). The changes are HTML, CSS and JavaScript. The PDF and Word
builders are unchanged: the sample DOCX built by PR 211's CI differs from the published `v0.6.3`
only in the edition table's version and status text, and `styles.xml` and `settings.xml` are
identical.

### Fixed

- Change `0136`: usability and accessibility floor from the audit of the published sites
  (`HUB-DEC-053`).
  - **Contrast.** Callout titles and title-block labels are back above 4.5:1 (Quarto dimmed them),
    and section numbers use `muted`.
  - **Text and targets.** Text is at least 12 px; sidebar rows, navbar tools, heading anchors and
    the phone title are at least 24 px targets.
  - **Phone menu.** Escape closes the book's phone menu, and focus moves into it when it opens.
  - **Anchors.** Anchor jumps on a phone stop below the bar.
  - **Tables.** Portal tables that scroll take keyboard focus. Decision tables close with one line.
  - **Diagrams.** Dark-mode raster diagrams keep the canvas behind them.
  - **Long URLs** wrap at 320 px.
  - **Offline.** The downloaded HTML edition works from disk: search through `search-index.js`,
    and Quarto's runtime through the classic `quarto-offline.js`.

### Changed

- Change `0136`: reading chrome follows the Owner's review.
  - **Sidebar.** Only the sidebar section of the current page is open. The sidebars have no
    vertical guide lines, and long titles wrap.
  - **Phone drawer.** Plain icon links in two columns instead of framed buttons, on the page
    canvas.
  - **Desktop navbar.** The icons match the phone bar, the text links carry the drawer's icons, the
    background takes the phone bar's tone, and theme then search come in the same order on both.
  - **One repository link** (`HUB-DEC-054`). "Source" with the GitHub icon and the star count
    replaces the "★ Star" link and Quarto's GitHub icon, which opened the same page; the catalog
    card does the same.
  - **Library home.** A two-column hero beside the catalog covers, three facts read from the
    catalog, and a strip of three paths instead of the illustrated doors. Guide cards drop their
    thumbnails. A card has one "Read handbook" button, a "Download" row and a quiet link line, and
    its cover no longer splits "ARCHITECTURE". Author, search and sort appear from six books.
  - **Sidebar marks.** Only read pages carry a mark, a small check; the counts line up.
  - **Chapter card.** The section list and the rail share the card evenly.
  - **Search.** The search field and results use the body size, and matches start at a word.
  - **Scrollbars.** Side panels scroll with a thin bar; the page keeps the native one.
  - **"In this chapter".** The hover underlines the title only.
  - **Printing.** A browser print prints the reading column.
  - **Design audit.** It gains the WCAG checks `H1`–`H6`, and a missing figure `alt` falls back to
    the caption.

- Change `0135`: template `1.12.0` pins toolkit `0.19.0` at `1b13cf3` (`toolkit-v0.19.0`), with no
  other template change. A book copied from `1.12.0` gets the reading-site changes of `0.19.0`
  (`HUB-DEC-052`).

## [0.19.0] - 2026-12-02

Minor release prepared by change `0134`. It carries the design plan the Owner approved on 2026-12-02,
merged since `toolkit-v0.18.0` (`76e6cbd`): the design-contract capture and checks (`0127`, PR 201;
a hub script, not book payload), the edition status on the reading-site cover (`0128`, PR 202), the
shared scale and Inter SemiBold (`0129`, PR 203), the reading chrome written at build time (`0130`,
PR 204), the chapter header (`0131`, PR 205), the search palette (`0132`, PR 206) and the portal home
(`0133`, PR 207). The changes are HTML, CSS, JavaScript and one web font. The PDF and Word builders
are unchanged: the sample DOCX built by PR 207's CI differs from the published `v0.6.2` only in the
edition table's version and status text.

### Added

- Change `0127`: `scripts/visual_audit.py` captures the reading site and the portal at 1440
  and 390 px in light and dark, the search palette, the pages without JavaScript and a page-to-page
  navigation contact sheet. It measures the design-contract checks named after the 2026-12-02 design
  audit and compares two captures side by side. The sample `edition-preview` runs it with
  `--strict` against the `KNOWN_GAPS` list.
- Change `0129`: a shared scale of space, text, weight and layer custom properties on every page,
  documented in `docs/design.md` ("Shared scale"); the Inter SemiBold (600) web face, from the
  same Inter 4.1 release.

### Changed

- Change `0133`: the portal home title uses the same heading scale as the guides and the books
  (it was 40 px bold against 48 px medium); the unused hero size tokens are removed from the token
  contract. Star links show the count only from 10 stars (`HANDBOOK_STAR_MIN` moves the
  threshold), so pages no longer read "★ Star · 0". This closes the audit findings B1 and B3, and
  the strict visual audit has no known gaps left.

- Change `0129`: the 49 numbered `book-metric-N` placeholders are now role names with the same
  values, and every `z-index` in `handbook.css` and `reading.css` uses a `--z-*` property (the portal keeps
  only local 0/1 stacking inside one component). Headings and labels that ask for weight 600
  now render in the real SemiBold face instead of a synthetic bold. PDF and Word are unchanged.
- Change `0130`: the build writes the reading chrome into the HTML (`site_chrome.py`): the phone
  top and bottom bars on every book and portal page, sidebar option A on book pages and the guide
  rail on the portal. CSS alone decides which chrome a width shows, so a page no longer appears as
  Quarto left it and is then rebuilt by `reading-nav.js`, which now keeps only state. Phones show
  the same top bar everywhere (menu, title, search, theme), the navbar links move to the top of the
  drawer, the book sidebar no longer repeats the book title as its first entry, and sidebar numbers
  use the sans face with tabular figures.

### Fixed

- Change `0132`: the search palette's result titles were 20 px display type against a 15 px body,
  the matched term had 11 px of padding that opened gaps inside words, and the close key, the
  counts and the footer used the monospace face. Titles are now 16 px Inter at medium weight, the
  highlight has no padding, and the palette uses the sans face with tabular figures. This closes the
  audit finding D1.

- Change `0131`: the chapter header is one column (breadcrumb, title and a grey metadata line
  instead of three coloured chips), then one card with the vertical section list beside the "Use
  this chapter when" rail. The horizontal track no longer overflows or clamps its labels in the
  narrow desktop text column. The rail title rendered at the 24 px heading size because the page's
  `h2` rules outranked its class; it is now a label. Step numbers, the position label, the portal
  cover foot, the version line, the star count and the stack-page versions use the sans face with tabular figures instead of
  the monospace face. This closes the audit findings C1–C4.

- Change `0130`: during a phone page transition the bars no longer disappear or slide with the
  content. Each bar is a view-transition group without animation, and a render-blocking
  `rel="expect"` link (only without reduced motion) keeps the bottom bar in the snapshot. This
  closes the audit findings A1–A5 and E2.

- Change `0128`: the reading-site cover of a release build said "Prepared — not released" (SA
  `v6.0.3`) or "Prepared — not published" (sample `v0.6.2`). It printed the book-owned metadata
  `status`, which books keep at "Prepared" until the tag, and the release build runs before the tag
  exists. The cover now states the kind of build: "Released edition", "Pre-release edition"
  (any prerelease suffix, as in the PDF and Word edition fields) or "Preview — not a released
  edition".

## [1.11.0] - 2026-12-02

Template release prepared by change `0125` and published as `template-v1.11.0` (tag object `81b8b71`, mirror commit `df43b4b`, exported from hub `b96ad3a`; change `0126`). Template `1.11.0` pins toolkit `0.18.0`: hub commit
`76e6cbdefc73d6b521a79d79c3e5836f15bd3a86`, the merge of PR 197 (change `0124`) and the
`toolkit-v0.18.0` tag the Owner approved on 2026-12-02 (`HUB-DEC-051`). The standard profile stays
`1.1.0`. `publishing/_quarto.yml` carries the search options of change `0119` (overlay, 50 results,
no collapse, parent context, no Quarto shortcut); the toolkit sets the same options at build time,
so a book that keeps the older `search: true` gets the palette as well. A book copied from 1.11.0
gets the reading-site changes of `0.18.0`: the theme reveal, the search palette, sidebar option A
with read marks, the phone bars, the content-only page transition and the chapter header. The
release changes no PDF, Word or Markdown builder (see change `0124` for the per-change evidence), so it needs no desktop Word
check. The Owner approved the tag on 2026-12-02 ("Apruebo las tres", `HUB-DEC-051`).

## [0.18.0] - 2026-12-02

Minor release prepared by change `0124`. It carries the reading-site and portal changes merged since
`toolkit-v0.17.1` (`e491dce`): the theme reveal (`0118`, PR 192), the search palette (`0119`, PR 191),
sidebar option A with read marks and the phone bars (`0121`, PR 193), the content-only page
transition (`0120`, PR 194), the chapter header (`0122`, PR 195), the guide sidebar on the portal
help pages (`0123`, PR 196) and the documentation-currency checker (`0116`, PR 189). The template
`1.10.3` release (`0115`, PR 188) and the tag records `0114`/`0117` are outside the toolkit payload.
The changes are HTML, CSS and JavaScript; the record for this release lists which changes measured the
PDF, Word, Markdown and source payloads and which did not. Whether the books take a new edition for
`0.18.0` is an Owner decision pending; `HUB-DEC-047` covered only an invisible fix.

### Added

- The portal guide pages get the same option-A rail as the books: one structure groups the eight
  guides as "Get started", "Publish and contribute" and "Reference", each with a callout mark and a
  page count; the current page is highlighted and its level-2 headings are sub-links with a
  scroll-spy (FAQ topics, not every question). The library home keeps no rail, the guide rail has no
  read marks or progress, and the phone top and Back/Next bars follow the guide order (change `0123`,
  `HUB-DEC-050`).
- Every chapter and appendix on a book reading site opens with a built header: a
  `Chapters / Chapter N of M` or `Appendices / Appendix X` breadcrumb, `n min read` and
  `k sections` chips plus a worked-example count when present, a clickable section track that marks
  the current section while scrolling, and a side rail that reuses the chapter's existing "When to
  Use This Chapter" callout instead of repeating it. Counts come from the build, front matter has no
  header, and the header wraps down to 320 px (change `0122`).
- Search on the reading site and the portal is a command palette: `Ctrl`/`Cmd`+`K` or `/` opens a
  centred overlay over Quarto's own `search.json`, results are grouped by kind with a header and
  count, the matched term is highlighted, each result shows its title, chapter/page context and a
  one-line excerpt, and the footer carries the key hints and total. It works with the keyboard, in
  both themes and at 390 px, where the dialog fills the screen with the input at the top (change
  `0119`).
- Book reading sites get sidebar option A: the book's real parts with a callout-colour mark and a
  count (plain for front matter, `read/total` for chapters, a letter range for appendices),
  monospace chapter numbers, a tinted current page with a 3 px inset accent bar, read rings after
  the reader has scrolled 90% of the page, and a `Progress n / total` line. Read paths stay in the
  reader's `localStorage`, scoped to the book's site path, and the sidebar renders without marks
  when storage is unavailable. At 768 px and below, a slim fixed top bar reuses Quarto's menu,
  search and theme controls, a 2 px progress line follows the scroll, and a fixed bottom bar shows
  Back and `Next: <title>`, hides while scrolling down and returns on scroll up or at the end.
  The portal sidebar and the desktop header are unchanged (change `0121`, `HUB-DEC-050`).
- The hub portal and the book reading sites reveal a theme change in a 450 ms circle growing from
  the theme toggle when View Transitions are available, using one packaged script that wraps
  Quarto's own toggle. Reduced motion and browsers without View Transitions switch instantly, the
  stored preference and icon are unchanged, and the reveal itself is not a page transition
  (change `0118`).

### Changed

- The hub portal and the book reading sites fade and slide only the main content area between
  same-origin pages: 150 ms out and 220 ms in, with the header, sidebar and margin TOC staying
  still. Reduced motion or no cross-document View Transitions keep the plain navigation, and the
  0118 circular theme reveal still works. This restores a content-only page transition under
  `HUB-DEC-050` and also resets the theme transition guard after a failed call, covers the new
  scripts in the wheel and corrects the 0118 evidence (change `0120`).
- The documentation-currency check now also ties `docs/architecture.md`, `docs/design.md`,
  `docs/portal.md`, `docs/setup.md` and the portal guide pages to the toolkit and template versions
  they state, using narrow patterns for the portal's stack rows, "Pinned toolkit" and `toolkit
  <code>` statements and leaving dated history exempt. `AGENTS.md` requires a change that alters
  documented behaviour, a version or a workflow to update the documentation and portal pages in the
  same pull request, and the pull-request checklist and `sdd/README.md` state the same expectation
  (change `0116`, `HUB-DEC-049`).

## [1.10.3] - 2026-12-01

Template release prepared by change `0115`. Template `1.10.3` pins toolkit `0.17.1`: hub commit
`e491dcec26289a3ec4abf3b46a984fa1cfa75b3d`, the merge of PR 186 (change `0113`) and the
`toolkit-v0.17.1` tag the Owner approved. The standard profile stays `1.1.0` and the template files
are otherwise unchanged from `1.10.2`. A book copied from 1.10.3 gets the reading-site table focus
script: wrappers are keyboard stops only while they overflow on a phone, and callout and bare tables
get the same wrapper, label, edge shadow and focus ring. The PDF, Word and Markdown payloads are
unchanged. The tag `template-v1.10.3` was approved by the Owner on 2026-12-01 (`HUB-DEC-048`) and created the
same day: tag object `1ef9808`, mirror commit `89fd6b3`. Existing books keep `HUB-DEC-047` and pick
`0.17.1` up in their next content edition.

## [0.17.1] - 2026-11-30

Toolkit patch release prepared by change `0113`. It carries the changes merged since
`toolkit-v0.17.0`: the phone-table focus script and its wheel packaging (change `0104`, PR 177; the
test-only flake fix in change `0112`, PR 185), the batch catalog update (change `0105`, PR 176), the
portal GitHub icon (change `0106`, PR 180), the portal guide visual system (change `0107`, PR 179),
the "Work with AI agents" and "Under the hood" pages (changes `0108`, PR 182, and `0109`, PR 183), the
home feature band and FAQ groups (change `0111`, PR 181), and the documentation audit (change `0110`,
PR 178). A book that upgrades gets only the reading-site table focus script; the PDF, Word and
Markdown payloads are unchanged. The tag `toolkit-v0.17.1` was approved and pushed at `e491dce` (2026-12-01). `HUB-DEC-047` records that books pick `0.17.1` up in their next content edition.

### Added

- The portal has an "Under the hood" guide page: the audited toolkit, Quarto, Python and browser
  versions (with CI-resolved and platform values labelled) in five stack groups, an eight-station
  journey from the book repository to the portal that is vertical below 1100 px, the four ownership zones, the trust boundaries and links to the
  architecture and contract docs on GitHub. The page has its own description, sitemap entry, navbar
  entry and home guide card; no page overflows at 320, 390, 768 or 1280 px in light or dark
  (change `0109`).
- Portal guide page "Work with AI agents" (`agents.html`): a six-card toolbox with the real
  versions, a four-step change record drawn as a folder that fills up, the
  implementer–reviewer–owner relay and a focusable code-block prompt for a first session. It is
  linked from one of the seven home guide cards with the PR 181 thumbnail, the Guides menu and
  "Create your handbook" (change `0108`).

### Changed

- Table wrappers are a tab stop and a `region` landmark only while they actually overflow on a
  phone: a reading-site script sets `tabindex`/`role` from `scrollWidth > clientWidth` and removes
  them when the wrapper fits or the viewport grows (a `ResizeObserver` plus a resize fallback).
  Callout and bare tables get the same scroll wrapper, classic edge shadow and caption-or-header
  label as captioned float tables, so keyboard access and the hidden-content cue are consistent.
  The float wrappers keep their build-time attributes for readers without JavaScript; the new
  wrappers rely on the script. The script ships in the packaged wheel, and the wheel-install job
  stages every render resource from the installed package. The PDF, Word and Markdown payloads are
  unchanged (change `0104`, issue 169).
- The portal home page presents the four platform facts in one illustrated feature band, with a
  chapter, a check, a shield and an open door, and each guide card carries a small inline drawing of
  the page it opens. The FAQ groups its seven questions under Reading, Writing, Publishing, AI and
  formats, and Licensing, each group with an icon, and every answer is a native
  `<details>`/`<summary>` accordion with no JavaScript. The existing anchors and question search
  entries keep working, and the icons stay at most 18 px at 360 and 390 px in both themes
  (change `0111`).
- The hub portal's collapsed navbar now shows the GitHub icon in the top bar at every width,
  outside the hamburger menu, with a 44 px target and the same Quarto tool the book reading sites
  use. The star item stays in the menu with its count, and desktop keeps the books' single top-bar
  icon beside it (change `0106`).
- The portal's guide pages use six visual components instead of same-looking card grids: a transit
  line for every step sequence, a manuscript-to-editions fan, a "You do" / "The platform does"
  split, an annotated starter-repository tree, three home doors and a four-zone ownership strip.
  The components reflow vertically at 360 and 390 px, keep semantic lists, use the design tokens
  and inline icons in both themes, and preserve the existing facts. Browser tests cover overflow,
  the vertical timeline, role colours, icon sizes and the doors (change `0107`).
- `catalog-update` accepts several `slug=tag` pairs in one run: the `releases` input replaces the
  single `slug` and `tag` inputs, each pair is applied with `update_catalog.py`, the combined
  catalog is verified once and one `catalog/batch-<run-id>` branch lists every pair. This keeps the
  "verify every listed release" guarantee when several books are redeployed at once (issue 175,
  change `0105`).

### Fixed

- The phone table browser test waits for `table-scrollers.js` to finish marking the wrappers, using
  `page.wait_for_function` on the expected `tabindex`/`role` state instead of fixed sleeps. This
  removes the WebKit flake in `PhoneTableBrowserTests` without changing the reading-site behaviour
  (change `0112`, issue 184).
- Audited `README.md` and every document under `docs/` against toolkit `0.17.0`, template `1.10.2`,
  the workflows and the current catalog, and corrected stale claims about the portal engine, Phase 6,
  build dependencies, profile resolution, asset counts and command names. Rewrote
  `docs/architecture.md` with the real repositories, build stack, CI jobs, release and delivery flow
  and trust boundaries (change `0110`).

## [1.10.2] - 2026-11-30

Template release prepared by change `0103`. Template `1.10.2` pins toolkit `0.17.0`: hub commit
`8b946724ebf3b5631f9dfac1cb39bdae80d11e3f`, the merge of PR 171. The standard profile stays `1.1.0`
and the template files are otherwise unchanged. A book copied from 1.10.2 gets the reading-site
tables that keep words whole and fit, scroll and shade on a phone, and the per-page search and
social metadata; the PDF, Word and Markdown payloads are unchanged, as the `0097` and `0099`
reviews measured. The upgrade guide gains the example "toolkit 0.16.2 to 0.17.0". The tag
`template-v1.10.2` was created and published (tag object `09d3a68`, mirror commit `fb232a2`).

## [0.17.0] - 2026-11-30

Toolkit minor release prepared by change `0102`. It carries the changes merged since
`toolkit-v0.16.2`: 44 px star links and the required Quarto-test CI step (change `0093`, PR 159);
the portal guide pages at the library width and 44 px navigation chips (changes `0094`, PR 160, and
`0095`, PR 161); the guide-card text, last-row and scrollbar rules (changes `0096`, PR 162, `0098`,
PR 164, and `0100`, PR 167); reading-site tables that fit, scroll and shade in Chromium, Firefox and
WebKit (change `0097`, PR 163); and per-page search and social metadata for book reading sites and
the portal (changes `0099`, PR 166, and `0101`, PR 170). A book that upgrades gets the new reading
site: tables that keep words whole and scroll with an edge shadow, and a distinct description,
social card, JSON-LD and sitemap `lastmod` on every page. The PDF, Word and Markdown payloads are
unchanged, as the `0097` and `0099` reviews measured. The tag `toolkit-v0.17.0` waits for the
Owner's approval; registering the deployed sites in Google Search Console is an Owner action.

### Added

- Every book reading site generates its own search and social metadata at build time: a distinct
  `description`, `og:description` and `twitter:description` per page (an explicit page
  `description:` wins, otherwise the first prose paragraph, trimmed to 160 characters), a stable
  1200 × 630 per-book social card with image dimensions and alt text, `og:type` `book`/`article`,
  `og:site_name`, `og:locale`, Schema.org `Book`, `Chapter`/`WebPage` and `BreadcrumbList` JSON-LD,
  and a deterministic `<lastmod>` in `sitemap.xml` from each source file's last git commit. The
  visible page body and the PDF, Word and Markdown editions are unchanged (change `0099`).
- The portal publishes search metadata on every page: a distinct description of at most 160
  characters, Open Graph title/description/url/type/site name, a 1200 × 630 `og:image` with alt
  text, `twitter:card=summary_large_image`, Schema.org `WebSite` and `ItemList` JSON-LD on the home
  page and `BreadcrumbList` on the inner pages, a sitemap whose lastmod dates come from each page's
  last commit (the `portal-pages` checkout is no longer shallow) and a `robots.txt` that names the
  sitemap. The image is generated from the packaged tokens and Inter typeface by
  `scripts/generate_portal_og_image.py` (change `0101`).

### Changed

- Reading-site tables keep their words whole on a phone: below 600 px the table text is 13 px
  from a new `table_phone_px` token, cells use tighter padding, and a word breaks only when it
  cannot fit a line (headers never break, and hyphenation is manual). A cell floor of 5.25em holds
  a normal word, and a wide table's first column gets 7em. A captioned table's wrapper scrolls in
  Chromium, Firefox and WebKit and shows a classic edge shadow only on the side with hidden
  content; the wrapper is a named keyboard-reachable region with a focus ring. Desktop and tablet
  widths, PDF and Word are unchanged, and the portal guide pages keep their released table preview
  (change `0097`).
- The Design page's in-page navigation chips are 44 × 44 px touch targets at every width, built
  from the same `action-height` token as the portal action buttons instead of the 24 px card-link
  target, and they wrap without horizontal overflow at 320 and 390 px. The home page and the other
  guide pages are unchanged. The portal width, the FAQ measure, the Design page anchors and the chip
  size are now pinned by browser tests instead of hand measurement (change `0095`).
- The portal guide pages (`how-it-works`, `create`, `publishing`, `contribute`, `faq`) and the
  Design page use the library's full column like the home page: `main` is 1135 px at 1280 and
  1600 px and 947 px at 992 px, level with the library content. Running prose keeps the body
  measure (68ch), while cards, grids, tables, callouts and action rows fill the column; the FAQ
  is a balanced two-column flow from 992 px and keeps one search entry per question, and the
  Design page has a compact in-page navigation. The FAQ and Design pages lose their per-page
  contents sidebar to reach the library width; the guide-only grid rules leave the home page as it
  was (change `0094`).
- The star link in the reading-site and portal navbars is a 44 × 44 px touch target from 992 px
  up, up from 36 px, and the expanded navbar keeps its previous height (portal 56 px, reading site
  58.125 px). Below 992 px the collapsed menu keeps its full-width row at least 44 px high. The
  page never overflows at 320, 390, 992, 1000 or 1280 px (change `0093`, issue 148). Its navbar
  label carries a `star-link` span that the shared CSS sizes.
- The portal reads its star counts with a bounded pool of eight lookups, one request per distinct
  repository, in a deterministic order, and a 5 s per-request timeout instead of 10 s. A failed or
  slow lookup still shows the link without a number (change `0093`, issue 148).

### Fixed

- The portal guide-grid breakpoints leave room for a 15 px classic scrollbar: `columns-three` moves
  from 860 to 880 px and `columns-four` from 1120 to 1140 px, so the narrowest card text stays at
  least 200 px in a real browser window (206 px at 880 and 203.5 px at 1140 with the scrollbar;
  the old boundaries gave 199.33 and 198.5 px). Pipelines take their column count from a
  `pipeline--<arity>` modifier instead of the number of cards, so 3 to 7 steps never leave a single
  card in the last row, and an unlabelled pipeline falls back to one column. The guide-grid browser
  test pins 860/880/1120/1140, reserves the scrollbar width and adds a parametrised 3–7 step
  pipeline case. The home page is unchanged (change `0100`, issue 165).
- The portal guide grids use an explicit column count per grid and breakpoint, so no multi-column
  grid leaves a single card alone in its last row. Four-card grids (the four owner cards, the
  `create` feature cards and the four-step pipelines) go 1 → 2 × 2 → 4, the five-card edition strip
  and pipelines 1 → 3 + 2 from 860 px, and the eight-feature grid 1 → 2 → 4. At 600 and 768 px the
  five-card grids use one full-width column, because two columns would strand the fifth card and
  three columns would leave 134 to 190 px of text. Every guide card keeps at least 200 px of text
  from 320 to 1600 px; the guide-grid browser test now asserts both the text floor and the last-row
  rule at every width. The home page keeps its base layout (change `0098`).
- The portal guide grids keep a readable text column at every width. On a phone they are one
  column with the icon above the title (at 390 px the feature cards had 79 px of text and were
  477 px tall; at 320 px 45 px); from 600 px they auto-fit cards no narrower than 240 px plus their
  padding and borders, so the four-step pipelines no longer keep four columns at 768 px with 116 px
  of text. The home page keeps its base layout. A browser test pins a text column of at least 200 px
  for every guide grid from 320 to 1600 px, and one column, full-width text and a sane card height
  at 320 and 390 px (change `0096`).
- The rollback-only legacy portal no longer overflows at 320 and 390 px: the card link row wraps
  instead of staying on one line (change `0093`, issue 148).

### CI

- The `publication-build` job now runs every Quarto-gated test file, so each file guarded by
  `BUILD_AVAILABLE` or a Quarto check executes there; `checks` and `quickstart` still skip those
  tests by design. It also installs Playwright Chromium for the portal browser tests (change
  `0093`, issue 137).

## [1.10.1] - 2026-11-27

Template release prepared by change `0092`. Template `1.10.1` pins toolkit `0.16.2`: hub commit
`25fb8010970f95e1d00afbff87f5657d1ce102ba`, the merge of PR 153. The standard profile stays `1.1.0` and the
template files are otherwise unchanged. The upgrade guide gains the example "toolkit 0.16.1 to
0.16.2". The tag `template-v1.10.1` waits for the Owner's approval.

## [0.16.2] - 2026-11-27

Toolkit patch release prepared by change `0091`. It carries change `0090` (PR 152): Word no longer
splits a word inside a table cell, which the Owner found in the sample 0.6.0 preview ("Novembe" /
"r 2026"). Table words split by Word go from 10 to 0 in the sample and from 42 to 0 in the Solutions
Architecture Handbook (PDF 569 to 566 pages): before, on the 0.16.1 sample preview (run 45975745994)
and the SA 6.0.0 preview of PR 147; after, on the PR 152 previews (run 46006866263). It also carries
change `0089` (PR 151): the optional catalog link to a release's extras (issue 142). Table column
widths change in the reading site, PDF and Word editions, so the Owner's desktop Word check of the
new DOCX comes before the tag.

### Added

- The catalog and the portal can link a release's optional book-owned extras pair
  (`book-extras.zip` and `EXTRAS-SHA256SUMS.txt`). `latest_release.extras` is optional and
  backward-compatible; `update_catalog` writes it when both assets are uploaded, online
  verification checks the pair, and each portal card shows an `Extras` button and an
  `Extras checksums` link when the field is present (change `0089`, issue 142).

### Fixed

- Word no longer splits a word inside a table cell. `table-layout.lua` floors each column from its
  longest unbreakable piece measured in Inter Bold at 10.5 pt, plus the cell margins, and takes a
  deficit from every column with room above its own floor instead of one donor. The embedded ASCII
  widths come from `Inter-Bold.ttf` through `scripts/table_font_widths.py`, whose `--check`
  mode keeps them in step (change `0090`, the Owner's Word check of the sample 0.6.0 preview).

## [1.10.0] - 2026-11-27

Template release prepared by change `0088`. Template `1.10.0` pins toolkit `0.16.1`: hub commit
`0c89c38c9375d39cc9f2747469f545ee5dd7b561`, the merge of PR 149. The standard profile stays
`1.1.0`. The release workflow reads the repository star count before the build (change `0085`),
the README describes the star link, and `NOTICE.md` names Inter and JetBrains Mono (change `0083`).
The upgrade guide gains the example "toolkit 0.14.2 to 0.16.1". The Owner approved the tag
`template-v1.10.0` on 2026-11-27.

## [0.16.1] - 2026-11-27

Toolkit patch release prepared by change `0087`. It carries change `0085` (PR 146): GitHub star
links with a build-time count, the portal guide pages, button rows that never touch on a phone and
covers that open the reading site; and change `0086` (PR 147): the 0081 follow-ups (issue 138).
The PDF and Word editions of the Solutions Architecture Handbook are content-identical (the preview
`word/document.xml` is byte-identical to `0.16.0`'s; the PDF has the same text, images and 569
pages), so no desktop Word check is needed for this toolkit release. The Owner approved the tag on
2026-11-27.

### Added

- GitHub stars: a "★ Star" link with the star count in the portal header, on each catalog card and
  in each book's reading-site navbar. The count is read at build time (`HANDBOOK_STARS=fetch` in
  `portal-pages`, `HANDBOOK_STAR_COUNTS` from a book's release workflow) and written into the page;
  any failure shows the link without a number. `portal-pages` also rebuilds daily (issue 141,
  change `0085`, `HUB-DEC-046`).
- A book cover in the library opens the book's reading site (change `0085`).

### Changed

- Button rows on every portal page keep a gap at every width and take a full row each on a phone;
  before, "Browse the library" and "Create your handbook" touched on a phone (change `0085`).
- The guide pages (How the platform works, Create your handbook, Publishing and withdrawal,
  Contribute) show the editions, features, ownership and steps as cards with icons, and the home
  page lists what the platform does (change `0085`).
- The PDF body size comes from the `type.body.print_size_pt` token through the generated
  `hb-body-size` constant, and a conformance test checks the Quarto show partial (issue 142).
- The Word and PDF gap rules share tested helpers for the 15% threshold and the 10 pt safety
  margin, and the PDF tall-group guard measures the group's final height (change `0086`, issue
  138). The non-PNG figure difference between Word and the PDF is recorded as a known gap.

### Fixed

- Word figure placement no longer counts a print-scale factor that rounds to 1.0 as a scaled
  figure; the PDF applies the same rounded factor (change `0086`, issue 138).
- `keep_leadins` no longer counts or chains keeps inside a Word callout box, so the
  `docx_float_leadins` report reflects only keeps that survive `release_callout_keeps` (change
  `0086`, issue 138).

## [0.16.0] - 2026-11-26

Toolkit minor release prepared by change `0084`. It carries change `0083` (PR 140): one typeface,
Inter, in every edition and the portal, with the fonts embedded in the Word edition. The Owner
checked the CI-built 6.0.0 DOCX of PR 140 in desktop Word and approved the tag.

### Changed

- Every edition and the portal use Inter for text and headings in place of Source Sans 3 and
  Source Serif 4; JetBrains Mono stays the code font (change `0083`, `HUB-DEC-045`). The Word
  edition now embeds Inter and JetBrains Mono, so desktop Word shows them without an install; the
  DOCX grows by the embedded fonts. The packaged Source Sans 3 and Source Serif 4 files are removed.
  The PDF body text is set at 9.5 pt instead of 10 pt, because Inter runs larger at the same size;
  page counts of the PDF and the DOCX change with the typeface.

## [0.15.0] - 2026-11-26

Toolkit minor release prepared by change `0082`. It carries the changes merged after
`toolkit-v0.14.2`: change `0081` (print figure and callout placement, PRs 133–136) changes how
the Word and PDF editions lay out figures and callouts; changes `0079` and `0080` fix the clean-
clone gate and make `book-html.zip` reproducible. The Owner checked the CI-built 6.0.0 DOCX of PR
136 in desktop Word and approved the tag.

### Changed

- Figures stay right after the text that introduces them in the PDF and Word editions, and print
  at 85% of their stated size (in Word, PNG figures only: an SVG keeps its size there) (change `0081`, from the Owner's checks of the Solutions
  Architecture Handbook 6.0.0 preview). PDF figures no longer float. In both editions a figure
  that nearly fits the gap in front of it is scaled further. Neither step goes below 75% of the
  natural size. `build.tool_versions.docx_figure_placement` records the Word counts and
  `<handbook-figure-fit>` records the PDF decisions. Callout boxes stay whole; a pitfall and its
  decision are separate boxes; in Word no paragraph inside a box, and no spacer or paragraph before
  it, keeps with next, so a pitfall that fits stays on the page before its decision and a box that
  starts a page has no empty line above it. A PDF review checklist whose title names decisions
  keeps the checklist colour. In the HTML light theme a raster figure no longer shows white
  while the scroll reveal fades it in.

### Fixed

- The Markdown leak check also catches the given spelling of a build's repository and output paths
  when they are reached through a symlink, as macOS does with `/var`; `stage_figures` accepts a
  workspace reached through a symlink. The `clean-clone` workflow installs Playwright and Chromium so
  that its no-skip gate passes with the browser tests running (change `0079`, issue 113).
- `book-html.zip` is byte-reproducible for the same commit: the build removes the render-time
  `lastmod` that Quarto writes into `sitemap.xml`, as the portal already did; both now share
  `artifacts.omit_sitemap_times` (change `0080`, issue 98).

## [1.9.2] - 2026-11-20

Template release prepared by change `0078`. Template `1.9.2` pins toolkit `0.14.2` at
`47c37e23819abb801b1c8635401d6b64e7e14fad` (tag `toolkit-v0.14.2`) and
keeps standard profile `1.1.0` and the workflows of `1.9.0`. The coordinator publishes the template
mirror and tag after the merge and the Owner's approval.

### Changed

- `book.yaml` and `requirements.txt` pin toolkit `0.14.2`; the Word edition gains the float and
  section-introduction fixes of change `0076`, and every edition the links of change `0075`.

## [0.14.2] - 2026-11-20

Toolkit patch release prepared by change `0077`. It carries the changes merged after
`toolkit-v0.14.1`: changes `0075` (cross-reference links) and `0076` (Word floats and section
introductions) change the toolkit that books install, from the Owner's review of the Solutions
Architecture Handbook 4.0.0 preview; change `0072` changes the catalog verification and the portal,
which run from the hub. The PDF and HTML builders are unchanged apart from the added links. The Owner
checked the CI-built 4.0.0 DOCX of change `0076` in desktop Word. The tag needs the Owner's approval.

### Added

- Catalog schema `1.2` records each book's `authors` (change `0072`): the catalog lists the author of
  both books, `catalog_verification` compares the field with `publishing/metadata.yaml` in the
  release's `book-source.zip`, and the catalog automation keeps the field and the schema version when
  it moves a book to a newer release. Schema `1.1` catalogs without `authors` stay valid, and the
  listing request asks for the author names.

### Changed

- The portal shows the authors on each card (`By …`) and on the generated cover, adds an Author
  select beside the topic chips, the search and the sort, matches author names in the search, and
  names the publisher in the footer (change `0072`).

### Fixed

- Cross-reference links: a handbook location ("Section 8.4", "Table 8.8") no longer starts a version
  list, so a later location in the same sentence is linked ("…, Section 2.12 sets …"). Software and
  standard version lists ("TLS 1.2 minimum, 1.3 preferred") stay plain (change `0075`).
- Word: captioned tables and figures are no longer wrapped in Quarto's one-cell layout table. Desktop
  Word did not carry a heading's keep-with-next into that wrapper, so a heading or a short
  introduction stayed at the foot of a page while its table or figure moved to the next one. A short
  introduction between two headings now also keeps with the next heading (change `0076`).

## [1.9.1] - 2026-11-19

Template release prepared by change `0074`. Template `1.9.1` pins toolkit `0.14.1` at
`9c4355e5174c41dbbaaae7fe6304c247768b69d2` (tag `toolkit-v0.14.1`) and keeps standard
profile `1.1.0` and the workflows of `1.9.0`. The coordinator publishes the template mirror and tag
after the merge and the Owner's approval.

### Changed

- `book.yaml` and `requirements.txt` pin toolkit `0.14.1`; the reading site gains the figure and
  theme fixes of change `0071`.

## [0.14.1] - 2026-11-19

Toolkit patch release prepared by change `0073`. It carries the fixes merged after `toolkit-v0.14.0`:
changes `0068` and `0071` change the toolkit that books install; changes `0069` and `0070` change the
hub's catalog verification and workflows, which run from the hub and are listed here for
completeness. The PDF and DOCX builders are unchanged. The tag needs the Owner's approval.

### Fixed

- Web reading site: raster figures blend with the light canvas even inside revealed sections, and
  invert to light lines on the dark canvas (change `0071`); the theme toggle no longer changes the
  navbar height because both schemes share one navbar padding, and a scheme-parity test keeps every
  non-colour SCSS variable identical.
- qpdf 11 or later is installed and version-checked in every hub workflow that runs the toolkit tests
  or builds a book (change `0070`). `portal-pages.yml` and `catalog-update.yml` now install
  `poppler-utils qpdf libreoffice-writer`, `ci.yml` installs qpdf for its check jobs and verifies the
  version in `publication-build`, and `clean-clone.yml` installs qpdf and LibreOffice on Linux and
  macOS. A test fails if a workflow that runs `make check`/`make full`, `build-book` or the build
  tests does not install and verify qpdf. The release verifier also retries transient HTTP
  429/5xx responses up to three times (2/4/8 s, or a numeric `Retry-After` up to 30 s) without
  writing partial files.
- Catalog release verification accepts the optional `book-extras.zip` and `EXTRAS-SHA256SUMS.txt`
  pair alongside the seven declared assets (change `0069`). One of the pair alone, or any other
  name, still fails; the verifier checks the sums line, the ZIP checksum and archive integrity, and
  rejects unsafe member paths. Extras are not catalog asset roles.
- Preview builds validate a book-owned Document Control `Version` row against the release version
  they preview (change `0068`): the `-preview` suffix is removed only for that check, so a final
  `3.1.0` book that states `3.1` previews, while release builds stay strict and exact. The suffix is
  defined once in the toolkit and reused by `scripts/edition_preview.py`.

## [1.9.0] - 2026-11-18

Template release prepared by change `0065` and repinned by change `0067`. Template `1.9.0` pins toolkit `0.14.0` at
`9dedd3c70bb7ad345eb2e3dbcb54773de9bc4ea2` (tag `toolkit-v0.14.0`) and keeps standard
profile `1.1.0`. It also carries everything prepared for templates `1.7.0` and `1.8.0`, which are
superseded and never tagged (Owner decision, 2026-11-17): `template-v1.9.0` is the first template tag
after `template-v1.6.0`. The template mirror and tag are published by the coordinator after the merge
and the Owner's approval.

### Changed

- Template `release.yml` and `ci.yml` install qpdf 11 or later, and a release whose manifest shows no
  compacted PDF fails (change `0062`).

## [0.14.0] - 2026-11-18

Toolkit release prepared by change `0064`: changes `0060`, `0061`, `0062` and `0063`, the fixes from
the Owner's review of the toolkit 0.13.0 previews, and change `0066` (repinned by change `0067`),
the fix from the Owner's Word and PDF check of the 0.14.0 previews. It also carries everything prepared for `0.12.0`
and `0.13.0`, which are superseded and never tagged (Owner decision, 2026-11-17): `toolkit-v0.14.0`
is the first toolkit tag after `toolkit-v0.11.0`. The tag needs the Owner's approval and desktop Word
check, because the DOCX gains appendix labels, keep-with-next tables and natural-size figures.

### Added

- Page-sized tables stay with their captions and with the heading or lead-in that precedes them in PDF and Word; raster figures keep their natural physical size and the tall-page cap in every edition, with light-only raster background blending in HTML (change `0061`).
- Lossless PDF compaction with qpdf (change `0062`), on by default: `build-book` runs qpdf 11 or
  later with `--deterministic-id --object-streams=generate --compress-streams=y
  --stream-data=compress --recompress-flate --compression-level=9`, verifies the result with
  `qpdf --check` and an unchanged page count, and keeps it only when it is strictly smaller. A
  release build fails without qpdf; an explicit `--preview` build records `skipped` in the manifest;
  `--no-optimize` turns the compaction off with the PNG and ZIP optimization. The manifest adds
  `build.optimization.pdf` (tool, version, status, and bytes before and after) and hub CI, the
  template CI and the template release workflow install qpdf.

### Fixed

- Print editions no longer show a white box around raster figures (change `0066`). Typst and Word
  embed a staged colour-to-alpha copy of a white-backed PNG, while HTML keeps the original image and
  its light-only CSS blending. Figure ids, widths, captions, anchors and the Markdown edition are
  unchanged; the source PNGs in the book repository are never modified.
- PDF bookmarks keep their section numbers (change `0063`, issue #99). The heading numbering
  function is no longer `context`: Typst cannot resolve a contextual function while it assembles the
  PDF outline, so numbered headings lost their number and kept only the separating space in the
  bookmark. Chapter and section bookmarks now read exactly like the Contents page (`1. Why Handbooks
  Fail`, `3.3 Diagrams, Tables and Explicit Cross-References`); unnumbered front matter, References,
  the Index and the literal appendix entries are unchanged.
- Appendices and Document Control normalization (change `0060`):
  - Appendix headings read the literal "Appendix X — Title" in the body, the PDF Contents and bookmarks, the DOCX heading and cached contents, and the HTML page title and sidebar, for sources that carry the label and for `{.unnumbered}` and numbered ones alike, with no double space after the dash.
  - Appendix sections are staged as literal "A.N Title" headings, so their numbering is the same in HTML, PDF, DOCX and Markdown.
  - The print editions keep one flat chapter list: Quarto's native `book.appendices` no longer opens a standalone page holding only "Appendices".
  - The reading site builds an "Appendices" part that holds only the appendices; References and the analytic Index stay top level after it and the References breadcrumb reads "References". The post-render HTML rewriting is removed.
  - Appendix figure and table labels (`tbl-a-1`, `fig-f-1`) read "Table A.1" and "Figure F.1" in HTML, DOCX and the list pages; section anchors, glossary pointers, cross-reference links and Index locations keep their parity.
  - A book-owned Document Control `| Field | Value |` table is validated against the edition version instead of receiving a duplicate table.


## [1.8.0] - Superseded, never tagged

Superseded by `1.9.0` (Owner decision, 2026-11-17); its changes ship in `template-v1.9.0`.

Template release prepared by change `0059`. Template `1.8.0` pins toolkit `0.13.0` at
`4b9e3114d0a6c638eb7715784e7f0bb622f88322` (`toolkit-v0.13.0` once the Owner approves the tag) and keeps standard
profile `1.1.0`. Its release workflow publishes a book's own `release-assets` as `book-extras.zip`.
The template mirror and tag are published by the coordinator after the merge and the Owner's approval.

### Added

- Book-owned extra release assets (change `0057`, gap G6): template `release.yml` optionally runs `make release-assets RELEASE_ASSETS_DIR="$RUNNER_TEMP/extra-assets"` when defined in the book's `Makefile`, verifies that the working tree remains clean, validates regular file constraints (names matching `^[A-Za-z0-9][A-Za-z0-9._-]*$`, caps of max 100 files, 10 MB per file, 50 MB total, and no collisions with publication payloads), packages them deterministically into `book-extras.zip`, and writes `EXTRAS-SHA256SUMS.txt`. Books without the target publish only the standard seven files.

## [0.13.0] - Superseded, never tagged

Superseded by `0.14.0` (Owner decision, 2026-11-17); its changes ship in `toolkit-v0.14.0`.

Toolkit release prepared by change `0058`: changes `0052`, `0053` and `0055`. The tag
`toolkit-v0.13.0` needs the Owner's approval and desktop Word check, because the DOCX gains links,
the Index and recompressed images.

### Added

- Opt-in `publication.cross_reference_links`: staged, whitelist-only prose navigation with stable section anchors and cross-page HTML links (change `0052`, G8); existing books remain opted out.
- Opt-in glossary definition pointers and a final analytic Index (change `0053`, G9/G4), with declared glossary/vocabulary inputs, cross-edition internal links and protected print rows; prose term auto-linking remains off.
- Lossless artifact size optimization (change `0055`), on by default: staged PNG diagrams are losslessly recompressed (filter 0, zlib level 9) with exact pixel-identity verification before Quarto rendering, and ZIP distributions (Word `.docx` package and HTML site archive `book-html.zip`) are compressed at zlib level 9. The `--no-optimize` build flag opts out of both PNG recompression and ZIP level 9 compression.

## [1.7.0] - Superseded, never tagged

Superseded by `1.9.0` (Owner decision, 2026-11-17); its changes ship in `template-v1.9.0`.

Template release prepared by change `0056`. Template `1.7.0` pins toolkit `0.12.0` at
`0824ddfaebd28f170f157fcb38641c7dc65d6c20` (`toolkit-v0.12.0` once the Owner approves the tag) and
standard profile `1.1.0`. The template mirror and tag are published by the coordinator after the
merge and the Owner's approval. Hub CI's edition preview also builds the Solutions Architecture
Handbook.

### Changed

- Template `release.yml` accepts pre-release versions `X.Y.Z-rc.N` alongside stable `X.Y.Z`, publishing pre-releases with `--prerelease --latest=false` while keeping Pages deployment and site verification active (Gap G1).
- Template `initialize_book.py` writes a clean, tailored book README with book title, summary, contributor pointers, and verification commands (Gap G11).
- Align author guide and template quickstart documentation to specify the exact required branch protection status check `Fast checks` (Gap G10).

## [0.12.0] - Superseded, never tagged

Superseded by `0.14.0` (Owner decision, 2026-11-17); its changes ship in `toolkit-v0.14.0`.

Toolkit release prepared by change `0054`: changes `0050` and `0051`. The tag `toolkit-v0.12.0`
needs the Owner's approval and the Owner's desktop Word check of a DOCX built with it, because the
DOCX table and figure labels change.

### Added

- Standard profile version 1.1.0 (`HUB-DEC-044`, change `0050`):
  - Qualified callout titles (G3): callout titles may include domain qualifiers preceding the title on word boundaries (e.g. `Architecture Review Checklist — Requirements` satisfies `Review Checklist`).
  - Appendix rule (G2): appendices in chapter mode and appendix mode are validated by a dedicated appendix rule (single H1, non-empty body) instead of textbook chapter anatomy.
  - Unit relaxations: permits multiple closing elements of the same kind, block list bodies following a label paragraph, and ignores table cells in the unit scanner.
  - A bold paragraph label inside a heading section of the same name (`**Worked example.**` inside
    `## 17.5 Worked Example`) is section body prose, not a wrong-form heading. This fourth
    relaxation goes beyond the three named in `HUB-DEC-044 (2)` and needs the Owner's
    confirmation before the tag.
- Packaged snapshot `src/handbook_toolkit/profile_data/standard-1.1.0.yaml`; profile 1.0.0 and 0.2.0 remain resolvable.

### Fixed

- Figure and table numbering follows the displayed chapters in every edition (Gap G12, change
  `0051`): numbered chapters use `N.M`, appendices use their letter (`A.1`) in HTML, DOCX, PDF and
  Markdown, tables and figures in unnumbered front matter are numbered `0.N` continuously, and those
  in unnumbered back matter `BM.N`. An author-written caption prefix (`Figure 1.1 — …`) is stripped
  when it matches its position, and a mismatch fails the build. The List of Tables and List of
  Figures carry the same labels. Visible change: the sample's front-matter `Table 1` becomes
  `Table 0.1`.

## [1.6.0] - 2026-11-15

Template release. Template `1.6.0` pins toolkit `0.11.0` at
`d4bef53af4c70f86fecdb13d1924c79353dde32f` (`toolkit-v0.11.0`). It carries the preview-aligned
scale and controls, uniform cream table bodies without stripes in every edition, no page
transition, and the example chapter's neutral Review Checklist role. The release workflow checks
the deployed reading site's assets with `site_check` in a read-only job after Pages deployment.
The template mirror and tag are published by the coordinator after this change is merged.

## [0.11.0] - 2026-11-15

### Changed

- Align the portal and reading site with the Owner's design preview: token-driven Bootstrap scale,
  rounded compact controls, smaller book cards and whole-card home guide links.
- Use uniform surface-filled table bodies and border rules across HTML, PDF and DOCX. Web tables
  and PDF tables have rounded corners; PDF keeps page splitting and Word keeps native square corners.
- Remove cross-document page transitions and render-blocking capture metadata; retain reduced-motion
  guards, reading progress, once-only reveals, card stagger and hover/focus/theme interactions.

### Fixed

- Remove decorative hover arrows from buttons while retaining lift and keyboard focus.
- The template's example Review Checklist now opts into the documented neutral review role in
  HTML and DOCX, matching PDF. This content correction is queued for the later template 1.6.0
  release; the current template version and toolkit pin are unchanged here.

## [1.5.1] - 2026-11-15

Template release. Template `1.5.1` pins toolkit `0.10.3` (`58384af`). The release workflow already
installs LibreOffice and passes `--require-page-numbers` (change `0038`), so the book's indexes open
with cached page numbers; no other template file changes. Toolkit 0.10.2 was tagged but is not
pinned by any template or book, because the reading site it builds loads its stylesheets from a
hidden directory that static hosts do not publish (change `0042`).

## [0.10.4] - 2026-11-15

### Added

- `python3 -m handbook_toolkit.site_check URL`: checks a deployed site from the outside by
  requesting every local stylesheet, script and image its pages load. `portal-pages` runs it after
  each deployment.

### Changed

- The reading site and Quarto portal share token-driven layered page transitions, once-only
  reveals, reading progress and native hover/focus, details and theme micro-interactions, guarded
  by the reduced-motion preference and feature support.

### Fixed

- The online release gate (`catalog_verification`) applied the build invariants of the current
  toolkit to releases built by older versions, so a new Word or site rule rejected an edition that
  was valid when it was published and blocked the portal deployment. `inspect_payload` now takes
  `build_invariants`; the release gate checks integrity, format and local targets only. This
  change is hub-side: books do not need `0.10.4`.

## [0.10.3] - 2026-11-15

### Fixed

- The reading site and the Quarto portal loaded their stylesheets, fonts and favicon from a hidden
  directory, `.handbook-render/`. Static hosts do not publish hidden paths: the deployed Quarto
  portal rendered without styles, and so would any book deployed with `actions/upload-pages-artifact`
  v4 or later, which the book template uses. The directory is now `handbook-render/`, and the HTML
  payload inspection and the portal builder reject any hidden path.

## [0.10.2] - 2026-11-14

The Markdown edition now uses native chapter-aware figure, table and listing labels and cross-
references matching the other editions, including unnumbered front matter and appendices.

Native Word indexes now open with linked, cached page numbers obtained from a private LibreOffice
bookmark probe and verified by a second conversion. No fields are marked dirty and the document
requests no update on open. F9 remains available to repaginate each index in desktop Word, and
"Update entire table" rebuilds each list: the caption markers are not formatted as hidden text,
which made desktop Word skip them.
Captioned data tables use direct cell banding; callout tables stay plain. Releases require the
probe with `build-book --require-page-numbers`; local builds without it warn and record title-only
caches. Decimal page-number restarts are respected; unsupported formats fail a required probe.

Also included since 0.10.1: an opt-in generated Quarto portal (`build-portal --engine quarto`) and
`design-preview`, with shared token-driven code colours. Portal deployment and its page-weight
exception are governed separately by change 0033.

## [1.5.0] - 2026-11-14

Template release. Template `1.5.0` pins toolkit `0.10.1` (`d4480f9`) and adapts the shipped Quarto
configuration to the new reading site: `publishing/_quarto.yml` already selects `dark: cosmo` and has
no legacy navbar Tables entry, so the `0.9.2` to `0.10.0` upgrade note requires no further template
change. Toolkit `0.10.0` was tagged but is not pinned by any template or book, because `0.10.1` fixes
its figure-path defect in the PDF and DOCX editions (change `0037`).

## [0.10.1] - 2026-11-14

### Fixed

- PDF and DOCX builds failed for a figure in any page other than the first when the first page
  lives in a different directory: the image path was rebased for every chapter. The first page's
  images are now rebased when it is staged, and the image part of the Pandoc filter is removed.

## [0.10.0] - 2026-11-14

### Changed

- Generate reading-site theme layers from tokens with one base in light and dark; package layout CSS.
- Render nonempty table, figure and listing indexes as native Quarto pages without HTML repair.
- Separate publication orchestration, staging, identity and edition packaging into focused modules.
- Add a generated web cover, native part navigation, edition footer, favicon and social metadata.
- Add an original SVG example figure and native CSS motion that respects reduced-motion preferences.
- Validate component contrast; darken the light/print warning accent for accessible small titles.

## [1.4.2] - 2026-11-14

Template release. Template `1.4.2` pins toolkit `0.9.2` (`2e29438`) and changes nothing else: the
`0.9.1` to `0.9.2` upgrade note requires no manuscript or configuration edit. The hub
`template-install` job derives the expected version from `template/book/book.yaml`, so the pin is the
only update it needs.

## [0.9.2] - 2026-11-13

### Fixed

- Word callouts use the reference document's real style names, with one definition per style.
- Contents and caption lists are native Word fields with linked cached entries. Until a viewer updates the fields, cached entries contain linked titles only,
  without tabs, empty page references or dangling dot leaders; no page numbers are invented.
- Lists of Tables, Figures and Listings share one registry and appear only for existing entries.
  The PDF now includes a conditional List of Figures.
- Word table banding comes from reference styles, callout tables stay unbanded, font aliases are
  declared, and callout boxes fit the text column.
- The DOCX gate rejects duplicate/undefined styles, invalid authored property containers,
  malformed fields and broken bookmark references. A real figure and LibreOffice conversion
  exercise the build in CI.
- First-page image paths are rebased in a native Pandoc filter when staged as index.qmd.
- The HTML Tables page has one title rule without the extra empty band.

## [0.9.1] - 2026-11-13

### Changed

- Hub and book web now share a 1300 px desktop column, so the library chrome and the three-column book align.
- The List of Tables moved from the top navigation to the book sidebar, directly below Document Control; the generated page reuses the book chrome.
- Callout-contained tables drop the alternating stripe in HTML, PDF and DOCX and inherit the callout tint.
- `Review Checklist` uses a new neutral callout role in HTML, PDF and DOCX; section 2.2 now uses the warning and important roles for its two closing callouts.
- Web code and licence blocks use the `code` token, matching the PDF block colour and spanning the full column.
- DOCX callouts are single-cell tables with an aligned left rule and keep-together rows; titles carry their palette colour directly; tables keep body text left and captions centred.
- The Word List of Tables is a static, clickable index that links to each table bookmark; licence blocks reflow to the full text width.

## [0.9.0] - 2026-11-13

### Changed

- Hub cards and header: full-width intro, single-line edition links and the preview tag style.
- Book web: 1040 px navbar, bold display brand, Pages link for Handbook Hub, dedicated List of Tables page, no colored title band and full-width prose.
- Callouts share one accent/tint palette in web, PDF and DOCX; PDF callouts are atomic and do not split across pages; Word callouts are real shaded boxes with keep-together rules.
- Table rows alternate with a `table_stripe` token in web, PDF and DOCX; outer table borders are removed and captions stay centered below.
- Word pages use the cream canvas, a static List of Tables, `updateFields`, teal first-row headers and a 10.5 pt body.

## [0.8.0] - 2026-11-13

### Changed

- Replaced Liberation Sans/Arial with a real editorial type system: Source Sans 3 for text and
  Source Serif 4 for headings, both self-hosted as renamed OFL subsets for the web and embedded in
  the PDF. The DOCX names the upstream families; the metric-compatible Arial fallback is gone.
- Compacted the portal to the reviewed card and control scale, and rebuilt the book chrome from
  tokens: canvas navbar and sidebar, teal links, near-black headings, title-block band and a soft
  divider.
- Unified table captions and numbering. The build no longer injects bold `Table N.M` paragraphs;
  every table is a Quarto float with a deterministic id, captions sit below the table in italic,
  and the PDF, HTML and DOCX share chapter-based numbers. The PDF gains a List of Tables.
- Replaced the table width floor with a longest-token calculation, so long labels such as
  `Detailed content specification` and `Continuous unversioned edits` no longer overflow or break
  mid-word.
- Rebuilt the DOCX reference: Contents title, page breaks before each top-level section, teal
  first-row table headers with white bold text, body/table/callout text at 10.5 pt, callout title
  and body styles for Note/Tip/Warning/Important, and a List of Tables.

### Fixed

- The book site no longer inherits the grey Bootstrap navbar or the blue default links; it uses the
  same canvas, accent and display face as the library portal.
- The portal uses the tighter preview scale (15 px body, 8 rem cover, compact format buttons) rather
  than the oversized card layout.

## [0.7.0] - 2026-11-12

### Added

- A packaged semantic design-token contract: `design/tokens.json`, its schema, a loader and tests
  that require every colour role to cover light, dark and print, and that recompute each declared
  WCAG contrast pair.
- One brand typeface: Liberation Sans, subsetted and self-hosted as WOFF2 under the CSS name
  `Handbook Sans`, with JetBrains Mono for code. The PDF embeds the family and the DOCX names its
  metric-compatible equivalent, Arial.
- Generated surfaces: portal `:root` variables and fonts, a book `design-tokens.css` with a
  `quarto-dark` scheme, Typst design constants and a DOCX reference document generated from the
  tokens.
- Portal contribution path: a **Source and issues** link derived from the verified release URL,
  accent-insensitive card search and a correct singular result count.
- Template reader path: full-book search, `repo-url`/`repo-actions`, a library link, release
  downloads, a light/dark theme and two plain-language issue forms. Initialize rewrites the
  `OWNER/REPOSITORY` placeholder.
- Library portal: generated book covers, download buttons per edition, text search, static guide
  sections (platform, author path, publishing and withdrawal, contributing, questions and answers)
  and an `llms.txt` index for AI tools.
- Catalog schema `1.1`: optional `latest_release.assets` with a direct download link per artifact
  role. `update_catalog.py` records the links for a newly listed release and online verification
  checks each link against the release manifest. A `1.0` catalog stays valid.
- Catalog update automation: the `catalog-update` workflow validates a published release, updates an
  existing catalog entry, verifies the result and leaves a branch for review. It is manual-dispatch
  only and defaults to a dry run.
- Thin Claude Code and GitHub Copilot adapters, the adapter contract and a drift check that rejects
  missing, drifting or over-long adapters.
- Linux and macOS clean-clone matrix for the hub and the public sample book, with a post-merge run on
  `main` at `ad1f5b8`.
- Operations runbook covering toolkit/profile upgrade, rollback, release withdrawal and incident
  response.

### Fixed

- The Markdown leak guard in `build-book` compares the rendered text with its CommonMark backslash
  escapes removed as well as raw, so it detects a path such as `/tmp/build_dir` even when the gfm
  writer renders it as `/tmp/build\_dir`. This closes the real gap behind the intermittent
  `test_local_path_in_the_markdown_fails_the_build` failure. It ships in this release.

## [0.6.0] - 2026-11-10

### Added

- A fifth payload, `book.md`: one GitHub-flavoured Markdown edition of the whole book in reading
  order, rendered with Quarto `gfm` from the same source commit. It opens with the document-control
  fields (title, version, commit, licenses), keeps headings, tables, callouts and cross-reference
  text, and replaces each figure by its caption because one file cannot carry the images.
- `inspect_payload(..., version=...)` checks the Markdown edition: UTF-8, document-control header,
  version and commit identity, and no raw `<script>` or absolute local path.
- An upgrade note for `0.5.0` to `0.6.0` in `docs/book-upgrade.md`.

### Changed

- Publication manifest schema `1.1` lists five artifacts (`html`, `pdf`, `docx`, `markdown`,
  `source`). Schema `1.0` with four artifacts stays valid, so releases published before `0.6.0` keep
  verifying.
- `write_manifest` writes schema `1.1` and requires the five payloads; `verify_publication` accepts
  both versions and rejects a version whose payload set does not match.
- `catalog_verification` derives the expected release asset count from the manifest instead of a
  fixed six, so a `1.0` release keeps six assets and a `1.1` release has seven.
- The template pins toolkit `0.6.0`; `publication.formats` in `book.yaml` still lists only `html`,
  `pdf` and `docx`, because the Markdown edition is implicit like the source bundle.

### Migration

A book bumps `toolkit` and its `requirements.txt` commit, keeps `publication.formats` unchanged, and
updates any release workflow that uploads a fixed list of six files to upload seven.

## [0.5.0] - 2026-11-08

### Added

- Print-layout stage for Typst builds, the packaged HTML stylesheet and the DOCX reference document.
- Bundled Selawik, JetBrains Mono and Liberation Sans fonts with their license files. See `NOTICE.md`.
- `scripts/generate_reference_docx.py`, which generates the DOCX reference document without any Pandoc template part.

### Changed

- Toolkit `0.5.0` names the rendering changes integrated after `0.4.0`. Hub commits from `988773c` to
  `5f96202` carried those changes while still reporting `0.4.0`, so manifests of sample releases
  `v0.1.1` to `v0.2.0` report `0.4.0` and only their pinned commit identifies the code used.
- The template pins toolkit `0.5.0`.
- Packaged style comments no longer name a vendor.
- The code font is JetBrains Mono instead of Cascadia Code, and styles no longer fall back to fonts from the build environment.

### Fixed

- Typst heading, table-of-contents and print layout, and packaging of the render resources in the wheel.
- The manuscript validator accepts letter-prefixed appendix numbers such as `A.2`.

## [0.4.0] and earlier

### Added

- Hub onboarding guide at `docs/setup.md` and a README quickstart covering reader/contributor/
  maintainer/book-author paths, tested Linux prerequisites, in-repo `.venv` install, no-make checks
  and missing-pip/venv troubleshooting.
- Pinned-toolkit installation instructions and `requirements.txt` for the independent book template,
  with the future Quarto/publication toolchain kept separate from current validators.
- Initial hub scaffold: governance, architecture and contract documents, phased implementation plan,
  proposed standard editorial profile, JSON schemas, book template, empty catalog and lightweight SDD
  records.
- `handbook-toolkit` 0.1.0 with deterministic catalog, profile and book validators and unit tests.
- `handbook-toolkit` 0.2.0 adds `validate-manuscript` for structural section-pilot and chapter
  validation against an explicit profile, without requiring visuals.
- `handbook-toolkit` 0.3.0 adds `build-book`: exact toolkit-pin enforcement, staged source/manuscript
  validation, one Quarto HTML/Typst/DOCX render with `--no-execute`, payload inspection,
  manifest/checksum identity and atomic finalization, without publishing. It also runs the
  reference/label/image gate and stages the packaged Quarto/Typst render resources. `--profile` is
  optional; the exact book pin resolves from the installed packaged profile.
- `handbook-toolkit` 0.4.0 publishes the assembled build, reference and render-resource APIs as the
  supported Phase 2 surface. The generated Typst project sets a white brand primary and explicit
  black link color, which removes the orange-book chapter-title block that overflowed the right page
  edge while keeping links readable.
- Standard profile `1.0.0`: every approved `0.2.0` rule is unchanged and each rule now carries an
  explicit `automated`, `assisted` or `manual` classification. The packaged `0.2.0` snapshot remains
  resolvable.
- Book template `1.0.0`: `publishing/_quarto.yml`, publication metadata, `LICENSE`, `LICENSE-CODE`,
  `NOTICE.md`, and `make check`/`build`/`full` targets against the pinned toolkit. A regression test
  copies the template outside the hub, replaces identifiers, runs the checks and performs a real
  six-file build.
- `docs/book-upgrade.md` records the supported toolkit/profile upgrade procedure, including the
  `0.3.0` to `0.4.0` and profile `0.2.0` to `1.0.0` path.
- Basic CI running the fast and full repository checks.
- CI `wheel-install` job that builds the wheel, verifies the packaged schemas, installs it in an
  isolated environment and validates a book outside the hub checkout.
- Dual licensing (`LICENSE`, `LICENSE-CODE`) and attribution notice.

### Changed

- The default standard profile is now `1.0.0`; the template pins toolkit `0.4.0` and profile `1.0.0`,
  and its requirements file points at the reviewed hub commit.
- Owner approved the Phase 1 foundation, the dual-license defaults, the broad technical/software
  audience and standard profile `0.2.0`, and authorized root integration of the reviewed
  `feat/topic-neutral-profile` branch. Pilot approval and release remain unauthorized. See
  `sdd/changes/0005-owner-approvals/`.
- Standard profile `0.2.0`: the mandatory architecture-specific checklist is now a topic-neutral
  `Review Checklist`; figures and tables are optional when they would not help the reader, and their
  absence is not an exception. The template pins the new profile version. See
  `sdd/changes/0004-topic-neutral-profile/`.

### Fixed

- The toolkit now ships its JSON Schemas as package data and resolves them from the installed package
  by default. An independent book can validate without a hub checkout or a vendored `schemas/`
  directory. `--schemas` remains an explicit override. See
  `sdd/changes/0002-toolkit-packaged-schemas/`.
- Documented CLI examples now put global `--root` and `--schemas` options before the subcommand, and a
  regression test parses every documented example. See
  `sdd/changes/0003-cli-docs-and-wheel-ci/`.

### Notes

- No GitHub repository was created, no site was deployed, no release was published and this change
  did not modify the sample-book or reference-handbook content. The sample repository was scaffolded
  concurrently by its own session.
