#!/usr/bin/env python3
"""
Text formatting layer — the `spans` table in the source text database.

Principle: annotations sit ABOVE the word grid (book, chapter, verse, position),
the same grid that carries the interlinear, the `red` marker and the NA28
apparatus sigla. One layer thus serves the browser, Typst and any future full
typesetting of the text. Ranges are closed: [from, to] inclusive, and an anchor
is a triple (chapter, verse, position). Positions within a verse may have gaps,
so tuples are compared, never counted.

Kinds:
  paragraph  point  new paragraph BEFORE the anchor word
  stanza     point  stanza break (in poetic text) BEFORE the word
  line       range  one line of poetry/hymn (each line on a new line)
  speech     range  an utterance; speaker = the speaker; speeches may nest
  quotation  range  quotation from the Old Testament; ref = a siglum such as
                    "Ps 1,1", relation = quotation | allusion
  aside      range  narrator's insertion (explanation, gloss)
  capitals   range  words set in capitals (e.g. a divine name); the API applies
                    the capital letters — the word data stays untouched

The database is book.TEXT_DB (env FS_DB overrides it, to try annotations on a
copy) and the book is book.TEXT_BOOK_ID.

Usage:
  python3 src/spans.py init          # create the table (idempotent)
  python3 src/spans.py seed-red      # speech/Jezus from runs of red=1
  python3 src/spans.py seed-blocks   # paragraphs from layer-I block boundaries
                                     #   (reads book.EXEGESIS_DB; run `make build` first)
  python3 src/spans.py check         # validation + statistics
  python3 src/spans.py show CH,V     # a verse (or CH,V1-V2) with its spans
  python3 src/spans.py text CH       # a chapter (or CH,V1-V2) as plain text;
                                     #   words of Jesus in «…», sigla kept
  python3 src/spans.py lint          # partially overlapping spans

As a library (annotation scripts):
  import spans
  spans.add("quotation", spans.word(CH, V, "first"), spans.word(CH, V, "last"),
            ref="Ps 1,1", relation="quotation")
"""
import os
import pathlib
import sqlite3
import sys
import unicodedata

import book

# FS_DB allows trying annotations on a copy of the database
DB = pathlib.Path(os.environ.get("FS_DB", book.TEXT_DB))
BOOK = book.TEXT_BOOK_ID

KINDS = ("paragraph", "stanza", "line", "speech", "quotation", "aside", "capitals")
POINT_KINDS = ("paragraph", "stanza")
RELATIONS = ("quotation", "allusion")
SPEAKER_JESUS = "Jezus"     # speaker value is data (Polish)

