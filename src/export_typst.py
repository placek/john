#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Export of the exegesis to Typst: pericopes + themes, ready for `typst compile`.

Run:     python3 src/export_typst.py   (needs the built database: make db)
Output:  build/exegesis.typ  ->  typst compile --font-path assets/fonts build/exegesis.typ build/<slug>-exegesis.pdf

Same rule as export_site.py: no second implementation of the API. It imports
server.py and uses the same functions (api_pericope, api_themes, ...), so the
content is identical to the web browser. Formatting is standard (default
headings, New Athena Unicode); the only custom element is the interlinear
card with Strong's number and morphology (MorphGNT).
"""
import html.parser
import re

import book
import server

OUT = book.BUILD / "exegesis.typ"

# NA28 apparatus signs woven into the Greek text: dropped in print
SIGNS = re.compile("[°˸⸀-⸟][¹²³]?")

# Family name declared inside assets/fonts/rgreek.ttf
RGREEKL_FAMILY = "Rgreekl2"


def strip_signs(s):
    return SIGNS.sub("", s or "").strip()


# ---- escaping / markdown -> Typst ---------------------------------------------
def esc(s):
    """Escape Typst special characters in content mode (not asterisks —
    md() handles those)."""
    s = (s or "")
    for a, b in (("\\", "\\\\"), ("#", "\\#"), ("[", "\\["), ("]", "\\]"),
                 ("$", "\\$"), ("`", "\\`"), ("_", "\\_"), ("<", "\\<"),
                 (">", "\\>"), ("@", "\\@"), ("~", "\\~")):
        s = s.replace(a, b)
    return s


def md(s):
    """body_md -> Typst content: paragraphs, **bold**, *italic*."""
    if not s:
        return ""
    paragraphs = []
    for chunk in re.split(r"\n\n+", s.strip()):
        t = esc(chunk).replace("\n", " ")
        t = re.sub(r"\*\*(.+?)\*\*", lambda m: "#strong[" + m.group(1) + "]", t)
        t = re.sub(r"\*(.+?)\*", lambda m: "#emph[" + m.group(1) + "]", t)
        t = t.replace("*", "\\*")
        paragraphs.append(t)
    return "\n\n".join(paragraphs)


def q(s):
    """Typst string literal (no dash/quote substitutions)."""
    return '"' + (s or "").replace("\\", "\\\\").replace('"', '\\"') + '"'


def morph_code(code):
    """Compact MorphGNT code: without trailing hyphens."""
    return (code or "").rstrip("-")


def verse_label(d, ch, v):
    h = d["head"]
    return f"{ch},{v}" if h["chapter_start"] != h["chapter_end"] else str(v)


class _ApparatusText(html.parser.HTMLParser):
    """The NA28 apparatus comes from server.py as trimmed HTML (sup, em,
    span.ap-gr ...). Flatten it to plain text: witnesses stay whole, only
    without raising numbers to superscript. No function calls are emitted, so
    a notation bracket (e.g. "(β)") cannot fuse into a chain of Typst calls."""

    def __init__(self):
        super().__init__()
        self.buf = []

    def handle_data(self, data):
        # the apparatus is not markdown — a witness asterisk (ℵ*, D*, B*) is literal
        self.buf.append(esc(data).replace("*", "\\*"))

    def result(self):
        return " ".join("".join(self.buf).split())


def apparatus_text(s):
    p = _ApparatusText()
    p.feed(s or "")
    p.close()
    return p.result()


# ---- preamble -------------------------------------------------------------------
PREAMBLE = r"""// GENERATED FILE — python3 src/export_typst.py. Do not edit by hand.
#let verba    = rgb("#7a1f1f")   // verba Christi — only in the interlinear
#let heading-blue = rgb("#1f5a8f")   // headings — bold, bluish
#let versenum = rgb("#c0392b")   // verse numbers (interlinear and NA28 apparatus)

