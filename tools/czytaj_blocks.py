# -*- coding: utf-8 -*-
"""
Wspólny model tekstu do czytania (czytaj.html, ePUB, PDF).

Bierze perykopę z app.api_czytanie() — słowa NA28 + spany formatowania — i składa
z niej bloki: akapity, wiersze poezji i przerwy strofy, a przy każdym słowie
klasy (słowa Jezusa, inni mówcy, cytat ST, wtrącenie narratora), odsyłacz po
cytacie oraz znaczniki początku wersetu i rozdziału. To dokładny odpowiednik
logiki w browser/czytaj.html (funkcja perykopa), żeby wszystkie nośniki pokazywały
ten sam podział.

Blok:  {"typ": "p" | "w" | "s", "slowa": [...]}
         p — akapit, w — wiersz poezji, s — przerwa strofy (bez słów)
Słowo: {"ch", "v", "pos", "tekst", "segmenty", "klasy": set(...),
        "ref_po": "Wj 3,14" | None, "nowy_wers": bool, "nowy_rozdzial": bool}
Klasy: jezus, inny, cyt, kom.
"""


def kl(ch, v, pos):
    """Porządek kotwic (rozdział, werset, pozycja) jako jedna liczba."""
    return ch * 10_000_000 + v * 10_000 + pos


def bloki(perykopa):
    spany = [{"kind": s[0], "a": kl(*s[1:4]), "b": kl(*s[4:7]),
              "speaker": s[7], "ref": s[8]} for s in perykopa["spans"]]

    def punkty(rodzaj):
        return {s["a"] for s in spany if s["kind"] == rodzaj}

    akapity, strofy = punkty("akapit"), punkty("strofa")
    wiersze = [s for s in spany if s["kind"] == "wiersz"]
    pocz_linii = {s["a"] for s in wiersze}
    kon_linii = {s["b"] for s in wiersze}
    zakresy = [s for s in spany if s["kind"] in ("mowa", "cytat", "komentarz")]
    ref_po = {s["b"]: s["ref"] for s in spany if s["kind"] == "cytat"}

    wynik, biezacy = [], None
    ostatni_wers = ostatni_rozdz = None

    def otworz(typ):
        nonlocal biezacy
        biezacy = {"typ": typ, "slowa": []}
        wynik.append(biezacy)

    for i, w in enumerate(perykopa["words"]):
        ch, v, pos, tekst = w[0], w[1], w[2], w[3]
        segmenty = w[4] if len(w) > 4 else None
        k = kl(ch, v, pos)
        if i and k in akapity:
            biezacy = None
        if k in strofy:
            biezacy = None
            wynik.append({"typ": "s", "slowa": []})
        if k in pocz_linii and (biezacy is None or biezacy["typ"] != "w"):
            otworz("w")
        elif biezacy is None:
            otworz("p")

        wers = (ch, v)
        nowy_wers = wers != ostatni_wers
        nowy_rozdzial = nowy_wers and v == 1 and ch != ostatni_rozdz
        if nowy_wers:
            ostatni_wers = wers
        if nowy_rozdzial:
            ostatni_rozdz = ch

        aktywne = [s for s in zakresy if s["a"] <= k <= s["b"]]
        mowcy = [s["speaker"] for s in aktywne if s["kind"] == "mowa"]
        klasy = set()
        if mowcy and all(m == "Jezus" for m in mowcy):
            klasy.add("jezus")
        elif mowcy:
            klasy.add("inny")
        if any(s["kind"] == "cytat" for s in aktywne):
            klasy.add("cyt")
        if any(s["kind"] == "komentarz" for s in aktywne):
            klasy.add("kom")

        biezacy["slowa"].append({
            "ch": ch, "v": v, "pos": pos, "tekst": tekst, "segmenty": segmenty,
            "klasy": klasy, "ref_po": ref_po.get(k),
            "nowy_wers": nowy_wers, "nowy_rozdzial": nowy_rozdzial})

        if k in kon_linii and biezacy["typ"] == "w":
            biezacy = None
    return wynik
