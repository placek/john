#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Warstwa formatowania tekstu NA28 — tabela `spans` w db.sqlite.

Zasada: adnotacje stoją NAD siatką słów (book, chapter, verse, position) —
tą samą, na której leżą interlinia, znacznik `red` i sigla aparatu NA28.
Dzięki temu jedna warstwa obsłuży przeglądarkę, Typst i przyszły pełny
skład tekstu z ligaturami. Zakresy są domknięte: [od, do] włącznie, a kotwica
to trójka (rozdział, werset, pozycja). Pozycje w werseie mogą mieć luki —
porównujemy krotki, nie liczymy słów.

Rodzaje (kind):
  akapit       punkt   nowy akapit PRZED słowem kotwicy
  strofa       punkt   przerwa strofy (w tekście poetyckim) PRZED słowem
  wiersz       zakres  jeden wiersz poezji/hymnu (każdy wiersz w nowej linii)
  mowa         zakres  wypowiedź; speaker = mówiący; mowy mogą się zagnieżdżać
  cytat        zakres  cytat ze Starego Testamentu; ref = „Ps 69,10",
                       relation = cytat | aluzja
  komentarz    zakres  wtrącenie narratora (wyjaśnienie, glosa)
  wersaliki    zakres  słowa składane wersalikami (np. imię Boże ἐγώ εἰμι w J 6,20);
                       wielkie litery stosuje API — dane słów zostają nietknięte

Użycie:
  python3 tools/format_spans.py init        # utwórz tabelę (idempotentnie)
  python3 tools/format_spans.py seed-red    # mowa/Jezus z ciągów red=1
  python3 tools/format_spans.py check       # walidacja + statystyki
  python3 tools/format_spans.py show 2,13   # werset (lub 2,13-17) ze spanami
  python3 tools/format_spans.py tekst 2     # rozdział (lub 2,13-17) jako tekst;
                                            #   słowa Jezusa w «…», sigla zachowane
  python3 tools/format_spans.py lint        # częściowe nakładanie się spanów

Jako biblioteka (skrypty adnotujące):
  import format_spans as fs
  fs.dodaj("cytat", fs.slowo(2, 17, "ζῆλος"), fs.slowo(2, 17, "με"),
           ref="Ps 69,10", relation="cytat")
