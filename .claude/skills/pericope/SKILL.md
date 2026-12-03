---
name: pericope
description: Add, revise or review a pericope in the exegesis database (data/pericopes/*.json) - data model, label rules, status rules, patristic honesty, content conventions, build and checks. Use for "add a pericope", "write the exegesis of <siglum>", "revise/review pericope n", "continue the exegesis", or any edit to data/pericopes/*.json. The content of the exegesis is written in Polish; this procedure is in English.
---

# Adding or revising a pericope

Book-specific facts (siglum prefix, chapters, parts, Fathers) come from `book.toml`,
`data/delimitation.md` and the `## This book` section of `CLAUDE.md`. Content is Polish.

## Before writing

1. Read `CLAUDE.md` (conventions, honesty rules, pitfalls) and, for the prose, the
   `humanizer-pl` skill. The editorial standard applies from the first sentence.
2. Look at the benchmark: `make markdown PID=1 OUT=/tmp/pattern.md` (first pericope = measure of
   density and tone). Never write in a different register than the existing pericopes.
3. See what exists: `make list` (id, siglum, title, status). Check `data/delimitation.md`;
   boundaries are settled by agreement, do not move them on your own.
4. Pericope delimitation follows the narrative/literary unit and lectionary tradition, not equal verse counts.

## Where data lives

Code is never touched. A pericope is an entry in the `pericopes` array of one file in
`data/pericopes/`. Files are named `NN-slug.json`; `NN` follows row-id order
(`position`). **Append new files at the end; never insert in the middle** - the build
orders by file name and row ids derive from that order, so an insertion renumbers everything after it.

File layout (shared vocabulary at file level + self-contained pericope bundles):

```jsonc
{
 "books":     [["Am", "Księga Amosa", "OT", 37]],      // only NEW books (testament OT|NT)
 "verses":    {"chapter": 2, "items": [[12, "Greek text", "working translation"]]},
 "lexemes":   [["ναός", "naos", "rzeczownik", "przybytek - dom samej Obecności"]],
 "semitic":   [],                                        // terms, lang hbr|aram
 "lexeme_semitic": [], "occurrences": [], "works": [],
 "themes":    [["theme name", "description"]],          // only NEW themes
 "pericopes": [ /* bundles, see below */ ]
}
```

Existing lexemes/themes are skipped by `INSERT OR IGNORE`; do not duplicate them. Check first:
`SELECT lemma FROM lexeme`, `SELECT name FROM theme` in `build/exegesis.sqlite`.

## Pericope bundle

Required keys: `pericope`, `intro`, `blocks`, `sections`, `refs`, `patristic`, `textual`,
`theme_links`. Optional: `structure` (rendered as the "Struktura całości" subsection of
section I), `section_viii` (inserted before the last two sections), `citations`, `revision_note`.

```jsonc
{
 "pericope": {"cs": 2, "vs": 12, "ce": 2, "ve": 25,
              "title": "Purgatio templi (Oczyszczenie świątyni)",
              "motto": "Latin motto (Polish gloss)",
              "status": "in_progress", "position": 8},
 "intro": "Introductory paragraph of section I: place in the book's composition, interpretive axis.",
 "blocks": [                       // section I: text + philological analysis
  {"cs": 2, "vs": 13, "ce": 2, "ve": 15, "label": "w. 13–15",
   "greek": "full source text of the block", "transl": "full working translation",
   "units": [ ["Greek phrase", "Polish gloss", "Analysis: grammar, semantics, background. One paragraph = one thought."] ]}
 ],
 // sections II-VIII + conclusion + note, ALWAYS in this order, no Roman numerals in titles
 "sections": [
  {"type": "context",       "title": "Kontekst historyczny, językowy, kulturowy i religijny", "body": "...", "children": []},
  {"type": "theology",      "title": "Obserwacje teologiczne i filozoficzne w duchu tomistycznym", "body": "...", "children": []},
  {"type": "human_author",  "title": "Autor ludzki: kim jest i co chce przekazać", "body": "...", "children": []},
  {"type": "divine_author", "title": "Autor Boży: co Duch Święty chce przekazać", "body": "...", "children": []},
  {"type": "references",    "title": "Sieć odniesień biblijnych", "body": "...", "children": []},
  {"type": "reception",     "title": "Znaczenie w historii i liturgii Kościoła", "body": null,
   "children": [["Historia dogmatu", "..."], ["Liturgia", "..."]]},
  {"type": "patristics",    "title": "Komentarze Ojców Kościoła (catena patrum)", "body": "One sentence introducing the voices.", "children": []},
  {"type": "conclusion",    "title": "Zakończenie: intencja całości", "body": "...", "children": []},
  {"type": "note",          "title": "Nota warsztatowa", "body": "...", "children": []}
 ],
 // [anchor, book, ch_from, v_from, ch_to, v_to, label, relation, note]
 // anchor: ["pericope"] | ["section", title] | ["unit", block_label, index]
 "refs": [ [["unit", "w. 13–15", 0], "Wj", 12, 1, 12, 14, "Wj 12", "background", "why this link matters"] ],
 // [block_label, author, work_title, locus, body]
 "patristic": [ ["w. 13–15", "św. Augustyn", "In Iohannis Evangelium tractatus", "Tract. in Io. 10", "Paraphrase of the Father's thought, not a fake quotation."] ],
 // [author, locus, anchor, note, work_title]
 "citations": [],
 // [verse, lemma, problem_type, witnesses, assessment]  (or 6 elements with chapter first)
 "textual": [],
 // [theme_name, anchor]; anchor: ["pericope"] | ["block", block_label]; theme must exist or be in "themes"
 "theme_links": [ ["theme name", ["block", "w. 18–22"]] ],
 "revision_note": "Date and scope of the revision - goes to revision_log."
}
```

Enums (enforced by `CHECK`): `status` draft, in_progress, complete, needs_revision;
`section_type` philology, context, theology, human_author, divine_author, references,
patristics, reception, conclusion, note, other; `relation` quotation, allusion, typology,
parallel, contrast, elaboration, background, compare; `tradition` patristic, scholastic,
magisterium, modern, jewish, ancient_philosophy, other; `lang` hbr, aram.

**Labels match character for character.** `patristic`, `refs` with a `unit` anchor and
`theme_links` with a `block` anchor cite `blocks[*].label` exactly, including the en dash
(`w. 6–8`, not `w. 6-8`). A mismatch is a `KeyError` in `make db` - the only data error the build catches.

**Status.** Pericopes written by Claude get `in_progress`, never `complete`. Only the owner
sets `complete`, after verification against sources. A pericope under revision goes to `needs_revision`.

**Liturgy has no key of its own.** Liturgical reception is a subsection of the `reception`
section: rites, lectionary sigla, Liturgy of the Hours loci woven into prose. Roman and
Byzantine traditions separately; where a link to a feast is calendrical or homiletic rather
than lectionary, say so. Model: the "Liturgia" subsection of an existing late pericope.

## Typography and encoding

- **Greek in composed form (NFC).** No breathing or accent standing alone before a letter
  (`Ἦν` U+1F2E, not `῏Ην` U+1FCF + Η): the ligature encoder (`src/rgreekl.py`) decomposes to
  NFD and loses the base letter. Applies to `verses.items[*][1]`, `blocks[*].greek`,
  `units[*][0]`. Standalone `᾽`/`᾿` as elision mark (`δ᾽`) is fine. Editorial brackets stay in the text.
- **Quotes.** Opening `„` (U+201E), closing plain ASCII `"` (U+0022), never `”` or `’`.
  Unbalanced quotes are data errors the build does not catch.
