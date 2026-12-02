# Exegesis of a biblical book (book facts: book.toml; see `## This book`)

A SQLite database with a full exegesis, pericope by pericope; the goal is a book and a
searchable database of verse analysis.

## Principle

This is a **theology workshop, not a text generator**. Every pericope gets eight layers of
analysis (I-VIII) and a catena of the Fathers. Volume is not the goal, density is: each
sentence carries philology, context or theology. If a paragraph can be struck without loss, strike it.

## Language policy
Code, identifiers, comments, docs, CLI/log messages: **English**. Exegesis content, UI labels
in web pages and generated documents, titles: **Polish**. Greek/Latin/Hebrew stay as they are.

## Layout

```
Makefile  shell.nix  book.toml     # the only per-book config is book.toml
data/schema.sql                    # database schema (layers 1-8)
data/introduction.json             # introduction to the whole book
data/pericopes/NN-slug.json        # SOURCE OF TRUTH of the exegesis (NN = row-id order)
data/text.sqlite                   # SOURCE OF TRUTH of the text (Greek, Polish, Vulgate, apparatus)
data/delimitation.md               # table of pericopes; boundaries change only by agreement
data/review-log.md                 # scientific review log, one row per file
src/*.py (+epub_filter.lua)        # build and exporters; book-agnostic (config from book.toml via src/book.py)
web/index.html  web/reader.html    # web browser and reading text
assets/fonts/                      # newathu.ttf, rgreek.ttf
build/                             # everything generated (gitignored)
.claude/skills/                    # pericope, new-book, text-source, humanizer-pl
```

## Workflow

`make` is the only entrypoint (it re-enters `nix-shell`; nothing else must be installed).
`make help` lists the targets (`db`, `serve`, `markdown`, `pdf`, `site`, `check`, `list`...).

```bash
git pull                                       # history may grow without you
make db                                        # 1. database from scratch
make markdown PID=8 OUT=/tmp/check.md          # 2. inspect one pericope
make check                                     # 3. compile + lint data conventions
```

Safety net: `make db` (label mismatch -> `KeyError`; schema `CHECK` rejects values outside
the vocabularies) and `make check`. If both pass, commit.
Procedure for a pericope: skill `pericope` - read it **before** writing any data. Another
book: skill `new-book`. Text source: skill `text-source`. Polish prose style: `humanizer-pl`.

## Data rules

- `data/pericopes/*.json`, `data/introduction.json` and `data/text.sqlite` are the sources.
  Never edit anything in `build/`; the database is always built from scratch.
- JSON is written with `json.dumps(obj, ensure_ascii=False, indent=1)` plus a trailing
  newline; any other formatting makes the diff cover the whole file.
- File names `NN-slug.json`: new files appended at the end, never inserted in the middle
  (row ids derive from file order).
- Block labels in `patristic`, `refs` (`unit` anchor) and `theme_links` (`block` anchor) match
  `blocks[*].label` character for character, en dash included (`w. 6–8`).
- Enum vocabularies (status, section_type, relation, tradition, lang) are listed in the
  `pericope` skill and enforced by `CHECK`; `status` flow: draft -> in_progress -> complete -> needs_revision.

## Patristic honesty - IMPORTANT

Patristic content is written **from memory**, not from reading sources:

1. Paraphrase the Father's thought; quote verbatim only when sure of the wording.
2. Give the *locus* by standard numbering but treat it as a **hint to verify**.
3. Always remind in the work summary that loci and details need checking against sources
   (Źródła Myśli Teologicznej, PSP, Migne) before publication.
4. Invent no works or homily numbers; an author without locus beats a made-up signature.

Same for council dates, manuscript variants and liturgical details.

## Content conventions

- **Foreign languages.** Every Greek, Latin, Hebrew and Aramaic expression gets a Polish
  gloss in parentheses directly after it - always, also on repetition and in chat replies.
  Foreign first: ἐσκήνωσεν (rozbił namiot) · *gratia capitis* (łaska
  głowy) · chesed we'emet (łaska i wierność).
- **Text.** Greek: Nestle-Aland. The Polish working translation is own and deliberately
  literal; never copy or paraphrase copyrighted translations (Biblia Tysiąclecia, Paulists, Warsaw).
- **Titles** of pericopes are Latin with a Polish gloss in parentheses
  (`Purgatio templi (Oczyszczenie świątyni)`), like `motto`; the `title` field holds it all.
- **Typography.** Polish quotes „…" where the closing mark is **plain ASCII `"`**, not `”`.
  En dash in ranges (`w. 6–8`, `J 1,1–14`); em dash `—` for parentheticals; Markdown
  italics for Latin terms.
- **Tone.** Factual, dense, no preaching, no second person; beautiful in the punchline,
  never long-winded in the argument.
- **Status.** Claude writes `in_progress`, never `complete`; only the owner sets `complete`
  after verification against sources.
- "Nota warsztatowa" is filtered out of web and PDF (Markdown only): do not invest in it.

## Pitfalls (learned the hard way)

- **Quotes in Python.** Polish `„…"` inside a double-quoted string ends the string. JSON has
  no such problem, but every script touching content does: use triple apostrophes
  `'''„…"'''` and pass long blocks through a file (`<<'EOF'`), not a literal.
- **`sed` and `#`.** Never use `#` as a `sed` delimiter when pattern or replacement contains
  `#`; use Python for substitutions in code and content.
- **FTS5.** `remove_diacritics` works only for Latin. Search Greek, Hebrew and Polish "ł" in
  full form: `MATCH 'λόγος'`, `MATCH 'światłość'`. Indexed: `analysis_unit`, `section`,
  `commentary_block`, `lexeme`; section VII prose is searchable.
- **Liturgy lives in prose.** Liturgical reception is a subsection of section VII (reception),
  not a table (`liturgical_use` was removed: two layers diverged and contradicted each
  other). Weave lectionary sigla and rites into the paragraph; do not restore the table.

## This book

Gospel according to St John, J 1,1 – 21,25; 45 pericopes (`data/delimitation.md`), parts in
`book.toml`. All pericopes are `complete` and have passed scientific review (log:
`data/review-log.md`). The Gospel is closed; current work is revisions, not new pericopes.

**Fathers present in the base:** Origen, Tertullian, St Irenaeus of Lyon, St Justin Martyr,
St Athanasius, St Hilary of Poitiers, St Gregory of Nazianzus, St John Chrysostom,
St Augustine, St Cyril of Alexandria, St John of Damascus; plus St Thomas Aquinas
(scholastic) and modern commentaries (Brown, Barrett, Schnackenburg, Mędala, Stachowiak).
For a new pericope reach first for those who really commented on it: Chrysostom and Augustine
went through the whole Gospel homily by homily, Cyril and Origen left continuous commentaries.
Pattern of density and tone: pericope 1 (Prologue).