"""
import os
import pathlib
import sqlite3
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
# FS_DB pozwala próbować adnotacji na kopii bazy
DB = pathlib.Path(os.environ.get("FS_DB", ROOT / "db.sqlite"))
KSIEGA = 500  # Ewangelia Jana w bazie źródłowej

RODZAJE = ("akapit", "strofa", "wiersz", "mowa", "cytat", "komentarz", "wersaliki")
PUNKTOWE = ("akapit", "strofa")
RELACJE = ("cytat", "aluzja")

SCHEMA = """
CREATE TABLE IF NOT EXISTS spans(
  id        integer PRIMARY KEY,
  book      integer NOT NULL,
  kind      text    NOT NULL CHECK (kind IN
            ('akapit','strofa','wiersz','mowa','cytat','komentarz','wersaliki')),
  ch_from   integer NOT NULL, v_from integer NOT NULL, pos_from integer NOT NULL,
  ch_to     integer NOT NULL, v_to   integer NOT NULL, pos_to   integer NOT NULL,
  speaker   text,
  ref       text,
  relation  text CHECK (relation IS NULL OR relation IN ('cytat','aluzja')),
  note      text,
  CHECK ((ch_from, v_from, pos_from) <= (ch_to, v_to, pos_to)),
  CHECK (kind NOT IN ('akapit','strofa')
         OR (ch_from, v_from, pos_from) = (ch_to, v_to, pos_to)),
  CHECK (kind <> 'mowa'  OR speaker IS NOT NULL),
  CHECK (kind <> 'cytat' OR (ref IS NOT NULL AND relation IS NOT NULL)),
  UNIQUE (book, kind, ch_from, v_from, pos_from, ch_to, v_to, pos_to, speaker, ref)
);
CREATE INDEX IF NOT EXISTS spans_od ON spans(book, ch_from, v_from);
"""


def polacz():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def init():
    con = polacz()
    # CHECK w SQLite nie da się zmienić przez ALTER: starsza tabela bez rodzaju
    # `wersaliki` jest przebudowywana (dane kopiowane bez zmian)
    stara = con.execute("SELECT sql FROM sqlite_master WHERE name='spans'").fetchone()
    if stara and "wersaliki" not in stara[0]:
        con.executescript("ALTER TABLE spans RENAME TO spans_stara; DROP INDEX IF EXISTS spans_od;")
        con.executescript(SCHEMA)
        con.execute("""INSERT INTO spans SELECT id, book, kind, ch_from, v_from, pos_from,
                       ch_to, v_to, pos_to, speaker, ref, relation, note FROM spans_stara""")
        con.execute("DROP TABLE spans_stara")
    con.executescript(SCHEMA)
    con.commit()
    con.close()


def _norm(s):
    """Greka bez akcentów, wielkości liter i sigli aparatu — do szukania słów."""
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "".join(c for c in s.replace("ς", "σ") if "α" <= c <= "ω")


def slowa_wersetu(ch, v, con=None):
    zamknij = con is None
    con = con or polacz()
    wiersze = con.execute("""SELECT position, text, red FROM words
                             WHERE book=? AND chapter=? AND verse=?
                             ORDER BY position""", (KSIEGA, ch, v)).fetchall()
    if zamknij:
        con.close()
    return wiersze


def slowo(ch, v, forma, n=1, con=None):
    """Kotwica (ch, v, pos) n-tego wystąpienia słowa `forma` w wersecie.
    Porównanie bez akcentów i sigli. Błąd, gdy słowa brak (nie zgadujemy)."""
    cel = _norm(forma)
    trafienia = [w["position"] for w in slowa_wersetu(ch, v, con)
                 if _norm(w["text"]) == cel]
    if len(trafienia) < n:
        raise LookupError(f"{ch},{v}: brak słowa „{forma}” (n={n}); "
                          f"werset: {[w['text'] for w in slowa_wersetu(ch, v, con)]}")
    return (ch, v, trafienia[n - 1])


def pierwsze(ch, v, con=None):
    w = slowa_wersetu(ch, v, con)
    return (ch, v, w[0]["position"])


def ostatnie(ch, v, con=None):
    w = slowa_wersetu(ch, v, con)
    return (ch, v, w[-1]["position"])


def dodaj(kind, od, do=None, speaker=None, ref=None, relation=None,
          note=None, con=None):
    """Dodaje span; dla rodzajów punktowych `do` pomijamy."""
    if kind not in RODZAJE:
        raise ValueError(f"nieznany rodzaj: {kind}")
    do = do or od
    zamknij = con is None
    con = con or polacz()
    # UNIQUE w SQLite nie zrównuje NULL-i, więc idempotencję pilnujemy sami (IS)
    if con.execute("""SELECT 1 FROM spans WHERE book=? AND kind=?
                      AND ch_from=? AND v_from=? AND pos_from=?
                      AND ch_to=? AND v_to=? AND pos_to=?
                      AND speaker IS ? AND ref IS ?""",
                   (KSIEGA, kind, *od, *do, speaker, ref)).fetchone():
        if zamknij:
            con.close()
        return
    con.execute("""INSERT INTO spans
        (book, kind, ch_from, v_from, pos_from, ch_to, v_to, pos_to,
         speaker, ref, relation, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (KSIEGA, kind, *od, *do, speaker, ref, relation, note))
    if zamknij:
        con.commit()
        con.close()


def seed_red():
    """mowa/Jezus z ciągłych przebiegów red=1 (po całym słowniku słów)."""
    con = polacz()
    con.execute("DELETE FROM spans WHERE kind='mowa' AND speaker='Jezus' "
                "AND note='z red'")
    wszystkie = con.execute("""SELECT chapter, verse, position, red FROM words
                               WHERE book=? ORDER BY chapter, verse, position""",
                            (KSIEGA,)).fetchall()
    poczatek = koniec = None
    n = 0
    for w in wszystkie + [None]:
        kotwica = (w["chapter"], w["verse"], w["position"]) if w else None
        if w and w["red"]:
            poczatek = poczatek or kotwica
            koniec = kotwica
        elif poczatek:
            dodaj("mowa", poczatek, koniec, speaker="Jezus", note="z red", con=con)
            n += 1
            poczatek = koniec = None
    con.commit()
    con.close()
    print(f"seed-red: {n} wypowiedzi Jezusa")