- **Dashes.** Em dash `—` for parentheticals; en dash `–` in ranges (`w. 6–8`, `J 1,1–14`).
  No hyphen between digits (except ISO dates).
- **Quotations are inviolable.** A `„…"` passage longer than a few words is a verse, a
  liturgical formula or a Father's sentence: copy it word for word, including capitalisation.
- **File format.** `json.dumps(obj, ensure_ascii=False, indent=1)` plus a trailing newline.
  Any other formatting makes the diff cover the whole file.

## Build and checks

```bash
make db                          # database from scratch from data/
make markdown PID=<n> OUT=/tmp/check.md   # inspect one pericope
make check                       # compile sources, lint data conventions
make markdown                    # all pericopes -> build/exegesis.md
```

`make check` lints the conventions above (dashes in ranges, quotes, uncomposed Greek);
run it before committing. If `make db` passes and the export looks like the benchmark, commit.

## Quality criteria

**I (philology).** Each block has source text and a working translation. Units cover the
phrases that carry weight (not every word): grammar (tense, mood, article, case), semantics,
Semitic background - not just "the message".
**II (context).** Concrete: realia, customs, archaeology, Second Temple Judaism, targums,
Qumran. No generalities about "those times".
**III (theology).** Real Thomistic metaphysics (act/potency, essence/existence, causality,
participation, grace/nature), not pious remarks with a Latin insert. Latin terms always glossed.
**IV (human author)** asks about literary and redactional design; **V (divine author)** about
meaning for the Church and the reader today - no preaching, no second person plural.
**VI (references).** At least 6-8 references, each with a relation and a note saying what the
link is. Typology names the figure and the fulfilment.
**VII (reception).** History of dogma (if the pericope weighed in disputes), lectionary,
iconography, spirituality; concrete dates and names.
**Catena.** 3-4 voices with different emphases, each attached to the block it really concerns.
**Apparatus.** Textual notes only where the critical edition records a real problem. Invent no variants.
The "Nota warsztatowa" is not worth investment: web and PDF filter it out; it reaches only Markdown export.