SCHEMA = """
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


def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def init():
    con = connect()
    # A CHECK cannot be changed with ALTER in SQLite: an older table without
    # the `capitals` kind is rebuilt (data copied unchanged).
    old = con.execute("SELECT sql FROM sqlite_master WHERE name='spans'").fetchone()
    if old and "capitals" not in old[0]:
        con.executescript("ALTER TABLE spans RENAME TO spans_old; DROP INDEX IF EXISTS spans_from;")
        con.executescript(SCHEMA)
        con.execute("""INSERT INTO spans SELECT id, book, kind, ch_from, v_from, pos_from,
                       ch_to, v_to, pos_to, speaker, ref, relation, note FROM spans_old""")
        con.execute("DROP TABLE spans_old")
    con.executescript(SCHEMA)
    con.commit()
    con.close()


def _norm(s):
    """Greek without accents, case and apparatus sigla — for matching words."""
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "".join(c for c in s.replace("ς", "σ") if "α" <= c <= "ω")


def verse_words(ch, v, con=None):
    close = con is None
    con = con or connect()
    rows = con.execute("""SELECT position, text, red FROM words
                          WHERE book=? AND chapter=? AND verse=?
                          ORDER BY position""", (BOOK, ch, v)).fetchall()
    if close:
        con.close()
    return rows


def word(ch, v, form, n=1, con=None):
    """Anchor (ch, v, pos) of the n-th occurrence of `form` in the verse.
    Compared without accents and sigla. Error when the word is missing (no guessing)."""
    target = _norm(form)
    hits = [w["position"] for w in verse_words(ch, v, con) if _norm(w["text"]) == target]
    if len(hits) < n:
        raise LookupError(f"{ch},{v}: word “{form}” not found (n={n}); "
                          f"verse: {[w['text'] for w in verse_words(ch, v, con)]}")
    return (ch, v, hits[n - 1])


def first(ch, v, con=None):
    w = verse_words(ch, v, con)
    return (ch, v, w[0]["position"])


def last(ch, v, con=None):
    w = verse_words(ch, v, con)
    return (ch, v, w[-1]["position"])


def add(kind, start, end=None, speaker=None, ref=None, relation=None,
        note=None, con=None):
    """Add a span; for point kinds `end` is omitted. Idempotent."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind: {kind}")
    end = end or start
    close = con is None
    con = con or connect()
    # UNIQUE in SQLite does not equate NULLs, so idempotence is enforced here (IS)
    if con.execute("""SELECT 1 FROM spans WHERE book=? AND kind=?
                      AND ch_from=? AND v_from=? AND pos_from=?
                      AND ch_to=? AND v_to=? AND pos_to=?
                      AND speaker IS ? AND ref IS ?""",
                   (BOOK, kind, *start, *end, speaker, ref)).fetchone():
        if close:
            con.close()
        return
    con.execute("""INSERT INTO spans
        (book, kind, ch_from, v_from, pos_from, ch_to, v_to, pos_to,
         speaker, ref, relation, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (BOOK, kind, *start, *end, speaker, ref, relation, note))
    if close:
        con.commit()
        con.close()


def seed_red():
    """speech/Jezus from continuous runs of red=1 (over the whole word table)."""
    con = connect()
    con.execute("DELETE FROM spans WHERE kind='speech' AND speaker=? "
                "AND note='from red'", (SPEAKER_JESUS,))
    rows = con.execute("""SELECT chapter, verse, position, red FROM words
                          WHERE book=? ORDER BY chapter, verse, position""",
                       (BOOK,)).fetchall()
    start = end = None
    n = 0
    for w in rows + [None]:
        anchor = (w["chapter"], w["verse"], w["position"]) if w else None
        if w and w["red"]:
            start = start or anchor
            end = anchor
        elif start:
            add("speech", start, end, speaker=SPEAKER_JESUS, note="from red", con=con)
            n += 1
            start = end = None
    con.commit()
    con.close()
    print(f"seed-red: {n} utterances of Jesus")


def seed_blocks():
    """Paragraphs from the text division in layer I (philology): every commentary
    block (`w. 1–4`) starts a paragraph on the first word of its first verse.
    This is not guessing — the block division is the exegete's decision and lives
    in data/pericopes/*.json. It works only where the exegesis already exists;
    the rest of the book is annotated by hand. Rows carry `note='from blocks'`,
    so re-seeding deletes exactly its own and leaves hand-written annotations."""
    if not book.EXEGESIS_DB.exists():
        raise SystemExit(f"Exegesis database not found: {book.EXEGESIS_DB} (run make build)")
    ex = sqlite3.connect(book.EXEGESIS_DB)
    blocks = ex.execute("""SELECT DISTINCT chapter_start, verse_start
                           FROM commentary_block
                           ORDER BY chapter_start, verse_start""").fetchall()
    ex.close()
    con = connect()
    con.execute("DELETE FROM spans WHERE kind='paragraph' AND note='from blocks'")
    n = skipped = 0
    for ch, v in blocks:
        try:
            anchor = first(ch, v, con)
        except IndexError:
            skipped += 1
            continue
        add("paragraph", anchor, note="from blocks", con=con)
        n += 1
    con.commit()
    con.close()
    print(f"seed-blocks: {n} paragraphs"
          + (f", {skipped} blocks without words in the text database" if skipped else ""))


def check():
    con = connect()
    bad = 0
    words = {(r[0], r[1], r[2]) for r in con.execute(
        "SELECT chapter, verse, position FROM words WHERE book=?", (BOOK,))}
    for s in con.execute("SELECT * FROM spans ORDER BY id"):
        for anchor in ((s["ch_from"], s["v_from"], s["pos_from"]),
                       (s["ch_to"], s["v_to"], s["pos_to"])):
            if anchor not in words:
                print(f"ERROR span {s['id']} ({s['kind']}): no word {anchor}")
                bad += 1
    print("kind        count")
    for r in con.execute("SELECT kind, count(*) n FROM spans GROUP BY kind"):
        print(f"{r['kind']:<11} {r['n']}")
    con.close()
    if bad:
        raise SystemExit(f"{bad} invalid anchors")
    print("OK — all anchors exist in words")


def show(ref):
    ch, rest = ref.split(",", 1)
    lo, _, hi = rest.partition("-")
    con = connect()
    for v in range(int(lo), int(hi or lo) + 1):
        print(f"--- {ch},{v}")
        for w in verse_words(int(ch), v, con):
            marks = [f"{s['kind']}"
                     + (f":{s['speaker'] or s['ref']}" if s['speaker'] or s['ref'] else "")
                     for s in con.execute("""SELECT * FROM spans WHERE book=? AND
                       (?,?,?) BETWEEN (ch_from,v_from,pos_from) AND (ch_to,v_to,pos_to)""",
                                          (BOOK, int(ch), v, w["position"]))]
            print(f"{w['position']:>3} {w['text']:<22} {' '.join(marks)}")
    con.close()


def text(ref):
    """A chapter (`2`) or a verse range (`2,13-17`) as compact reading text for
    annotating; words of Jesus (red) in «…»."""
    ch, _, rest = ref.partition(",")
    con = connect()
    if rest:
        lo, _, hi = rest.partition("-")
        verses = range(int(lo), int(hi or lo) + 1)
    else:
        verses = [r[0] for r in con.execute(
            "SELECT DISTINCT verse FROM words WHERE book=? AND chapter=? ORDER BY verse",
            (BOOK, int(ch)))]
    for v in verses:
        parts, in_red = [], False
        for w in verse_words(int(ch), v, con):
            if w["red"] and not in_red:
                parts.append("«")
            if not w["red"] and in_red:
                parts.append("»")
            in_red = bool(w["red"])
            parts.append(w["text"])
        if in_red:
            parts.append("»")
        print(f"{ch},{v}  " + " ".join(parts).replace("« ", "«").replace(" »", "»"))
    con.close()


def lint():
    """For range kinds: two spans of the same kind must be disjoint or nested —
    partial overlap is usually an anchor error."""
    con = connect()
    issues = 0
    for kind in ("speech", "quotation", "line", "aside", "capitals"):
        sp = con.execute("""SELECT * FROM spans WHERE kind=? ORDER BY
                            ch_from, v_from, pos_from""", (kind,)).fetchall()
        for i, a in enumerate(sp):
            a0 = (a["ch_from"], a["v_from"], a["pos_from"])
            a1 = (a["ch_to"], a["v_to"], a["pos_to"])
            for b in sp[i + 1:]:
                b0 = (b["ch_from"], b["v_from"], b["pos_from"])
                b1 = (b["ch_to"], b["v_to"], b["pos_to"])
                if b0 > a1:
                    break
                if b1 > a1 and b0 > a0:       # b starts inside a and extends beyond it
                    print(f"overlap {kind}: {a['id']} {a0}-{a1} / {b['id']} {b0}-{b1}")
                    issues += 1
    for r in con.execute("""SELECT id, ch_from, v_from, pos_from FROM spans
                            WHERE kind='paragraph' GROUP BY ch_from, v_from, pos_from
                            HAVING count(*) > 1"""):
        print(f"duplicate paragraph at {r['ch_from']},{r['v_from']}")
        issues += 1
    con.close()
    print("lint: no issues" if not issues else f"lint: {issues} issues")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "check"
    if command == "init":
        init()
        print("OK — spans table ready")
    elif command == "seed-red":
        init()
        seed_red()
    elif command == "seed-blocks":
        init()
        seed_blocks()
    elif command == "check":
        check()
    elif command == "text":
        text(sys.argv[2])
    elif command == "lint":
        lint()
    elif command == "show":
        show(sys.argv[2])
    else:
        raise SystemExit(__doc__)
