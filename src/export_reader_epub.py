#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ePUB with the book text for reading — the same content and formatting as
web/reader.html: paragraphs, speeches (Jesus in red, other speakers in violet),
Old Testament quotations (bold, with a reference), lines of poetry, narrator
asides, verse and chapter numbering and NA28 apparatus signs.

Run:     python3 src/export_reader_epub.py [file.epub]
Output:  build/<slug>-text.epub  (needs the built database: make db)

Greek goes as plain Unicode with the New Athena Unicode typeface embedded. There
are no RGreekL ligatures: e-book readers handle embedded typefaces unevenly, and
text encoded for RGreekL is Latin characters that look like gibberish without the
typeface — the ligatures are in the PDF and on the reader.html page.
"""
import datetime
import html
import pathlib
import re
import sys
import uuid
import zipfile

import book
import reader_blocks
import server

OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else book.out("text.epub")
TITLE = f"{book.NAME} — tekst grecki NA28"
SIGNS = re.compile(r"([°˸⸀-⸟][¹²³]?)")
CLASS = {"jesus": "j", "other": "i", "quote": "c", "aside": "k"}
FONT = book.FONTS / "newathu.ttf"

CSS = """\
@font-face { font-family: 'New Athena Unicode'; src: url(fonts/newathu.ttf); }
body { font-family: 'New Athena Unicode', serif; line-height: 1.7; margin: 0 .4em; }
h1 { font-size: 1.5em; margin: 1em 0 .3em; }
h2 { font-family: serif; font-size: .95em; letter-spacing: .06em; text-transform: uppercase;
     font-weight: normal; margin: 2em 0 .8em; border-bottom: 1px solid #999; padding-bottom: .2em; }
h2 small { font-size: .8em; letter-spacing: 0; text-transform: none; color: #777; margin-left: .5em; }
p { margin: 0 0 .8em; }
p.w { margin: 0 0 0 1.4em; text-indent: -1.4em; padding-left: 1.4em; }
p.s { margin: 0; height: .7em; }
.j { color: #c62f2c; }
.i { color: #5c61b3; }
.c { font-weight: bold; }
.k { opacity: .75; font-size: .94em; }
.sigla { color: #a07800; font-size: .8em; vertical-align: .12em; }
sup.v { font-size: .68em; color: #a07800; margin: 0 .15em 0 .1em; font-family: serif; }
sup.ref { font-size: .66em; color: #b5421a; margin-left: .15em; font-family: serif; white-space: nowrap; }
.r { font-family: serif; font-weight: bold; font-size: 1.8em; line-height: 1; color: #a07800; margin-right: .25em; }
.legenda p { margin: 0 0 .5em; font-family: serif; }
"""


def esc(t):
    return html.escape(t or "", quote=False)


def word_html(w):
    """An NA28 word as XHTML: apparatus signs in separate <span>s, formatting classes."""
    text = "".join(f'<span class="sigla">{esc(k)}</span>' if SIGNS.fullmatch(k) else esc(k)
                   for k in SIGNS.split(w["text"]) if k)
    classes = " ".join(CLASS[k] for k in ("jesus", "other", "quote", "aside") if k in w["classes"])
    result = f'<span class="{classes}">{text}</span>' if classes else text
    if w["ref_after"]:
        result += f'<sup class="ref">{esc(w["ref_after"])}</sup>'
    return result


def number(w):
    if w["new_chapter"]:
        return f'<span class="r" id="r{w["ch"]}">{w["ch"]}</span>'
    if w["new_verse"]:
        return f'<sup class="v">{w["v"]}</sup>'
    return ""


def latin_title(t):
    """A pericope title in the data is "Latin (Polish translation)" — only the Latin goes to the ePUB."""
    m = re.match(r"^(.*?)\s+\([^()]+\)$", t or "")
    return m.group(1) if m else t


def assemble():
    data = server.api_reading()
    chapters = {}           # chapter number -> list of XHTML fragments
    index = []              # (chapter, pericope id, title, siglum)

    def file_of(ch):
        return chapters.setdefault(ch, [])

    for p in data:
        blocks = reader_blocks.blocks(p)
        first = next(w for b in blocks for w in b["words"])
        ch0 = first["ch"]
        title = latin_title(p["title"])
        file_of(ch0).append(f'<h2 id="p{p["id"]}">{esc(title)}<small>{esc(p["siglum"].replace("-", "–"))}</small></h2>')
        index.append((ch0, p["id"], title, p["siglum"]))
        for b in blocks:
            if b["kind"] == "stanza":
                file_of(ch0).append('<p class="s"></p>')
                continue
            # a block crossing a chapter boundary is split: every chapter is a separate file
            pieces, run, run_ch = [], [], None
            for w in b["words"]:
                if run_ch is not None and w["ch"] != run_ch:
                    pieces.append((run_ch, run)); run = []
                run_ch = w["ch"]
                run.append(w)
            pieces.append((run_ch, run))
            for ch, words in pieces:
                ch0 = ch
                inner = " ".join(number(w) + word_html(w) for w in words)
                file_of(ch).append(f'<p class="{"w" if b["kind"] == "line" else "t"}">{inner}</p>')
    return chapters, index


def xhtml(title, content, lang="grc"):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}">
<head><meta charset="utf-8"/><title>{esc(title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body>
{content}
</body>
</html>
"""


def main():
    if not server.DB.exists():
        raise SystemExit(f"Database missing: {server.DB}\nRun first: make db")
    chapters, index = assemble()
    address = lambda ch: f"r{ch:02d}.xhtml"

    pages = {}
    pages["title.xhtml"] = xhtml(TITLE, f"""<h1>{esc(TITLE)}</h1>
<p lang="grc">{esc(book.GREEK_TITLE)}</p>
<div class="legenda">
<p><span class="j">Czerwień</span> — słowa Jezusa.</p>
<p><span class="i">Fiolet</span> — wypowiedzi innych osób.</p>
<p><span class="c">Pogrubienie</span> — cytat ze Starego Testamentu; odsyłacz przy końcu cytatu
(<sup class="ref">Wj 3,14</sup>).</p>
<p><span class="k">Przygaszenie</span> — wtrącenie narratora.</p>
<p>Małe znaki <span class="sigla">⸀ ⸂ ⸃ ⸄ ⸅ ⸆ °</span> — miejsca aparatu krytycznego NA28 (bez not).</p>
<p>Tekst grecki: Nestle-Aland, wyd. 28. Podział na akapity, mowy, cytaty i wiersze to opracowanie
redakcyjne wymagające sprawdzenia w wydaniu krytycznym.</p>
</div>""", "pl")
    for ch in sorted(chapters):
        pages[address(ch)] = xhtml(f"Rozdział {ch}", "\n".join(chapters[ch]))

    # table of contents: chapters, and pericopes within them
    entries = []
    for ch in sorted(chapters):
        children = "".join(f'<li><a href="{address(c)}#p{pid}">{esc(t)} <small>({esc(sig)})</small></a></li>'
                           for c, pid, t, sig in index if c == ch)
        entries.append(f'<li><a href="{address(ch)}#r{ch}">Rozdział {ch}</a><ol>{children}</ol></li>')
    nav = xhtml("Spis treści", f'<nav epub:type="toc" id="toc"><h1>Spis treści</h1><ol>{"".join(entries)}</ol></nav>', "pl")

    book_id = uuid.uuid5(uuid.NAMESPACE_URL, f"https://github.com/{book.REPO}/{book.SLUG}-text")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="css" href="style.css" media-type="text/css"/>',
                '<item id="title" href="title.xhtml" media-type="application/xhtml+xml"/>']
    manifest += [f'<item id="r{ch}" href="{address(ch)}" media-type="application/xhtml+xml"/>' for ch in sorted(chapters)]
    if FONT.exists():
        manifest.append('<item id="font" href="fonts/newathu.ttf" media-type="font/ttf"/>')
    spine = ['<itemref idref="title"/>'] + [f'<itemref idref="r{ch}"/>' for ch in sorted(chapters)]
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id" xml:lang="pl">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="id">urn:uuid:{book_id}</dc:identifier>
<dc:title>{esc(TITLE)}</dc:title>
<dc:language>grc</dc:language>
<dc:language>pl</dc:language>
<meta property="dcterms:modified">{now}</meta>
</metadata>
<manifest>
{chr(10).join(manifest)}
</manifest>
<spine>
{chr(10).join(spine)}
</spine>
</package>
"""
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w") as z:
        # mimetype must be first and uncompressed
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS, compress_type=zipfile.ZIP_DEFLATED)
        for name, content in pages.items():
            z.writestr(f"OEBPS/{name}", content, compress_type=zipfile.ZIP_DEFLATED)
        if FONT.exists():
            z.write(FONT, "OEBPS/fonts/newathu.ttf", compress_type=zipfile.ZIP_DEFLATED)
        else:
            print("warning: newathu.ttf missing — ePUB without the embedded typeface")
    print(f"OK -> {OUT} ({OUT.stat().st_size} bytes, {len(chapters)} chapters)")


if __name__ == "__main__":
    main()
