#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Przeglądarka egzegezy Ewangelii Jana — bardzo prosty serwer.

Uruchomienie:   python3 browser/app.py   (lub: make serve)
Potem:          http://localhost:8000

Bez zależności zewnętrznych (tylko biblioteka standardowa).
Baza jest otwierana w trybie tylko do odczytu.
"""
import html
import html.parser
import http.server
import itertools
import json
import os
import pathlib
import re
import socketserver
import sqlite3
import sys
import unicodedata
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent          # browser/
ROOT = HERE.parent
DB = ROOT / "data" / "egzegeza_jana.sqlite"
# Baza źródłowa tekstu: interlinia grecko-polska (words), aparat (commentaries)
# i Wulgata (latin_verses). Ewangelia Jana ma w niej numer księgi 500.
# Dołączamy ją do połączenia przez ATTACH jako `zrodlo` — jedno połączenie
# obsługuje obie bazy, a zapytania mogą łączyć egzegezę z tekstem w SQL.
DB_TEKST = ROOT / "db.sqlite"
MA_TEKST = DB_TEKST.exists()
KSIEGA_JANA = 500
PORT = int(os.environ.get("PORT", "8000"))

# ---- krój RGreekL: greka pisana ligaturami ---------------------------------
# Silnik (tools/rgreekl.py) i krój (rgreek.ttf) leżą w repozytorium, bo CI
# buduje stronę i PDF z samego checkoutu — trzymane obok, w ../rgreekl, były
# niewidoczne dla runnera i ligatury cicho znikały z Pages i z PDF.
# Krój jest freeware Vernona E. Kooya: wolno rozprowadzać i osadzać
# w dokumencie, nie wolno modyfikować ani używać komercyjnie.
# RGREEKL_DIR nadal nadpisuje jedno i drugie, gdy silnik trzymasz poza repo.
# Gdy silnika nie ma, pole greek_rgreekl jest None i przeglądarka rysuje
# zwykłą grekę Unicode — nic się nie psuje.
_RGREEKL_ZEWN = os.environ.get("RGREEKL_DIR")
RGREEKL_DIR = pathlib.Path(_RGREEKL_ZEWN) if _RGREEKL_ZEWN else ROOT / "tools"
RGREEKL_FONT = (RGREEKL_DIR if _RGREEKL_ZEWN else ROOT) / "rgreek.ttf"
RGREEKL_RODZINA = "Rgreekl2"          # nazwa rodziny w rgreek.ttf


def _wczytaj_rgreekl():
    """(modul, ustawienia) albo None. Ustawienia = domyślne skryptu, czyli to,
    co rgreekl.py robi wywołany bez argumentów."""
    if not (RGREEKL_DIR / "rgreekl.py").exists():
        return None
    if str(RGREEKL_DIR) not in sys.path:
        sys.path.insert(0, str(RGREEKL_DIR))
    try:
        import rgreekl
    except ImportError:
        return None
    return rgreekl, rgreekl.settings_from(rgreekl.build_parser().parse_args([]))


RGREEKL = _wczytaj_rgreekl()

# Diakrytyki pisane osobno przed wielką literą — w tekście Jana jest to U+1FCF
# przed Η (J 11,1; 11,55; 12,20; 18,25). Enkoder normalizuje wejście do NFD
# i taki znak rozkłada mu się na spację z markami, bez litery bazowej, więc
# przydech i cyrkumfleks przepadają. Składamy je z następną literą wcześniej:
# U+1FCF + Η daje Ἦ (U+1F2E), które enkoder rozumie.
_MARKI_PISANE_OSOBNO = {}
for _cp in range(0x1FBD, 0x2000):
    _rozklad = unicodedata.normalize("NFKD", chr(_cp))
    if (len(_rozklad) > 1 and _rozklad[0] == " "
            and all(unicodedata.combining(_c) for _c in _rozklad[1:])):
        _MARKI_PISANE_OSOBNO[chr(_cp)] = _rozklad[1:]


def _zloz_marki(tekst):
    wynik = []
    i = 0
    while i < len(tekst):
        znak = tekst[i]
        nastepny = tekst[i + 1] if i + 1 < len(tekst) else ""
        marki = _MARKI_PISANE_OSOBNO.get(znak)
        if marki and nastepny.isalpha():
            wynik.append(unicodedata.normalize("NFC", nastepny + marki))
            i += 2
        else:
            wynik.append(znak)
            i += 1
    return "".join(wynik)


def koduj_rgreekl(tekst):
    """Werset jako lista odcinków [{lig, text}, ...] albo None, gdy silnika nie ma.

    Odcinki lig=True są zakodowane dla kroju RGreekL — to znaki z zakresów
    łacińskich, które wyglądają jak greka dopiero pod tym krojem. Odcinki
    lig=False to nawiasy edytorskie NA28: ten font mapuje ( ) na przydechy,
    a [ ] na litery, więc muszą zostać poza krojem ligaturowym. Kryterium jest
    zbiór rgreekl.ODD — dokładnie te znaki, które font trzyma jako klawisze.
    """
    if not RGREEKL or not tekst:
        return None
    modul, ustawienia = RGREEKL
    odcinki = []
    for ligatury, znaki in itertools.groupby(_zloz_marki(tekst),
                                             lambda z: z not in modul.ODD):
        frag = "".join(znaki)
        if ligatury:
            klastry, _ = modul.parse_unicode(frag, ustawienia["circ"])
            frag = modul.encode(klastry, ustawienia)["text"]
        odcinki.append({"lig": ligatury, "text": frag})
    return odcinki



def _pytaj(sql, args=()):
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if MA_TEKST:
        con.execute("ATTACH DATABASE ? AS zrodlo", (f"file:{DB_TEKST}?mode=ro",))
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def q(sql, args=()):
    return _pytaj(sql, args)


def qt(sql, args=()):
    """Zapytanie sięgające tabel bazy źródłowej (zrodlo.*); bez niej brak danych."""
    if not MA_TEKST:
        return []
    return _pytaj(sql, args)


class _CzystyAparat(html.parser.HTMLParser):
    """Aparat w bazie jest HTML-em z odsyłaczami do wewnętrznej pomocy
    (`href="C:@1018 0"`). Zostawiamy sam tekst i minimalny zestaw znaczników:
    <el> (greka) zamieniamy na rozpoznawalny <span>, resztę odrzucamy."""

    DOZWOLONE = {"sup", "sub", "em", "i", "b", "small"}

    def __init__(self):
        super().__init__()
        self.kawalki = []
        self.stos = []          # źródło bywa niedomknięte — domykamy sami

    def handle_starttag(self, tag, attrs):
        if tag in self.DOZWOLONE:
            self.kawalki.append(f"<{tag}>")
            self.stos.append(tag)
        elif tag == "el":
            self.kawalki.append('<span class="ap-gr">')
            self.stos.append("span")

    def handle_endtag(self, tag):
        znacznik = "span" if tag == "el" else tag
        if znacznik not in self.stos:
            return                       # zamknięcie bez otwarcia — pomijamy
        while self.stos:                 # domknij też to, co zostało otwarte w środku
            otwarty = self.stos.pop()
            self.kawalki.append(f"</{otwarty}>")
            if otwarty == znacznik:
                break

    def handle_data(self, data):
        self.kawalki.append(html.escape(data))

    def zamknij(self):
        self.close()
        while self.stos:
            self.kawalki.append(f"</{self.stos.pop()}>")
        return " ".join("".join(self.kawalki).split())


_SUP = re.compile(r"<sup>((?:(?!</?sup>).)*)</sup>")


def oczysc_aparat(tekst):
    p = _CzystyAparat()
    p.feed(tekst or "")
    wynik = p.zamknij()
    # W źródle bywa gubione </sup>, więc po zbilansowaniu indeksem górnym
    # obejmowane są całe frazy. Prawdziwe siglum jest krótkie (75, *, ms,
    # v.l., 1.13) — dłuższe zawartości rozwijamy do zwykłego tekstu.
    while True:
        krotszy = _SUP.sub(lambda m: m.group(0) if len(m.group(1)) <= 6 else m.group(1), wynik)
        if krotszy == wynik:
            return wynik
        wynik = krotszy


# ---------------------------------------------------------------- API
def api_intro():
    """Wprowadzenie do całej księgi: meta (tytuł/motto/lead) + drzewo sekcji."""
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
    return q("""
        SELECT p.id, p.title, p.motto, p.status, p.chapter_start,
               b.abbrev_pl || ' ' || p.chapter_start || ',' || p.verse_start ||
               '-' || CASE WHEN p.chapter_start = p.chapter_end
                           THEN p.verse_end
                           ELSE p.chapter_end || ',' || p.verse_end END AS siglum
        FROM pericope p JOIN book b ON b.id = p.book_id
        ORDER BY p.position
    """)


def _zastosuj_wersaliki(wersety, interlinia, spany):
    """Rodzaj spanu `wersaliki` (tools/format_spans.py): słowa składane wielkimi
    literami — np. imię Boże ἐγώ εἰμι w J 6,20. Dane w bazie zostają nietknięte;
    wielkie litery stosujemy dopiero tu, w odpowiedzi API:
      • interlinia — grecka forma i polski odpowiednik słowa,
      • tekst perykopy (kolumna grecka, także wersja ligaturowa) — dopasowanie
        frazy z samych słów spanu; gdy w wersecie sigla rozdzielają słowa i fraza
        się nie znajdzie, werset zostaje bez zmian (bez zgadywania)."""
    zakresy = [((s["ch_from"], s["v_from"], s["pos_from"]), (s["ch_to"], s["v_to"], s["pos_to"]))
               for s in spany if s["kind"] == "wersaliki"]
    if not zakresy:
        return
    sigla = re.compile(r"[°˸⸀-⸟][¹²³]?|[·,.;:?!]")
    for od, do in zakresy:
        slowa = [w for w in interlinia
                 if od <= (w["chapter"], w["verse"], w["position"]) <= do]
        for w in slowa:
            w["text"] = w["text"].upper()
            if w.get("translation"):
                w["translation"] = w["translation"].upper()
        for (ch, v) in {(w["chapter"], w["verse"]) for w in slowa}:
            fraza = " ".join(sigla.sub("", w["text"].lower()).strip()
                             for w in slowa if (w["chapter"], w["verse"]) == (ch, v)).strip()
            for wers in wersety:
                if (wers["chapter"], wers["verse_num"]) == (ch, v) and fraza in wers["text_greek"]:
                    wers["text_greek"] = wers["text_greek"].replace(fraza, fraza.upper(), 1)
                    wers["greek_rgreekl"] = koduj_rgreekl(wers["text_greek"])


def api_pericope(pid):
    head = q("""SELECT p.*, b.abbrev_pl FROM pericope p
                JOIN book b ON b.id = p.book_id WHERE p.id = ?""", (pid,))
    if not head:
        return None
    head = head[0]

    # zakres wersetów porównujemy parami (rozdział, werset) — perykopa może
    # przekraczać granicę rozdziałów (np. J 7,53-8,11)
    zakres = (head["book_id"], head["chapter_start"], head["verse_start"],
              head["chapter_end"], head["verse_end"])

    verses = q("""SELECT v.chapter, v.verse_num, v.text_greek, v.text_working_pl
                  FROM verse v
                  WHERE v.book_id = ?
                    AND (v.chapter, v.verse_num) BETWEEN (?, ?) AND (?, ?)
                  ORDER BY v.chapter, v.verse_num""", zakres)
    for v in verses:
        v["greek_rgreekl"] = koduj_rgreekl(v["text_greek"])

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

    # odniesienia mogą wisieć na perykopie, sekcji albo jednostce analizy
    refs = q("""SELECT sr.target_label, sr.relation, sr.note_md,
                       CASE WHEN sr.pericope_id IS NOT NULL THEN 'perykopa'
                            WHEN sr.section_id  IS NOT NULL THEN sec.title
                            ELSE 'analiza ' || cb.label END AS kotwica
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
                   ORDER BY v.chapter, v.verse_num""", zakres)

    # leksemy występujące w perykopie — do przypisów słownikowych przy blokach
    lexemes = q("""SELECT l.lemma, l.translit, l.pos, l.gloss_pl,
                          lo.form_in_text, v.chapter, v.verse_num
                   FROM lexeme_occurrence lo
                   JOIN lexeme l ON l.id = lo.lexeme_id
                   JOIN verse v ON v.id = lo.verse_id
                   WHERE v.book_id = ?
                     AND (v.chapter, v.verse_num) BETWEEN (?, ?) AND (?, ?)
                   ORDER BY v.chapter, v.verse_num, l.lemma""", zakres)

    # interlinia grecko-polska z bazy źródłowej (db.sqlite): słowo po słowie,
    # z kodem Stronga, morfologią i znacznikiem `red` (słowa Jezusa)
    interlinia = qt("""SELECT chapter, verse, position, text, translation,
                              strong, morphology, red
                       FROM zrodlo.words
                       WHERE book = ?
                         AND (chapter, verse) BETWEEN (?, ?) AND (?, ?)
                       ORDER BY chapter, verse, position""",
                    (KSIEGA_JANA, head["chapter_start"], head["verse_start"],
                     head["chapter_end"], head["verse_end"]))

    # warstwa formatowania tekstu (tools/format_spans.py): akapity, mowy,
    # cytaty ST, poezja, wtrącenia narratora — zakresy nad siatką słów.
    # Starszy db.sqlite bez tabeli `spans` po prostu nie daje formatowania.
    try:
        spany = qt("""SELECT id, kind, ch_from, v_from, pos_from, ch_to, v_to, pos_to,
                             speaker, ref, relation, note
                      FROM zrodlo.spans
                      WHERE book = ?
                        AND (ch_to, v_to) >= (?, ?) AND (ch_from, v_from) <= (?, ?)
                      ORDER BY ch_from, v_from, pos_from, ch_to DESC, v_to DESC, pos_to DESC""",
                   (KSIEGA_JANA, head["chapter_start"], head["verse_start"],
                    head["chapter_end"], head["verse_end"]))
    except sqlite3.OperationalError:
        spany = []

    # Wulgata — trzecia kolumna tekstu paralelnego
    lacina = qt("""SELECT chapter, verse, text
                   FROM zrodlo.latin_verses
                   WHERE book = ?
                     AND (chapter, verse) BETWEEN (?, ?) AND (?, ?)
                   ORDER BY chapter, verse""",
                (KSIEGA_JANA, head["chapter_start"], head["verse_start"],
                 head["chapter_end"], head["verse_end"]))

    # aparat krytyczny NA28 (commentaries) — wpisy kluczowane markerem, który
    # jest wpleciony w tekst grecki interlinii (np. °, ⸀, ⸂)
    aparat = [{"chapter": r["chapter_from"], "verse": r["verse_from"],
               "marker": r["marker"], "text": oczysc_aparat(r["text"])}
              for r in qt("""SELECT chapter_from, verse_from, marker, text
                             FROM zrodlo.commentaries
                             WHERE book = ?
                               AND (chapter_from, verse_from) BETWEEN (?, ?) AND (?, ?)
                             ORDER BY chapter_from, verse_from, marker""",
                          (KSIEGA_JANA, head["chapter_start"], head["verse_start"],
                           head["chapter_end"], head["verse_end"]))]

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

    _zastosuj_wersaliki(verses, interlinia, spany)

    return {"head": head, "verses": verses, "sections": sections,
            "blocks": blocks, "units": units, "catena": catena,
            "refs": refs, "textual": textual,
            "lexemes": lexemes, "interlinia": interlinia, "spans": spany, "aparat": aparat,
            "lacina": lacina, "themes": [t["name"] for t in themes]}


def api_search(term):
    term = term.strip()
    if not term:
        return []
    rows = q("""SELECT entity, entity_id,
                       snippet(fts_tresc, 0, '<mark>', '</mark>', '…', 18) AS snip
                FROM fts_tresc WHERE fts_tresc MATCH ? LIMIT 60""", (f'"{term}"',))
    out = []
    for r in rows:
        loc = _locate(r["entity"], r["entity_id"])
        if loc:
            out.append({**loc, "snippet": r["snip"], "entity": r["entity"]})
    return out


def _locate(entity, eid):
    """Ustala perykopę i etykietę dla trafienia FTS."""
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
                       group_concat(v.chapter || ',' || v.verse_num, '; ') AS miejsca
                FROM lexeme l
                LEFT JOIN lexeme_occurrence lo ON lo.lexeme_id = l.id
                LEFT JOIN verse v ON v.id = lo.verse_id
                GROUP BY l.id HAVING miejsca IS NOT NULL
                ORDER BY l.lemma""")


