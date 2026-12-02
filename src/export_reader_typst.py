#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
The book text for reading as a PDF (Typst) — the same formatting as
web/reader.html: paragraphs, speeches (Jesus in red, other speakers in violet),
Old Testament quotations (bold, with a reference), lines of poetry, narrator
asides, verse and chapter numbering, NA28 apparatus signs and Greek written
with RGreekL ligatures.

Run:     python3 src/export_reader_typst.py   (needs the built database: make db)
Output:  build/reader.typ  ->  typst compile --font-path assets/fonts build/reader.typ build/<slug>-text.pdf

Layout: title page, legend and pericope index without page numbers; then the
text, where the bottom margin carries the page number and the top margin the
address of the text visible on the page ("J 4,5–28" or "J 4,50 – 5,3" across a
chapter boundary) and the Latin title of the pericope.

Page address: every verse has two invisible <vs> markers (start and end of the
verse). The first marker on a page points at the first visible verse (if it is an
end marker, the page starts mid-verse), the last one at the last verse; with no
markers on the page (a very long verse) the last marker of the previous pages
applies. Nothing here is computed from positions on the page.
"""
import re

import book
import export_typst as et
import reader_blocks
import server

OUT = book.BUILD / "reader.typ"
SIGNS = re.compile(r"([°˸⸀-⸟][¹²³]?)")

PREAMBLE = r"""// GENERATED FILE — python3 src/export_reader_typst.py. Do not edit by hand.
#let gold  = rgb("#a07800")   // verse and chapter numbers, apparatus signs
#let jesus  = rgb("#c62f2c")   // words of Jesus
#let other  = rgb("#5c61b3")   // other speakers
#let accent = rgb("#b5421a")   // pericope titles, OT references
#let muted  = luma(110)

#set document(title: %(title)s)
#set page(paper: "a5", margin: (top: 2.2cm, bottom: 2cm, x: 1.7cm))
#set text(font: ("New Athena Unicode", "Libertinus Serif"), size: 9.5pt, lang: "pl", hyphenate: false)
#set par(justify: false, leading: 0.72em, spacing: 0.85em)

// word: colour, bold (OT quotation — synthetic, because RGreekL has no bold) and body;
// box = unbreakable word (the encoded text is Latin characters in which Typst
// would see line-break opportunities)
#let wd(col, bold, body) = box(text(fill: col, stroke: if bold { 0.28pt + col } else { none }, body))
// numbers: one plain sans-serif face, lining and tabular figures, no bold
#let numfont = ("Liberation Sans", "DejaVu Sans", "Arial")
#let figures(size, base, n) = text(font: numfont, size: size, fill: gold, baseline: base, weight: "regular",
  features: ("lnum", "tnum"), str(n))
