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
drawn by DesignForge's poster component (`designforge.poster/1`, `DF-DEC-010`), and the model a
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


