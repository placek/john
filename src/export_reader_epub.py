#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ePUB z tekstem Ewangelii do czytania — ta sama zawartość i formatowanie co
browser/czytaj.html: akapity, mowy (Jezus czerwienią, inni mówcy fioletem),
cytaty ze Starego Testamentu (pogrubione, z odsyłaczem), wiersze poezji,
wtrącenia narratora, numeracja wersetów i rozdziałów oraz znaki aparatu NA28.

Uruchomienie:  python3 tools/export_czytaj_epub.py [plik.epub]
Wynik:         ewangelia-jana.epub  (wymaga zbudowanej bazy: make build)

Greka idzie zwykłym Unicode z osadzonym krojem New Athena Unicode. Ligatur
RGreekL tu nie ma: czytniki e-booków różnie obsługują osadzone kroje, a tekst
zakodowany dla RGreekL to łacińskie znaki, które bez tego kroju wyglądają jak
bełkot — ligatury są w PDF i na stronie czytaj.html.
"""
import datetime
import html
import pathlib
import re
import sys
import uuid
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "browser"))
sys.path.insert(0, str(ROOT / "tools"))
import app  # noqa: E402
import czytaj_blocks  # noqa: E402

OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "ewangelia-jana.epub"
TYTUL = "Ewangelia według św. Jana — tekst grecki NA28"
SIGLA = re.compile(r"([°˸⸀-⸟][¹²³]?)")
KLASA = {"jezus": "j", "inny": "i", "cyt": "c", "kom": "k"}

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


def slowo_html(s):
    """Słowo NA28 jako XHTML: sigla aparatu w osobnych <span>, klasy formatowania."""
    tekst = "".join(f'<span class="sigla">{esc(k)}</span>' if SIGLA.fullmatch(k) else esc(k)
                    for k in SIGLA.split(s["tekst"]) if k)
    klasy = " ".join(KLASA[k] for k in ("jezus", "inny", "cyt", "kom") if k in s["klasy"])
    wyn = f'<span class="{klasy}">{tekst}</span>' if klasy else tekst
    if s["ref_po"]:
        wyn += f'<sup class="ref">{esc(s["ref_po"])}</sup>'
    return wyn


def numer(s):
    if s["nowy_rozdzial"]:
        return f'<span class="r" id="r{s["ch"]}">{s["ch"]}</span>'
    if s["nowy_wers"]:
        return f'<sup class="v">{s["v"]}</sup>'
    return ""


def tytul_lacinski(t):
    """Tytuł perykopy w danych to „Łacina (polskie tłumaczenie)" — do ePUB idzie sama łacina."""
    m = re.match(r"^(.*?)\s+\([^()]+\)$", t or "")
    return m.group(1) if m else t


def zloz():
    dane = app.api_czytanie()
    rozdzialy = {}          # numer rozdziału -> lista fragmentów XHTML
    spis = []               # (rozdzial, id_perykopy, tytul, siglum)

    def plik(ch):
        return rozdzialy.setdefault(ch, [])

    for p in dane:
        bl = czytaj_blocks.bloki(p)
        pierwsze = next(s for b in bl for s in b["slowa"])
        ch0 = pierwsze["ch"]
        tyt = tytul_lacinski(p["title"])
        plik(ch0).append(f'<h2 id="p{p["id"]}">{esc(tyt)}<small>{esc(p["siglum"].replace("-", "–"))}</small></h2>')
        spis.append((ch0, p["id"], tyt, p["siglum"]))
        for b in bl:
            if b["typ"] == "s":
                plik(ch0).append('<p class="s"></p>')
                continue
            # blok przecinający granicę rozdziału dzielimy: każdy rozdział to osobny plik
            kawalki, bieg, ch_bieg = [], [], None
            for s in b["slowa"]:
                if ch_bieg is not None and s["ch"] != ch_bieg:
                    kawalki.append((ch_bieg, bieg)); bieg = []
                ch_bieg = s["ch"]
                bieg.append(s)
            kawalki.append((ch_bieg, bieg))
            for ch, slowa in kawalki:
                ch0 = ch
                wnetrze = " ".join(numer(s) + slowo_html(s) for s in slowa)
                plik(ch).append(f'<p class="{"w" if b["typ"] == "w" else "t"}">{wnetrze}</p>')
    return rozdzialy, spis


