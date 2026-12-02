# -*- coding: utf-8 -*-
"""
Shared model of the reading text (reader.html, ePUB, PDF).

Takes a pericope from server.api_reading() — NA28 words + formatting spans — and
assembles blocks from it: paragraphs, poetry lines and stanza breaks, with
per-word classes (words of Jesus, other speakers, OT quotation, narrator aside),
the reference after a quotation, and verse / chapter start markers. It mirrors
the logic of web/reader.html so every medium shows the same division.

Public API
----------
blocks(pericope) -> list[Block]      (`pericope` is one item of api_reading())
position_key(ch, v, pos) -> int      (order of anchors as a single number)

Block: {"kind": "paragraph" | "line" | "stanza", "words": [...]}
         paragraph — a paragraph; line — a line of poetry;
         stanza — a stanza break (no words)
Word:  {"ch", "v", "pos", "text", "segments",
        "classes": set(...),
        "ref_after": "Wj 3,14" | None,
        "new_verse": bool, "new_chapter": bool}
Classes: "jesus" (words of Jesus), "other" (another speaker),
         "quote" (OT quotation), "aside" (narrator aside).
"""
from server import JESUS_SPEAKER


def position_key(ch, v, pos):
    """Order of anchors (chapter, verse, position) as a single number."""
    return ch * 10_000_000 + v * 10_000 + pos


def blocks(pericope):
    spans = [{"kind": s[0], "a": position_key(*s[1:4]), "b": position_key(*s[4:7]),
              "speaker": s[7], "ref": s[8]} for s in pericope["spans"]]

    def points(kind):
        return {s["a"] for s in spans if s["kind"] == kind}

    paragraphs, stanzas = points("paragraph"), points("stanza")
    lines = [s for s in spans if s["kind"] == "line"]
    line_starts = {s["a"] for s in lines}
    line_ends = {s["b"] for s in lines}
    ranges = [s for s in spans if s["kind"] in ("speech", "quotation", "aside")]
    ref_after = {s["b"]: s["ref"] for s in spans if s["kind"] == "quotation"}

    result, current = [], None
    last_verse = last_chapter = None

    def open_block(kind):
        nonlocal current
        current = {"kind": kind, "words": []}
        result.append(current)

    for i, w in enumerate(pericope["words"]):
        ch, v, pos, text = w[0], w[1], w[2], w[3]
        segments = w[4] if len(w) > 4 else None
        k = position_key(ch, v, pos)
        if i and k in paragraphs:
            current = None
        if k in stanzas:
            current = None
            result.append({"kind": "stanza", "words": []})
        if k in line_starts and (current is None or current["kind"] != "line"):
            open_block("line")
        elif current is None:
            open_block("paragraph")

        verse = (ch, v)
        new_verse = verse != last_verse
        new_chapter = new_verse and v == 1 and ch != last_chapter
        if new_verse:
            last_verse = verse
        if new_chapter:
            last_chapter = ch

        active = [s for s in ranges if s["a"] <= k <= s["b"]]
        speakers = [s["speaker"] for s in active if s["kind"] == "speech"]
        classes = set()
        if speakers and all(m == JESUS_SPEAKER for m in speakers):
            classes.add("jesus")
        elif speakers:
            classes.add("other")
        if any(s["kind"] == "quotation" for s in active):
            classes.add("quote")
        if any(s["kind"] == "aside" for s in active):
            classes.add("aside")

        current["words"].append({
            "ch": ch, "v": v, "pos": pos, "text": text, "segments": segments,
            "classes": classes, "ref_after": ref_after.get(k),
            "new_verse": new_verse, "new_chapter": new_chapter})

        if k in line_ends and current["kind"] == "line":
            current = None
    return result