#set document(title: %(title)s)
#set page(paper: "a4", margin: (x: 2.1cm, top: 2.4cm, bottom: 2cm),
  numbering: "1", number-align: center,
  header: context {
    // running header: title of the current pericope (last H1/H2 heading on
    // this or an earlier page); skipped on the page where the title appears
    let p = here().page()
    let hs = query(heading.where(level: 1).or(heading.where(level: 2)))
      .filter(h => h.location().page() <= p)
    if hs.len() > 0 and hs.last().location().page() != p { emph(hs.last().body) }
  })
#set text(font: "New Athena Unicode", size: 11pt, lang: "pl", hyphenate: true)
#set par(justify: true)
#show heading: set text(fill: heading-blue, weight: "bold")
#set table(stroke: 0.5pt + luma(70%%))   // table borders — grey, thin

// interlinear card — the only custom formatting in the document:
// Greek / translation / Strong / morphology (MorphGNT)
#let iw(gr, pl, s, m, red: false) = box(inset: (x: 1.5pt, y: 1pt), baseline: 0pt,
  stack(dir: ttb, spacing: 4.5pt,
    align(center, text(fill: if red { verba } else { black }, size: 10pt, gr)),
    align(center, text(size: 8pt, pl)),
    align(center, text(fill: luma(110), size: 6pt, s)),
    align(center, text(fill: luma(110), size: 6pt, m)),
  ))
#let iv(n) = text(size: 8.5pt, weight: "bold", fill: versenum, n)
"""


def main_header():
    return [
        PREAMBLE % {"title": q(book.EXEGESIS_NAME)},
        r'#align(center)[',
        r'  #v(3cm)',
        f'  #text(size: 24pt)[{esc(book.EXEGESIS_NAME)}]',
        r'  #v(0.6cm)',
        r'  #emph[perykopa po perykopie — filologia, kontekst, teologia, katena Ojców]',
        r']',
        r'#pagebreak()',
        r'#outline(title: [Spis perykop], depth: 2, indent: auto)',
    ]


def part_page(title, pericopes):
    """Divider page of a part of the book (book.toml [[parts]]) — level 1;
    the part's pericopes are level 2 in the outline."""
    first = pericopes[0]["siglum"].split(" ", 1)[1].split("-")[0]
    last = pericopes[-1]
    end = last["siglum"].split("-")[-1]
    if "," not in end:
        end = f'{last["siglum"].split(" ", 1)[1].split(",")[0]},{end}'
    return "\n".join([
        r'#pagebreak(weak: true)',
        r'#v(5cm)',
        r'#align(center)[',
        f'  #heading(level: 1)[{esc(title)}]',
        r'  #v(0.4cm)',
        f'  #emph[{esc(book.ABBREV)} {esc(first)} – {esc(end)}]',
        r']',
    ])


# RGreekL: the glyphs "μο" (ǝ, U+01DD) and Ʈ have about 0.3 / 0.24 em of empty
# space on the right in the typeface, which leaves a hole inside the word (e.g.
# μονογενοῦς). The typeface must not be modified (licence), so after those
# glyphs the spacing is pulled back by the given em. The same numbers are in
# web/index.html and web/reader.html.
RGREEKL_SLACK = {"ǝ": 0.26, "Ʈ": 0.19}


def ligature_text(part):
    """A word in the RGreekL typeface as a chain of #text(...) with spacing
    pulled back after the RGREEKL_SLACK glyphs (not after the last character)."""
    result, run = [], ""
    for i, ch in enumerate(part):
        run += ch
        if ch in RGREEKL_SLACK and i < len(part) - 1:
            result.append((run, RGREEKL_SLACK[ch]))
            run = ""
    if run:
        result.append((run, 0))
    return "".join(
        '#text(font: "%s", top-edge: 0.72em, bottom-edge: -0.28em, hyphenate: false, %s)%s'
        % (RGREEKL_FAMILY, q(b), ("#h(-%sem)" % pullback) if pullback else "")
        for b, pullback in result)


