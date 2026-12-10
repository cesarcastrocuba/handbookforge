# Moved: the SDLC baseline lives in CoreForge

The SDLC baseline (reusable `hygiene` workflow, caller and policy templates, repository settings
and conventions) moved to [CoreForge](https://github.com/cesarcastrocuba/coreforge) on
2026-12-10 (`CF-DEC-001`). Read the guide at
<https://github.com/cesarcastrocuba/coreforge/blob/main/sdlc/README.md>.

Callers that still pin `cesarcastrocuba/handbookforge/.github/workflows/reusable-hygiene.yml` at a
commit keep working, because a commit pin never changes; move them with one line, as the guide's
"Moving a caller from HandbookForge to CoreForge" section shows.
