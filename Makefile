# Egzegeza Ewangelii Jana — build & serve
#
#   make            # lista celów (help)
#   make all        # zbuduj bazę (jeśli brak) i uruchom serwer
#   make build      # (prze)buduj bazę SQLite od zera z data/*.json
#   make serve      # uruchom serwer webowy (browser/: index.html + API)
#   make check      # bramka „done": build od zera + dymik eksportu
#   make export     # wyeksportuj wszystkie perykopy do Markdown
#   make export PID=4 [OUT=baranek.md]   # jedną perykopę
#   make site       # statyczna wersja przeglądarki (site/) — np. GitHub Pages
#   make typst      # reprezentacja Typst (egzegeza.typ)
#   make pdf        # złóż PDF (egzegeza.pdf) — wymaga typst
#   make epub       # złóż ePUB (egzegeza.epub) — wymaga pandoc
#   make czytaj     # tekst do czytania: ewangelia-jana.pdf (typst) i ewangelia-jana.epub
#   make clean      # usuń wygenerowaną bazę, site/, eksport Typst i ePUB
#
# Układ repozytorium:
#   data/     — źródła: schema.sql + *.json (oraz generowana baza)
#   tools/    — narzędzia: egzegeza_jana_build.py, export_pericope.py
#   browser/  — przeglądarka: app.py (backend) + index.html
#
# Wymaga tylko python3 (biblioteka standardowa) — patrz shell.nix.

PYTHON ?= python3
TYPST  ?= typst
DB      = data/egzegeza_jana.sqlite
TYP     = egzegeza.typ
PDF     = egzegeza.pdf
PANDOC ?= pandoc
EPUB    = egzegeza.epub
EPUB_MD = egzegeza_jan1.md
CZYTAJ_TYP  = ewangelia.typ
CZYTAJ_PDF  = ewangelia-jana.pdf
CZYTAJ_EPUB = ewangelia-jana.epub
SOURCES = tools/egzegeza_jana_build.py data/schema.sql \
          data/wprowadzenie.json \
          data/prolog.json data/continuation.json data/kana.json \
          data/swiatynia.json data/nikodem.json data/oblubieniec.json \
          data/samarytanka.json data/dworzanin.json data/betesda.json \
          data/mowa.json data/chleb.json data/eucharystia.json \
          data/bracia.json data/swieto.json data/woda.json data/adultera.json \
          data/swiatlosc.json data/abraham.json data/niewidomy.json data/pasterz.json data/poswiecenie.json data/lazarz.json data/kajfasz.json data/namaszczenie.json data/wjazd.json data/ziarno.json data/bilans.json data/umycie.json data/zdrada.json data/mieszkania.json data/paraklet.json data/krzew.json data/nienawisc.json data/duch.json data/radosc.json data/modlitwa.json data/pojmanie.json data/pilat.json data/golgota.json data/zmartwychwstanie.json data/epilog.json
BUILD   = tools/egzegeza_jana_build.py
APP     = browser/app.py
EXPORT  = tools/export_pericope.py
PORT    ?= 8007
PID     ?= all
OUT     ?=

.DEFAULT_GOAL := help

.PHONY: all serve build rebuild export site typst pdf epub czytaj czytaj-pdf czytaj-epub clean check help

## pokaż listę celów z opisami (domyślny cel — `make`)
help:
	@awk '/^## /{d = substr($$0, 4); n = 1} /^[a-z0-9_-]+:/ && n {printf "  %-12s %s\n", $$1, d; n = 0}' $(MAKEFILE_LIST)

## zbuduj bazę (jeśli brak) i wystaw stronę z backendem
all: serve

## uruchom serwer — serwuje index.html oraz /api/* na http://localhost:$(PORT)
serve: $(DB)
	PORT=$(PORT) $(PYTHON) $(APP)

## zbuduj bazę SQLite tylko gdy brak lub gdy zmieniły się źródła
$(DB): $(SOURCES)
	$(PYTHON) $(BUILD)

## wymuś przebudowę bazy od zera
build: $(SOURCES)
	$(PYTHON) $(BUILD)

rebuild: clean build

## bramka „done": build od zera + dymik eksportu (perykopa 4 -> /dev/null)
check: build
	$(PYTHON) $(EXPORT) 4 /dev/null

## eksport perykopy do Markdown; PID=all (domyślnie) lub numer, OUT=plik.md (opcjonalnie)
export: $(DB)
	$(PYTHON) $(EXPORT) $(PID) $(OUT)

## statyczna wersja przeglądarki: site/ (index.html + api/*.json) — hosting bez Pythona
site: $(DB)
	$(PYTHON) tools/export_site.py

## reprezentacja Typst: egzegeza.typ (perykopy + motywy)
typst: $(TYP)

$(TYP): $(DB) tools/export_typst.py
	$(PYTHON) tools/export_typst.py

## złóż PDF z reprezentacji Typst (wymaga typst — patrz shell.nix)
pdf: $(PDF)

$(PDF): $(TYP) newathu.ttf rgreek.ttf
	$(TYPST) compile --font-path . $(TYP) $(PDF)

## złóż ePUB z eksportu Markdown (wymaga pandoc — patrz shell.nix)
## rozdział = perykopa (poziom 1); „Nota warsztatowa" wycina tools/epub_filter.lua
epub: $(EPUB)

$(EPUB): $(DB) $(EXPORT) tools/epub_filter.lua
	$(PYTHON) $(EXPORT) all $(EPUB_MD)
	$(PANDOC) $(EPUB_MD) -f markdown -t epub3 -o $(EPUB) \
	  --lua-filter=tools/epub_filter.lua \
	  --toc --toc-depth=2 --split-level=1 \
	  --metadata title="Egzegeza Ewangelii według św. Jana" \
	  --metadata lang=pl

## tekst Ewangelii do czytania (jak czytaj.html): PDF przez Typst i ePUB
czytaj: czytaj-pdf czytaj-epub

## PDF tekstu do czytania (ewangelia-jana.pdf)
czytaj-pdf: $(CZYTAJ_PDF)

$(CZYTAJ_PDF): $(DB) tools/export_czytaj_typst.py tools/czytaj_blocks.py newathu.ttf rgreek.ttf
	$(PYTHON) tools/export_czytaj_typst.py
	$(TYPST) compile --font-path . $(CZYTAJ_TYP) $(CZYTAJ_PDF)

## ePUB tekstu do czytania (ewangelia-jana.epub)
czytaj-epub: $(CZYTAJ_EPUB)

$(CZYTAJ_EPUB): $(DB) tools/export_czytaj_epub.py tools/czytaj_blocks.py
	$(PYTHON) tools/export_czytaj_epub.py $(CZYTAJ_EPUB)

## usuń wygenerowaną bazę, stronę statyczną, eksport Typst i ePUB
clean:
	rm -f $(DB) egzegeza.typ egzegeza.pdf $(EPUB) $(CZYTAJ_TYP) $(CZYTAJ_PDF) $(CZYTAJ_EPUB)
	rm -f egzegeza_jan1.md pericope_*.md
	rm -rf site
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