def xhtml(tytul, tresc, jezyk="grc"):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{jezyk}" lang="{jezyk}">
<head><meta charset="utf-8"/><title>{esc(tytul)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body>
{tresc}
</body>
</html>
"""


def main():
    if not app.DB.exists():
        raise SystemExit(f"Brak bazy: {app.DB}\nUruchom najpierw: make build")
    rozdzialy, spis = zloz()
    adres = lambda ch: f"r{ch:02d}.xhtml"

    strony = {}
    strony["tytul.xhtml"] = xhtml(TYTUL, f"""<h1>{esc(TYTUL)}</h1>
<p lang="grc">ΚΑΤΑ ΙΩΑΝΝΗΝ (według Jana)</p>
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
    for ch in sorted(rozdzialy):
        strony[adres(ch)] = xhtml(f"Rozdział {ch}", "\n".join(rozdzialy[ch]))

    # spis treści: rozdziały, a w nich perykopy
    pozycje = []
    for ch in sorted(rozdzialy):
        dzieci = "".join(f'<li><a href="{adres(c)}#p{pid}">{esc(t)} <small>({esc(sig)})</small></a></li>'
                         for c, pid, t, sig in spis if c == ch)
        pozycje.append(f'<li><a href="{adres(ch)}#r{ch}">Rozdział {ch}</a><ol>{dzieci}</ol></li>')
    nav = xhtml("Spis treści", f'<nav epub:type="toc" id="toc"><h1>Spis treści</h1><ol>{"".join(pozycje)}</ol></nav>', "pl")

    id_ksiazki = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/placek/john/ewangelia-jana")
    teraz = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    czcionka = ROOT / "newathu.ttf"
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="css" href="style.css" media-type="text/css"/>',
                '<item id="tytul" href="tytul.xhtml" media-type="application/xhtml+xml"/>']
    manifest += [f'<item id="r{ch}" href="{adres(ch)}" media-type="application/xhtml+xml"/>' for ch in sorted(rozdzialy)]
    if czcionka.exists():
        manifest.append('<item id="font" href="fonts/newathu.ttf" media-type="font/ttf"/>')
    kolejnosc = ['<itemref idref="tytul"/>'] + [f'<itemref idref="r{ch}"/>' for ch in sorted(rozdzialy)]
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id" xml:lang="pl">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="id">urn:uuid:{id_ksiazki}</dc:identifier>
<dc:title>{esc(TYTUL)}</dc:title>
<dc:language>grc</dc:language>
<dc:language>pl</dc:language>
<meta property="dcterms:modified">{teraz}</meta>
</metadata>
<manifest>
{chr(10).join(manifest)}
</manifest>
<spine>
{chr(10).join(kolejnosc)}
</spine>
</package>
"""
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""
    with zipfile.ZipFile(OUT, "w") as z:
        # mimetype musi być pierwszy i nieskompresowany
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS, compress_type=zipfile.ZIP_DEFLATED)
        for nazwa, tresc in strony.items():
            z.writestr(f"OEBPS/{nazwa}", tresc, compress_type=zipfile.ZIP_DEFLATED)
        if czcionka.exists():
            z.write(czcionka, "OEBPS/fonts/newathu.ttf", compress_type=zipfile.ZIP_DEFLATED)
        else:
            print("uwaga: brak newathu.ttf — ePUB bez osadzonego kroju")
    print(f"OK -> {OUT} ({OUT.stat().st_size} bajtów, {len(rozdzialy)} rozdziałów)")


if __name__ == "__main__":
    main()
