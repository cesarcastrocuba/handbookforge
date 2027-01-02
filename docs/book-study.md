# Book study data

A book's study products are its flashcards, its quiz, its learning reports (briefing, study guide,
executive summary), its infographics and the interactive pages on its site. All of them are built
from the edition's own words, with no AI (`HF-DEC-010`). `handbookforge study` reads the parts every
standard chapter already has and writes them into one JSON file per edition:

| From | Into `study.json` |
| --- | --- |
| The chapter heading (`# 6. Title {#sec-...}`) and its numbered sections (`## 6.1`, `### 6.1.1`) | `chapters[].number`, `title`, `id`, `sections[]` (`section`, `title`, `id` when the heading has an anchor, `level`, `summary`: the first sentence of the section's first paragraph, word for word) |
| "When to Use This Chapter" | `when_to_use[]`, one string per list item |
| "Key Takeaway" | `key_takeaway` |
| "Common Pitfall" | `pitfalls[]`: `name` (the first sentence), `fix` (the rest), `text`, `where` (the section) |
| "Decision & Trade-off" | `decisions[]`: `question` and `options[]` (`option`, `choose_when`, `consequences`) from its table, `where` |
| A title containing "Review Checklist" (also "Architecture Review Checklist — …") | `review_checklist[]`, from `- [ ]` or `☐` items |
| The glossary table (`\| Term \| Meaning \| Defined in \|`) in the appendices or back matter | `glossary[]` and, per chapter, `terms[]`: the terms defined in that chapter's sections |

Text is kept word for word; only Markdown marks are removed (emphasis, code marks, links keep their
text, citations and footnote marks go). `where.id` is the section's anchor, or the anchor of the
closest anchored section above it, so every entry can link to the book.

```bash
handbookforge study --edition 1.1.0                  # writes build/study.json
handbookforge study --edition 1.1.0 -o study.json    # another path
handbookforge study --check                          # reports what a product would miss, writes nothing
```

`--check` reports a chapter without a "When to Use This Chapter" list, a "Key Takeaway" or a review
checklist, a book without a glossary table, and a glossary row that points to a section that does
not exist. The file is a build output: it is made from an approved commit and is not committed.

The schema is `handbookforge.study/1`:

```json
{
  "schema": "handbookforge.study/1",
  "book": {"id": "security-architecture-handbook", "title": "Security Architecture Handbook",
           "slug": "security-architecture-handbook", "edition": "1.1.0", "repository": "https://github.com/..."},
  "language": "en",
  "chapters": [{"number": 6, "title": "Identity Architecture", "id": "sec-identity-architecture",
                "file": "manuscript/chapters/ch06-identity-architecture.qmd",
                "sections": [], "when_to_use": [], "key_takeaway": "", "pitfalls": [],
                "decisions": [], "review_checklist": [], "terms": [], "cards": [], "questions": []}],
  "glossary": [{"term": "AAL", "meaning": "Authenticator assurance level: ...", "sections": ["6.2.2"]}],
  "seed": 1
}
```

## Cards and questions

Each chapter also carries the flashcards and quiz questions every study product shows, made in one
place (`handbookforge.practice`) so the book site and DocForge's `flashcards` and `quiz` types
agree. Nothing is written by hand or by a model:

- `cards`: `{kind, front, back, where}`. Kinds `terms` (term, meaning), `pitfalls` (name, remedy:
  the callout's last sentence) and `decisions` (question, options and when to choose each).
- `questions`: `{kind, context, question, options, answer, explanation, where}`, kinds taken in
  turn. `context` is the section the question comes from (shown before answering);
  `explanation` is the book's own text shown after (the full meaning, the whole pitfall, or each
  option's consequences, one per line). Wrong options are other terms or remedies of the chapter
  (a term borrows glossary neighbours when the chapter has too few); a decision offers its own
  options.

`where` is `{section, title, id}`: the number and title a reader sees and the anchor that links to
the section. Options are shuffled by a generator fixed by `--seed` (default 1) and the item, so the
same edition and seed always give the same questions.

On the seven books of 2026-12-17, the Security Architecture handbook gives 23 chapters, 119 glossary
terms, 115 pitfalls and 115 decisions with no problem reported; the sample handbook has no glossary
table, which `--check` reports.

## Infographic figures

Each chapter also carries `infographic`: the figures of DiagramForge's `infographic` pack
(`DG-DEC-006`) that show it at a glance, made in one place (`handbookforge.infographic`) so the
book site and DocForge's `infographic` type draw the same ones:

- `steps`: the numbered sections in reading order (up to eight); each step's note is the section's
  `summary`.
- `cycle`: the Key Takeaway split at its semicolons, when it has three to eight clauses.
- `compare`: one per Decision & Trade-off callout with two to four options: "Choose when" and,
  as the note, the consequences.

Items carry `where` instead of a link; each product links them to its own copy of the book
(`with_links`).

## Posters

Each chapter also carries `posters` (`HF-DEC-014`): the chapter on one page, in up to five models
drawn by DesignForge's poster component (`designforge.poster/1`, `DF-DEC-012`), and the model a
product shows by default (`default`, `road` unless the book says otherwise). The book site's study
page and DocForge's `infographic` type read the same posters (`handbookforge.poster`):

- `road` (the default): the numbered sections in reading order (up to eight), each with the first
  sentence of its opening paragraph (a bold lead such as **Context and constraints.** is skipped)
  and the question of the Decision & Trade-off callout inside it.
- `cycle`: the Key Takeaway split at its semicolons (three to eight clauses); when the chapter has
  as many decisions as clauses, each clause carries its section and decision.
- `compare`: the first Decision & Trade-off table with two to four options, each column labelled
  with the table's own headings (Choose when, Consequences, Main drawback...), and the chapter's
  other decisions below with their options.
- `timeline` and `levels`: facts the callouts do not hold as structure (moments, levels). The book
  writes them once in `study.yaml`:

```yaml
posters:
  6:                       # chapter number
    default: road          # the model products show first (optional)
    compare: {decision: "6.2.5"}   # which decision the compare poster shows (optional)
    timeline:
      section: "6.6"       # every fact below is checked against this section and its subsections
      title: Consolidating Three Workforce Directories
      axis: {start: 0, end: 24, step: 3, prefix: M, limit: {at: 24, label: 24-month integration programme}}
      items:
        - {at: 9, tag: By month 9, label: Two-way trusts removed, text: "Both two-way trusts were removed by month 9"}
      figures:
        - {value: "16,500 → 13,900", label: Workforce identities}
      callout: {label: Failure scenario, text: "a leaver test found that ..."}
    levels:
      section: "6.2.2"
      items:               # top level first
        - {short: AAL3, label: Phishing-resistant and hardware-bound, text: "multi-factor authentication with ..."}
```

Every `text` (of an item, a figure or the callout) must appear word for word in the cited section,
and every number in a heading, a tag, a figure or the limit label must appear in it too. Reading
the study data (`handbookforge study`, every web build) refuses a poster that breaks either rule or
DesignForge's poster schema, naming each problem, so a poster quotes the book and invents nothing.
Headings (`label`, `tag`, `short`) may be the author's own short words.

Each section of the study data also carries `text`: its opening paragraphs as the book writes them
(bold and italics kept, links reduced to their text), whole paragraphs up to about 220 words. The
study page's viewers use it for the section preview (`DF-DEC-011`): *Read 6.2.2* and the References
links to the chapter's sections open the section's text beside the cards or the quiz, with the
book's name and edition and an *Open in the book* button.

## Reference cards

A book may carry reference cards (`HF-DEC-017`): a chapter, or the whole book, on one page, drawn by
DiagramForge's `reference-card` and `process` types (`DG-DEC-009`). The book asks for them in
`study.yaml`:

```yaml
cards:
  book: true            # the book card, first on the Reference Cards page
  chapters: all         # or a list such as [1, 2, 3]
  layout: sheet         # optional: each chapter on a full page (below); default `card`
  shapes:               # optional: fix a chapter's shape, table or row icons
    2: {shape: table, table: "Recurring principle conflicts and their guardrails",
        icons: {"Least privilege versus operability": lock}}
```

A chapter card has a header (the chapter title and the first sentence of its Key Takeaway), one
main block, three panels (the opening paragraph, the Chapter Review's Key Takeaways and the "When
to Use This Chapter" items) and the sections as chips. The main block takes one of nine shapes,
chosen by fixed rules from what the chapter holds, in this order of preference (the rarer first):

- `levels`: a captioned table whose first column names numbered levels (`Level 1`, `Tier 2`,
  `L3`...), drawn as a pyramid with the highest level on top;
- `timeline`: a captioned table of three to eight rows whose first column names moments (`Day 1`,
  `Week 2`, `T+30 min`, `Phase 3`, a year...), drawn on a line: the moment, then the next two cells;
- `stats`: a captioned table of two to eight rows named in words in its first column, with a column
  of short figures (a digit, at most 16 characters, not a cross-reference such as `12.2.2` or
  `Chapter 15`): each row a tile with the figure large, its name and the next column as a note; the
  figure column's heading says what the figures are;
- `cycle`: the Key Takeaway, when it splits into three to six sentences and clauses (at `; `),
  numbered round a ring;
- `compare`: the Decision & Trade-off with the most options (two to four), side by side, each field
  labelled with its column in the chapter's table;
- `table`: the captioned table with the most rows that fits a card (two to four columns, three to
  sixteen rows, at most 1,100 characters);
- `steps`: the chapter's sections (three to ten) as a numbered path, each with its first sentence
  (without the unit's **Definition.** label); the chips are left out, since the path shows them;
- `checklist`: the "Review Checklist" callout's three to twelve items (`☐ ...`, `- [ ] ...` or
  `- ...`), each with a box to tick.
- `case`: the worked example's labelled parts (`**Context and constraints.**`,
  `**Alternatives considered.**`, `**Outcome.**`...; numbered steps left out), three to six of
  them, each with its first sentence (and the next one when the first is under 80 characters).

A table takes its `: caption` line as its title, or else the sentence that introduces it ("..., as
the table shows."). A timeline also comes from a list of three to twelve items that each start with
a moment (`- Hour 1: ...`). A Key Takeaway or a Purpose sentence longer than 300 characters gives the
header its first clause; the "What it is" panel carries the opening paragraph's first sentences, up
to 700 characters.

A chapter leaves out the shapes of the three chapters before it (then two, then one) and takes, of
the rest, the one the book has used least so far, the rarer shape first on a tie; so every shape a
book can take turns up, spread out, and the same manuscript always gives the same shapes. A shape fixed in
`study.yaml` wins.

### Full-page chapter sheets

With `layout: sheet` (owner request 2027-01-01) a chapter card fills its printed page in the sober
look of the book's figures (DiagramForge `look: book`, `DG-DEC-015`): a slate header, greys, and
blue only for the one key box. Under the header come, in this order:

- the **Key Takeaway** in the blue box;
- the card's drawing, when the chapter's shape is one the rest of the page does not say (`levels`,
  `timeline`, `stats` or `cycle`), with near-white shapes and a thin grey edge; a caption that
  points at the chapter's table or figure ("as the table shows") is left out, and a cycle, which is
  the Key Takeaway split round a ring, takes the blue box's place;
- **Remember**: the Chapter Review's Key Takeaways, numbered, in two columns;
- **The decisions this chapter helps you take**: each Decision & Trade-off's question with its
  options, beside the section it sits in (a link on the web);
- **Avoid** (each Common Pitfall's name and the last sentence of its fix) and **Before you sign
  off** (the Review Checklist) side by side;
- **In the worked example (N.N)**: two to four measures from the worked example's labelled
  paragraph on costs, measures or results, each a value (`from 38% to 91%`, `64%`, `6 working
  days`) and the words it measures;
- **Standards, other books and cases**: the standards the chapter cites as library spans, the
  worked cases of its sections and the sections of other books it points to, from
  `xrefs.lock.json` (each a link on the web).

Every text but the panels' labels and the lock's titles is quoted from the chapter and checked.
The printed sheet is at most 92 % of the text height, under its heading. When it is taller it is
first printed a little smaller (down to 640/700 of its size); then, one at a time and only when
the cut makes the page shorter, the links keep only the standards, the checklist its first seven
items, the measures three, the pitfalls only their names, the checklist five items, and the
measures and the Remember list go. Whatever room is then left gives back, in part or whole, the
Remember list, the measures, the pitfalls' fixes and the checklist. The web page shows the whole
sheet, light and dark, and Word the printed one as native shapes.

The book card reads the Introduction: the chapter groups of its structure list
(`- **Label (Chapters 1–8):** text`) become phases with their chapters as numbered tiles (each a
link to its page), the first sentence of the Purpose is the subtitle, and the Objectives list and
the "Start with" column of the readers' table are its panels.

Every text is quoted from the manuscript as written and checked against it; the build fails on a
card that does not quote its page. The cards do not interrupt the Introduction or the chapters:
they are gathered on one page of their own, **Reference Cards** (`reference-cards.qmd`, added by
the build), the book card first and then one card per chapter, each under its own heading. In the
PDF and the Word file the page comes before the References, each card on a printed page of its own
at the full text width. On the web it is listed under "Study this book" right after
"Overview" in a book with a learning section, and before the References in one without; the web
page opens with an index that jumps to each card, and every card has a full-screen button. The PDF prints a card's
picture, drawn upright (portrait): the header, the main shape and the panels. The text of the
picture selects, searches and copies in order, and each link of the drawing (a decision's section,
another book) is laid over it as a link of the same place and size. The book's card leaves out the
panels ("What it is", "Key Takeaways", "When to use this chapter"; the Objectives and "Start with"
for the book card), since the chapter and the Introduction already say them; the wide video copy
keeps them.

On the web the card is HTML, not a picture (`handbookforge.cards_html`, owner request
2027-01-02): the same header, blocks, columns and colours as the printed page, in the site's light
and dark schemes, and on a phone the same blocks one under the other. Its text can be selected,
the site search finds it and a screen reader reads it in order; every decision, standard, other
book and section is a link, and a chapter's card ends with links to all its sections. Only the
small drawing (a pyramid, a cycle, figures, a timeline) is inline SVG; on a phone a cycle shows its
circle and then its steps as a numbered list (beside the circle on a wider screen), and a pyramid, figures or a timeline are a list. Each
block has a stable id, the same in every book, on `data-part`: `header`, `main`, `panel-key`,
`panel-takeaways`, `panel-decisions` with `decision-1`, `decision-2`... for each decision,
`panel-pitfalls`, `panel-checklist`, `panel-results`, `panel-links`, `sections` and `footer`.

Word carries the card as text (`handbookforge.cards_docx`): paragraphs and tables laid out like the
printed page (the dark header with its icon, the key box, the labelled blocks, the review points in
two columns, the pitfalls beside the checklist, the worked-example tiles, the standards as tags).
Word sets the text tighter than the drawing, so it keeps more of what the PDF has to cut (the
pitfalls' fixes, the last checklist items, the other books) and still fits one page. Only the small drawing is a drawing of Word
shapes (`diagramforge.card_word`). A decision links to its section and another book to its site.
EPUB carries the picture as a PNG, drawn by Quarto's own Typst. For videos (MediaForge), the site
also carries the wide card with its panels as
`handbook-render/cards/web/<key>-landscape-light.svg` (`<key>` is `book`, `ch1`, `ch2`...), each
part a named group (`id="<key>-header"`, `<key>-main`, `<key>-panel-<kind>`, `<key>-sections`,
`<key>-footer`, with `data-part`) so a video can reveal it part by part; no page links it. With
`layout: sheet` the video copy stays the classic wide card, so the parts the videos name do not
change, and the `video-cards` step of `handbookforge check` reports any part a script in
`video/*/script.md` reveals that its card lacks. The Markdown editions
keep the text as written and carry no cards.

## Study pages and the study index

Each web build reads the study data from the manuscript as written and adds, for every chapter
with cards or questions, a page `study/<chapter>.html` with two DesignForge viewers (`DF-DEC-007`):
the flashcards and the quiz. Every card and question links back to its section, and the chapter's
header gets a "Study this chapter" link to the page. Nothing leaves the reader's browser.

The site also gets `study-index.json` (`handbookforge.study-index/1`): every study product of the
edition with the chapters and section anchors it uses. Products made elsewhere (a DocForge deck,
report or infographic, a mind map) are listed in the book's optional `study.yaml`, appear in the
index and on the study pages under "More to study":

```yaml
products:
  - kind: deck            # cards, quiz, deck, mindmap, report or infographic
    title: Identity architecture briefing deck
    url: https://example.org/decks/identity/
    chapters: [6]
    anchors: [sec-identity-fabric]   # the sections it is built from
    edition: "1.1.0"                 # the edition it was made from
```

`handbookforge study --check` reports a listed product that cites an anchor or a chapter the edition
no longer has, or (with `--edition`) one made from another edition, so a product is redone or
relinked before it drifts from the book.

"More to study", at the end of each study page, gathers everything around the chapter, read from
the rendered chapter and the study data with no AI: the study material listed in `study.yaml`, the
chapter's numbered sections, the other chapters it links to (with how many references), the
sections of other handbooks it cites and the worked cases that develop it ("Developed as a case").
Above it, the study page draws the chapter's mind map with DiagramForge (`diagramforge.mindmap`,
from the chapter's headings, two levels deep): each node links to its section, and pointing at a
node shows its summary (the first sentence of the section, word for word; the Key Takeaway for the
chapter node) in a panel on the right; selecting it again opens the section. Under the summary, a
References block lists the node's anchored subsections and what the book cites inside that section
(other chapters, other handbooks, worked cases), each tagged; the chapter node lists the chapter's
sections. Below the mind map, the chapter's default poster is drawn on the page, and the other
models of the chapter are a tab away (The road, The cycle, The choice, The timeline, The levels);
every stop, option and moment links to its section.
The same groups go into both viewers' manifests (`related`), so the flashcards and the quiz show a
References button (bookmarks icon, key `R`) that opens them in a panel.



## Learning inside the book

A book can bring its study material into the book itself (`HF-DEC-018`, `handbookforge.learning`)
by asking in `study.yaml`:

```yaml
learning:
  practice: true    # a "Practice this chapter" box after each chapter's Review Questions
  page: true        # a "Study this book" page and a "Study" item in the top bar
  paths: true       # a path per reader of the Introduction's table (needs page)
  answers: appendices/appendix-l-answers-to-the-review-questions.qmd   # optional
```

- **Practice this chapter.** The box closes each chapter's Review Questions (standard profile
  `1.2.0`). On the web it shows the chapter's flashcards and quiz (with their counts), mind map and
  guided tour as tiles that open the chapter's study page, with links to the chapter's answers and
  to the book's study page. The PDF, Word and EPUB editions get a box with the same material in
  words, the study page's address and a QR code of it, in the note colour of the book's callouts
  and never split across pages. The Markdown editions keep the text as
  written.
- **Study this book.** A section of the book's sidebar, listed last and opened by "Study" in the
  top bar (after "Downloads"), with up to five pages: *Overview* (`study.html`: where to continue,
  first a chapter with flashcards due today, then the first chapter not yet read, and one card per
  page with the reader's own progress, the first one leading to the *Reference Cards* when the book
has them), *Practice by chapter* (`study-practice.html`: a table of
  every chapter's material and progress, with a link to each chapter's reference card), *Paths by role* (`study-paths.html`), *Final exam*
  (`study-exam.html`) and *Downloads* (`study-downloads.html`: all the flashcards as
  `study/flashcards-anki.txt`, which Anki imports as one deck per chapter, and
  `study/flashcards.csv`, and the answers). A page without material is left out. These pages are
  study, not reading: the sidebar counts them but keeps them out of the reading progress
  (DesignForge `apply_book_site(..., practice=...)`). Each chapter's and each path's study page is
  put inside the same frame after the render, under *Practice by chapter* or *Paths by role*, and
  shows its parts (flashcards, quiz, mind map, guided tour, more) as tabs, listed in the page's
  right column as its *Contents*, like a chapter's (a bar of tabs on narrow screens); each tab has
  its own address (`#quiz`), so a link opens it and the back button returns to it. The way back is
  the sidebar: *More to study* opens with *This chapter*, the chapter in the book and its reference card, then the related
  chapters and the other handbooks' sections, under each handbook's name (the emphasised title
  the text gives before the link, `*Software Architecture Handbook*`). The mind map has a control
  bar like the viewers' (`HF-DEC-020`): previous and next main branch (the others dim), *N of M
  branches explored* (a branch counts once the reader opens it; kept in the browser under
  `handbook-learn:<book>/map:<chapter>`), zoom, fit, drag when zoomed, main branches only, search
  (Enter selects the first match), *Download SVG* and full screen, with keys ←/→, +/−, 0, b, / and
  f. The side panel adds the selected box's subsections and *Practise*: how many of the chapter's
  flashcards and questions cite that section, linked to them. Reading marks stay per page, so the
  map counts branches explored, not sections read.
- **Downloads per chapter.** Each part of a chapter's study page offers its own files on its bar:
  flashcards as an Anki import (`<chapter>-flashcards-anki.txt`) and CSV, the quiz as CSV
  (`chapter, kind, question, options, answer, section, explanation`), the guided tour as Markdown
  in the book's words, and the mind map as SVG. *Downloads* keeps the whole book's flashcards.
- **Paths by role.** Each row of the Introduction's table `| Profile | What they use the handbook
  for | Start with |` becomes a path, read from the "Start with" cell as written: chapters
  (`2, 4, 8`, `Chapters 1–6, then 16`), sections (`1.3`), appendices (`Appendix D`,
  `Appendices D and G`) and front-matter pages by their title (`The Solutions Architect Role`).
  A part (`Part II`, `Part III and Part IV`) becomes its chapters, read from the Introduction's
  outline (`- **Part II (Chapters 6–10)** ...`). Words that name no step (`then the relevant domain
  chapter`) stay on the path's page as a note, and a row with no chapter or section gets no path. Each path has a page
  `study/path-<profile>.html` with its steps (and each chapter's reading time), its flashcards and
  a quiz that draws twenty of its questions at random each time the page opens.
- **Guided tour.** On each chapter's study page the posters give way to a guided tour (a
  DesignForge viewer in mode `tour`): one step per main section, in order, with the section's
  opening paragraphs (or, when it opens straight into subsections, the first one's definition),
  each subsection with its definition and the section's decision with its options, then the
  chapter's key takeaway. Every word comes from the book. The reference card condenses the chapter
  on one page; the tour walks it.
- **Progress.** In a book with a `learning` block, the flashcards and quiz of each chapter and
  path keep the reader's progress in the browser (DesignForge `DF-DEC-015`): the cards marked
  learned and each answer, under `<book id>/ch<NN>/cards|quiz` and `<book id>/path-<slug>/...`.
  A reload keeps them, *Reset progress* and *Start again* forget them, and the study page's
  chapter table shows each chapter's progress. It also marks as *Read* the chapters the book's
  pages have recorded as read (the reading marks of DesignForge `reading-nav.js`, key
  `handbook-read:` and the site's root), and each path page ticks the steps already read. Those
  marks are only read here; resetting study progress leaves them alone. Nothing leaves the browser.
- **Final exam.** The *Final exam* page (`study-exam.html`) holds a quiz drawing forty
  of the book's questions (every chapter's) at random each time the page opens. When every
  question is answered, the page keeps the last and the best score in the browser (key
  `handbook-learn:<book id>/exam/result`) and shows *Passed* from 70 % (`PASS_MARK`). The path
  quizzes keep their result the same way (`<book id>/path-<slug>/result`); a review of the missed
  questions (DesignForge `DF-DEC-016`) does not count as an attempt. The page's right column keeps
  *Your exam*: the current question, the score so far, the pass mark and the last result. Each
  question's section is shown only once it is answered, so it is a pointer for review, not a hint.
- **Certificate.** Each path page closes with a certificate section listing two conditions: every
  step of the path read in the book (the reading marks above) and the path quiz at 70 % or more.
  When both hold, the reader types a name and prints the certificate, or saves it as a PDF from
  the browser's print dialog; the page prints only the certificate (book, path, name, quiz score,
  date). The name stays in the browser. The certificate says it is a record of self-study, not an
  accreditation.
- **Spaced repetition.** The flashcards follow DesignForge `DF-DEC-016`: a card marked known comes
  back after 1, 3, 7, 16 and 35 days, a card marked again comes back the same day, and the cards
  due today come first.
- **Answers.** The answers appendix is the one part the book writes. It opens with
  `# Appendix <letter> — ...` and has one section per chapter whose heading names it
  (`## L.1 Chapter 1. Architecture Requirements`), holding a numbered list with one short answer
  per review question, in order. The build fails when a chapter's answers do not match its review
  questions one for one; each chapter's box links to its section of the appendix, and the PDF and
  Word boxes name the appendix.
