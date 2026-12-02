---
name: text-source
description: How data/text.sqlite (the text source - Greek with apparatus, Polish interlinear, Vulgate, MorphGNT morphology, spans formatting layer) is built, verified and refreshed. Use for "build/rebuild text.sqlite", "make the text source for another book", "interlinear, Vulgate or apparatus is missing", "morphology is in the wrong notation", "where does this file come from", or any `make text` / `make spans` work.
---

# Text source: data/text.sqlite

`data/text.sqlite` is the source of truth for the **text itself** (not the exegesis, which is
`data/*.json` -> `build/exegesis.sqlite`). Both book repos use the same schema and pipeline.
It is the most expensive element of a new book: settle it before writing the first pericope.
Commit it: CI builds from the checkout, which has no sibling directories.

Commands (`make` enters nix-shell itself):

```bash
make text     # src/text_build.py: rebuild from the ../na modules; then src/morphgnt_import.py
make spans    # refresh the formatting layer (seed-red, seed-blocks, check, lint)
```

`book.toml` has a `[text]` table steering the pipeline: `na_module` (the `../na/<book>.sqlite`
file), `morphgnt_file` (e.g. `64-Jn-morphgnt.txt`), `vulgate_splits` (where the Vulgate verse
must be cut to match the Greek). The book number is `text_book_id` in `[book]`.

Honesty note: in this repo the file predates `src/text_build.py`; its provenance was not
re-proven through the script, so `make text` may differ from the committed file. Compare
before replacing it.

## Core rule

**Every column has a proven source or does not exist.** Morphology, Strong numbers,
apparatus witnesses are factual data with an air of precision; invented or "approximately
converted" values are worse than empty ones. An empty cell is honest and visible.

## Content

```sql
words(book, chapter, verse, position, text, strong, morphology, translation, red)
latin_verses(book, chapter, verse, text, eusebeios)
commentaries(book, chapter_from, verse_from, chapter_to, verse_to, is_preceding, marker, text)
```

Plus `spans` (formatting layer, below). `position` counts from zero; `red` marks words of
Jesus. `words.text` carries the Greek **with apparatus signs** (`°`, `⸀`, `⸂`, `⸆`...), which the
web UI links to `commentaries` via `marker`.

| column | source |
|---|---|
| `words` (all) | `../na/<book>.sqlite`, a finished product of the `../na/db/` pipeline |
| `words.text` | NA27ca Greek with apparatus signs (`../na/db/02.sqlite`) |
| `words.strong` | A Reader's Greek NT, 3rd ed. (`01.sqlite`) |
| `words.translation` | Popowski-Wojciechowski interlinear (`03.sqlite`); multiword glosses may be shifted by one token - existing state, do not hand-fix |
| `words.morphology` | **MorphGNT (SBLGNT edition)**, never Robinson |
| `words.red` | no module has it; hand-marked in the finished `../na` files |
| `latin_verses.text` | Clementine Vulgate, module `CVUL` from `../bible-databases`, re-split at Greek verse boundaries |
| `latin_verses.eusebeios` | headers of `NA28.commentaries`; unused by code, provenance of a few values unproven |
| `commentaries` | module `NA27ca.commentaries` |

ph4 modules (`CVUL`, `NA27ca`, `NA28`) sit in `../bible-databases` as `.zip`; the builder
unpacks them to a temp dir. Override with `NA_DIR`, `PH4_DIR`. Book numbers go in tens from
Matthew: Mt 470, Mk 480, Lk 490, Jn 500.

## Step 1: prove provenance before trusting a module

A module with the right name may be another edition (`NA28.commentaries` is not
`NA27ca.commentaries`: 856 vs 1528 rows for John). Take a book already in the file and diff it
against the candidate: group rows into `Counter`s and compare `A - B`, `B - A`. Zero (or one or
two rows) on both sides means it is the same module. For the Vulgate normalise whitespace
(`re.sub(r'\s+([;:,.!?])', r'\1', s)`). Where provenance cannot be proven, say so in README
and keep the column empty or marked, never pretend.

## Step 2: words

If `../na/<book>.sqlite` exists, copy it and overwrite morphology (step 5). If not, the
`../na/db/` pipeline must be recreated: tokenise Greek from `02` with apparatus signs, Strong
numbers from `01`, and Polish glosses from `03` (a flattened interlinear; word boundaries
recovered by matching token counts). This is non-trivial and error-prone; check `../na` first.

## Step 3: Vulgate and verse boundaries

The Clementine Vulgate divides verses differently from the critical text, so a plain join on
(chapter, verse) shifts Latin against Greek. Measure first: compare max verse per chapter and
the sets of verses on both sides. Locate each cut **by comparing content** (print Greek,
Polish and Latin side by side for the whole chapter), cut the Latin verse that spans two
Greek ones, shift the rest of the chapter. These cuts are `vulgate_splits` in `book.toml`.
Latin verses without Greek counterparts (omissions of the critical text) **stay** as rows
without a partner. Invariant: every Greek verse has a Latin row.

## Step 4: apparatus, Eusebian numbers

