#!/usr/bin/env python3
"""Build the text tables of data/text.sqlite (book.TEXT_DB): the source of truth
for the text of the book itself, separate from the exegesis database.

Tables rebuilt from scratch on every run (inside one transaction, so a failed
build leaves the old file intact):

    words         <- ../na/<na_module>.sqlite (book id = book.TEXT_BOOK_ID)
                     product of the ../na/db/ pipeline: Greek text with
                     apparatus marks from 02.sqlite (NA27ca), Strong numbers
                     from 01.sqlite (Reader's GNT), the Polish interlinear
                     translation from 03.sqlite (Popowski-Wojciechowski) and
                     `red`, the marker of words of Jesus (verba Christi)
    morphology    <- MorphGNT, SBLGNT edition (src/morphgnt_import.py); the
                     01.sqlite codes are Robinson's and are overwritten
    latin_verses  <- CVUL.SQLite3 (Clementine Vulgate), whitespace-normalised
                     and re-split at the Greek verse boundaries listed in
                     book.toml [[text.vulgate_splits]]
    commentaries  <- NA27ca.commentaries.SQLite3: the critical apparatus
    eusebeios     <- NA28.commentaries.SQLite3: Eusebian numbers from headings

The `spans` table (formatting layer: paragraphs, speeches, quotations, poetry)
is NOT rebuilt. It is hand-written or seeded data (`make spans`) that cannot be
regenerated from the sources, so this script leaves its rows untouched and only
creates the table (and its index) when it is absent.

Per-book settings come from book.toml: [book] text_book_id and the [text]
table (na_module, morphgnt_file, vulgate_splits). Source locations can be
overridden with the environment variables NA_DIR (default ../na) and PH4_DIR
(default ../bible-databases); MORPHGNT_DIR points at local MorphGNT files.

GRAMMAR CODES. The ../na/db/ modules carry Robinson codes (`V-PAI-3S`), while
the exegesis uses the ten-character MorphGNT notation (`v-3pai-s--`). Robinson
is NOT converted to MorphGNT: it does not distinguish middle from passive in
perfect participles, so a conversion would invent distinctions the source does
not have. The codes are taken from MorphGNT itself: morphgnt_import.py pairs
tokens by normalised Greek and overwrites the `morphology` column.

Usage:  python3 src/text_build.py
"""
import argparse
import os
import pathlib
import re
import sqlite3
import tempfile
import zipfile

import book

DB = book.TEXT_DB
BOOK_ID = book.TEXT_BOOK_ID
_TEXT_CFG = book.TEXT

NA_DIR = pathlib.Path(os.environ.get("NA_DIR", book.ROOT.parent / "na"))
PH4_DIR = pathlib.Path(os.environ.get("PH4_DIR", book.ROOT.parent / "bible-databases"))

WORDS_SOURCE = NA_DIR / f"{_TEXT_CFG.get('na_module', '')}.sqlite"
VULGATE_MODULE = "CVUL"             # CVUL.zip -> CVUL.SQLite3
APPARATUS_MODULE = "NA27ca"         # NA27ca.zip -> NA27ca.commentaries.SQLite3
EUSEBIUS_MODULE = "NA28"            # NA28.zip  -> NA28.commentaries.SQLite3
MORPHGNT_FILE = _TEXT_CFG.get("morphgnt_file", "")
VULGATE_SPLITS = _TEXT_CFG.get("vulgate_splits", [])

SCHEMA_TABLES = """
CREATE TABLE words(
  book integer,
  chapter integer,
  verse integer,
  position integer,
  text varchar(255),
  strong varchar(255),
  morphology varchar(255),
  translation varchar(255),
  red boolean default false,
  primary key (book, chapter, verse, position)
);
CREATE TABLE latin_verses(
  book integer,
  chapter integer,
  verse integer,
  text varchar(255), eusebeios int default(0),
  primary key (book, chapter, verse)
);
CREATE TABLE commentaries(
  book numeric,
  chapter_from numeric,
  verse_from numeric,
  chapter_to numeric,
  verse_to numeric,
  is_preceding numeric,
  marker text,
  text text not null default '',
  primary key (book, chapter_from, verse_from, marker)
);
"""