#let sign(z) = text(size: 0.78em, fill: gold, baseline: -0.12em, z)
#let vnum(n) = figures(0.6em, -0.4em, n)
#let chnum(n) = figures(1.6em, 0em, n)
#let xref(s) = box(text(size: 0.62em, fill: accent, baseline: -0.4em, s))
// verse marker (start or end) — invisible; the page-top address is assembled from it
#let vm(c, v, t) = [#metadata((c, v, t)) <vs>]
#let address(a, b) = {
  let (c1, v1, ..) = a
  let (c2, v2, ..) = b
  if c1 == c2 and v1 == v2 { [%(abbrev)s #c1,#v1] }
  else if c1 == c2 { [%(abbrev)s #c1,#v1–#v2] }
  else { [%(abbrev)s #c1,#v1 – #c2,#v2] }
}

#show heading.where(level: 1): it => block(above: 3.2em, below: 0.9em, sticky: true,
  text(size: 1.05em, tracking: 0.04em, weight: "bold", fill: accent, it.body))
"""

TITLE_PAGES = r"""
#page(numbering: none, header: none, footer: none)[
  #v(3.2cm)
  #align(center)[
    #text(size: 22pt, weight: "bold", fill: accent)[%(name)s]
    #v(0.5em)
    #text(size: 13pt)[tekst grecki — Nestle-Aland, wyd. 28]
    #v(1.6em)
    #text(size: 16pt)[%(greek)s]
  ]
]
#page(numbering: none, header: none, footer: none)[
  #text(size: 8.5pt)[
    #text(weight: "bold", fill: accent)[Znaczenie oznaczeń]
    #v(0.4em)
    #text(fill: jesus)[Czerwień] — słowa Jezusa. \
    #text(fill: other)[Fiolet] — wypowiedzi innych osób. \
    #strong[Pogrubienie] — cytat ze Starego Testamentu; odsyłacz przy końcu cytatu (#xref[Wj 3,14]). \
    #text(fill: muted)[Przygaszenie] — wtrącenie narratora. \
    #text(fill: gold)[Małe złote znaki ⸀ ⸂ ⸃ ⸄ ⸅ ⸆ °] — miejsca aparatu krytycznego NA28 (bez not). \
    #text(fill: gold)[Złote cyfry] — numery wersetów; duża cyfra — początek rozdziału. \
    U góry strony: adres tekstu widocznego na stronie i tytuł perykopy; u dołu: numer strony.
    #v(0.6em)
    Podział na akapity, mowy, cytaty i wiersze to opracowanie redakcyjne wymagające sprawdzenia
    w wydaniu krytycznym. Greka pisana krojem RGreekL (V. E. Kooy, freeware — bez użycia
    komercyjnego) i New Athena Unicode.
  ]
  #v(1.2em)
  #outline(title: [Spis perykop], depth: 1, indent: 0pt)
]
"""

TEXT = r"""
#set page(numbering: "1",
  header: context {
    let pg = here().page()
    let all_m = query(<vs>)
    let before = all_m.filter(m => m.location().page() < pg)
    let on_page = all_m.filter(m => m.location().page() == pg)
    let last_m = if on_page.len() > 0 { on_page.last() } else if before.len() > 0 { before.last() } else { none }
    let first_m = if on_page.len() > 0 { on_page.first() } else { last_m }
    if last_m != none {
      align(center, text(size: 8pt, fill: muted)[
        #address(first_m.value, last_m.value) · #emph(first_m.value.at(2))])
    }
  },
  footer: context align(center, text(size: 8pt, fill: muted, counter(page).display())))
#counter(page).update(1)
"""


def latin_title(t):
    m = re.match(r"^(.*?)\s+\([^()]+\)$", t or "")
    return m.group(1) if m else t


def word(w):
    """A word as #wd(colour, bold)[...]: signs (#sign), RGreekL ligatures, editorial brackets."""
    colour = ("jesus" if "jesus" in w["classes"] else "other" if "other" in w["classes"]
              else "muted" if "aside" in w["classes"] else "black")
    pieces = []
    if w["segments"]:
        for g in w["segments"]:
            kind, t = g[0], g[1:]
            if kind == "s":
                pieces.append(f"#sign({et.q(t)})")
            elif kind == "l":
                pieces.append(et.ligature_text(t))
            else:
                pieces.append("#" + et.q(t))
    else:  # without the RGreekL engine: plain Unicode Greek
        for k in SIGNS.split(w["text"]):
            if k.strip():
                pieces.append(f"#sign({et.q(k)})" if SIGNS.fullmatch(k) else "#" + et.q(k.strip()))
    return f"#wd({colour}, {'true' if 'quote' in w['classes'] else 'false'})[{''.join(pieces)}]"


def pericope(p):
    blocks = reader_blocks.blocks(p)
    flat = [w for b in blocks for w in b["words"]]
    # end of verse: the word after which (chapter, verse) changes or the pericope ends
    last_words = {id(flat[i]) for i in range(len(flat))
                  if i == len(flat) - 1
                  or (flat[i + 1]["ch"], flat[i + 1]["v"]) != (flat[i]["ch"], flat[i]["v"])}
    # the verse marker does NOT go into the heading: outline repeats the heading
    # body and the markers would be duplicated on the index pages; the first verse
    # has its own marker right under the heading (the heading is sticky, so always
    # on the same page)
    title = et.q(latin_title(p["title"]))
    out = [f"#heading(level: 1)[{et.esc(latin_title(p['title']))}]",
           f"#block(above: 0pt, below: 1.1em, text(size: 0.8em, fill: muted)[{et.esc(p['siglum'].replace('-', '–'))}])"]
    for b in blocks:
        if b["kind"] == "stanza":
            out.append("#v(0.6em)")
            continue
        parts = []
        for w in b["words"]:
            start = ""
            if w["new_verse"]:
                start += f"#vm({w['ch']}, {w['v']}, {title})"
                start += (f"#chnum({w['ch']})#h(0.25em)" if w["new_chapter"]
                          else f"#vnum({w['v']})#h(0.12em)")
            end = f"#xref({et.q(w['ref_after'])})" if w["ref_after"] else ""
            if id(w) in last_words:
                end += f"#vm({w['ch']}, {w['v']}, {title})"
            parts.append(start + word(w) + end)
        text = " ".join(parts)
        if b["kind"] == "line":
            out.append("#block(inset: (left: 1.2em), above: 0.3em, below: 0.3em)["
                       "#set par(hanging-indent: 1.1em)\n" + text + "]")
        else:
            out.append(text)
    return "\n\n".join(out)


def main():
    if not server.DB.exists():
        raise SystemExit(f"Database missing: {server.DB}\nRun first: make db")
    data = server.api_reading()
    document = "\n".join([PREAMBLE % {"title": et.q(f"{book.NAME} — tekst grecki NA28"),
                                      "abbrev": book.ABBREV},
                          TITLE_PAGES % {"name": et.esc(book.NAME),
                                         "greek": et.esc(book.GREEK_TITLE)},
                          TEXT, "\n\n".join(pericope(p) for p in data)]) + "\n"
    book.BUILD.mkdir(exist_ok=True)
    OUT.write_text(document, encoding="utf-8")
    pdf = book.out("text.pdf").relative_to(book.ROOT)
    print(f"OK -> {OUT} ({OUT.stat().st_size} bytes, {len(data)} pericopes)\n"
          f"     typst compile --font-path assets/fonts {OUT.relative_to(book.ROOT)} {pdf}")


if __name__ == "__main__":
    main()
