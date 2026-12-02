#!/usr/bin/env python3
"""Write MorphGNT grammar codes into the `words.morphology` column of
data/text.sqlite (book.TEXT_DB).

MorphGNT codes are ten characters: part of speech (2 chars) plus the inflection
code (8 chars), concatenated and lower-cased - `v-3iai-s--`, `n-----dsf-`,
`ra----nsm-`. This is the only morphology notation used in the repositories.

    python3 src/morphgnt_import.py                       # this book, per book.toml
    python3 src/morphgnt_import.py --db other.sqlite --book 500 \\
            --file 64-Jn-morphgnt.txt --keep-existing

Defaults: --db book.TEXT_DB, --book book.TEXT_BOOK_ID, --file [text]
morphgnt_file from book.toml, --dir $MORPHGNT_DIR (without it the file is
downloaded from GitHub; version via $MORPHGNT_VERSION, default 6.12).

Source: MorphGNT, SBLGNT edition (James K. Tauber, ed.), morphological
analysis and lemmatisation under CC-BY-SA 3.0,
https://github.com/morphgnt/sblgnt. Only the CODES are taken; the Greek text of
the database stays the one supplied by text_build.py.

## Why matching and not replacement

MorphGNT follows the SBLGNT text, while text.sqlite follows the NA critical
text with apparatus marks, so the token sequences are not identical: they
differ where the editions read differently (Bethzatha / Bethesda in John 5,2),
where NA puts a word in editorial brackets and SBLGNT omits it, and where the
word order differs. Tokens are paired by normalised Greek (without accents,
apparatus marks, brackets and case) in two difflib passes: first within a
chapter, then within a verse for whatever the first pass did not reach.

Unpaired tokens are NOT guessed. They stay without a code (or keep their
current code with --keep-existing) and the script prints their number. These
are exactly the places where the NA text differs from SBLGNT, i.e. where a
MorphGNT code would be invented.
"""
import argparse
import collections
import difflib
import os
import pathlib
import re
import sqlite3
import unicodedata
import urllib.request

import book

MORPHGNT_URL = "https://raw.githubusercontent.com/morphgnt/sblgnt/{version}/{file}"
VERSION = os.environ.get("MORPHGNT_VERSION", "6.12")

# Characters that are not part of a word: NA critical apparatus marks,
# editorial brackets, indices of repeated apparatus marks.
SIGLA = set("°˸⸀⸁⸂⸃⸄⸅⸆⸇⸈⸉⸊⸋⸌⸍⸎⸏⸐⸑⸒⸓⸔⸕⸖⸗⸘⸙⸚⸛⸜⸝⸞⸟¹²³[]()⟦⟧")


def base_form(s):
    """Form used for pairing: no sigla, brackets, diacritics or case."""
    s = "".join(c for c in (s or "") if c not in SIGLA)
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^α-ω]", "", s.replace("ς", "σ"))


def load_morphgnt(file, directory=None):
    """List of MorphGNT tokens: chapter, verse, code, normalised word form."""
    if directory:
        content = (pathlib.Path(directory) / file).read_text(encoding="utf-8")
    else:
        url = MORPHGNT_URL.format(version=VERSION, file=file)
        with urllib.request.urlopen(url, timeout=60) as r:
            content = r.read().decode("utf-8")
    tokens = []
    for line in content.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        bcv = parts[0]
        tokens.append({"chapter": int(bcv[2:4]), "verse": int(bcv[4:6]),
                       "code": (parts[1] + parts[2]).lower(), "base": base_form(parts[4])})
    if not tokens:
        raise SystemExit(f"MorphGNT file {file} yielded no tokens.")
    return tokens


def load_words(con, book_id):
    return [{"chapter": ch, "verse": v, "position": p, "text": t, "code": m,
             "base": base_form(t)}
            for ch, v, p, t, m in con.execute(
                """SELECT chapter, verse, position, text, morphology FROM words
                   WHERE book = ? ORDER BY chapter, verse, position""", (book_id,))]


def _pair(indices, words, tokens, result, taken):
    a = [words[i]["base"] for i in indices]
    b = [t["base"] for t in tokens]
    blocks = difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks()
    for a0, b0, n in blocks:
        for k in range(n):
            i, j = indices[a0 + k], b0 + k
            if result[i] is None and j not in taken:
                result[i] = tokens[j]["code"]
                taken.add(j)


def match(words, tokens):
    """List of codes parallel to `words`; None where there is no pair."""
    result = [None] * len(words)
    mg_chapter, mg_verse = collections.defaultdict(list), collections.defaultdict(list)
    for t in tokens:
        mg_chapter[t["chapter"]].append(t)
        mg_verse[(t["chapter"], t["verse"])].append(t)
    db_chapter, db_verse = collections.defaultdict(list), collections.defaultdict(list)
    for i, w in enumerate(words):
        db_chapter[w["chapter"]].append(i)
        db_verse[(w["chapter"], w["verse"])].append(i)

    for ch, indices in db_chapter.items():
        _pair(indices, words, mg_chapter.get(ch, []), result, set())
    for key, indices in db_verse.items():
        missing = [i for i in indices if result[i] is None]
        if missing:
            _pair(missing, words, mg_verse.get(key, []), result, set())
    return result


def main():
    cfg_file = book.TEXT.get("morphgnt_file")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--db", default=str(book.TEXT_DB))
    p.add_argument("--book", type=int, default=book.TEXT_BOOK_ID,
                   help="book number in the database (default: book.toml text_book_id)")
    p.add_argument("--file", default=cfg_file, required=cfg_file is None,
                   help="MorphGNT file (default: book.toml [text] morphgnt_file)")
    p.add_argument("--dir", default=os.environ.get("MORPHGNT_DIR"),
                   help="local directory with MorphGNT files; without it they are "
                        "downloaded from GitHub")
    p.add_argument("--keep-existing", action="store_true",
                   help="leave unpaired tokens with the code they already have")
    a = p.parse_args()

    tokens = load_morphgnt(a.file, a.dir)
    con = sqlite3.connect(a.db)
    words = load_words(con, a.book)
    if not words:
        raise SystemExit(f"Book {a.book} not found in {a.db}.")
    codes = match(words, tokens)

    changed, unpaired, no_code = 0, 0, 0
    for w, code in zip(words, codes):
        if code is None:
            unpaired += 1
            if a.keep_existing:
                continue
            code = ""
        if code != (w["code"] or ""):
            changed += 1
        con.execute("""UPDATE words SET morphology = ?
                        WHERE book = ? AND chapter = ? AND verse = ? AND position = ?""",
                    (code, a.book, w["chapter"], w["verse"], w["position"]))
        if not code:
            no_code += 1
    con.commit()
    con.close()

    paired = len(words) - unpaired
    print(f"MorphGNT {VERSION} / {a.file}: {len(tokens)} source tokens")
    print(f"book {a.book} in {a.db}: {len(words)} words")
    print(f"  paired      {paired:6d}  ({paired / len(words) * 100:.2f}%)")
    print(f"  unpaired    {unpaired:6d}  ({unpaired / len(words) * 100:.2f}%)"
          + ("  - existing code kept" if a.keep_existing
             else f", of which without code {no_code}"))
    print(f"  changed     {changed:6d}")


if __name__ == "__main__":
    main()