SCHEMA_SPANS = """
CREATE TABLE IF NOT EXISTS spans(
  id        integer PRIMARY KEY,
  book      integer NOT NULL,
  kind      text    NOT NULL CHECK (kind IN
            ('paragraph','stanza','line','speech','quotation','aside','capitals')),
  ch_from   integer NOT NULL, v_from integer NOT NULL, pos_from integer NOT NULL,
  ch_to     integer NOT NULL, v_to   integer NOT NULL, pos_to   integer NOT NULL,
  speaker   text,
  ref       text,
  relation  text CHECK (relation IS NULL OR relation IN ('quotation','allusion')),
  note      text,
  CHECK ((ch_from, v_from, pos_from) <= (ch_to, v_to, pos_to)),
  CHECK (kind NOT IN ('paragraph','stanza')
         OR (ch_from, v_from, pos_from) = (ch_to, v_to, pos_to)),
  CHECK (kind <> 'speech'    OR speaker IS NOT NULL),
  CHECK (kind <> 'quotation' OR (ref IS NOT NULL AND relation IS NOT NULL)),
  UNIQUE (book, kind, ch_from, v_from, pos_from, ch_to, v_to, pos_to, speaker, ref)
);
CREATE INDEX IF NOT EXISTS spans_from ON spans(book, ch_from, v_from);
"""

_TMP = tempfile.TemporaryDirectory()


def open_ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def module(directory, name, suffix=""):
    """A ph4 module as a path to its .SQLite3 file: unpacked or taken from a .zip."""
    fname = f"{name}{suffix}.SQLite3"
    for candidate in [directory / fname] + list(directory.glob(f"**/{fname}")):
        if candidate.exists():
            return candidate
    archive = directory / f"{name}.zip"
    if archive.exists():
        with zipfile.ZipFile(archive) as z:
            if fname in z.namelist():
                return pathlib.Path(z.extract(fname, _TMP.name))
    raise SystemExit(
        f"Module {fname} not found in {directory}.\n"
        f"Provide {name}.zip (ph4.org) or the unpacked module; "
        f"the directory is set by PH4_DIR."
    )


def normalize_latin(text):
    """Drop the space before punctuation (French style) and collapse whitespace."""
    return re.sub(r"\s+", " ", re.sub(r"\s+([;:,.!?])", r"\1", text)).strip()


def split_vulgate(latin, splits):
    """Re-split Vulgate verses to the Greek numbering.

    `latin` maps (chapter, verse) -> text; `splits` is a list of dicts with
    `chapter`, `verse` and `marker`. Latin verse `verse` of `chapter` is cut
    before the first occurrence of `marker` into verses N and N+1, and every
    later Latin verse of that chapter moves up by one (cumulatively when a
    chapter has several splits). Returns a sorted list of (chapter, verse, text).
    """
    cuts = {(s["chapter"], s["verse"]): s["marker"] for s in splits}
    rows, shift, last_chapter = [], 0, None
    for (ch, v), text in sorted(latin.items()):
        if ch != last_chapter:
            shift, last_chapter = 0, ch
        marker = cuts.get((ch, v))
        if marker is None:
            rows.append((ch, v + shift, text))
            continue
        i = text.find(marker)
        if i < 0:
            raise SystemExit(f"Vulgate {ch},{v}: split marker {marker!r} not found "
                             f"- check the Vulgate module")
        rows.append((ch, v + shift, text[:i].strip()))
        rows.append((ch, v + shift + 1, text[i:].strip()))
        shift += 1
    return rows


