# Exegesis of the Gospel according to St John

A theology workshop: a SQLite database with a full exegesis, pericope by pericope - eight
layers of analysis (I-VIII) and a catena of the Fathers - from which a web browser, PDF, ePUB,
Markdown and a static site are built. Content is Polish; code and docs are English.
Book facts live in `book.toml`; the engine (`src/`, `web/`, `assets/`, `Makefile`) is
book-agnostic and shared with the twin repositories.

## Quick start

The only prerequisite is [Nix](https://nixos.org/). `make` re-enters `nix-shell` itself
(Python standard library, Typst, Pandoc); nothing else is installed.

```bash
make serve     # build the database, browser at http://localhost:8007
make site      # static site in build/site (GitHub Pages)
make help      # all targets
```

## Targets

| target | result |
|---|---|
| `make db` | `build/exegesis.sqlite` from `data/`, always from scratch |
| `make serve` | web browser (port from `book.toml`, override `PORT=`) |
| `make markdown PID=<n\|all> [OUT=f]` | Markdown export (`build/exegesis.md` for all) |
| `make pdf` / `make epub` | `build/<slug>-exegesis.pdf` / `.epub` |
| `make reader-pdf` / `make reader-epub` | reading text: `build/<slug>-text.pdf` / `.epub` |
| `make site` | static site `build/site/` with PDFs and ePUBs |
| `make text` | rebuild `data/text.sqlite` from the `../na` modules (skill `text-source`) |
| `make spans` | refresh the text-formatting layer in `data/text.sqlite` |
| `make check` | compile sources, lint data conventions |
| `make list` | pericope index: id, siglum, title, status |
| `make clean` | remove `build/` |

## Layout

```
book.toml  Makefile  shell.nix     # per-book config; entrypoint; toolchain
data/
  schema.sql                       # database schema (DDL)
  introduction.json                # introduction to the whole book
  pericopes/NN-slug.json           # exegesis, source of truth (NN = row-id order)
  text.sqlite                      # text source: Greek, interlinear, Vulgate, apparatus, spans
  delimitation.md                  # table of pericopes (id, siglum, file, title)
  review-log.md                    # scientific review log
src/                               # build_db, exporters, server, spans, text pipeline
web/                               # index.html (exegesis), reader.html (reading text)
assets/fonts/                      # newathu.ttf, rgreek.ttf
build/                             # all generated outputs (gitignored)
.claude/skills/                    # pericope, new-book, text-source, humanizer-pl
```

## Data

Content is data, not code: a pericope is an entry in the `pericopes` array of a file in
`data/pericopes/`; `src/build_db.py` builds the database from `data/` and contains no content.
Never edit `build/` by hand. The pericope list with sigla and files is in `data/delimitation.md`.
Conventions, honesty rules and procedures: `CLAUDE.md` and `.claude/skills/`.

## Sources and licences

Greek text: Nestle-Aland. Working Polish translation: own, literal. Morphology:
MorphGNT, SBLGNT Edition, ed. James K. Tauber (<https://github.com/morphgnt/sblgnt>,
DOI 10.5281/zenodo.376200), CC-BY-SA 3.0; the SBLGNT text itself is not included.
Fonts: `rgreek.ttf` (Rgreekl2, V. E. Kooy) is freeware - may be embedded and redistributed,
not modified or used commercially; `newathu.ttf` has its own terms. Patristic loci are written
from memory and require verification against sources before publication.
