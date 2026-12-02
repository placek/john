#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Export of the static version of the browser — e.g. for GitHub Pages.

Run:     python3 src/export_site.py   (needs the built database and the PDF/ePUB
         downloads in build/: the Makefile builds them before `site`)
Output:  build/site/ — index.html, reader.html, api/*.json, fonts, downloads

Rule: no second implementation of the API. We import src/server.py and call the
same functions the server answers with — every endpoint becomes a file:

    /api/book             -> api/book.json
    /api/intro            -> api/intro.json
    /api/pericopes        -> api/pericopes.json
    /api/pericope?id=N    -> api/pericope-N.json
    /api/lexicon          -> api/lexicon.json
    /api/themes           -> api/themes.json
    /api/reading          -> api/reading.json (reader.html)
    /api/search?q=...     -> api/search.json (index; filtering is done in the browser)

HTML pages are copied with a data-static attribute on <html> — the front-end then
switches itself to JSON files and client-side search (see web/index.html).
"""
import json
import shutil

import book
import server

SITE = book.SITE
API = SITE / "api"
HTML_MARKER = '<html lang="pl">'


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path.stat().st_size


def search_index():
    """Static counterpart of FTS: the same entities that fts_content indexes."""
    entries = []

    def add(entity, eid, *parts):
        text = " — ".join(str(c).strip() for c in parts if c and str(c).strip())
        if not text:
            return
        loc = server.locate(entity, eid)
        if loc:
            entries.append({**loc, "entity": entity, "text": text})

    for r in server.q("SELECT id, phrase_greek, phrase_translation_pl, body_md FROM analysis_unit"):
        add("analysis_unit", r["id"], r["phrase_greek"], r["phrase_translation_pl"], r["body_md"])
    for r in server.q("SELECT id, title, body_md FROM section"):
        add("section", r["id"], r["title"], r["body_md"])
    for r in server.q("SELECT id, label, greek_text, working_translation_pl FROM commentary_block"):
        add("commentary_block", r["id"], r["label"], r["greek_text"], r["working_translation_pl"])
    for r in server.q("SELECT id, body_md FROM patristic_comment"):
        add("patristic_comment", r["id"], r["body_md"])
    for r in server.q("SELECT id, lemma, translit, gloss_pl FROM lexeme"):
        add("lexeme", r["id"], r["lemma"], r["translit"], r["gloss_pl"])
    return entries


def copy_page(name):
    page = (book.WEB / name).read_text(encoding="utf-8")
    if HTML_MARKER not in page:
        raise SystemExit(f"Marker {HTML_MARKER} not found in web/{name}")
    (SITE / name).write_text(
        page.replace(HTML_MARKER, '<html lang="pl" data-static>', 1), encoding="utf-8")


def main():
    if not book.EXEGESIS_DB.exists():
        raise SystemExit(f"Missing database: {book.EXEGESIS_DB}\nRun first: make build")
    downloads = [book.BUILD / name for name in server.DOWNLOADS.values()]
    missing = [p for p in downloads if not p.exists()]
    if missing:
        raise SystemExit("Missing downloads: " + ", ".join(str(p) for p in missing)
                         + "\nRun first: make pdf epub reader-pdf reader-epub")

    if SITE.exists():
        shutil.rmtree(SITE)
    API.mkdir(parents=True)

    pericopes = server.api_pericopes()
    write(API / "book.json", server.api_book())
    write(API / "intro.json", server.api_intro())
    write(API / "pericopes.json", pericopes)
    for p in pericopes:
        write(API / f"pericope-{p['id']}.json", server.api_pericope(p["id"]))
    write(API / "lexicon.json", server.api_lexicon())
    write(API / "themes.json", server.api_themes())
    write(API / "search.json", search_index())
    write(API / "reading.json", server.api_reading())

    copy_page("index.html")
    copy_page("reader.html")
    # GitHub Pages: switch Jekyll off so it does not process the files
    (SITE / ".nojekyll").write_text("", encoding="utf-8")

    # PDF/ePUB downloads (exegesis and reading text), linked from the page headers
    for path in downloads:
        shutil.copy(path, SITE / path.name)

    # Greek typefaces used by @font-face: New Athena Unicode and RGreekL
    # (ligatures in the pericope text)
    for font in server.FONT_FILES.values():
        if font.exists():
            shutil.copy(font, SITE / font.name)
        else:
            print(f"warning: missing {font} — the page will show Greek in a fallback font")

    size = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file())
    print(f"OK -> {SITE}  ({len(pericopes)} pericopes, {size} bytes)")


if __name__ == "__main__":
    main()
