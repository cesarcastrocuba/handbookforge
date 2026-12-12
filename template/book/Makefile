TOOLKIT ?= handbookforge
COMMIT ?= $(shell git rev-parse HEAD)
OUTPUT ?= ../dist
BUILD_FLAGS ?=
CHECK_FLAGS ?=

.PHONY: check full build doctor status context

# Fast checks: descriptor, reading order, cross-reference gate and cross-book lock, with one short
# report (CI passes CHECK_FLAGS=--github for annotations and a job summary).
check:
	$(TOOLKIT) --root . check $(CHECK_FLAGS)

# Which tools this machine has (add --build for the build tools) and which HandbookForge is pinned.
doctor:
	$(TOOLKIT) doctor

status:
	$(TOOLKIT) --root . status --online

# Book card and chapter summaries in _build/context (ignored by Git): read them, and the other
# books' cards in the library's llms.txt, before writing a cross-book reference.
context:
	$(TOOLKIT) --root . context book

# Full check: fast checks plus a real seven-file local build. Requires Quarto 1.11.9 and pdfinfo.
full: check build

# The build also runs manuscript validation before rendering.
build: check
	$(TOOLKIT) build-book --repo . --commit $(COMMIT) --output $(OUTPUT) --mode chapter $(BUILD_FLAGS)
