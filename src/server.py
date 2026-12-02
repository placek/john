#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Web browser for the exegesis database: a very small server.

Run:    python3 src/server.py   (or: make serve)    PORT=... overrides book.toml
Then:   http://localhost:<port>

Standard library only. Databases are opened read-only: the exegesis database
(build/exegesis.sqlite) is the main connection and the source-text database
(data/text.sqlite) is ATTACHed as `source`, so one query can join exegesis
with text.

Endpoints (the static site, src/export_site.py, writes the same payloads
as api/*.json):
  /api/book         book facts from book.toml (+ download file names)
  /api/intro        introduction to the whole book
  /api/pericopes    pericope list (with siglum and `part`)
  /api/pericope?id=N
  /api/search?q=...
  /api/lexicon
  /api/themes
  /api/reading      the whole book for continuous reading (reader.html)

Static pages come from web/, downloadable artifacts (PDF/ePUB) from build/,
fonts from assets/fonts.
"""
import html
import html.parser
import http.server
import itertools
import json
import os
import re
import socketserver
import sqlite3
import unicodedata
import urllib.parse

import book

DB = book.EXEGESIS_DB
TEXT_DB = book.TEXT_DB
HAS_TEXT = TEXT_DB.exists()
PORT = int(os.environ.get("PORT", book.PORT))

# Speaker string of the spans table for the words of Jesus (data, Polish).
JESUS_SPEAKER = "Jezus"

# Downloadable artifacts: key -> file name (built into build/ by the Makefile).
DOWNLOADS = {
    "exegesis_pdf": book.out("exegesis.pdf").name,
    "exegesis_epub": book.out("exegesis.epub").name,
    "text_pdf": book.out("text.pdf").name,
    "text_epub": book.out("text.epub").name,
}
DOWNLOAD_TYPES = {".pdf": "application/pdf", ".epub": "application/epub+zip"}
# Fonts live in assets/fonts and are served at the site root.
FONT_FILES = {"/newathu.ttf": book.FONTS / "newathu.ttf",
              "/rgreek.ttf": book.FONTS / "rgreek.ttf"}

# ---- RGreekL typeface: Greek written with ligatures --------------------------
# The engine (src/rgreekl.py) and the typeface (assets/fonts/rgreek.ttf) live in
# the repository. The font is freeware by Vernon E. Kooy: it may be distributed
# and embedded in a document, but not modified or used commercially.
# Without the engine, `greek_rgreekl` is None and the browser draws plain
# Unicode Greek.
try:
    import rgreekl
    RGREEKL = (rgreekl, rgreekl.settings_from(rgreekl.build_parser().parse_args([])))
except ImportError:
    RGREEKL = None

# Diacritics written separately before a capital letter (e.g. U+1FCF before Η).
# The encoder normalizes input to NFD and such a character decomposes into a
# space plus marks, with no base letter, so breathing and circumflex are lost.
# They are composed with the next letter beforehand: U+1FCF + Η gives Ἦ
# (U+1F2E), which the encoder understands.
_DETACHED_MARKS = {}
for _cp in range(0x1FBD, 0x2000):
    _decomposed = unicodedata.normalize("NFKD", chr(_cp))
    if (len(_decomposed) > 1 and _decomposed[0] == " "
            and all(unicodedata.combining(_c) for _c in _decomposed[1:])):
        _DETACHED_MARKS[chr(_cp)] = _decomposed[1:]


def _compose_marks(text):
    result = []
    i = 0
    while i < len(text):
        char = text[i]
        following = text[i + 1] if i + 1 < len(text) else ""
        marks = _DETACHED_MARKS.get(char)
        if marks and following.isalpha():
            result.append(unicodedata.normalize("NFC", following + marks))
            i += 2
        else:
            result.append(char)
            i += 1
    return "".join(result)


def encode_rgreekl(text):
    """A verse as a list of segments [{lig, text}, ...], or None without the engine.

    Segments with lig=True are encoded for the RGreekL typeface — characters from
    Latin ranges that look like Greek only under that font. Segments with
    lig=False are NA28 editorial brackets: the font maps ( ) to breathings and
    [ ] to letters, so they must stay outside the ligature typeface. The
    criterion is the set rgreekl.ODD — exactly the characters the font keeps
    as keys.
    """
    if not RGREEKL or not text:
        return None
    module, settings = RGREEKL
    segments = []
    for ligatures, chars in itertools.groupby(_compose_marks(text),
                                              lambda c: c not in module.ODD):
        fragment = "".join(chars)
        if ligatures:
            clusters, _ = module.parse_unicode(fragment, settings["circ"])
            fragment = module.encode(clusters, settings)["text"]
        segments.append({"lig": ligatures, "text": fragment})
    return segments


# ---- database access ------------------------------------------------------------
def q(sql, args=()):
    """Query over the exegesis database (and `source.*` when the text DB exists)."""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if HAS_TEXT:
        con.execute("ATTACH DATABASE ? AS source", (f"file:{TEXT_DB}?mode=ro",))
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def qt(sql, args=()):
    """Query reaching source tables (source.*); without the text DB: no data."""
    if not HAS_TEXT:
        return []
    return q(sql, args)


class _ApparatusCleaner(html.parser.HTMLParser):
    """The apparatus in the database is HTML with links into an internal help
    system (`href="C:@1018 0"`). Only the text and a minimal set of tags is
    kept: <el> (Greek) becomes a recognizable <span>, the rest is dropped."""

    ALLOWED = {"sup", "sub", "em", "i", "b", "small"}

    def __init__(self):
        super().__init__()
        self.pieces = []
        self.stack = []          # the source may leave tags open — close them here

    def handle_starttag(self, tag, attrs):
        if tag in self.ALLOWED:
            self.pieces.append(f"<{tag}>")
            self.stack.append(tag)
        elif tag == "el":
            self.pieces.append('<span class="ap-gr">')
            self.stack.append("span")

    def handle_endtag(self, tag):
        name = "span" if tag == "el" else tag
        if name not in self.stack:
            return                       # closing tag without opening — skip
        while self.stack:                # also close what was opened inside
            opened = self.stack.pop()
            self.pieces.append(f"</{opened}>")
            if opened == name:
                break

    def handle_data(self, data):
        self.pieces.append(html.escape(data))

    def finish(self):
        self.close()
        while self.stack:
            self.pieces.append(f"</{self.stack.pop()}>")
        return " ".join("".join(self.pieces).split())


_SUP = re.compile(r"<sup>((?:(?!</?sup>).)*)</sup>")


def clean_apparatus(text):
    parser = _ApparatusCleaner()
    parser.feed(text or "")
    result = parser.finish()
    # The source sometimes loses </sup>, so after balancing, whole phrases end
    # up in superscript. A real siglum is short (75, *, ms, v.l., 1.13) —
    # longer contents are unwrapped to plain text.
    while True:
        shorter = _SUP.sub(lambda m: m.group(0) if len(m.group(1)) <= 6 else m.group(1), result)
        if shorter == result:
            return result
        result = shorter


# ---- parts of the book --------------------------------------------------------
def part_of(chapter, verse):
    """Name of the part (book.toml [[parts]]) that contains (chapter, verse):
    the last part whose `from` is <= the position."""
    name = None
    for part in book.PARTS:
        if (chapter, verse) >= tuple(part["from"]):
            name = part["name"]
    return name


# ---------------------------------------------------------------- API
def api_book():
    """Facts from book.toml for the front-end, plus download file names."""
    return {"slug": book.SLUG, "abbrev": book.ABBREV, "name": book.NAME,
            "exegesis_name": book.EXEGESIS_NAME, "greek_title": book.GREEK_TITLE,
            "chapters": book.CHAPTERS, "repo": book.REPO,
            "parts": [{"name": p["name"], "from": list(p["from"])} for p in book.PARTS],
            "downloads": dict(DOWNLOADS)}


def api_intro():
    """Introduction to the whole book: meta (title/motto/lead) + section tree."""
    meta = {r["key"]: r["value"] for r in
            q("SELECT key, value FROM meta WHERE key LIKE 'intro_%'")}
    return {
        "title": meta.get("intro_title", "Wprowadzenie"),
        "motto": meta.get("intro_motto"),
        "lead":  meta.get("intro_lead"),
        "sections": q("""SELECT id, parent_id, title, body_md, position
                         FROM intro_section ORDER BY parent_id IS NOT NULL, position"""),
    }


def api_pericopes():
    rows = q("""
        SELECT p.id, p.title, p.motto, p.status, p.chapter_start, p.verse_start,
               b.abbrev_pl || ' ' || p.chapter_start || ',' || p.verse_start ||
               '-' || CASE WHEN p.chapter_start = p.chapter_end
                           THEN p.verse_end
                           ELSE p.chapter_end || ',' || p.verse_end END AS siglum
        FROM pericope p JOIN book b ON b.id = p.book_id
        ORDER BY p.position
    """)
    for r in rows:
        r["part"] = part_of(r["chapter_start"], r.pop("verse_start"))
    return rows


def _apply_capitals(verses, interlinear, spans):
    """Span kind `capitals` (src/spans.py): words set in capital letters — e.g.
    the divine name ἐγώ εἰμι (I am). Data in the database stays untouched;
    capitals are applied only here, in the API response:
      - interlinear — the Greek form and the Polish counterpart of the word,
      - pericope text (the Greek column, also the ligature version) — matching
        a phrase built from the span's own words; when sigla split the words in
        a verse and the phrase is not found, the verse is left as is
        (no guessing)."""
    ranges = [((s["ch_from"], s["v_from"], s["pos_from"]), (s["ch_to"], s["v_to"], s["pos_to"]))
              for s in spans if s["kind"] == "capitals"]
    if not ranges:
        return
    sigla = re.compile(r"[°˸⸀-⸟][¹²³]?|[·,.;:?!]")
    for start, end in ranges:
        words = [w for w in interlinear
                 if start <= (w["chapter"], w["verse"], w["position"]) <= end]
        for w in words:
            w["text"] = w["text"].upper()
            if w.get("translation"):
                w["translation"] = w["translation"].upper()
        for (ch, v) in {(w["chapter"], w["verse"]) for w in words}:
            phrase = " ".join(sigla.sub("", w["text"].lower()).strip()
                              for w in words if (w["chapter"], w["verse"]) == (ch, v)).strip()
            for verse in verses:
                if (verse["chapter"], verse["verse_num"]) == (ch, v) and phrase in verse["text_greek"]:
                    verse["text_greek"] = verse["text_greek"].replace(phrase, phrase.upper(), 1)
                    verse["greek_rgreekl"] = encode_rgreekl(verse["text_greek"])


def api_pericope(pid):
    head = q("""SELECT p.*, b.abbrev_pl FROM pericope p
                JOIN book b ON b.id = p.book_id WHERE p.id = ?""", (pid,))
    if not head:
        return None
    head = head[0]

    # the verse range is compared as (chapter, verse) pairs — a pericope may
    # cross a chapter boundary
    span = (head["book_id"], head["chapter_start"], head["verse_start"],
            head["chapter_end"], head["verse_end"])
    text_span = (book.TEXT_BOOK_ID, head["chapter_start"], head["verse_start"],
                 head["chapter_end"], head["verse_end"])

    verses = q("""SELECT v.chapter, v.verse_num, v.text_greek, v.text_working_pl
                  FROM verse v
                  WHERE v.book_id = ?
                    AND (v.chapter, v.verse_num) BETWEEN (?, ?) AND (?, ?)
                  ORDER BY v.chapter, v.verse_num""", span)
    for v in verses:
        v["greek_rgreekl"] = encode_rgreekl(v["text_greek"])

    sections = q("""SELECT id, parent_id, section_type, title, body_md, position
                    FROM section WHERE pericope_id = ?
                    ORDER BY position, id""", (pid,))

    blocks = q("""SELECT cb.id, cb.section_id, cb.label, cb.greek_text,
                         cb.working_translation_pl, cb.position,
                         cb.chapter_start, cb.verse_start,
                         cb.chapter_end, cb.verse_end
                  FROM commentary_block cb
                  JOIN section s ON s.id = cb.section_id
                  WHERE s.pericope_id = ? ORDER BY cb.position""", (pid,))

    units = q("""SELECT au.id, au.block_id, au.phrase_greek,
                        au.phrase_translation_pl, au.body_md, au.position
                 FROM analysis_unit au
                 JOIN commentary_block cb ON cb.id = au.block_id
                 JOIN section s ON s.id = cb.section_id
                 WHERE s.pericope_id = ? ORDER BY au.position""", (pid,))

    catena = q("""SELECT cb.label, w.author, w.title AS work_title,
                         w.title_pl, pc.locus, pc.body_md
                  FROM patristic_comment pc
                  JOIN work w ON w.id = pc.work_id
                  JOIN commentary_block cb ON cb.id = pc.block_id
                  JOIN section s ON s.id = cb.section_id
                  WHERE s.pericope_id = ?
                  ORDER BY cb.position, pc.position""", (pid,))

    # references may hang on the pericope, a section or an analysis unit
    refs = q("""SELECT sr.target_label, sr.relation, sr.note_md,
                       CASE WHEN sr.pericope_id IS NOT NULL THEN 'perykopa'
                            WHEN sr.section_id  IS NOT NULL THEN sec.title
                            ELSE 'analiza ' || cb.label END AS anchor
                FROM scripture_ref sr
                LEFT JOIN section sec ON sec.id = sr.section_id
                LEFT JOIN analysis_unit au ON au.id = sr.analysis_unit_id
                LEFT JOIN commentary_block cb ON cb.id = au.block_id
                LEFT JOIN section s2 ON s2.id = cb.section_id
                WHERE sr.pericope_id = ? OR sec.pericope_id = ? OR s2.pericope_id = ?
                ORDER BY sr.id""", (pid, pid, pid))

    textual = q("""SELECT v.chapter, v.verse_num, tn.lemma_text, tn.issue,
                          tn.readings_md, tn.assessment_md
                   FROM textual_note tn JOIN verse v ON v.id = tn.verse_id
                   WHERE v.book_id = ?
                     AND (v.chapter, v.verse_num) BETWEEN (?, ?) AND (?, ?)
                   ORDER BY v.chapter, v.verse_num""", span)

    # lexemes occurring in the pericope — for dictionary notes next to blocks
    lexemes = q("""SELECT l.lemma, l.translit, l.pos, l.gloss_pl,
                          lo.form_in_text, v.chapter, v.verse_num
                   FROM lexeme_occurrence lo
                   JOIN lexeme l ON l.id = lo.lexeme_id
                   JOIN verse v ON v.id = lo.verse_id
                   WHERE v.book_id = ?
                     AND (v.chapter, v.verse_num) BETWEEN (?, ?) AND (?, ?)
                   ORDER BY v.chapter, v.verse_num, l.lemma""", span)

    # Greek-Polish interlinear from the source DB: word by word, with Strong's
    # code, morphology and the `red` flag (words of Jesus)
    interlinear = qt("""SELECT chapter, verse, position, text, translation,
                               strong, morphology, red
                        FROM source.words
                        WHERE book = ?
                          AND (chapter, verse) BETWEEN (?, ?) AND (?, ?)
                        ORDER BY chapter, verse, position""", text_span)

    # text formatting layer (src/spans.py): paragraphs, speeches, OT quotations,
    # poetry, narrator asides — ranges over the word grid. An older text DB
    # without the `spans` table simply gives no formatting.
    try:
        spans = qt("""SELECT id, kind, ch_from, v_from, pos_from, ch_to, v_to, pos_to,
                             speaker, ref, relation, note
                      FROM source.spans
                      WHERE book = ?
                        AND (ch_to, v_to) >= (?, ?) AND (ch_from, v_from) <= (?, ?)
                      ORDER BY ch_from, v_from, pos_from, ch_to DESC, v_to DESC, pos_to DESC""",
                   (book.TEXT_BOOK_ID, head["chapter_start"], head["verse_start"],
                    head["chapter_end"], head["verse_end"]))
    except sqlite3.OperationalError:
        spans = []

    # Vulgate — the third column of parallel text
    latin = qt("""SELECT chapter, verse, text
                  FROM source.latin_verses
                  WHERE book = ?
                    AND (chapter, verse) BETWEEN (?, ?) AND (?, ?)
                  ORDER BY chapter, verse""", text_span)

    # NA28 critical apparatus (commentaries) — entries keyed by the marker woven
    # into the Greek text of the interlinear (e.g. °, ⸀, ⸂)
    apparatus = [{"chapter": r["chapter_from"], "verse": r["verse_from"],
                  "marker": r["marker"], "text": clean_apparatus(r["text"])}
                 for r in qt("""SELECT chapter_from, verse_from, marker, text
                                FROM source.commentaries
                                WHERE book = ?
                                  AND (chapter_from, verse_from) BETWEEN (?, ?) AND (?, ?)
                                ORDER BY chapter_from, verse_from, marker""", text_span)]

    themes = q("""SELECT DISTINCT t.name FROM theme_link tl
                  JOIN theme t ON t.id = tl.theme_id
                  LEFT JOIN section s  ON s.id  = tl.section_id
                  LEFT JOIN commentary_block cb ON cb.id = tl.block_id
                  LEFT JOIN section s2 ON s2.id = cb.section_id
                  LEFT JOIN analysis_unit au ON au.id = tl.analysis_unit_id
                  LEFT JOIN commentary_block cb2 ON cb2.id = au.block_id
                  LEFT JOIN section s3 ON s3.id = cb2.section_id
                  WHERE tl.pericope_id = ? OR s.pericope_id = ?
                     OR s2.pericope_id = ? OR s3.pericope_id = ?
                  ORDER BY t.name""", (pid, pid, pid, pid))

    _apply_capitals(verses, interlinear, spans)

    head["part"] = part_of(head["chapter_start"], head["verse_start"])
    return {"head": head, "verses": verses, "sections": sections,
            "blocks": blocks, "units": units, "catena": catena,
            "refs": refs, "textual": textual,
            "lexemes": lexemes, "interlinear": interlinear, "spans": spans,
            "apparatus": apparatus, "latin": latin,
            "themes": [t["name"] for t in themes]}


def api_search(term):
    term = term.strip()
    if not term:
        return []
    rows = q("""SELECT entity, entity_id,
                       snippet(fts_content, 0, '<mark>', '</mark>', '…', 18) AS snip
                FROM fts_content WHERE fts_content MATCH ? LIMIT 60""", (f'"{term}"',))
    out = []
    for r in rows:
        loc = locate(r["entity"], r["entity_id"])
        if loc:
            out.append({**loc, "snippet": r["snip"], "entity": r["entity"]})
    return out


def locate(entity, eid):
    """Finds the pericope and a label for an FTS hit. The `where` labels are
    Polish reader-facing text."""
    if entity == "analysis_unit":
        r = q("""SELECT s.pericope_id AS pid, p.title, cb.label
                 FROM analysis_unit au JOIN commentary_block cb ON cb.id = au.block_id
                 JOIN section s ON s.id = cb.section_id
                 JOIN pericope p ON p.id = s.pericope_id WHERE au.id = ?""", (eid,))
        if r:
            return {"pericope_id": r[0]["pid"], "pericope": r[0]["title"],
                    "where": f"analiza {r[0]['label']}"}
    elif entity == "patristic_comment":
        r = q("""SELECT s.pericope_id AS pid, p.title, cb.label, w.author
                 FROM patristic_comment pc JOIN commentary_block cb ON cb.id = pc.block_id
                 JOIN section s ON s.id = cb.section_id
                 JOIN pericope p ON p.id = s.pericope_id
                 JOIN work w ON w.id = pc.work_id WHERE pc.id = ?""", (eid,))
        if r:
            return {"pericope_id": r[0]["pid"], "pericope": r[0]["title"],
                    "where": f"katena {r[0]['label']} — {r[0]['author']}"}
    elif entity == "section":
        r = q("""SELECT s.pericope_id AS pid, p.title, s.title AS stitle
                 FROM section s JOIN pericope p ON p.id = s.pericope_id
                 WHERE s.id = ?""", (eid,))
        if r:
            return {"pericope_id": r[0]["pid"], "pericope": r[0]["title"],
                    "where": (r[0]["stitle"] or "sekcja")[:60]}
    elif entity == "commentary_block":
        r = q("""SELECT s.pericope_id AS pid, p.title, cb.label
                 FROM commentary_block cb JOIN section s ON s.id = cb.section_id
                 JOIN pericope p ON p.id = s.pericope_id WHERE cb.id = ?""", (eid,))
        if r:
            return {"pericope_id": r[0]["pid"], "pericope": r[0]["title"],
                    "where": f"tekst {r[0]['label']}"}
    elif entity == "lexeme":
        r = q("SELECT lemma FROM lexeme WHERE id = ?", (eid,))
        if r:
            return {"pericope_id": None, "pericope": "Leksykon",
                    "where": r[0]["lemma"]}
    return None


def api_lexicon():
    return q("""SELECT l.lemma, l.translit, l.pos, l.gloss_pl,
                       group_concat(v.chapter || ',' || v.verse_num, '; ') AS places
                FROM lexeme l
                LEFT JOIN lexeme_occurrence lo ON lo.lexeme_id = l.id
                LEFT JOIN verse v ON v.id = lo.verse_id
                GROUP BY l.id HAVING places IS NOT NULL
                ORDER BY l.lemma""")


def api_themes():
    # Each theme is expanded to the pericopes it touches — a theme anchor
    # (theme_link) hangs on a pericope, section, block or analysis unit, so the
    # pericope is reached through COALESCE over the whole chain.
    rows = q("""
        SELECT t.id AS theme_id, t.name, t.description_md,
               p.id AS pericope_id, p.position, p.title,
               b.abbrev_pl || ' ' || p.chapter_start || ',' || p.verse_start ||
               '-' || CASE WHEN p.chapter_start = p.chapter_end
                           THEN p.verse_end
                           ELSE p.chapter_end || ',' || p.verse_end END AS siglum
        FROM theme t
        LEFT JOIN theme_link tl ON tl.theme_id = t.id
        LEFT JOIN section s   ON s.id  = tl.section_id
        LEFT JOIN commentary_block cb  ON cb.id  = tl.block_id
        LEFT JOIN section s2  ON s2.id = cb.section_id
        LEFT JOIN analysis_unit au ON au.id = tl.analysis_unit_id
        LEFT JOIN commentary_block cb2 ON cb2.id = au.block_id
        LEFT JOIN section s3  ON s3.id = cb2.section_id
        LEFT JOIN pericope p ON p.id = COALESCE(tl.pericope_id, s.pericope_id,
                                                s2.pericope_id, s3.pericope_id)
        LEFT JOIN book b ON b.id = p.book_id
        ORDER BY t.name, p.position, p.id""")
    themes, by_id = [], {}
    for r in rows:
        theme = by_id.get(r["theme_id"])
        if theme is None:
            theme = {"name": r["name"], "description_md": r["description_md"],
                     "pericopes": [], "_pid": {}}
            by_id[r["theme_id"]] = theme
            themes.append(theme)
        pid = r["pericope_id"]
        if pid is None:
            continue
        entry = theme["_pid"].get(pid)
        if entry is None:
            entry = {"id": pid, "siglum": r["siglum"], "title": r["title"], "n": 0}
            theme["_pid"][pid] = entry
            theme["pericopes"].append(entry)
        entry["n"] += 1
    for theme in themes:
        theme.pop("_pid")
        theme["links"] = sum(e["n"] for e in theme["pericopes"])
    return themes


_NA28_SIGLA = re.compile(r"([°˸⸀-⸟][¹²³]?)")


def word_segments(text):
    """A word as a list of segments for reader.html, or None without the engine.
    Each segment is a string with a kind prefix: `s` — an NA28 apparatus sign
    (stays Unicode, because it is a button), `l` — Greek encoded for RGreekL,
    `n` — characters that must stay outside the ligature typeface (editorial
    brackets). Encoding word by word gives the same as encoding the whole verse
    (checked on every verse), so sigla can be split off without losing ligatures."""
    if not RGREEKL:
        return None
    segments = []
    for piece in _NA28_SIGLA.split(text):
        if not piece:
            continue
        if _NA28_SIGLA.fullmatch(piece):
            segments.append("s" + piece)
            continue
        for seg in encode_rgreekl(piece.strip()) or []:
            if seg["text"]:
                segments.append(("l" if seg["lig"] else "n") + seg["text"])
    return segments


def api_reading():
    """The whole book for continuous reading (reader.html): per pericope only the
    NA28 words, formatting spans and apparatus — no commentary, so it stays light.
    Words: [chapter, verse, position, text, segments|None]; spans: [kind, ch1, v1,
    pos1, ch2, v2, pos2, speaker, ref, relation]; apparatus: [chapter, verse,
    marker, text]."""
    result = []
    for p in api_pericopes():
        d = api_pericope(p["id"])
        result.append({
            "id": p["id"], "title": p["title"], "siglum": p["siglum"], "part": p["part"],
            "words": [[w["chapter"], w["verse"], w["position"], w["text"],
                       word_segments(w["text"])] for w in d["interlinear"]],
            "spans": [[s["kind"], s["ch_from"], s["v_from"], s["pos_from"],
                       s["ch_to"], s["v_to"], s["pos_to"],
                       s["speaker"], s["ref"], s["relation"]] for s in d["spans"]],
            "apparatus": [[a["chapter"], a["verse"], a["marker"], a["text"]]
                          for a in d["apparatus"]],
        })
    return result


ROUTES = {
    "/api/book":      lambda p: api_book(),
    "/api/reading":   lambda p: api_reading(),
    "/api/intro":     lambda p: api_intro(),
    "/api/pericopes": lambda p: api_pericopes(),
    "/api/pericope":  lambda p: api_pericope(int(p.get("id", ["1"])[0])),
    "/api/search":    lambda p: api_search(p.get("q", [""])[0]),
    "/api/lexicon":   lambda p: api_lexicon(),
    "/api/themes":    lambda p: api_themes(),
}


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(book.WEB), **kwargs)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ROUTES:
            try:
                data = ROUTES[parsed.path](urllib.parse.parse_qs(parsed.query))
                payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:  # a readable error instead of a stack trace in the browser
                payload = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(payload)
            return
        # assets outside web/: PDF/ePUB downloads (build/) and fonts (assets/fonts)
        if self._serve_external(parsed.path, headers_only=False):
            return
        if parsed.path == "/":
            self.path = "/index.html"
        elif parsed.path == "/reader":
            self.path = "/reader.html"
        return super().do_GET()

    def do_HEAD(self):
        # reader.html checks with HEAD whether the downloads exist
        parsed = urllib.parse.urlparse(self.path)
        if self._serve_external(parsed.path, headers_only=True):
            return
        return super().do_HEAD()

    def _serve_external(self, request_path, headers_only):
        """Files living outside web/ (PDF, ePUB, fonts). True if the request was handled."""
        name = request_path.lstrip("/")
        if request_path in FONT_FILES:
            path, ctype = FONT_FILES[request_path], "font/ttf"
        elif name in DOWNLOADS.values():
            path, ctype = book.BUILD / name, DOWNLOAD_TYPES[os.path.splitext(name)[1]]
        else:
            return False
        if not path.exists():
            self.send_error(404, f"Missing {path.name}")
            return True
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if not headers_only:
            self.wfile.write(data)
        return True

    def log_message(self, fmt, *args):
        pass  # quiet console


if __name__ == "__main__":
    if not DB.exists():
        raise SystemExit(f"Missing database: {DB}\nRun first: make build")
    socketserver.TCPServer.allow_reuse_address = True  # allow rebinding the port after a restart
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        print(f"{book.EXEGESIS_NAME} — server running:  http://localhost:{PORT}")
        print("Stop: Ctrl+C")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