def api_themes():
    # Każdy motyw rozwijamy do perykop, których dotyka — kotwica motywu
    # (theme_link) wisi na perykopie, sekcji, bloku albo jednostce analizy,
    # więc do perykopy docieramy przez COALESCE po całym łańcuchu.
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
    motywy, indeks = [], {}
    for r in rows:
        m = indeks.get(r["theme_id"])
        if m is None:
            m = {"name": r["name"], "description_md": r["description_md"],
                 "pericopes": [], "_pid": {}}
            indeks[r["theme_id"]] = m
            motywy.append(m)
        pid = r["pericope_id"]
        if pid is None:
            continue
        pp = m["_pid"].get(pid)
        if pp is None:
            pp = {"id": pid, "siglum": r["siglum"], "title": r["title"], "n": 0}
            m["_pid"][pid] = pp
            m["pericopes"].append(pp)
        pp["n"] += 1
    for m in motywy:
        m.pop("_pid")
        m["powiazania"] = sum(pp["n"] for pp in m["pericopes"])
    return motywy


_SIGLA_NA28 = re.compile(r"([°˸⸀-⸟][¹²³]?)")


def segmenty_slowa(tekst):
    """Słowo jako lista segmentów dla strony czytaj.html albo None bez silnika.
    Każdy segment to napis z prefiksem rodzaju: `s` — znak aparatu NA28 (zostaje
    Unicode, bo to przycisk), `l` — grecka zakodowana dla RGreekL, `n` — znaki,
    które muszą zostać poza krojem ligaturowym (nawiasy edytorskie).
    Kodowanie słowo po słowie daje to samo co kodowanie całego wersetu — sprawdzone
    na wszystkich 878 wersetach — więc sigla można wydzielić bez utraty ligatur."""
    if not RGREEKL:
        return None
    segmenty = []
    for kawalek in _SIGLA_NA28.split(tekst):
        if not kawalek:
            continue
        if _SIGLA_NA28.fullmatch(kawalek):
            segmenty.append("s" + kawalek)
            continue
        for o in koduj_rgreekl(kawalek.strip()) or []:
            if o["text"]:
                segmenty.append(("l" if o["lig"] else "n") + o["text"])
    return segmenty