## Patristic honesty

Patristic content is written from memory, not from reading the sources.

1. Paraphrase the Father's thought; quote verbatim only when sure of the wording.
2. Give the *locus* by standard numbering but treat it as a hint to verify.
3. Invent no works or homily numbers. An author without locus beats a made-up signature.
4. Watch attributions (pseudonymous works under famous names); name a doubtful work as such.
5. Do not add a Father just for the count of voices; if nobody commented on the pericope separately, say so in the note.
6. **Always** end the work summary by reminding that loci and details need checking against
   sources (Źródła Myśli Teologicznej, PSP, Migne) before publication. Same for dates of
   councils, manuscript variants and liturgical details.

## Editorial standard (Polish prose)

Detailed rules: `humanizer-pl` skill. What a pass over the whole book teaches and a single
pericope does not show:

- **A template repeated across pericopes is the worst offender.** A closing section opened
  by the same sentence in 22 pericopes is the main sign of a machine. Vary fixed openings.
- **The same aphorism must not stand in three sections.** Keep one, where it belongs.
- **Do not announce that you will get to the point - get to it** ("Warto zauważyć, że…",
  colons announcing one's own category).
- **"Not X but Y"** stays where it corrects a wrong belief; not as rhythm in every paragraph.
- **Repeating the key verse** in intro, structure and conclusion is a deliberate frame.
- After a later edit, protect: non-Latin expressions, quotations, italics (Latin, work titles),
  sigla, numbers. Edited text must be **shorter**, not longer.

## Do not

- Set status `complete`.
- Edit anything in `build/`; only `data/*.json`, then `make db`.
- Change the schema without need; if a new data layer does not fit, ask first.
- Restore a `liturgical_use` table or a `liturgy` key.
- Duplicate lexemes or themes.
- Quote or paraphrase copyrighted Polish translations.
- Run a local model over the corpus "to improve style": tried once, it flattened the author's
  diction, bloated the text by 6% and invented Greek in lexemes.

## Closing report

State what was created (numbers: blocks, units, references, catena voices), the interpretive
axis, new themes and lexemes - and the reminder to verify patristic loci against sources.