def check():
    con = polacz()
    zle = 0
    slowa = {(r[0], r[1], r[2]) for r in con.execute(
        "SELECT chapter, verse, position FROM words WHERE book=?", (KSIEGA,))}
    for s in con.execute("SELECT * FROM spans ORDER BY id"):
        for kotw in ((s["ch_from"], s["v_from"], s["pos_from"]),
                     (s["ch_to"], s["v_to"], s["pos_to"])):
            if kotw not in slowa:
                print(f"BŁĄD span {s['id']} ({s['kind']}): brak słowa {kotw}")
                zle += 1
    print("rodzaj      liczba")
    for r in con.execute("SELECT kind, count(*) n FROM spans GROUP BY kind"):
        print(f"{r['kind']:<11} {r['n']}")
    con.close()
    if zle:
        raise SystemExit(f"{zle} błędnych kotwic")
    print("OK — wszystkie kotwice istnieją w words")


def show(ref):
    ch, reszta = ref.split(",", 1)
    od, _, do = reszta.partition("-")
    con = polacz()
    for v in range(int(od), int(do or od) + 1):
        print(f"--- {ch},{v}")
        for w in slowa_wersetu(int(ch), v, con):
            znaczniki = [f"{s['kind']}"
                         + (f":{s['speaker'] or s['ref']}" if s['speaker'] or s['ref'] else "")
                         for s in con.execute("""SELECT * FROM spans WHERE book=? AND
                           (?,?,?) BETWEEN (ch_from,v_from,pos_from) AND (ch_to,v_to,pos_to)""",
                                              (KSIEGA, int(ch), v, w["position"]))]
            print(f"{w['position']:>3} {w['text']:<22} {' '.join(znaczniki)}")
    con.close()


def tekst(ref):
    """Rozdział (`2`) albo zakres wersetów (`2,13-17`) jako zwarty tekst
    do czytania przy adnotowaniu; słowa Jezusa (red) w «…»."""
    ch, _, reszta = ref.partition(",")
    con = polacz()
    if reszta:
        od, _, do = reszta.partition("-")
        wersety = range(int(od), int(do or od) + 1)
    else:
        wersety = [r[0] for r in con.execute(
            "SELECT DISTINCT verse FROM words WHERE book=? AND chapter=? ORDER BY verse",
            (KSIEGA, int(ch)))]
    for v in wersety:
        czesci, w_czerwieni = [], False
        for w in slowa_wersetu(int(ch), v, con):
            if w["red"] and not w_czerwieni:
                czesci.append("«")
            if not w["red"] and w_czerwieni:
                czesci.append("»")
            w_czerwieni = bool(w["red"])
            czesci.append(w["text"])
        if w_czerwieni:
            czesci.append("»")
        print(f"{ch},{v}  " + " ".join(czesci).replace("« ", "«").replace(" »", "»"))
    con.close()


def lint():
    """Dla rodzajów zakresowych: dwa spany tego samego rodzaju mają być
    rozłączne albo zagnieżdżone — częściowe nakładanie to zwykle błąd kotwicy."""
    con = polacz()
    uwagi = 0
    for rodzaj in ("mowa", "cytat", "wiersz", "komentarz", "wersaliki"):
        sp = con.execute("""SELECT * FROM spans WHERE kind=? ORDER BY
                            ch_from, v_from, pos_from""", (rodzaj,)).fetchall()
        for i, a in enumerate(sp):
            a0 = (a["ch_from"], a["v_from"], a["pos_from"])
            a1 = (a["ch_to"], a["v_to"], a["pos_to"])
            for b in sp[i + 1:]:
                b0 = (b["ch_from"], b["v_from"], b["pos_from"])
                b1 = (b["ch_to"], b["v_to"], b["pos_to"])
                if b0 > a1:
                    break
                if b1 > a1 and b0 > a0:       # b zaczyna się w a i wychodzi poza a
                    print(f"nakładanie {rodzaj}: {a['id']} {a0}-{a1} / {b['id']} {b0}-{b1}")
                    uwagi += 1
    for r in con.execute("""SELECT id, ch_from, v_from, pos_from FROM spans
                            WHERE kind='akapit' GROUP BY ch_from, v_from, pos_from
                            HAVING count(*) > 1"""):
        print(f"podwójny akapit w {r['ch_from']},{r['v_from']}")
        uwagi += 1
    con.close()
    print("lint: bez uwag" if not uwagi else f"lint: {uwagi} uwag")


if __name__ == "__main__":
    komenda = sys.argv[1] if len(sys.argv) > 1 else "check"
    if komenda == "init":
        init()
        print("OK — tabela spans gotowa")
    elif komenda == "seed-red":
        init()
        seed_red()
    elif komenda == "check":
        check()
    elif komenda == "tekst":
        tekst(sys.argv[2])
    elif komenda == "lint":
        lint()
    elif komenda == "show":
        show(sys.argv[2])
    else:
        raise SystemExit(__doc__)