def api_czytanie():
    """Cała Ewangelia do czytania ciągłego (strona czytaj.html): na perykopę
    same słowa NA28, spany formatowania i aparat — bez komentarza, więc lekko.
    Słowa: [rozdz, werset, pozycja, tekst, segmenty|None]; spany: [rodzaj, rozdz1, w1, poz1,
    rozdz2, w2, poz2, mówca, ref, relacja]; aparat: [rozdz, werset, znak, tekst]."""
    wynik = []
    for p in api_pericopes():
        d = api_pericope(p["id"])
        wynik.append({
            "id": p["id"], "title": p["title"], "siglum": p["siglum"],
            "words": [[w["chapter"], w["verse"], w["position"], w["text"],
                       segmenty_slowa(w["text"])] for w in d["interlinia"]],
            "spans": [[s["kind"], s["ch_from"], s["v_from"], s["pos_from"],
                       s["ch_to"], s["v_to"], s["pos_to"],
                       s["speaker"], s["ref"], s["relation"]] for s in d["spans"]],
            "aparat": [[a["chapter"], a["verse"], a["marker"], a["text"]]
                       for a in d["aparat"]],
        })
    return wynik


ROUTES = {
    "/api/czytanie":  lambda p: api_czytanie(),
    "/api/intro":     lambda p: api_intro(),
    "/api/pericopes": lambda p: api_pericopes(),
    "/api/pericope":  lambda p: api_pericope(int(p.get("id", ["1"])[0])),
    "/api/search":    lambda p: api_search(p.get("q", [""])[0]),
    "/api/lexicon":   lambda p: api_lexicon(),
    "/api/themes":    lambda p: api_themes(),
}


