#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tekst Ewangelii do czytania jako PDF (Typst) — to samo formatowanie co
browser/czytaj.html: akapity, mowy (Jezus czerwienią, inni mówcy fioletem),
cytaty ze Starego Testamentu (pogrubione, z odsyłaczem), wiersze poezji,
wtrącenia narratora, numeracja wersetów i rozdziałów, znaki aparatu NA28 oraz
greka pisana ligaturami RGreekL.

Uruchomienie:  python3 tools/export_czytaj_typst.py   (wymaga zbudowanej bazy: make build)
Wynik:         ewangelia.typ  →  typst compile --font-path . ewangelia.typ ewangelia-jana.pdf

Układ: strona tytułowa, legenda i spis perykop bez paginacji; potem tekst, gdzie
dolny margines niesie numer strony, a górny adres tekstu widocznego na stronie
(„J 4,5–28" albo „J 4,50 – 5,3" przy przejściu przez granicę rozdziału).

Adres na górze strony: każdy werset ma dwa niewidoczne znaczniki <vs> (początek
i koniec wersetu). Pierwszy znacznik na stronie wskazuje pierwszy widoczny werset
(jeśli to znacznik końca, strona zaczyna się w środku wersetu), ostatni — ostatni;
bez znaczników na stronie (bardzo długi werset) obowiązuje ostatni znacznik
z poprzednich stron. Niczego tu nie wyznaczamy z położeń na stronie.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "browser"))
sys.path.insert(0, str(ROOT / "tools"))
import app  # noqa: E402
import czytaj_blocks  # noqa: E402
import export_typst as et  # noqa: E402  (q, esc, tekst_ligatur — wspólne z PDF egzegezy)

OUT = ROOT / "ewangelia.typ"
SIGLA = re.compile(r"([°˸⸀-⸟][¹²³]?)")

PREAMBULA = r"""// PLIK GENEROWANY — python3 tools/export_czytaj_typst.py. Nie edytować ręcznie.
#let zloto  = rgb("#a07800")   // numery wersetów i rozdziałów, sigla aparatu
#let czerw  = rgb("#c62f2c")   // słowa Jezusa
#let fiolet = rgb("#5c61b3")   // wypowiedzi innych osób
#let akcent = rgb("#b5421a")   // tytuły perykop, odsyłacze do ST
#let szary  = luma(110)

#set document(title: "Ewangelia według św. Jana — tekst grecki NA28")
#set page(paper: "a5", margin: (top: 2.2cm, bottom: 2cm, x: 1.7cm))
#set text(font: ("New Athena Unicode", "Libertinus Serif"), size: 9.5pt, lang: "pl", hyphenate: false)
#set par(justify: false, leading: 0.72em, spacing: 0.85em)

// słowo: kolor, pogrubienie (cytat ST — sztuczne, bo RGreekL nie ma pogrubienia) i treść;
// box = słowo nierozdzielne (zakodowany tekst to znaki łacińskie, w których Typst
// widziałby miejsca łamania wiersza)
#let sl(col, gruby, body) = box(text(fill: col, stroke: if gruby { 0.28pt + col } else { none }, body))
// numery: jeden prosty krój bezszeryfowy, cyfry lustrzane (lining) i tabelaryczne, bez pogrubień
#let kn = ("Liberation Sans", "DejaVu Sans", "Arial")
#let cyfry(rozm, base, n) = text(font: kn, size: rozm, fill: zloto, baseline: base, weight: "regular",
  features: ("lnum", "tnum"), str(n))
#let sg(z) = text(size: 0.78em, fill: zloto, baseline: -0.12em, z)
#let nw(n) = cyfry(0.6em, -0.4em, n)
#let rozdz(n) = cyfry(1.6em, 0em, n)
#let odsylacz(s) = box(text(size: 0.62em, fill: akcent, baseline: -0.4em, s))
// znacznik wersetu (początek lub koniec) — niewidoczny; z niego składa się adres na górze strony
#let vm(c, v, t) = [#metadata((c, v, t)) <vs>]
#let adres(a, b) = {
  let (c1, v1) = a
  let (c2, v2) = b
  if c1 == c2 and v1 == v2 { [J #c1,#v1] }
  else if c1 == c2 { [J #c1,#v1–#v2] }
  else { [J #c1,#v1 – #c2,#v2] }
}

#show heading.where(level: 1): it => block(above: 3.2em, below: 0.9em, sticky: true,
  text(size: 1.05em, tracking: 0.04em, weight: "bold", fill: akcent, it.body))
"""