def pericope_greek(v):
    """Greek column of the pericope text, written with RGreekL ligatures.

    server.encode_rgreekl() returns the verse in pieces: encoded (RGreekL
    typeface) and raw — NA28 editorial brackets, which this font lacks because
    it keeps ( ) as breathing keys. Those stay in New Athena.

    top-edge/bottom-edge are fixed because rgreek.ttf declares a line box almost
    twice as tall as New Athena (1209/-717 instead of 732/-284 per 1000 units
    per em); without them table rows would swell twofold."""
    pieces = v.get("greek_rgreekl")
    if not pieces:
        return q(strip_signs(v["text_greek"]))
    # The encoded text is Latin characters, so Typst sees break opportunities
    # in it (/ - ...) and, with hyphenate: true, splits it with Polish patterns.
    # Every word (a run between spaces, also across piece boundaries) goes into
    # a #box, which is unbreakable.
    words = [[]]
    for o in pieces:
        for i, part in enumerate(o["text"].split(" ")):
            if i:
                words.append([])
            if not part:
                continue
            if o["lig"]:
                words[-1].append(ligature_text(part))
            else:
                words[-1].append("#" + q(part))
    return "[" + " ".join("#box[" + "".join(w) + "]" for w in words if w) + "]"


def parallel_text(d):
    """Greek-Polish (and Latin) columns of the pericope text."""
    latin = {(l["chapter"], l["verse"]): l["text"] for l in d.get("latin", [])}
    has_latin = bool(latin)
    cols = "(auto, 1fr, 1fr, 1fr)" if has_latin else "(auto, 1fr, 1fr)"
    out = [r'#block(breakable: true, above: 0.8em)[',
           f'#table(columns: {cols}, stroke: white, inset: (x: 5pt, y: 3pt), align: top + left,']
    chapter = None
    multi = d["head"]["chapter_start"] != d["head"]["chapter_end"]
    for v in d["verses"]:
        key = (v["chapter"], v["verse_num"])
        if multi and v["chapter"] != chapter:
            chapter = v["chapter"]
            out.append(f'  table.cell(colspan: {4 if has_latin else 3}, '
                       f'strong[Rozdział {chapter}]),')
        num = f'{v["chapter"]},{v["verse_num"]}' if multi else str(v["verse_num"])
        cells = [f'iv({q(num)})',
                 pericope_greek(v),
                 q(v["text_working_pl"] or "")]
        if has_latin:
            cells.append(f'emph({q(latin.get(key, ""))})')
        out.append("  " + ", ".join(cells) + ",")
    out.append(")]")
    return "\n".join(out)


def interlinear_block(d, b):
    """Interlinear for a block's range: word-by-word cards with Strong and morphology."""
    start = (b["chapter_start"], b["verse_start"])
    end = (b["chapter_end"], b["verse_end"])
    words = [w for w in d.get("interlinear", [])
             if start <= (w["chapter"], w["verse"]) <= end]
    if not words:
        return None
    verses = {}
    for w in words:
        verses.setdefault((w["chapter"], w["verse"]), []).append(w)
    # every verse = a grid row: number (top) + wrapping word cards
    cells = []
    multi = d["head"]["chapter_start"] != d["head"]["chapter_end"]
    for (ch, v), ws in sorted(verses.items()):
        num = f"{ch},{v}" if multi else str(v)
        cards = []
        for w in ws:
            cards.append('#iw({}, {}, {}, {}{})'.format(
                q(strip_signs(w["text"])),
                q("" if not w["translation"] or w["translation"] == "-" else w["translation"]),
                q(w["strong"] or ""),
                q(morph_code(w["morphology"])),
                ", red: true" if w["red"] else ""))
        cells.append(f'iv({q(num)})')
        cells.append("par(justify: false, leading: 1.8em)[" + " ".join(cards) + "]")
    # number aligned to the top of the verse (align: top); whole block with margins
    return ("#block(breakable: true, above: 1.6em, below: 1.6em)[\n"
            "#grid(columns: (auto, 1fr), column-gutter: 5pt, row-gutter: 1.35em, align: top,\n  "
            + ",\n  ".join(cells) + "\n)\n]")