Copy the apparatus unchanged. The primary key of `commentaries` is
`(book, chapter_from, verse_from, marker)`: two notes with one sign in one verse make
`INSERT` fail. Let it fail; silent loss is worse. Eusebian numbers come from `NA28.commentaries`
headers (`Eusebian section/canon number:.*?<td>(\d+)</td>`).

## Step 5: morphology from MorphGNT, never from Robinson

Ten-character MorphGNT notation (part of speech 2 chars + 8 inflection chars, lowercase):
`v-3iai-s--`, `n-----dsf-`. Slots: POS 0-1, person 2, tense 3, voice 4, mood 5, case 6,
number 7, gender 8, degree 9; the code is `(column 2 + column 3).lower()`.

The interlinear modules carry **Robinson** codes (`V-PAI-3S`); they cannot be converted without
inventing distinctions (Robinson does not separate middle from passive in perfect
participles). Take codes from MorphGNT itself via `src/morphgnt_import.py` (`MORPHGNT_DIR`
points at a local copy; args: database, book number, MorphGNT file).

Matching is **by normalised Greek content** (no accents, apparatus signs, brackets, case),
two `difflib` passes (chapter, then verse for leftovers) - never by token index, which looks
right to the first difference and is shifted afterwards. Mismatches degrade into **visible
holes**. Tokens without a pair (where NA and SBLGNT read differently) are **not guessed or
filled by hand**: about 0.3-1.4% per book. `--keep-existing` preserves earlier codes for
unmatched tokens; use only if the file had correct morphology from another edition.

Attribution is required: MorphGNT, SBLGNT Edition, ed. James K. Tauber,
<https://github.com/morphgnt/sblgnt>, DOI 10.5281/zenodo.376200, morphology CC-BY-SA 3.0.
SBLGNT text itself is licensed separately and is **not** in the repo: only the codes are imported.

## Step 6: verify the product, not the exit code

```bash
python3 - <<'PY'
import sqlite3
c = sqlite3.connect('file:data/text.sqlite?mode=ro', uri=True)
gs = {r for r in c.execute('SELECT DISTINCT chapter, verse FROM words')}
ls = {r for r in c.execute('SELECT chapter, verse FROM latin_verses')}
print('Greek without Latin (must be empty):', sorted(gs - ls))
print('Latin without Greek (omissions of the critical text):', sorted(ls - gs))
print('words without morphology:', c.execute("SELECT count(*) FROM words WHERE morphology=''").fetchone()[0])
print('code lengths (must be [10]):', sorted({len(m) for (m,) in c.execute("SELECT DISTINCT morphology FROM words WHERE morphology<>''")}))
print('Robinson codes (uppercase, must be 0):', c.execute("SELECT count(*) FROM words WHERE morphology GLOB '*[A-Z]*'").fetchone()[0])
PY
```

Then build and open a trial pericope (`make serve`, `/api/pericope?id=1`) and check that all
layers arrive: interlinear (with strong, morphology, red), Latin, apparatus, ligature Greek not null.
A build can exit 0 and still ship without a layer (a missing font once gave `null` ligature
Greek in every verse and a green deploy).

## Spans (formatting layer)

Reading-text formatting (paragraphs, speeches, OT quotations, poetry) is the table `spans`
in `data/text.sqlite`; `make db` does not recreate it. Kinds: paragraph, stanza, line, speech,
quotation, aside, capitals. `make spans` runs two seeds derived from data: `seed-red`
(speeches from the `red` column, `note='from red'`) and `seed-blocks` (paragraphs from the
block division, `note='from blocks'`); each deletes only its own rows, so hand annotations
survive reseeding. Do **not** guess OT quotations, poetry lines or narrator asides from
memory without a warning - same rule as patristic loci. Other `src/spans.py` subcommands:
`init`, `check`, `show`, `text`, `lint`.

## Pitfalls and do-nots

- Do not convert Robinson to MorphGNT; do not fill unmatched tokens by hand; do not
  generate morphology or Strong numbers from memory; do not match by token index.
- Do not delete Latin verses without a Greek counterpart.
- Do not edit `data/text.sqlite` by hand (except the spans layer via `src/spans.py`).
- Do not unify the colon/ano teleia (`·` vs `.`) across books or "fix" shifted interlinear glosses.
- Polish closing quote `"` ends a Python string: write such content in triple apostrophes.
- Never use `#` as a `sed` delimiter when pattern or replacement contains `#`; use Python.
- Do not pull SBLGNT text into the repo.

## Checklist for a new book

- [ ] `text_book_id` set; `../na/<book>.sqlite` existence checked
- [ ] `[text]` in `book.toml`: `na_module`, `morphgnt_file`, `vulgate_splits`
- [ ] Apparatus and Vulgate provenance proven against a book already present
- [ ] Vulgate divergence measured; cuts found by content comparison
- [ ] MorphGNT imported; coverage noted, holes left
- [ ] Invariants of step 6 pass; four layers visible in `/api/pericope`
- [ ] MorphGNT attribution and counts (words, verses, chapters) in README; file committed