def load_words(cur):
    src = open_ro(WORDS_SOURCE)
    rows = src.execute(
        """SELECT book, chapter, verse, position, text, strong, morphology,
                  translation, red
             FROM words WHERE book = ? ORDER BY chapter, verse, position""",
        (BOOK_ID,)).fetchall()
    src.close()
    cur.executemany("INSERT INTO words VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def load_vulgate(cur):
    src = open_ro(module(PH4_DIR, VULGATE_MODULE))
    latin = {(c, v): normalize_latin(t) for c, v, t in src.execute(
        "SELECT chapter, verse, text FROM verses WHERE book_number = ?",
        (BOOK_ID,))}
    src.close()
    rows = split_vulgate(latin, VULGATE_SPLITS)
    cur.executemany(
        "INSERT INTO latin_verses(book, chapter, verse, text) VALUES (?,?,?,?)",
        [(BOOK_ID, ch, v, t) for ch, v, t in rows])
    return len(rows)


def load_apparatus(cur):
    src = open_ro(module(PH4_DIR, APPARATUS_MODULE, ".commentaries"))
    rows = src.execute(
        """SELECT book_number, chapter_number_from, verse_number_from,
                  chapter_number_to, verse_number_to, is_preceding, marker, text
             FROM commentaries WHERE book_number = ?""",
        (BOOK_ID,)).fetchall()
    src.close()
    # The primary key is (book, chapter_from, verse_from, marker); a collision
    # means two apparatus notes with the same mark in one verse - let it fail
    # rather than silently swallow a note.
    cur.executemany("INSERT INTO commentaries VALUES (?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def apply_morphgnt(con, cur):
    """Overwrite `morphology` with MorphGNT codes. Unpaired tokens stay without
    a code: those are places where the NA text differs from SBLGNT, so a
    MorphGNT code would be invented there."""
    import morphgnt_import as mg
    tokens = mg.load_morphgnt(MORPHGNT_FILE, os.environ.get("MORPHGNT_DIR"))
    words = mg.load_words(con, BOOK_ID)
    codes = mg.match(words, tokens)
    cur.executemany(
        """UPDATE words SET morphology = ?
            WHERE book = ? AND chapter = ? AND verse = ? AND position = ?""",
        [(code or "", BOOK_ID, w["chapter"], w["verse"], w["position"])
         for w, code in zip(words, codes)])
    return sum(1 for c in codes if c)


EUSEBIUS = re.compile(r"Eusebian section/canon number:.*?<td>(\d+)</td>", re.S)


def load_eusebius(cur):
    src = open_ro(module(PH4_DIR, EUSEBIUS_MODULE, ".commentaries"))
    n = 0
    for ch, v, text in src.execute(
            """SELECT chapter_number_from, verse_number_from, text
                 FROM commentaries WHERE book_number = ?""", (BOOK_ID,)):
        m = EUSEBIUS.search(text or "")
        if not m:
            continue
        cur.execute("""UPDATE latin_verses SET eusebeios = ?
                        WHERE book = ? AND chapter = ? AND verse = ?""",
                    (int(m.group(1)), BOOK_ID, ch, v))
        n += cur.rowcount
    src.close()
    return n


def build():
    if not _TEXT_CFG.get("na_module") or not MORPHGNT_FILE:
        raise SystemExit("book.toml has no [text] na_module / morphgnt_file.")
    if not WORDS_SOURCE.exists():
        raise SystemExit(f"Words source not found: {WORDS_SOURCE}\n"
                         f"Point NA_DIR at the NA project directory.")
    DB.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB, isolation_level=None)     # explicit transaction below
    cur = con.cursor()
    try:
        cur.execute("BEGIN")
        for table in ("words", "latin_verses", "commentaries"):
            cur.execute(f"DROP TABLE IF EXISTS {table}")
        for statement in SCHEMA_TABLES.split(";"):
            if statement.strip():
                cur.execute(statement)
        for statement in SCHEMA_SPANS.split(";"):    # keeps existing spans rows
            if statement.strip():
                cur.execute(statement)

        words = load_words(cur)
        morphology = apply_morphgnt(con, cur)
        latin = load_vulgate(cur)
        apparatus = load_apparatus(cur)
        eusebius = load_eusebius(cur)
        cur.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            cur.execute("ROLLBACK")
        raise

    chapters = cur.execute("SELECT max(chapter) FROM words").fetchone()[0]
    verses = cur.execute(
        "SELECT count(*) FROM (SELECT DISTINCT chapter, verse FROM words)").fetchone()[0]
    red = cur.execute("SELECT count(*) FROM words WHERE red = 1").fetchone()[0]
    spans = cur.execute("SELECT count(*) FROM spans").fetchone()[0]
    con.close()

    print(f"words            {words:6d}  ({verses} verses, {chapters} chapters, "
          f"{red} words of Jesus)")
    print(f"morphology       {morphology:6d}  (MorphGNT; without code {words - morphology})")
    print(f"latin_verses     {latin:6d}  (Eusebian numbers in {eusebius})")
    print(f"commentaries     {apparatus:6d}")
    print(f"spans            {spans:6d}  (preserved, not rebuilt)")
    print(f"\nOK -> {DB}")


if __name__ == "__main__":
    argparse.ArgumentParser(
        description="Rebuild words, latin_verses and commentaries in data/text.sqlite "
                    "(spans is preserved). Settings: book.toml [text]; "
                    "env NA_DIR, PH4_DIR, MORPHGNT_DIR."
    ).parse_args()
    build()