STRONA_TYTULOWA = r"""
#page(numbering: none, header: none, footer: none)[
  #v(3.2cm)
  #align(center)[
    #text(size: 22pt, weight: "bold", fill: akcent)[Ewangelia według św. Jana]
    #v(0.5em)
    #text(size: 13pt)[tekst grecki — Nestle-Aland, wyd. 28]
    #v(1.6em)
    #text(size: 16pt)[ΚΑΤΑ ΙΩΑΝΝΗΝ (według Jana)]
  ]
]
#page(numbering: none, header: none, footer: none)[
  #text(size: 8.5pt)[
    #text(weight: "bold", fill: akcent)[Znaczenie oznaczeń]
    #v(0.4em)
    #text(fill: czerw)[Czerwień] — słowa Jezusa. \
    #text(fill: fiolet)[Fiolet] — wypowiedzi innych osób. \
    #strong[Pogrubienie] — cytat ze Starego Testamentu; odsyłacz przy końcu cytatu (#odsylacz[Wj 3,14]). \
    #text(fill: szary)[Przygaszenie] — wtrącenie narratora. \
    #text(fill: zloto)[Małe złote znaki ⸀ ⸂ ⸃ ⸄ ⸅ ⸆ °] — miejsca aparatu krytycznego NA28 (bez not). \
    #text(fill: zloto)[Złote cyfry] — numery wersetów; duża cyfra — początek rozdziału. \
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

TEKST = r"""
#set page(numbering: "1",
  header: context {
    let pg = here().page()
    let wsz = query(<vs>)
    let przed = wsz.filter(m => m.location().page() < pg)
    let na = wsz.filter(m => m.location().page() == pg)
    let ostatni = if na.len() > 0 { na.last() } else if przed.len() > 0 { przed.last() } else { none }
    let pierwszy = if na.len() > 0 { na.first() } else { ostatni }
    if ostatni != none {
      align(center, text(size: 8pt, fill: szary)[
        #adres(pierwszy.value, ostatni.value) · #emph(pierwszy.value.at(2))])
    }
  },
  footer: context align(center, text(size: 8pt, fill: szary, counter(page).display())))
#counter(page).update(1)
"""


def tytul_lacinski(t):
    m = re.match(r"^(.*?)\s+\([^()]+\)$", t or "")
    return m.group(1) if m else t


def slowo(s):
    """Słowo jako #sl(kolor, gruby)[…]: sigla (#sg), ligatury RGreekL, nawiasy edytorskie."""
    kolor = ("czerw" if "jezus" in s["klasy"] else "fiolet" if "inny" in s["klasy"]
             else "szary" if "kom" in s["klasy"] else "black")
    kawalki = []
    if s["segmenty"]:
        for g in s["segmenty"]:
            rodzaj, t = g[0], g[1:]
            if rodzaj == "s":
                kawalki.append(f"#sg({et.q(t)})")
            elif rodzaj == "l":
                kawalki.append(et.tekst_ligatur(t))
            else:
                kawalki.append("#" + et.q(t))
    else:  # bez silnika RGreekL: zwykła greka Unicode
        for k in SIGLA.split(s["tekst"]):
            if k.strip():
                kawalki.append(f"#sg({et.q(k)})" if SIGLA.fullmatch(k) else "#" + et.q(k.strip()))
    return f"#sl({kolor}, {'true' if 'cyt' in s['klasy'] else 'false'})[{''.join(kawalki)}]"


def perykopa(p):
    bl = czytaj_blocks.bloki(p)
    plaskie = [s for b in bl for s in b["slowa"]]
    # koniec wersetu: słowo, po którym zmienia się (rozdział, werset) albo kończy się perykopa
    koncowe = {id(plaskie[i]) for i in range(len(plaskie))
               if i == len(plaskie) - 1
               or (plaskie[i + 1]["ch"], plaskie[i + 1]["v"]) != (plaskie[i]["ch"], plaskie[i]["v"])}
    # znacznik wersetu NIE idzie do nagłówka: outline powtarza treść nagłówka i znaczniki
    # zdublowałyby się na stronach spisu; pierwszy werset ma własny znacznik tuż pod
    # nagłówkiem (nagłówek jest sticky, więc zawsze na tej samej stronie)
    tyt = et.q(tytul_lacinski(p["title"]))
    out = [f"#heading(level: 1)[{et.esc(tytul_lacinski(p['title']))}]",
           f"#block(above: 0pt, below: 1.1em, text(size: 0.8em, fill: szary)[{et.esc(p['siglum'].replace('-', '–'))}])"]
    for b in bl:
        if b["typ"] == "s":
            out.append("#v(0.6em)")
            continue
        czesci = []
        for s in b["slowa"]:
            poczatek = ""
            if s["nowy_wers"]:
                poczatek += f"#vm({s['ch']}, {s['v']}, {tyt})"
                poczatek += (f"#rozdz({s['ch']})#h(0.25em)" if s["nowy_rozdzial"]
                             else f"#nw({s['v']})#h(0.12em)")
            koniec = f"#odsylacz({et.q(s['ref_po'])})" if s["ref_po"] else ""
            if id(s) in koncowe:
                koniec += f"#vm({s['ch']}, {s['v']}, {tyt})"
            czesci.append(poczatek + slowo(s) + koniec)
        tekst = " ".join(czesci)
        if b["typ"] == "w":
            out.append("#block(inset: (left: 1.2em), above: 0.3em, below: 0.3em)["
                       "#set par(hanging-indent: 1.1em)\n" + tekst + "]")
        else:
            out.append(tekst)
    return "\n\n".join(out)


def main():
    if not app.DB.exists():
        raise SystemExit(f"Brak bazy: {app.DB}\nUruchom najpierw: make build")
    dane = app.api_czytanie()
    dokument = "\n".join([PREAMBULA, STRONA_TYTULOWA, TEKST,
                          "\n\n".join(perykopa(p) for p in dane)]) + "\n"
    OUT.write_text(dokument, encoding="utf-8")
    print(f"OK -> {OUT} ({OUT.stat().st_size} bajtów, {len(dane)} perykop)\n"
          f"     typst compile --font-path . {OUT.name} ewangelia-jana.pdf")


if __name__ == "__main__":
    main()
