---
name: new-book
description: How to stand up this exegesis repository for another biblical book (e.g. "do the same for Mark / Romans / Amos"). Covers what to copy, what to write (book.toml, data/, text.sqlite), one-time decisions (delimitation, Fathers, layers, translation) and the order of work. Use for "set up a new book repository". Content stays Polish; this procedure is in English.
---

# New book: standing up the repository

This moves the **machinery**, not the content. Pericopes are written per the `pericope` skill
(unchanged: the book changes, not the shape of work). Here: creating the repo and the
one-time decisions.

## Principles that carry over

**Theology workshop, not text generator.** Density over volume; a paragraph that can be struck
without loss is struck. A repo producing smooth text about nothing has failed even if the build passes.
**Workshop honesty.** Patristic content is written from memory: paraphrase, loci as hints to
verify, no invented works or homily numbers, same for council dates, manuscript variants and
liturgical details. Every work summary reminds that loci need checking against sources.

## What is engine and what is book

Everything under `src/`, `web/`, `assets/`, `Makefile`, `shell.nix`, `data/schema.sql`,
`.claude/skills/` and `.github/` is identical across book repositories - copy it unchanged.
Only these differ:

| file | what to write |
|---|---|
| `book.toml` | slug, abbrev (Polish siglum prefix), names, Greek title, chapters, `text_book_id`, repo, port, `[[parts]]`, `[text]` |
| `data/introduction.json` | introduction to the whole book (meta + `intro_section` tree) |
| `data/pericopes/NN-slug.json` | the pericopes (empty at the start) |
| `data/text.sqlite` | text source, see `text-source` skill |
| `data/delimitation.md`, `data/review-log.md` | delimitation table; review log (one row per file) |
| `CLAUDE.md` | shared sections + a `## This book` section (Fathers, specific themes, state of work) |
| `README.md` | project description; no pericope list |

Port must differ per book (so two browsers run at once). `[[parts]]`: a pericope belongs to the
last part whose `from = [chapter, verse]` is not after its start; parts may begin mid-chapter.

Old Testament books change more than they seem: source text BHS instead of NA (edition name in
the section I title, `SECTION_I_TITLE` in `src/build_db.py`), right-to-left in CSS and Typst,
no ligature Greek, `semitic_term` becomes the core, a different critical apparatus
(Qere/Ketiv, Masoretic witnesses).

## Order of work

1. **Text source.** Obtain interlinear and Vulgate (or equivalent), assemble `data/text.sqlite`
   per the `text-source` skill; check word and chapter counts. Without an interlinear you may
   drop it and base section I on your own analysis - but never invent morphology.
2. **Skeleton.** Copy the engine; write `book.toml`. `make db` on an empty `data/pericopes/`
   must pass and give a database with zeros (`data/introduction.json` needs at least `intro`
   with `title`, `motto`, `lead` and `sections: []`; `make site`, `pdf` must also pass).
3. **Delimitation.** Divide the book into pericopes and write `data/delimitation.md` **before**
   any content; present it as a proposal and start content after approval. Check mechanically:
   ranges contiguous, disjoint, covering the whole book, every verse within its chapter
   (compare against max verse per chapter in `words`). Moving a boundary later rewrites
   references and structure notes.
4. **Introduction.** `data/introduction.json` sets the tone; write it after delimitation and
   before the first pericope.
5. **Benchmark pericope.** Develop one (best the opening one) to the state you want repeated
   dozens of times. Do not start mass production before it is closed.
6. **The rest**, one at a time, `make db` after each, files appended at the end
   (`NN-slug.json`, NN = row-id order).
7. **Cross-cuts.** Themes and lexicon last, when the whole book is visible: review for
   semantic duplicates (the build catches only literal ones) and consistency of the link network.
8. **Review against sources**, log in `data/review-log.md`, one row per file. Only then
   status `complete` (set by the owner).

## One-time decisions

- **Delimitation** follows narrative unit and lectionary tradition, not equal verse counts; a
  wisdom or prophetic book gets its own distribution.
- **Fathers**: those who really commented on this book (continuous commentaries or homily
  series). Do not add a Father for the count of voices; if none commented continuously, say so
  and base the catena on scattered mentions. Watch pseudonymous attributions.
- **Eight layers**: I-VIII fit a Gospel. For an epistle the "human author" layer weighs more;
  for a prophet the historical context can swamp the rest. Change the layout once, in the
  schema and the `pericope` skill, never pericope by pericope.
- **Translation**: own, working, deliberately literal; never copy copyrighted Polish translations.
- **Language**: code and docs English; exegesis, titles and UI labels Polish.

## Pitfalls

- A section/part boundary may fall mid-chapter; parts are (chapter, verse) pairs.
- Everything the build needs must be in the repository (CI checks out one repo): fonts in
  `assets/fonts`, `data/text.sqlite` committed.
- Degradation can be silent (a missing font gave null ligature Greek everywhere with a green
  build). Verify products, not exit codes; make any new optional step fail loudly.
- Font licences: `rgreek.ttf` is freeware (embed and redistribute, no modification, no
  commercial use); replace before any paid edition. `newathu.ttf` has its own terms.
- Never run a local model over the whole corpus "to improve style".

## Report and "done"

Report outcomes, not activities: counts (blocks, units, references, catena), the interpretive
axis, new themes and lexemes, any failed step. Mandatory reminder: patristic loci and
liturgical details need verification against sources (Źródła Myśli Teologicznej, PSP, Migne).
A pericope is done when `make db` passes, the export looks like the benchmark and the content
meets the `pericope` skill criteria; the book is done after review against sources with a
log row per file. A passing build is necessary and nothing more.