def na28_apparatus(d, b):
    """NA28 critical apparatus (from the source database) for the block's verses."""
    start = (b["chapter_start"], b["verse_start"])
    end = (b["chapter_end"], b["verse_end"])
    entries = [a for a in d.get("apparatus", []) if start <= (a["chapter"], a["verse"]) <= end]
    if not entries:
        return ""
    out = [r'#heading(level: 5)[Aparat NA28]']
    for a in entries:
        mk = f' {esc(a["marker"])}' if a["marker"] else ""
        out.append(f'#iv({q(verse_label(d, a["chapter"], a["verse"]))}){mk} '
                   f'{apparatus_text(a["text"])}\n')
    return "\n".join(out)


def critical_apparatus(d, b):
    """Own textual-criticism notes (variants, punctuation) for the block's verses."""
    start = (b["chapter_start"], b["verse_start"])
    end = (b["chapter_end"], b["verse_end"])
    notes = [t for t in d.get("textual", []) if start <= (t["chapter"], t["verse_num"]) <= end]
    if not notes:
        return ""
    out = [r'#heading(level: 5)[Aparat krytyczny]']
    for t in notes:
        out.append(f'#strong[{esc(t["lemma_text"])}] '
                   f'#emph[(w. {esc(verse_label(d, t["chapter"], t["verse_num"]))} · {esc(t["issue"])})]\n')
        if t["readings_md"]:
            out.append(md(t["readings_md"]))
        if t["assessment_md"]:
            out.append(md(t["assessment_md"]))
    return "\n".join(out)


def analysis(d):
    out = [r'#heading(level: 3)[Analiza wers po wersie]']
    catena = {}
    for c in d.get("catena", []):
        catena.setdefault(c["label"], []).append(c)
    for b in d["blocks"]:
        out.append(f'#heading(level: 4)[{esc(b["label"])}]')
        il = interlinear_block(d, b)
        if il:
            out.append(il)
        else:
            out.append(f'{q(strip_signs(b["greek_text"]))}\n')
        if b["working_translation_pl"]:
            out.append(f'#emph[„{esc(b["working_translation_pl"])}”]\n')
        # apparatus right after the text (interlinear + translation), before the exegesis
        for part in (na28_apparatus(d, b), critical_apparatus(d, b)):
            if part:
                out.append(part)
        units = [u for u in d["units"] if u["block_id"] == b["id"]]
        if units:
            out.append(r'#heading(level: 5)[Egzegeza]')
        for u in units:
            if u["phrase_greek"]:
                gloss = f' #emph[— {esc(u["phrase_translation_pl"])}]' if u["phrase_translation_pl"] else ""
                out.append(f'#strong[{esc(u["phrase_greek"])}]{gloss}\n')
            out.append(md(u["body_md"]))
        # catena of the Fathers attached to the block label
        voices = catena.get(b["label"], [])
        if voices:
            out.append(r'#heading(level: 5)[Ojcowie Kościoła]')
        for c in voices:
            source = esc(c["title_pl"] or c["work_title"] or "")
            if c["locus"]:
                source += ", " + esc(c["locus"])
            out.append(f'#strong[{esc(c["author"])}] #emph[{source}]\n')
            out.append(md(c["body_md"]))
    return "\n\n".join(out)


def commentary(d):
    main = [s for s in d["sections"]
            if s["parent_id"] is None and s["section_type"] not in ("philology", "patristics", "note")]
    structure = next((s for s in d["sections"] if s["title"] == "Struktura całości"), None)
    if not main and not structure:
        return ""
    # no parent "Commentary" heading — sections sit directly at level 3
    # and their subsections at 4 (like the verses in the analysis)
    out = []
    if structure:
        out.append(f'#heading(level: 3)[{esc(structure["title"])}]')
        out.append(md(structure["body_md"]))
    for s in main:
        out.append(f'#heading(level: 3)[{esc(s["title"])}]')
        if s["body_md"]:
            out.append(md(s["body_md"]))
        for c in [x for x in d["sections"] if x["parent_id"] == s["id"]]:
            out.append(f'#heading(level: 4)[{esc(c["title"])}]')
            out.append(md(c["body_md"]))
    return "\n\n".join(out)


