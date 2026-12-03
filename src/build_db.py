#!/usr/bin/env python3
"""Build build/exegesis.sqlite from the source files in data/.

This file is the build mechanism ONLY. All content (schema and data) lives
elsewhere:

    data/schema.sql          database schema (DDL)
    data/introduction.json   introduction to the whole book (meta + intro_section)
    data/pericopes/NN-*.json one file per group of pericopes, ordered by name

Run:     python3 src/build_db.py
Result:  build/exegesis.sqlite (always built from scratch)

Every pericope file has the same structure: vocabulary shared at file level
(books, verses, lexemes, semitic, occurrences, works, themes) plus a list of
self-contained pericopes. Insertion order follows file-name order, so row ids
are stable.
"""
import json
import pathlib
import sqlite3

import book

DB = book.EXEGESIS_DB
SCHEMA = book.SCHEMA

# The title of section I is the structural skeleton of every pericope (data, not code).
SECTION_I_TITLE = ("Tekst grecki (Nestle-Aland, wyd. 28) z przekładem "
                   "roboczym i analizą filologiczną")

TABLES = ["intro_section", "book", "verse", "pericope", "section", "commentary_block",
          "analysis_unit", "lexeme", "semitic_term", "lexeme_semitic",
          "lexeme_occurrence", "scripture_ref", "work", "citation",
          "patristic_comment", "textual_note",
          "theme", "theme_link"]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def insert_pericope(cur, bundle, chapter, resolve):
    """Insert one pericope together with all of its content."""
    book_of, verse_of, work_of, theme_of = resolve
    pdata = bundle["pericope"]
    cur.execute("""INSERT INTO pericope(book_id, chapter_start, verse_start, chapter_end,
                   verse_end, title, motto, status, position, source_url)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (book_of(pdata.get("book", book.ABBREV)), pdata["cs"], pdata["vs"], pdata["ce"], pdata["ve"],
                 pdata["title"], pdata["motto"], pdata["status"], pdata["position"], pdata.get("source_url")))
    pid = cur.lastrowid

    section_id, block_id, unit_id = {}, {}, {}

    def add_section(stype, title, body, parent, pos):
        cur.execute("""INSERT INTO section(pericope_id, parent_id, section_type, title, body_md, position)
                       VALUES (?,?,?,?,?,?)""", (pid, parent, stype, title, body, pos))
        section_id[title] = cur.lastrowid
        return cur.lastrowid

    # Section I: Greek text + verse blocks + analysis units
    section1 = add_section("philology", SECTION_I_TITLE, bundle["intro"], None, 1)
    for bpos, b in enumerate(bundle["blocks"], start=1):
        cur.execute("""INSERT INTO commentary_block(section_id, chapter_start, verse_start,
                       chapter_end, verse_end, label, greek_text, working_translation_pl, position)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (section1, b["cs"], b["vs"], b["ce"], b["ve"], b["label"], b["greek"], b["transl"], bpos))
        block_id[b["label"]] = cur.lastrowid
        for upos, (phr, phr_pl, body) in enumerate(b["units"]):
            cur.execute("""INSERT INTO analysis_unit(block_id, phrase_greek, phrase_translation_pl,
                           body_md, position) VALUES (?,?,?,?,?)""",
                        (block_id[b["label"]], phr, phr_pl, body.strip(), upos))
            unit_id[(b["label"], upos)] = cur.lastrowid
    if "structure" in bundle:
        add_section("philology", "Struktura całości", bundle["structure"].strip(), section1, 99)

    # Sections II.. (when present, section_viii is inserted before the last two)
    sections = bundle["sections"]
    if "section_viii" in bundle:
        sections = sections[:-2] + [bundle["section_viii"]] + sections[-2:]
    for spos, s in enumerate(sections, start=2):
        top = add_section(s["type"], s["title"], s["body"], None, spos)
        for cpos, (ct, cb) in enumerate(s["children"], start=1):
            add_section(s["type"], ct, cb.strip(), top, cpos)

    def source_cols(src):
        if src[0] == "pericope":
            return pid, None, None
        if src[0] == "section":
            return None, section_id[src[1]], None
        if src[0] == "unit":
            return None, None, unit_id[(src[1], src[2])]
        raise ValueError(src)

    for src, tb, cs, vs, ce, ve, label, rel, note in bundle["refs"]:
        sp, ss, su = source_cols(src)
        cur.execute("""INSERT INTO scripture_ref(pericope_id, section_id, analysis_unit_id,
                       target_book_id, target_chapter_start, target_verse_start,
                       target_chapter_end, target_verse_end, target_label, relation, note_md)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (sp, ss, su, book_of(tb), cs, vs, ce, ve, label, rel, note))

    for author, locus, src, note, title in bundle.get("citations", []):
        sp, ss, su = source_cols(src)
        cur.execute("""INSERT INTO citation(work_id, locus, pericope_id, section_id,
                       analysis_unit_id, note_md) VALUES (?,?,?,?,?,?)""",
                    (work_of(author, title), locus, sp, ss, su, note))

    block_position = {}
    for blabel, author, wtitle, locus, body in bundle["patristic"]:
        block_position[blabel] = block_position.get(blabel, 0) + 1
        cur.execute("""INSERT INTO patristic_comment(work_id, block_id, locus, body_md, position)
                       VALUES (?,?,?,?,?)""",
                    (work_of(author, wtitle), block_id[blabel], locus, body.strip(),
                     block_position[blabel]))

    # a note is [verse no., ...] in the file chapter or [chapter, verse no., ...]
    for item in bundle["textual"]:
        note_chapter, vn, lemma, issue, readings, assessment = (
            item if len(item) == 6 else (chapter, *item))
        cur.execute("""INSERT INTO textual_note(verse_id, lemma_text, issue, readings_md, assessment_md)
                       VALUES (?,?,?,?,?)""", (verse_of(note_chapter, vn), lemma, issue, readings, assessment))

    for name, link in bundle["theme_links"]:
        cols = {"pericope_id": None, "section_id": None, "block_id": None, "analysis_unit_id": None}
        if link[0] == "pericope":
            cols["pericope_id"] = pid
        elif link[0] == "section":
            cols["section_id"] = section_id[link[1]]
        elif link[0] == "block":
            cols["block_id"] = block_id[link[1]]
        elif link[0] == "unit":
            cols["analysis_unit_id"] = unit_id[(link[1], link[2])]
        cur.execute("""INSERT INTO theme_link(theme_id, pericope_id, section_id, block_id, analysis_unit_id)
                       VALUES (?,?,?,?,?)""",
                    (theme_of(name), cols["pericope_id"], cols["section_id"],
                     cols["block_id"], cols["analysis_unit_id"]))

    note = bundle.get("revision_note")
    if not note:
        note = f"Dodano perykopę {pdata['title']} ({book.ABBREV} {pdata['cs']},{pdata['vs']}-{pdata['ve']}) z kateną"
    cur.execute("INSERT INTO revision_log(entity, entity_id, note) VALUES (?,?,?)",
                ("pericope", pid, note))


def insert_phase(cur, data):
    """Insert the shared vocabulary and all pericopes of one file."""
    def book_of(ab):
        return cur.execute("SELECT id FROM book WHERE abbrev_pl=?", (ab,)).fetchone()[0]

    def lex_of(lemma):
        return cur.execute("SELECT id FROM lexeme WHERE lemma=?", (lemma,)).fetchone()[0]

    def sem_of(tr):
        return cur.execute("SELECT id FROM semitic_term WHERE translit=?", (tr,)).fetchone()[0]

    def verse_of(chapter, vn):
        return cur.execute("SELECT id FROM verse WHERE chapter=? AND verse_num=?",
                           (chapter, vn)).fetchone()[0]

    def work_of(author, title):
        # `IS` is NULL-safe: some works have only an author (title=None)
        return cur.execute("SELECT id FROM work WHERE author IS ? AND title IS ?",
                           (author, title)).fetchone()[0]

    def theme_of(name):
        return cur.execute("SELECT id FROM theme WHERE name=?", (name,)).fetchone()[0]

    for key, value in data.get("meta", []):
        cur.execute("INSERT INTO meta(key, value) VALUES (?,?)", (key, value))

    for ab, nm, tst, ordn in data["books"]:
        cur.execute("INSERT OR IGNORE INTO book(abbrev_pl, name_pl, testament, canon_order) VALUES (?,?,?,?)",
                    (ab, nm, tst, ordn))

    chapter = data["verses"]["chapter"]
    # a verse item is [no., greek, translation] in the file chapter or
    # [chapter, no., greek, translation] for pericopes crossing a chapter boundary
    for item in data["verses"]["items"]:
        ch, vn, gk, pl = item if len(item) == 4 else (chapter, *item)
        cur.execute("INSERT INTO verse(book_id, chapter, verse_num, text_greek, text_working_pl) VALUES (?,?,?,?,?)",
                    (book_of(book.ABBREV), ch, vn, gk, pl))

    for lemma, tr, pos, gl in data["lexemes"]:
        cur.execute("INSERT OR IGNORE INTO lexeme(lemma, translit, pos, gloss_pl) VALUES (?,?,?,?)",
                    (lemma, tr, pos, gl))

    for term, tr, lang, gl in data["semitic"]:
        cur.execute("INSERT OR IGNORE INTO semitic_term(term, translit, lang, gloss_pl) VALUES (?,?,?,?)",
                    (term, tr, lang, gl))

    for lemma, sem_tr, note in data.get("lexeme_semitic", []):
        cur.execute("INSERT OR IGNORE INTO lexeme_semitic(lexeme_id, semitic_id, relation_note) VALUES (?,?,?)",
                    (lex_of(lemma), sem_of(sem_tr), note))

    # an occurrence is [lemma, verse no., form] in the file chapter or
    # [lemma, chapter, verse no., form] — same convention as verse items
    for item in data["occurrences"]:
        lemma, verse_chapter, vn, form = item if len(item) == 4 else (item[0], chapter, item[1], item[2])
        cur.execute("INSERT INTO lexeme_occurrence(lexeme_id, verse_id, form_in_text) VALUES (?,?,?)",
                    (lex_of(lemma), verse_of(verse_chapter, vn), form))

    for author, title, title_pl, century, trad in data["works"]:
        cur.execute("INSERT OR IGNORE INTO work(author, title, title_pl, century, tradition) VALUES (?,?,?,?,?)",
                    (author, title, title_pl, century, trad))

    for name, desc in data["themes"]:
        cur.execute("INSERT OR IGNORE INTO theme(name, description_md) VALUES (?,?)", (name, desc))

    resolve = (book_of, verse_of, work_of, theme_of)
    for bundle in data["pericopes"]:
        insert_pericope(cur, bundle, chapter, resolve)


def insert_intro(cur, data):
    """Introduction to the whole book: meta (title/motto/lead) + intro_section tree."""
    intro = data["intro"]
    for key in ("title", "motto", "lead"):
        cur.execute("INSERT INTO meta(key, value) VALUES (?,?)",
                    (f"intro_{key}", intro[key]))
    for spos, s in enumerate(intro["sections"], start=1):
        cur.execute("""INSERT INTO intro_section(parent_id, title, body_md, position)
                       VALUES (NULL,?,?,?)""", (s["title"], s["body"].strip(), spos))
        top = cur.lastrowid
        for cpos, (ct, cb) in enumerate(s.get("children", []), start=1):
            cur.execute("""INSERT INTO intro_section(parent_id, title, body_md, position)
                           VALUES (?,?,?,?)""", (top, ct, cb.strip(), cpos))


def build():
    DB.parent.mkdir(exist_ok=True)
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    cur = con.cursor()

    insert_intro(cur, load(book.INTRODUCTION))
    for path in sorted(book.PERICOPES.glob("*.json")):
        insert_phase(cur, load(path))

    con.commit()
    for t in TABLES:
        n = cur.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        print(f"{t:20s} {n:4d}")
    con.close()
    print(f"\nOK -> {DB}")


if __name__ == "__main__":
    if not SCHEMA.exists():
        raise SystemExit(f"Schema not found: {SCHEMA}")
    build()
