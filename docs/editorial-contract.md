# Editorial contract

The machine-readable contract is [`profiles/standard/profile.yaml`](../profiles/standard/profile.yaml)
and [`profile.schema.json`](../src/handbookforge/schemas/profile.schema.json). This document
explains the intent; the profile is authoritative when the two differ.

The profile is **Approved** (owner decision, 2026-11-06; updated to 1.1.0 under HUB-DEC-044 on
2026-11-16). `1.1.0` is the default for new books. It preserves every approved `1.0.0` and `0.2.0` rule
and adds qualified callout titles (`Architecture Review Checklist — Requirements`), dedicated appendix
validation (single H1, non-empty body, no textbook chapter anatomy required), and unit relaxations
(block list bodies after labels, multiple closing elements of the same kind, and ignoring table cells
in the unit scanner). `1.2.0` (`HF-DEC-015`, 2026-12-21) keeps every `1.1.0` rule and adds the
chapter review: a numbered section between the worked example and Further Reading with the chapter's
key takeaways and three to five review questions, as traditional handbooks close a chapter. `1.2.0`
is the default for new books; `1.1.0`, `1.0.0` and `0.2.0` remain resolvable for books that pin
them. Alternative profiles and explicit, owner-approved exceptions remain allowed.

## Why a profile exists

The reference handbook converged on a repeatable reader experience, but not every chapter needs the
same shape. The platform therefore separates:

- **Required skeleton** — the reader must always know why a chapter matters, how to use it and what
  to remember.
- **Required section closure** — a section ends with a concrete example, a pitfall and a real
  trade-off, so it informs a decision rather than only describing a topic.
- **Profile exceptions** — a book may declare a different profile or a recorded exception, approved
  by the owner. Exceptions are explicit, versioned and reviewed; they are not silent omissions.

## Standard chapter skeleton

In order:

1. `# N. Title` and one or two opening paragraphs.
2. A `When to Use This Chapter` callout.
3. A `Key Takeaway` callout.
4. Numbered sections `N.1 … N.k`.
5. One worked-example section (the in-practice element).
6. The `Review Checklist — <topic>` callout, as the last element of the worked example.
7. `## N.k Chapter Review` (profile `1.2.0`), directly before Further Reading, with two
   subsections in this order:
   - `### N.k.1 Key Takeaways`: a bullet list of 3–8 points the reader should keep, usually one per
     numbered section, each a claim the chapter supports rather than a list of its topics.
   - `### N.k.2 Review Questions`: a numbered list of 3–5 open questions. Each sends the reader back
     to the section that answers it (`(Section N.M)`), asks for a reason or a choice rather than a
     definition to recite, and at least one applies the chapter to the worked example.
8. `## N.k Further Reading` as the last numbered section.

The chapter review restates the chapter; it adds no new material, citation or figure. The opening
`Key Takeaway` callout gives the chapter's one idea before reading; the closing `Key Takeaways` give
the points to keep after it.

Callouts use this shape:

```markdown
::: {.callout-note appearance="simple" icon=false title="When to Use This Chapter"}
- A concrete situation where the chapter changes a decision.
:::
```

## Section and unit shape

A section either has no numbered subsections or at least two. A single subsection is a defect: add a
real second unit or merge it into the section.

Every unit starts with a one- or two-sentence definition and then three labelled paragraphs, in this
order:

```markdown
### N.M.K Title

**Definition.** What the concept is, in one or two sentences.

**Purpose.** The decisions it informs and the outcomes it changes.

**What it includes.** Dimensions, characteristics and key aspects.

**Why it is needed.** The consequence of omitting it and the evidence that shows it is in place.
```

Labels are bold, followed by a period. They are paragraphs, not headings. A unit is normally
150–350 words; reuse and reorganize real material before writing new prose.

A section closes with, in order:

1. `**Example.**` — a short, concrete case.
2. A `Common Pitfall` callout — the mistake, its consequence and how to avoid it.
3. A `Decision & Trade-off` callout — a framing sentence and a numbered
   `| Option | Choose when | Consequences |` table with 2–4 options.

The worked-example section follows its own shape. It begins with `*In practice:*` and may use
numbered steps, a figure or a table.

## Figures

- Use a figure when it explains a structure, flow, lifecycle, decision or relationship that prose
  would make harder to follow. Decorative images and word clouds are not figures.
- A section may have no figure. Do not add one for completeness; absence is not an exception.
- Graphviz is the default source format for diagrams. A rendered figure keeps its source in the book
  repository; `handbookforge diagrams` renders it in the book's house style and `make check`
  verifies the render ([book-diagrams.md](book-diagrams.md)).
- Preserve aspect ratio. Do not upscale a small diagram to fill the text column.
- At least 10 pt effective text in print. The reference handbook's RC5 work showed that nominal font
  size is not enough; validate the rendered and placed size.
- Natural width at most 2000 px at 200 dpi, with short node labels. Wide chains use a different rank
  direction or two rows.
- Every figure has alt text and a stable `Figure N.F — Title` caption.

## Tables

- Use a captioned table when readers must compare rows across the same columns. A section may have
  no table; do not add one for completeness.
- The caption goes below the table as `: Title`. The build numbers it as `Table N.T — Title`.
- Tables use adaptive column widths based on visible content, not a fixed equal split.
- A table is never placed directly after a figure, or vice versa; add explanatory prose between them.
- Tables inside `Decision & Trade-off` are not numbered and do not carry a caption.

## Cross-references and glossary

- Write references explicitly: `Chapter 4`, `4.2`, `Figure 4.1`, `Table 4.2`.
- Automatic glossary-term linking is off by default. A link must be deliberate and resolve to a real
  target; indiscriminate term links make prose noisy and create stale anchors.
- An index or glossary is generated from a curated source, not from automatic term detection.

## Review gates

| Gate | What the owner approves | What the reviewer verifies |
| --- | --- | --- |
| Brief | Audience, scope, outcomes, non-goals and length | Brief is testable and consistent with the profile |
| Outline | Chapter and section structure, optional figures/tables and checklists | Coverage, dependencies and no duplicate ownership |
| Pilot | One written section | Editorial quality, factual accuracy, figure/table readability, profile conformance |
| Expansion | Batches of chapters | Cross-references, consistency, licensing and evidence |
| Publication | Artifact set and release | Exact artifact bytes, manifest, checksums and catalog entry |

No substantive chapter expansion starts before the pilot is approved.

## Exceptions

An exception record states:

- the profile element and version;
- why the default does not fit;
- what replaces it;
- the scope (book, chapter or section);
- the owner approval reference and expiry or review trigger.

Record it under `sdd/changes/<id>/profile-exceptions.md` in the book repository. A book-wide
alternative profile is a new profile version, not an exception list.

Figures and tables are optional under the standard profile. Omitting either because it would not
help the reader is not an exception; an exception is only for a required element.

## Mechanical enforcement

The profile is enforced by the toolkit, and each rule declares its own enforcement classification
(`automated`, `assisted` or `manual`):

- `handbookforge validate-manuscript` applies the chapter, section and unit rules (skeleton,
  closure, labels, callout forms, appendix shape) for a section pilot, chapter or appendix against an
  explicit profile.
- `handbookforge validate-book --full` checks the descriptor and that every manuscript file is
  listed exactly once in the reading order.
- `handbookforge validate-references` checks explicit labels, cross-references and local image
  paths across the reading order.
- `handbookforge build-book` runs those gates on the staged commit before rendering and inspects
  the resulting payloads.

Figure and table rules are only partly automated: a table caption and the required unit labels are
checked, while figure readability, table widths, licensing and exceptions remain `manual` or
`assisted` review. The profile file is authoritative over this document, and the classification is
what the reviewer may claim as automated conformance.