def lexicon(d):
    """Lexemes of the pericope with an occurrence map. In the browser word
    meanings live in the interlinear tooltips — print has none, so the
    dictionary layer gets its own part, otherwise it vanishes from the PDF."""
    if not d.get("lexemes"):
        return ""
    by_lemma = {}
    for l in d["lexemes"]:
        w = by_lemma.setdefault(l["lemma"], {**l, "places": []})
        form = l["form_in_text"] if l["form_in_text"] != l["lemma"] else ""
        w["places"].append(verse_label(d, l["chapter"], l["verse_num"])
                           + (f' {form}' if form else ""))
    out = [r'#heading(level: 3)[Leksykon]',
           '#block(breakable: true)[#table(columns: (auto, 1fr), '
           'stroke: white, inset: (x: 5pt, y: 3pt), align: top + left,']
    for l in by_lemma.values():
        head = f'strong[{esc(l["lemma"])}]'
        if l["translit"]:
            head += f' + linebreak() + emph[{esc(l["translit"])}]'
        if l["pos"]:
            head += (f' + linebreak() + text(size: 8pt, fill: luma(110))'
                     f'[{esc(l["pos"])}]')
        content = md(l["gloss_pl"]) or ""
        places = " · ".join(esc(m) for m in l["places"])
        out.append(f'  {head}, [{content}\n\n'
                   f'#text(size: 8pt, fill: luma(110))[w. {places}]],')
    out.append(")]")
    return "\n".join(out)


def references(d):
    if not d.get("refs") and not d.get("themes"):
        return ""
    out = [r'#heading(level: 3)[Odniesienia i motywy]']
    if d.get("refs"):
        out.append('#block(breakable: true)[#table(columns: (auto, auto, 1fr), '
                   'stroke: white, inset: (x: 5pt, y: 3pt), align: top + left,')
        out.append('  table.header(repeat: true, strong[Miejsce], strong[Relacja], strong[Uwaga]),')
        for r in d["refs"]:
            out.append("  " + ", ".join([
                f'strong[{esc(r["target_label"])}]',
                f'emph[{esc(r["relation"])}]',
                f'[{md(r["note_md"]) or ""}]']) + ",")
        out.append(")]")
    if d.get("themes"):
        out.append("*Motywy:* " + ", ".join(esc(t) for t in d["themes"]))
    return "\n".join(out)


def introduction():
    """Introduction to the whole book — the first chapter of the document."""
    w = server.api_intro()
    main = [s for s in w["sections"] if not s["parent_id"]]
    children = lambda sid: [s for s in w["sections"] if s["parent_id"] == sid]
    out = [r'#pagebreak(weak: true)',
           f'#heading(level: 1)[{esc(w["title"])}]']
    if w.get("motto"):
        out.append(f'#emph[{esc(w["motto"])}]\n')
    if w.get("lead"):
        out.append(md(w["lead"]))
    for s in main:
        out.append(f'#heading(level: 2, outlined: false)[{esc(s["title"])}]')
        if s["body_md"]:
            out.append(md(s["body_md"]))
        for c in children(s["id"]):
            out.append(f'#heading(level: 3)[{esc(c["title"])}]')
            out.append(md(c["body_md"]))
    return "\n\n".join(out)


