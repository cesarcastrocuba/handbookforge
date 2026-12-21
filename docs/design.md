# Design contract

The visual language of the platform is data, not taste applied per pull request. One packaged token
document defines the colour roles, type roles, spacing and contrast floors that the portal, the book
HTML, the Typst/PDF edition and the DOCX edition must share.

**Status:** Implemented and current for toolkit `0.43.0` (`HF-DEC-001`, `HF-DEC-002`; the guides and this contract's page moved to the HandbookForge site), template `1.29.0` (standard profile `1.2.0`; `1.28.0` and `1.27.0` tagged as `template-v1.28.0` and `template-v1.27.0`) and catalog schema `1.3`.
The portal, the book stylesheet, the Typst theme and the DOCX reference document take their values
from this contract; the template exposes search, repository actions and a light/dark book theme. The
sections below keep the version history from `0.9` onward; the deployed surface is the Quarto portal
accepted in `HUB-DEC-041`. Browser-only rules added later (star links, guide grids, phone tables,
per-page metadata) are recorded in the change records named in `CHANGELOG.md`. Change `0107`
replaced the guide grids with the transit line, edition fan, automation split, annotated starter
tree, home doors and ownership strip; those components reuse this contract's colour tokens and
`PORTAL_METRICS` geometry. Change `0136` replaced the home doors with a hero beside the catalog
covers and a strip of three paths, and the guide cards dropped their illustrated thumbnails.

**Date:** 2026-12-01

## Source of truth

| Path | Purpose | License |
| --- | --- | --- |
| DesignForge `src/designforge/themes/handbook/tokens.json` | Semantic values for every surface (the `handbook` theme) | MIT |
| DesignForge `src/designforge/schemas/design-tokens.schema.json` | Shape contract for the token document | MIT |
| DesignForge `src/designforge/design.py` | Loader, role checks and the generated stylesheets, Typst and DOCX values (contrast maths from CoreForge) | MIT |
| DesignForge `src/designforge/assets/` | Fonts, book and portal stylesheets, scripts, favicon, DOCX reference, Typst theme | MIT; fonts SIL OFL 1.1 |
| DesignForge `tests/test_design.py` | Completeness, contrast and packaging tests | MIT |
| `src/handbookforge/design.py` | Re-exports DesignForge's `design` for HandbookForge callers; the template artwork | MIT, as toolkit code |
| `tests/test_design_conformance.py`, `tests/test_design_source.py` | Conformance of every generated surface with the tokens; no copy of the look left here | MIT, as toolkit code |
| `docs/design.md` | This contract and its rationale | CC BY-SA 4.0 |

The look moved to [DesignForge](https://github.com/cesarcastrocuba/designforge) with its history
(`CF-DEC-005`); HandbookForge installs a released DesignForge and keeps no copy. A book receives
the look with its pinned toolkit and never imports a checkout or copies a shared stylesheet.

## Principles

- Reading comes before decoration. Long-form text targets a 60 to 75 character measure, generous
  line height and an unambiguous heading hierarchy.
- One action leads. The portal offers one primary path per audience, and every book page offers
  reading, search, source and correction actions.
- A role keeps its meaning on every surface. Accent marks interaction, heading marks structure,
  canvas marks the platform.
- No borrowed identity. Values are original; no external theme catalogue, brand stylesheet or
  hosted design asset enters the product.
- Native capabilities first. Web uses the packaged WOFF2 subsets and the book's pinned Quarto
  features; print embeds the same approved OFL families.
- No action depends on hover. Keyboard and touch paths are the primary paths.

## Colour roles

All values are uppercase six-digit hex and every role declares a value for the three surface
families: light web, dark web and print.

| Role | Light web | Dark web | Print | Meaning |
| --- | --- | --- | --- | --- |
| `canvas` | `#F6F1E7` | `#141A1B` | `#F6F1E7` | Page background |
| `surface` | `#FFFDF8` | `#1C2526` | `#FFFDF8` | Cards and raised areas |
| `text` | `#1D2A2C` | `#EBE6DA` | `#1D2A2C` | Body copy |
| `muted` | `#55666A` | `#A3B0B0` | `#55666A` | Secondary copy, captions and metadata |
| `heading` | `#1D2A2C` | `#EBE6DA` | `#1D2A2C` | Headings and structural emphasis |
| `accent` | `#0B5D5F` | `#6FCFC6` | `#0B5D5F` | Links, active controls and outlines |
| `accent_solid` | `#0B5D5F` | `#157875` | `#0B5D5F` | Filled surfaces: buttons, covers, table headers |
| `on_solid` | `#FFFFFF` | `#FFFFFF` | `#FFFFFF` | Text on a filled accent surface |
| `border` | `#DDD3C0` | `#33403F` | `#DDD3C0` | Rules, dividers and table borders |
| `code` | `#F1F3F5` | `#1B2426` | `#F1F3F5` | Code and licence blocks |

Headings use the same near-black as body text on light and print; hierarchy comes from size, weight
and spacing rather than from a third hue. The dark scheme keeps the same relationship with a light
ink. This preserves the editorial character of the current portal and print editions instead of
introducing a separate heading colour.

| `callout` | Accent | Tint |
| --- | --- | --- |
| Note | `#0065B3` | `#EFF6FC` |
| Tip | `#107C10` | `#F1FAF1` |
| Warning | `#CE3901` | `#FDF3F0` |
| Important | `#5C2D91` | `#F5F0FA` |
| Review | `#55666A` | `#F2F1ED` |

The `review` role is opt-in: a callout carries the `review` class (for example
`::: {.callout-note .review title="Review Checklist"}`) and all three renderers use the neutral
accent and tint instead of the note blue. Tables inside callouts use the same surface-filled body rows and border rules as other tables.

Web, PDF and DOCX use the same callout accent/tint values. The PDF and DOCX page canvas is
`#F6F1E7`, the same paper tone as the reading site.

## Contrast policy

Every foreground/background pair used for text is declared in the token document with the schemes
it serves and a minimum ratio. The loader rejects a declaration below the WCAG 2.2 AA floor of
4.5:1 for normal text, and the test suite recomputes each ratio from the token values.

| Pair | Schemes | Measured |
| --- | --- | --- |
| `text` on `canvas` | light, dark, print | 13.14:1, 14.13:1, 14.79:1 |
| `text` on `surface` | light, dark | 14.55:1, 12.57:1 |
| `muted` on `canvas` | light, dark, print | 5.34:1, 7.87:1, 6.01:1 |
| `muted` on `surface` | light, dark | 5.91:1, 7.00:1 |
| `heading` on `canvas` | light, dark, print | 13.14:1, 14.13:1, 14.79:1 |
| `accent` on `canvas` | light, dark, print | 6.80:1, 9.57:1, 7.65:1 |
| `on_solid` on `accent_solid` | light, dark, print | 7.65:1, 5.28:1, 7.65:1 |

These figures cover declared token pairs only. They do not certify a rendered page, which still needs
a human review of real components, disabled states, focus rings, images and overlays.

Two accent roles are deliberate. `accent` is the link and outline colour, so it stays legible on
both canvases. `accent_solid` is the fill of buttons, covers and table headers and always pairs with
`on_solid`. In dark mode the solid stays deep enough for a white label (5.28:1) and still separates
from the canvas (3.33:1); using the light link accent as a fill would have forced a dark label and
lost that separation.

## Usability floor (change 0136)

Token ratios do not certify a rendered page, so the CI design audit (`scripts/visual_audit.py
capture --strict`) also measures the built sample site and the portal in both themes, at desktop
and phone width. It fails on:

- **H1, text contrast.** Visible text below 4.5:1, or below 3:1 for large text. The check uses the
  real opacity stack and background, so Quarto's own dimming counts too: 75 % on simple callout
  headers and 80 % on title-block labels both broke the token ratios and are reset to full
  strength.
- **H2, small text.** Text below 12 px.
- **H3, pointer targets.** Targets below 24 × 24 px (WCAG 2.2 SC 2.5.8). Links inside a sentence
  are exempt, as the criterion allows.
- **H4, missing alternatives.** A figure image without `alt`. The build gives such an image its
  caption, without the "Figure n:" label, as an honest fallback; the book still owes a written
  alternative.
- **H5, phone menu.** Opening the menu must move focus into it, Escape must close it and return
  focus to the menu button.
- **H6, anchors.** An anchor jump on a phone must land below the fixed top bar.

Each rule has a usability reason, and cosmetic changes do not override it:

- **Scrollbars.** The page keeps the browser's own scrollbar, the reader's main position cue. Only
  the side panels and the search results get a thin bar. Its thumb is the muted colour, over 3:1
  against the canvas, and its gutter is reserved so the content does not shift.
- **Search.** The palette matches at the start of a word. "adr" finds "ADR" and "ADRs" but not
  "headroom".
- **Offline.** A downloaded HTML edition works from disk. The build writes `search-index.js` next
  to `search.json`, and `quarto-offline.js` beside Quarto's module runtime. A one-line loader runs
  that classic bundle only for `file:` pages, so search, the table of contents and tabs work
  without a server.
- **Printing.** A browser print of a web page prints the reading column only.

## Type and layout roles

| Role | Web family | Print family | Web size | Print size | Line height | Measure |
| --- | --- | --- | --- | --- | --- | --- |
| `body` | Inter | Inter | 15 px | 9.5 pt | 1.55 | 68 characters |
| `display` | Inter | Inter | 34 px | 21 pt | 1.15 | none |
| `code` | Handbook Mono (JetBrains Mono) | JetBrains Mono | 13 px | 9 pt | 1.5 | none |

Spacing uses a 4 px unit with 56 px section rhythm. Controls use a 6 px radius and cards 8 px.

The brand typeface is **Inter** (4.1, SIL OFL 1.1) for text and headings in every medium, and
**JetBrains Mono** for code (`HUB-DEC-045`). The PDF sets body text at 9.5 pt, since Inter runs
larger than Source Sans at the same size; the Word body size is unchanged. The portal and the book
self-host subsetted WOFF2 files: Inter keeps its family name, the JetBrains Mono subset is named
`Handbook Mono`. The PDF embeds subsets of the upstream static TTFs. The DOCX names Inter and
JetBrains Mono and embeds the upstream TTFs unmodified as obfuscated font parts, so Word shows the
typeface without an install. Neither family declares a Reserved Font Name and both allow
installable embedding. The files ship in the toolkit and are listed in `NOTICE.md`; no font is
fetched from a third-party host. The web subsets keep the OFL text and URL in their name table and
are published together with their `OFL.txt` files.

The web uses three Inter weights: 400 for text, 600 (SemiBold, added by change `0129`) for
headings, labels and controls, and 700 for emphasis and the brand. A heading that asks for 600 used
to get the synthetic or nearest face, because only 400 and 700 were packaged. The SemiBold file is
the static `extras/ttf/Inter-SemiBold.ttf` of the same Inter 4.1 release, under the licence that
change `0083` reviewed. The PDF and the DOCX keep their four Inter faces.

## Shared scale (change 0129)

Every reading-site and portal page gets one scale as custom properties on `:root`. They are
generated from `SCALE` in `design.py` and prepended to `reading.css` and `handbook.css`. New rules
use the scale, not a new metric:

| Group | Properties |
| --- | --- |
| Space | `--space-1` .25rem, `--space-2` .5rem, `--space-3` .75rem, `--space-4` 1rem, `--space-5` 1.25rem, `--space-6` 1.5rem, `--space-8` 2rem, `--space-10` 2.5rem |
| Text | `--text-xs` .75rem, `--text-sm` .8125rem, `--text-base` .9375rem (the 15 px body), `--text-md` 1rem, `--text-lg` 1.125rem, `--text-xl` 1.375rem |
| Weight | `--weight-regular` 400, `--weight-medium` 600, `--weight-bold` 700 |
| Layer | `--z-raised` 1, `--z-drawer-backdrop` 1050, `--z-drawer` 1055, `--z-bar` 1100, `--z-progress` 2000, `--z-dialog` 3000 |

Rules for the shared chrome (header, phone bars, sidebar, search palette, chapter header). They are
the target: a component follows them when it moves onto the scale, and the component sections below
describe the released state until then:

- **Type.** Interface text is Inter. The monospace face is for code only, never for counters,
  section numbers, keyboard hints or labels; numbers that line up use
  `font-variant-numeric: tabular-nums`.
- **Labels.** A small uppercase label is a `<p>` or `<span>`, never a heading. A heading element
  inside the content takes the content's heading size, so a label element that is a heading grows
  with it (finding C1).
- **Layers.** `z-index` takes a `--z-*` property, never a number.
- **Weight.** Use one of the three weights above.

The layout stylesheet still uses the role names of `BOOK_METRICS`, such as `gap-md`, `text-small`
and `bp-phone`. Change `0129` renamed the numbered `book-metric-N` placeholders to these names
without changing any value. A component moves onto the scale when it is redesigned.

The web designs target a 60 to 75 character measure. Quarto renders the book content column and the
tools page applies `--measure`; the portal guide and design pages use the library's full column and
apply the same `--measure` to running prose, while cards, grids, tables and action rows fill it.

## Surface mapping

| Surface | How it consumes the contract |
| --- | --- |
| Portal | Generated `:root` variables in the deployed Quarto website pages (and the legacy single-page generator) plus the eight same-origin WOFF2 files |
| Book HTML | Generated `design-tokens.css` loaded before the layout stylesheet; dark values on `body.quarto-dark` and on the OS media query |
| PDF | Generated `design-tokens.typ` constants read by the Typst theme and print layout |
| DOCX | DesignForge's `designforge.reference_docx` reads the tokens at generation time; Inter for body text and headings and JetBrains Mono for code |

The Typst theme, the print layout and the DOCX reference no longer carry private palette constants.
The callout accent and tint values are defined in the token document under `callout`, with a light,
dark and print entry for each role, so they are part of the contract like every other colour role.
Web, PDF and DOCX read them from there; they are not a separate component palette.

## Word layout and indexes

The Word post-processor is isolated from publication orchestration. It works on parsed OOXML.
The reference generator and Pandoc callout filter obtain human-readable style names from
design.docx_callout_styles(), so titles inherit their bold face and token color from one style
definition. Callout boxes use a single non-splitting row within the text column.

Table bodies use direct tcPr/shd surface shading and a bottom cell border from the border token.
Header fill stays direct teal. Word has no rounded table corners; web tables use the card radius.
PDF tables use a rounded, clipped, breakable block; a 100-row probe retained all rows across eight pages. The reference document
has no band1Horz/band2Horz conditional formatting. The toolkit writes no row-level shading. Print colors in toolkit Python
come from design.docx_values(); the conformance gate scans every toolkit module.

Contents and caption lists are complex fields with cached hyperlinks. One registry covers tables,
figures and listings. A TC field at the start of each caption, never formatted as hidden text, selects entries with
portable field identifiers;
the list uses TOC with its field-identifier switch, not a localized style-list separator.
A private LibreOffice probe maps authored paragraph bookmarks to PDF destinations, caches numeric
PAGEREF results and verifies their pages by another conversion. There are no dirty flags or
update-on-open requests. Optional builds without a working probe contain linked titles only, no
tabs or PAGEREF fields. F9 repaginates each index in Word. Cached numbers reflect LibreOffice,
not a claim of identical Word pagination. Empty lists are omitted.

Word font declarations include single-name alternate-font chains: Inter → Segoe UI → Calibri →
Arial, and JetBrains Mono → Consolas → Courier New. An altName represents one alternate name, not a
CSS fallback list. The DOCX embeds Inter Regular, Bold, Italic and Bold Italic and JetBrains Mono
Regular, Bold and Italic as obfuscated TrueType parts (ISO/IEC 29500-1, 17.8.1), with a font key
derived from each file's hash so the same build gives the same bytes; the chains apply only when a
viewer ignores embedded fonts.

## Search palette (change 0119)

The reading site and the portal share one command palette built over Quarto's own `search.json`; no
second index or search engine is shipped. `Ctrl+K` / `Cmd+K` and `/` open a centred overlay, the
input keeps focus, and `↑`/`↓`, `Home`/`End`, `Enter`, `Esc` and `Tab` operate it. Results are grouped
by the kinds the index carries: chapters/appendices and sections for a book, pages and sections for
the portal. Figures, tables and glossary entries are not separate records in Quarto 1.11.9's search
index, so they are not a group.

The palette uses only the contract's tokens: `surface` and `canvas` for the dialog and backdrop,
`heading` and `muted` for text, the note tint with the accent rule for the active result, and the
warning tint for the matched term. The dialog is 46 rem wide and 70 vh tall on a desktop; below
600 px it fills the viewport with the input at the top and the results scrolling inside. Every
result shows its title, its chapter/page context and a one-line excerpt, and the footer carries the
key hints and the total. Since change `0136` the input and the result titles use the body size, the
magnifier is the same line icon as the navbar and the phone bar, and the focus ring is drawn once.
Since change `0132` the palette follows the chrome rules of the shared
scale: result titles are Inter at the `--text-md` size and medium weight, the matched term is
tinted without padding so the word keeps its spacing, and the close key, the group counts and the
footer use the sans face with tabular figures instead of the monospace face. The browser test runs in Chromium, Firefox and WebKit and asserts the
text/background contrast in both themes.

## Chapter header (change 0122)

Every rendered chapter and appendix on a book reading site opens with a built header above its
title. The build computes the numbers from the rendered page: body words divided by 230 words a
minute, rounded with a floor of one minute, the count of level-2 sections, and the count of level-2
headings whose title names a worked example. Reading time is measured on the rendered text rather
than the manuscript source, so headings, captions and code tokens count and no medium is weighted
differently; sample chapter 3 gives 22 minutes where its raw source would give 23. The values are
static text, so no count changes when scripts are blocked, and the reading order's `front` group,
the book's Front matter part, never gets a header or a chapter number.

A chapter shows `Chapters / Chapter N of M`; an appendix shows `Appendices / Appendix X`, with the
letter taken from its position. Since change `0131` the header is one column: the breadcrumb, the
title and one grey metadata line (`n min read`, `k sections` and, only when at least one exists, the
worked-example count), each item with a small icon in the accent colour and no box. Below it one card
holds the section list on the left and the rail on the right, sharing the width evenly with the rail
never narrower than 250 px (change `0136`); at 860 px and below the rail moves under the list.
Hovering a section underlines its title and rings its number, never the whole row. The list is vertical at every width, as on a phone in 0122: every level-2 section
with its number and full title, each item a real in-page link with focusable order following the
sections, so no label is cut and nothing scrolls sideways. Step numbers and the position label use the
sans face with tabular figures. A packaged script marks the section passing a quarter of the viewport as current, gives that
link `aria-current="step"`, marks the sections above it as done and updates the position label;
without the script every link still navigates.

The rail reuses the chapter's existing "When to Use This Chapter" callout: the build moves its list
items into the rail and removes the callout, so the text appears once and nothing is invented. A
chapter without that callout gets no rail. Each item is a box element and a text element, and only
the box is styled, so the search highlight's marks and runs inside the text keep it one line of
prose (change `0145`). The rail title is a label (`p`), not a heading, so the
page's heading rules cannot enlarge it and it stays out of the outline; the rail is a named
`complementary` region.

The header uses only contract tokens: `muted` and `text` for the breadcrumb, metadata and list,
`accent` for the metadata icons, `accent` and `accent-solid`/`on-solid` for the current step and the
tip accent for completed steps, over `canvas`, `surface` and `border`. The rail column is at most
250 px. No animation is added, so reduced motion needs no special case, and at 320 px the
breadcrumb, metadata, list and rail wrap without horizontal scrolling.

## Changing the contract

- A new or changed colour role requires an entry for all three schemes, a declared contrast pair
  where the role carries text, and an approved owner decision for a new visual direction.
- A new or changed type role requires both a web and a print value; a font addition requires a prior
  rights review and a `NOTICE.md` entry.
- Renderers may not introduce a raw colour or size that is absent from the tokens. The conformance
  tests in `tests/test_design_conformance.py` enforce that rule on every generated surface.
- Existing books keep their pinned toolkit until they upgrade through the documented path. A design
  change is not retroactive.
- Values that serve only one medium, such as a print rule colour, stay in the token document as an
  explicit per-scheme value rather than as a hidden constant in a renderer.

## Book navigation and phone bars

The book reading site keeps the book's own `_quarto.yml` structure; the sidebar does not invent
parts or editorial groups. The build writes the chrome into the HTML (DesignForge's `designforge.sitechrome`,
`DF-DEC-002`, change `0130`): it enhances Quarto's native sidebar on book pages, writes the guide rail on the portal's help
pages and writes both phone bars into every page. CSS alone decides which chrome a width shows, so a
page is never seen first as Quarto left it and then rebuilt, with or without JavaScript.
`reading-nav.js` keeps only state: the read marks and counts, the guide drawer, the scroll-hidden
bottom bar, the progress line and the section spy.

- the first sidebar entry, which repeats the book title already linked from the navbar and the phone
  title, is dropped;

- every top-level section gets a small mark from the callout palette, in token order, and a count on
  the right, right-aligned in one column: a plain page count for front matter, `read/total` for
  chapters, and a letter range for appendices;
- chapter and appendix numbers use the sans face with tabular figures, the current page gets a
  tint, accent text, a 3 px inset accent bar and `aria-current="page"`, and a read page shows a
  small green check on the right; unread pages keep that slot empty, so no row of grey rings
  competes with the titles (change `0136`);
- a page is read when the reader has scrolled 90% of its scrollable range. The set of read page paths is stored in
  `localStorage` under one key per site (the site root that Quarto's `quarto:offset` names, so a page
  in a subfolder shares it; change `0150`), every access is guarded, and nothing is
  sent anywhere; without storage the sidebar renders without marks;
- a `Progress n / total` line with a thin green bar closes the sidebar. Counts and marks carry
  visually hidden text, and Quarto's collapse buttons keep their keyboard behaviour;
- only the section that holds the current page is open; the cover opens the first section (front matter), where its Next link leads, and a reader
  opens any other section with its toggle (change `0136`). The cover's "Start reading" opens the first front-matter page that is not
  Document Control, usually the Introduction; a book whose front matter is only that page starts at its first chapter (change `0142`);
- sections have no vertical guide lines, rows are at least 24 px tall and long titles wrap inside
  the drawer instead of running past its edge (change `0136`).

The portal guide pages reuse the same rail and phone bars but not the book-only read marks or
progress. One structure in `portal_quarto.py` defines the groups "Get started" (How the platform
works, Create your handbook, Work with AI agents), "Publish and contribute" (Publishing and
withdrawal, Contribute to a handbook) and "Reference" (Under the hood, Design contract, Questions
and answers). Each group gets the next callout mark and its page count; the current page is
highlighted, and its level-2 headings appear beneath it as sub-links with a scroll-spy (on the FAQ
only the topic headings, not every question). The library home keeps its own layout; on a phone its
menu opens the same guide list as a drawer. On phones the guide rail opens from the same slim top
bar, and Back/Next follow the guide order above.

At 768 px and below every book and portal page shows the same top bar: menu, the page title (a link
to the site's first page), theme and search, in the desktop navbar's order with search at the right
edge, then a 2 px reading-progress line. A fixed bottom bar
shows Back and `Next: <title>`, taken from Quarto's page navigation on book pages and from the guide
order on the portal. The Quarto header is hidden at that width, so the links it carries (Handbook
Hub, Source, Downloads; Library, Design contract and the hub repository on the portal) open at the
top of the drawer, as plain links with a small line icon in two columns under the label; the
Source link takes the GitHub icon. The desktop navbar links carry the same icons, the navbar
background is the surface tone of the phone bar, and one "Source" link with the star count replaces
the former star link and Quarto's GitHub icon (`HUB-DEC-054`). The drawer uses the
page canvas, like the desktop sidebar, and the desktop navbar tools use the same 18 px icons and
44 px targets as the phone bar (change `0136`). The bottom bar hides while scrolling down and returns on scroll up or at the end;
the content and the offcanvas sidebar clear both bars, touch targets are at least 44 px, safe-area
insets apply, and the layout does not scroll horizontally from 320 px. Desktop keeps the Quarto
header.

On a chapter or appendix at that width, once the "In this chapter" card has scrolled above the top
bar, a row of numbered section dots stays fixed under it (change `0142`): the current section is
filled, sections already passed are tinted, the current title follows the row, and a tap jumps to
the section, which stops below the row. Each dot is a 28 px pill with the section number and an
accessible name with its title; the row scrolls sideways when the chapter has many sections and
keeps the current dot in view. The build writes the row into the page and the chapter script shows
it; without the script it stays hidden and the card is the only section list. The drawer and its
backdrop cover it. Desktop keeps the card only.

During a page transition each bar is a view-transition group of its own with no animation, so the
new bars replace the old ones in place while only the content fades and slides beneath them. The
bottom bar closes the body; a `<link rel="expect" blocking="render">` for it, limited to
`prefers-reduced-motion: no-preference`, keeps the browser from revealing the new page before the
parser has reached the bar. Without it the bar missed the transition snapshot and was hidden until
the transition ended. The transition is inside the reduced-motion guard.
`HUB-DEC-050` records the Owner's choice of sidebar option A together with the content-only page
transition, chapter header and phone bars.

## Implemented

Implemented and released in toolkit `0.9.1`, template `1.4.1` and sample `v0.4.1`: packaged tokens
and their contrast tests, generated portal CSS and self-hosted WOFF2 assets, generated book
stylesheet with a Quarto light/dark theme, Typst constants, DOCX style values, portal source links,
book search and repository actions in the template, and issue forms for corrections and proposals.
The catalog lists the release and `portal-pages` serves the portal built from it.

## Native reading-site rendering (0.10.0)

Both schemes use Cosmo plus a deterministic handbook-light.scss or handbook-dark.scss generated
from the packaged contract. Quarto brand YAML was evaluated first: its dual-scheme background and
type worked, but Cosmo retained its default body foreground and navbar background.
Sass defaults therefore map the Bootstrap/Quarto variables; semantic CSS variables remain the
shared interface. Packaged html/handbook.css supplies layout; its geometry substitutions resolve
from design.py. No handwritten layout CSS lives in a Python string.

Caption lists are generated QMD pages before HTML rendering. Quarto owns their navigation and
cross-reference numbering. There are no edits of rendered reading-site HTML. Font OFL notices
are copied as packaging resources. Markdown HTML wrappers are read with HTMLParser.

The chrome_rule token preserves the inherited Quarto outline/heading rules in each scheme when
using one base theme. It is distinct from the platform border token; no palette change is intended.

## Reading experience (0.10.0)

A metadata-driven, unnumbered cover precedes the front matter in HTML only. Quarto owns part groups,
caption list pages, search, breadcrumbs, canonical metadata and the edition page-footer. The cover
button and table-header links use on_solid on accent_solid. Footer copy uses muted on canvas.
Callout title contrast is validated on its actual tint in every scheme. The light/print warning
accent is now #CE3901 (4.57:1 on #FDF3F0); its previous accent measured 4.24:1 for small title text.

Once-only reveals and a scroll-timeline progress bar are progressive CSS. Callouts, figures and captioned tables are revealed; whole sections are not, because a view trigger holds its element at the first, transparent frame until it fires, and a jump that missed the trigger left a whole section invisible. After a hash jump, a resize or the end of a scroll, the page script finishes every reveal in or above the viewport (change `0142`). Cross-document page
transitions were removed in 0.11 after Owner preview feedback because that one animated the whole
page. `HUB-DEC-050` restores a content-only transition: the main content area is the only named
view-transition group, it fades and slides out in 150 ms and in from the opposite offset in 220 ms
with `ease`, and the root snapshot stays still, so the header, sidebar and margin TOC do not
crossfade. It runs only for same-origin cross-document navigations, not for in-page hash links,
downloads or external links; reduced motion disables it. The theme toggle is a separate same-document root
transition: when View Transitions exist and reduced motion is not requested, the new scheme is
revealed by a 450 ms circle growing from the button; otherwise the switch is instant. All animation
declarations are inside prefers-reduced-motion: no-preference; the only reduce-only rule is the
`@view-transition { navigation: none; }` override, and unsupported browsers keep static, visible
content. Durations and easing come from the motion tokens. The packaged reading stylesheet
provides visible keyboard focus; Quarto supplies the skip link and native tab order. No third-party
script, library or external font/image is added; the reading site's only custom scripts are the
packaged table-scroller and transition scripts, and the portal also inlines its filter script.

The original favicon is generated from accent_solid/on_solid. The template's original SVG diagram
is generated from print canvas/text values, so it remains portable in Typst and Word. System CSS
colors were tested and rejected because Typst rendered them black. Generated SVG source parity is
checked against its packaged drawing and the tokens.

## Living design page and portal parity

`handbookforge design-preview --output DIR` renders the living contract with Quarto 1.11.9.
The same page is `design.html` in the deployed portal website. Colour swatches and measured ratios,
type scale and component specimens come from the packaged contract, with light/dark controls and
no separate preview palette. Source is versioned under `render_data/portal/`, replacing a private,
out-of-repository preview. The portal uses the existing book Sass/CSS factories and motion guard;
only library layout is portal-specific. The shared Sass disables Cosmo's otherwise unused Google
Fonts import so no browser request reaches a third-party font host.

`HUB-DEC-041` deploys the Quarto website and keeps the single-page generator as `--engine legacy` for
rollback. The [parity table](https://github.com/cesarcastrocuba/handbooks-hub/blob/main/sdd/changes/0033-portal-quarto/record.md) separates functional parity
from page weight; the Owner accepted the larger page weight for the shared theme, navigation, search,
guide pages and Design page, with the measured figures in the change `0033` evidence.

## Preview alignment (0.11.0)

Bootstrap defaults consume the shared body size and line height, control/card radii, 14 px bold
buttons with 10 × 16 px padding, 24 px section headings and a responsive 2–3 rem page title.
The `web` token group supplies the shared scale. Portal tags are 11 px, format chips 12 px, card
titles 20 px and summaries 14 px. Interactive chips remain at least 24 px tall; category tags
are text labels. Guide links cover each complete card and preserve keyboard focus and hover lift.

The portal home title uses the same page-title scale and weight as the guide pages and the books
(change `0133`, audit finding B1); only its 22 ch measure is the hero's own. The former hero size
tokens are removed. Print border and
chrome-rule colors both match the light web border, `#DDD3C0`. Table-cell paragraphs are left
aligned in PDF while running prose remains justified.

Buttons keep their guarded hover/focus lift and visible focus outline without generated arrows.
Guide-card arrows and the explicit “Read handbook →” link text remain part of their content.
The template Review Checklist uses `.callout-note .review`; its full title also selects the
neutral PDF role by the existing `Review Checklist` substring matcher.
