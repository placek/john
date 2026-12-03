# Single entry point. Every target runs inside the nix-shell from shell.nix:
# `make <target>` re-invokes itself under `nix-shell --run`, so nothing else
# needs to be installed. Run `make help` for the target list.

ifndef IN_NIX_SHELL
GOALS := $(or $(MAKECMDGOALS),help)
.PHONY: $(GOALS)
$(GOALS):
	@nix-shell --run '$(MAKE) --no-print-directory $(MAKECMDGOALS)'
else

PY    := python3
BOOK  := $(PY) src/book.py
SLUG  := $(shell $(BOOK) SLUG)
PORT  ?= $(shell $(BOOK) PORT)
PID   ?= all
OUT   ?=

B     := build
DB    := $(B)/exegesis.sqlite
FONTS := $(wildcard assets/fonts/*.ttf)
DATA  := $(wildcard data/pericopes/*.json) data/introduction.json data/schema.sql book.toml

.DEFAULT_GOAL := help
.PHONY: help db serve markdown pdf epub reader-pdf reader-epub site spans text check list clean

help: ## list targets
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t14

$(DB): $(DATA) src/build_db.py src/book.py
	@mkdir -p $(B)
	$(PY) src/build_db.py

db: $(DB) ## build the exegesis database from data/ (from scratch)

serve: $(DB) ## web browser at http://localhost:$(PORT)
	PORT=$(PORT) $(PY) src/server.py

markdown: $(DB) ## export Markdown: PID=all|<n> [OUT=file.md]
	$(PY) src/export_markdown.py $(PID) $(OUT)

$(B)/exegesis.typ: $(DB) src/export_typst.py
	$(PY) src/export_typst.py

$(B)/$(SLUG)-exegesis.pdf: $(B)/exegesis.typ $(FONTS)
	typst compile --font-path assets/fonts $< $@

pdf: $(B)/$(SLUG)-exegesis.pdf ## exegesis PDF

$(B)/$(SLUG)-exegesis.epub: $(DB) src/export_markdown.py src/epub_filter.lua
	$(PY) src/export_markdown.py all $(B)/exegesis.md
	pandoc $(B)/exegesis.md -f markdown -t epub3 -o $@ \
	  --lua-filter=src/epub_filter.lua --toc --toc-depth=2 --split-level=1 \
	  --metadata title="$$($(BOOK) EXEGESIS_NAME)" --metadata lang=pl

epub: $(B)/$(SLUG)-exegesis.epub ## exegesis ePUB

$(B)/reader.typ: $(DB) src/export_reader_typst.py src/reader_blocks.py data/text.sqlite
	$(PY) src/export_reader_typst.py

$(B)/$(SLUG)-text.pdf: $(B)/reader.typ $(FONTS)
	typst compile --font-path assets/fonts $< $@

reader-pdf: $(B)/$(SLUG)-text.pdf ## reading text PDF

$(B)/$(SLUG)-text.epub: $(DB) src/export_reader_epub.py src/reader_blocks.py data/text.sqlite $(FONTS)
	$(PY) src/export_reader_epub.py $@

reader-epub: $(B)/$(SLUG)-text.epub ## reading text ePUB

site: $(DB) pdf epub reader-pdf reader-epub ## static site in build/site (GitHub Pages)
	$(PY) src/export_site.py

spans: ## refresh the formatting layer in data/text.sqlite (seed, check, lint)
	$(PY) src/spans.py seed-red
	$(PY) src/spans.py seed-blocks
	$(PY) src/spans.py check
	$(PY) src/spans.py lint

text: ## rebuild data/text.sqlite from the ../na modules (see text-source skill)
	$(PY) src/text_build.py

check: $(DB) ## compile sources and lint data conventions
	$(PY) -m compileall -q src
	$(PY) src/lint_data.py

list: $(DB) ## pericope index: id, siglum, title, status
	@$(PY) src/export_markdown.py index

clean: ## remove build/
	rm -rf $(B)
	find . -name __pycache__ -type d -prune -exec rm -rf {} +

endif