def pericope(pid):
    d = server.api_pericope(pid)
    h = d["head"]
    if h["chapter_start"] == h["chapter_end"]:
        siglum = f'{h["abbrev_pl"]} {h["chapter_start"]},{h["verse_start"]}–{h["verse_end"]}'
    else:
        siglum = (f'{h["abbrev_pl"]} {h["chapter_start"]},{h["verse_start"]}'
                  f'–{h["chapter_end"]},{h["verse_end"]}')
    intro = next((s for s in d["sections"]
                  if s["section_type"] == "philology" and s["parent_id"] is None), None)
    out = [r'#pagebreak(weak: true)']
    out.append(esc(siglum))
    out.append(f'#heading(level: 2)[{esc(h["title"])}]')
    if h["motto"]:
        out.append(f'#emph[{esc(h["motto"])}]\n')
    if intro and intro["body_md"]:
        out.append(md(intro["body_md"]))
    out.append(r'#heading(level: 3)[Tekst perykopy]')
    out.append(parallel_text(d))
    for part in (commentary(d), analysis(d), lexicon(d), references(d)):
        if part:
            out.append(part)
    return "\n\n".join(out)


def themes():
    out = [r'#pagebreak(weak: true)', r'#heading(level: 1)[Motywy]',
           r'#emph[Nici tematyczne przez całą księgę]' + '\n']
    for m in server.api_themes():
        out.append(f'#heading(level: 2, outlined: false)[{esc(m["name"])}]')
        if m.get("description_md"):
            out.append(md(m["description_md"]))
        ps = m.get("pericopes") or []
        if ps:
            out.append("*Perykopy:* " + ", ".join(esc(p["siglum"]) for p in ps))
    return "\n\n".join(out)


def check_completeness(document, pericopes):
    """Hard check: every pericope in the database must reach the document with
    every layer it has data for. An export that loses anything must fail
    loudly — not quietly ship an incomplete PDF."""
    missing = []
    for p in pericopes:
        if f'#heading(level: 2)[{esc(p["title"])}]' not in document:
            missing.append(f'pericope {p["siglum"]} — {p["title"]}')
            continue
        d = server.api_pericope(p["id"])
        layers = (
            ("pericope text", bool(d["verses"]), "Tekst perykopy"),
            ("analysis", bool(d["units"]), "Analiza wers po wersie"),
            ("lexicon", bool(d["lexemes"]), "Leksykon"),
            ("references", bool(d["refs"] or d["themes"]), "Odniesienia i motywy"),
            ("catena", bool(d["catena"]), "Ojcowie Kościoła"),
            ("critical apparatus", bool(d["textual"]), "Aparat krytyczny"),
        )
        for name, has_data, heading in layers:
            if has_data and f'[{heading}]' not in document:
                missing.append(f'{p["siglum"]}: missing layer "{name}"')
        for s in d["sections"]:
            if s["parent_id"] is None and s["section_type"] in (
                    "philology", "patristics", "note"):
                continue          # deliberately left out of print (as in the browser)
            if f'[{esc(s["title"])}]' not in document:
                missing.append(f'{p["siglum"]}: missing section "{s["title"]}"')
    if missing:
        raise SystemExit("Export incomplete — missing:\n  " + "\n  ".join(missing[:40]))


def main():
    if not server.DB.exists():
        raise SystemExit(f"Database missing: {server.DB}\nRun first: make db")
    parts_out = main_header()
    parts_out.append(introduction())
    everything = server.api_pericopes()
    # group the pericopes by part of the book (book.toml [[parts]]), in order
    for part in book.PARTS:
        group = [p for p in everything if p["part"] == part["name"]]
        if not group:
            continue
        parts_out.append(part_page(part["name"], group))
        for p in group:
            parts_out.append(pericope(p["id"]))
    parts_out.append(themes())
    document = "\n\n".join(parts_out) + "\n"
    check_completeness(document, everything)
    book.BUILD.mkdir(exist_ok=True)
    OUT.write_text(document, encoding="utf-8")
    pdf = book.out("exegesis.pdf").relative_to(book.ROOT)
    print(f"OK -> {OUT} ({OUT.stat().st_size} bytes, {len(everything)} pericopes)\n"
          f"     typst compile --font-path assets/fonts {OUT.relative_to(book.ROOT)} {pdf}")


if __name__ == "__main__":
    main()