class Handler(http.server.SimpleHTTPRequestHandler):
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
            except Exception as exc:  # czytelny błąd zamiast stack trace w przeglądarce
                payload = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(payload)
            return
        # zasoby spoza browser/: PDF i kroje. rgreek.ttf leży w ../rgreekl,
        # czyli poza repozytorium — podajemy go z miejsca, w którym mieszka.
        if self._plik_obok(parsed.path, tylko_naglowki=False):
            return
        if parsed.path == "/":
            self.path = "/index.html"
        elif parsed.path == "/czytaj":
            self.path = "/czytaj.html"
        return super().do_GET()

    def do_HEAD(self):
        # strona czytaj.html sprawdza HEAD-em, czy pliki do pobrania istnieją
        parsed = urllib.parse.urlparse(self.path)
        if self._plik_obok(parsed.path, tylko_naglowki=True):
            return
        return super().do_HEAD()

    def _plik_obok(self, sciezka_zadania, tylko_naglowki):
        """Pliki leżące poza browser/ (PDF, ePUB, kroje). True, gdy obsłużono żądanie."""
        for sciezka, plik, typ in (("/egzegeza.pdf", ROOT / "egzegeza.pdf", "application/pdf"),
                                   ("/ewangelia-jana.pdf", ROOT / "ewangelia-jana.pdf", "application/pdf"),
                                   ("/ewangelia-jana.epub", ROOT / "ewangelia-jana.epub", "application/epub+zip"),
                                   ("/newathu.ttf", ROOT / "newathu.ttf", "font/ttf"),
                                   ("/rgreek.ttf", RGREEKL_FONT, "font/ttf")):
            if sciezka_zadania != sciezka:
                continue
            if not plik.exists():
                self.send_error(404, f"Brak {plik.name}")
                return True
            dane = plik.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(dane)))
            self.end_headers()
            if not tylko_naglowki:
                self.wfile.write(dane)
            return True
        return False

    def log_message(self, fmt, *args):
        pass  # cisza w konsoli


if __name__ == "__main__":
    os.chdir(HERE)
    if not DB.exists():
        raise SystemExit(f"Brak bazy: {DB}\nUruchom najpierw: python3 tools/egzegeza_jana_build.py")
    socketserver.TCPServer.allow_reuse_address = True  # pozwól ponownie zająć port po restarcie
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        print(f"Egzegeza Jana — serwer działa:  http://localhost:{PORT}")
        print("Zatrzymanie: Ctrl+C")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nZatrzymano.")
