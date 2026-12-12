# Book catalogs

Many handbooks close with catalogs that repeat what the chapters already say. One appendix lists the
"Common Pitfall" callouts as anti-patterns, another the "Decision & Trade-off" callouts as recurring
decisions, and a pattern index points to the section that discusses each pattern. Written by hand,
these appendices drift from the chapters. `handbookforge catalogs` writes them from the chapters
instead (`HF-DEC-008`). The Solutions Architecture handbook generated them with its own script
first; this command is that script made generic.

## Opting in

A book opts in with a `catalogs.yaml` at its root. A book without one has nothing to generate, and
the `catalogs` step of `handbookforge check` passes.

```yaml
chapters: manuscript/chapters/ch*.qmd      # default
appendices:
  - output: manuscript/appendices/appendix-i-anti-pattern-catalog.qmd
    heading: "Appendix I — Anti-Pattern Catalog"
    prefix: I                               # section numbers I.1, I.2...
    intro: >-
      This catalog lists the anti-patterns described in the Common Pitfall callouts...
    callout: Common Pitfall                 # the callout title to collect
    entry: first-sentence                   # the first sentence of each callout
    columns: [Anti-pattern, Section]
    caption: "Anti-patterns from Chapter {number}"
  - output: manuscript/appendices/appendix-j-decision-catalog.qmd
    heading: "Appendix J — Decision Catalog"
    prefix: J
    callout: Decision & Trade-off
    entry: decision                         # the question and the options of the callout's table
    columns: [Decision, Options compared, Section]
    caption: "Decisions from Chapter {number}"
  - output: manuscript/appendices/appendix-h-pattern-catalog.qmd
    heading: "Appendix H — Pattern Catalog"
    prefix: H
    patterns: publishing/pattern-catalog.yaml
    columns: [Pattern, Problem it addresses, Section]
    caption: "Patterns for {group}"
```

- A **callout appendix** has one section per chapter (found by its H1, `# Chapter 3: Title` or
  `# 3. Title`) with a table of that chapter's callouts and the numbered H2 section (`## 3.4`) each
  sits in. With `entry: decision`, the first column of the callout's options table becomes the
  "options compared" cell.
- A **pattern appendix** reads a YAML mapping of categories to patterns
  (`{name, problem, section, match?}`). Each pattern must still be discussed in the section it
  names: its `match` text, or its name, must appear there. Otherwise the check fails and nothing is
  written.

## Commands

```bash
handbookforge catalogs           # write the appendices
handbookforge catalogs --check   # fail when a committed appendix is out of date (also in `check`)
```

The appendices are generated files: edit the chapters or the pattern source, then run the command.
Adopting the command does not change a published edition. Switching a book whose appendices were
written by hand changes them, so do it in a pull request for the book's next edition.
