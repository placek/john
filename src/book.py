"""Paths and per-book configuration (book.toml). Imported by every script in src/."""
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent

with open(ROOT / "book.toml", "rb") as _f:
    _CFG = tomllib.load(_f)

BOOK = _CFG["book"]
TEXT = _CFG.get("text", {})            # source-text builder settings ([text])
PARTS = _CFG["parts"]                  # [{"name": str, "from": [chapter, verse]}, ...]

SLUG = BOOK["slug"]
ABBREV = BOOK["abbrev"]
NAME = BOOK["name"]
EXEGESIS_NAME = BOOK["exegesis_name"]
GREEK_TITLE = BOOK["greek_title"]
CHAPTERS = BOOK["chapters"]
TEXT_BOOK_ID = BOOK["text_book_id"]
REPO = BOOK["repo"]
PORT = BOOK["port"]

# sources
DATA = ROOT / "data"
SCHEMA = DATA / "schema.sql"
INTRODUCTION = DATA / "introduction.json"
PERICOPES = DATA / "pericopes"          # NN-slug.json; file order = row-id order
TEXT_DB = DATA / "text.sqlite"          # source text: Greek, Latin, apparatus, spans
WEB = ROOT / "web"
FONTS = ROOT / "assets" / "fonts"

# generated (gitignored)
BUILD = ROOT / "build"
EXEGESIS_DB = BUILD / "exegesis.sqlite"
SITE = BUILD / "site"


def out(name):
    """Path of a generated artifact: build/<slug>-<name>, e.g. build/john-text.pdf."""
    BUILD.mkdir(exist_ok=True)
    return BUILD / f"{SLUG}-{name}"


if __name__ == "__main__":      # `python3 src/book.py SLUG` — used by the Makefile
    import sys
    print(globals()[sys.argv[1]])
