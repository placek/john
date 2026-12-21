# Egzegeza Ewangelii według św. Jana — baza SQLite

Baza `egzegeza_jana.sqlite` przechowuje pełną egzegezę perykopa po perykopie.
Zawartość: **cała Ewangelia, J 1,1–21,25**, w czterdziestu pięciu perykopach — Prolog (zmigrowany z dokumentu roboczego) oraz czterdzieści cztery perykopy J 1,15–21,25; wszystkie doprowadzone do pełnej egzegezy (status: ukończona).

## Układ repozytorium

Dane są oddzielone od narzędzi — pliki `.json` przechowują całą treść, a
skrypty w `tools/` są **wyłącznie** narzędziami, które z nich budują bazę.

```
data/                     ← źródła (pod kontrolą wersji)
  schema.sql              schemat bazy (DDL)
  wprowadzenie.json      Wprowadzenie do całej księgi (autor, tekst, recepcja…)
  prolog.json            Prolog J 1,1-14 + katena Ojców
  continuation.json      J 1,15-51 (pięć perykop)
  kana.json              J 2,1-11 (Wesele w Kanie)
  swiatynia.json         J 2,12-25 (Oczyszczenie świątyni)
  nikodem.json           J 3,1-21 (Rozmowa z Nikodemem)
  oblubieniec.json       J 3,22-36 (Przyjaciel Oblubieńca)
  samarytanka.json       J 4,1-42 (Samarytanka)
  dworzanin.json         J 4,43-54 (Syn dworzanina)
  betesda.json           J 5,1-18 (Uzdrowienie nad Betesdą)
  mowa.json              J 5,19-47 (Mowa o Synu i świadectwach)
  chleb.json             J 6,1-21 (Rozmnożenie chleba i przejście przez morze)
  eucharystia.json       J 6,22-71 (Mowa eucharystyczna o chlebie życia)
  bracia.json            J 7,1-13 (Niewiara braci i wejście na Święto Namiotów)
  swieto.json            J 7,14-36 (Nauczanie w połowie święta)
  woda.json              J 7,37-52 (Rzeki wody żywej)
  adultera.json          J 7,53-8,11 (Kobieta cudzołożna)
  swiatlosc.json         J 8,12-30 (Światłość świata)
  abraham.json           J 8,31-59 (Prawda, wolność i Abraham)
  niewidomy.json         J 9,1-41 (Uzdrowienie niewidomego od urodzenia)
  pasterz.json           J 10,1-21 (Dobry Pasterz)
  poswiecenie.json       J 10,22-42 (Święto Poświęcenia)
  lazarz.json            J 11,1-44 (Wskrzeszenie Łazarza)
  kajfasz.json           J 11,45-57 (Narada Sanhedrynu i proroctwo Kajfasza)
  namaszczenie.json      J 12,1-11 (Namaszczenie w Betanii)
  wjazd.json             J 12,12-19 (Wjazd do Jerozolimy)
  ziarno.json            J 12,20-36 (Grecy i mowa o ziarnie)
  bilans.json            J 12,37-50 (Bilans niewiary i ostatnie wołanie)
  umycie.json            J 13,1-20 (Umycie nóg)
  zdrada.json            J 13,21-38 (Zapowiedź zdrady i przykazanie nowe)
  mieszkania.json        J 14,1-14 (Droga, prawda i życie)
  paraklet.json          J 14,15-31 (Paraklet i pokój)
  krzew.json             J 15,1-17 (Krzew winny i przyjaciele)
  nienawisc.json         J 15,18-16,4 (Nienawiść świata i świadectwo Parakleta)
  duch.json              J 16,5-15 (Dzieło Parakleta)
  radosc.json            J 16,16-33 (Smutek zamieniony w radość)
  modlitwa.json          J 17,1-26 (Modlitwa arcykapłańska)
  pojmanie.json          J 18,1-27 (Pojmanie i przesłuchanie przed Annaszem)
  pilat.json             J 18,28-19,16 (Proces przed Piłatem)
  golgota.json           J 19,17-42 (Ukrzyżowanie, śmierć i pogrzeb)
  zmartwychwstanie.json  J 20,1-31 (Zmartwychwstanie: pusty grób i spotkania)
  epilog.json            J 21,1-25 (Epilog: połów, pasterz i świadek)
  egzegeza_jana.sqlite    baza generowana (make build; poza gitem)
tools/
  egzegeza_jana_build.py  buduje data/egzegeza_jana.sqlite z data/*.json
  export_pericope.py      regeneruje Markdown perykopy z bazy
browser/
  app.py                  backend (serwer + API, biblioteka standardowa)
  index.html              interfejs przeglądarki
Makefile                  make build | serve | export | clean
```

## Źródło tekstu: `db.sqlite`

W korzeniu repozytorium leży `db.sqlite` — **źródło prawdy dla samego tekstu**
Ewangelii (Jan ma w nim numer księgi `500`):

| tabela | zawartość |
|---|---|
| `words` | interlinia grecko-polska słowo po słowie: `text` (greka NA28 wraz ze znakami aparatu), `translation` (polski odpowiednik), `strong`, `morphology`, `footnote` oraz **`red`** — znacznik słów Jezusa (*verba Christi*) |
| `commentaries` | aparat krytyczny NA28, powiązany ze znakami (`marker`) wplecionymi w tekst grecki |
| `latin_verses` | Wulgata łacińska, werset po wersecie — trzecia kolumna tekstu paralelnego |

### Kody gramatyczne: MorphGNT

Morfologia stoi w zapisie **dziesięcioznakowym MorphGNT** — część mowy (2 znaki)
plus kod fleksyjny (8 znaków), małymi literami: `v-3iai-s--`, `n-----dsf-`,
`ra----nsm-`. Ten sam zapis ma baza Mateusza (`../matthew`), więc
`browser/index.html` i `export_typst.py` są w obu repozytoriach identyczne.

Kody nanosi `tools/morphgnt_import.py` z edycji SBLGNT MorphGNT, parując tokeny
po znormalizowanej grece (bez akcentów, znaków aparatu, nawiasów i wielkości
liter). MorphGNT idzie za tekstem SBLGNT, a `db.sqlite` za tekstem krytycznym
NA, więc pokrycie nie jest pełne: **15 414 z 15 635 słów (98,59%)** dostaje kod
z tej edycji. Pozostałe 221 tokenów — miejsca, gdzie wydania czytają inaczej
(Βηθζαθά w J 5,2 wobec Βηθεσδά u SBLGNT, słowa brane przez NA w nawias
edytorski) — zachowuje kody ze starszej, nieutrzymywanej już edycji MorphGNT
(CCAT), w której baza powstała. Dlatego skrypt uruchamia się tu
z `--zachowaj-istniejace`; bez tego przełącznika te 221 tokenów straciłoby
morfologię.

Przejście na edycję SBLGNT zmieniło 687 kodów (4,46% dopasowanych). Zmiany są
konwencjonalne, nie merytoryczne: najliczniejsza dotyczy przeczenia
οὐ / οὐκ / οὐχ, które CCAT znakował jako partykułę (`x---------`), a SBLGNT
znakuje jako przysłówek (`d---------`); podobnie χωρὶς (bez) i ὀπίσω (za,
z tyłu) przeszły z przysłówka na przyimek.

**Atrybucja.** MorphGNT: SBLGNT Edition, red. James K. Tauber, wersja 6.12,
<https://github.com/morphgnt/sblgnt>, DOI 10.5281/zenodo.376200. Analiza
morfologiczna i lematyzacja na licencji CC-BY-SA 3.0; sam tekst SBLGNT podlega
odrębnej licencji SBLGNT i w tej bazie nie występuje.

Baza egzegetyczna (`data/egzegeza_jana.sqlite`) pozostaje magazynem **komentarza**
— analiz, kateny, aparatu autorskiego i odniesień; tekst do prezentacji bierzemy
z `db.sqlite`. W sekcji „Analiza wers po wersie" przeglądarka wykorzystuje
wszystkie trzy warstwy `words` oraz `commentaries`:

- **interlinia** — greka nad polskim odpowiednikiem, słowa Jezusa czerwienią;
- **Strong i morfologia** — kliknięcie (lub Enter na zaznaczonym) słowa otwiera
  okienko z formą grecką, znaczeniem, numerem Stronga (odsyłacz do konkordancji)
  i **rozwiniętym po polsku** kodem morfologicznym: `v--papnsm-` czyta się jako
  „czasownik · praesens · strona czynna · imiesłów · mianownik · liczba
  pojedyncza · rodzaj męski";
- **aparat NA28** — wpisy z `commentaries` przypięte do wersetów bloku; znaki
  aparatu (`°`, `⸀`, `⸂`…) są podświetlone również wewnątrz greki interlinii, więc
  widać, do którego słowa odnosi się dana nota.

Każdy plik `data/*.json` ma tę samą strukturę: słownictwo współdzielone
(`books`, `verses`, `lexemes`, `semitic`, `occurrences`, `works`, `themes`)
oraz listę samodzielnych perykop (`pericopes`). `make build` (czyli
`python3 tools/egzegeza_jana_build.py`) buduje bazę od zera — najpierw
Wprowadzenie (meta + intro_section), potem perykopy w kolejności
`prolog → continuation → kana → swiatynia → nikodem → oblubieniec → samarytanka →
dworzanin → betesda → mowa → chleb → eucharystia → bracia → swieto → woda → adultera → swiatlosc → abraham → niewidomy → pasterz → poswiecenie → lazarz → kajfasz → namaszczenie → wjazd → ziarno → bilans → umycie → zdrada → mieszkania → paraklet → krzew → nienawisc → duch → radosc → modlitwa → pojmanie → pilat → golgota → zmartwychwstanie → epilog`.

## Formatowanie tekstu: tabela `spans`

Warstwa „Biblii czytelniczej" — akapity, dialogi, cytaty ze Starego Testamentu,
wiersze poezji — leży w `db.sqlite` jako tabela `spans`. Adnotacje są
**rozpiętościami nad siatką słów** `(book, chapter, verse, position)`, tą samą,
na której stoją interlinia, `red` i sigla aparatu NA28. Kotwica to trójka
`(rozdział, werset, pozycja)`, zakresy są domknięte; pozycje w wersecie mogą mieć
luki, więc porównujemy krotki. Jedna warstwa obsłuży przeglądarkę, Typst i
przyszły pełny skład greki z ligaturami, numeracją i znakami aparatu.

| `kind` | zakres | znaczenie |
|---|---|---|
| `akapit` | punkt | nowy akapit **przed** słowem kotwicy |
| `strofa` | punkt | przerwa strofy w tekście poetyckim |
| `wiersz` | zakres | jeden wiersz poezji (hymn Prologu, poetyckie cytaty) |
| `mowa` | zakres | wypowiedź; `speaker` = mówiący, mowy się zagnieżdżają. Wypowiedzi Jezusa są wyprowadzone z `red` (`note='z red'`) |
| `cytat` | zakres | cytat ze Starego Testamentu: `ref` (numeracja hebrajska, np. `Ps 69,10`), `relation` = `cytat` albo `aluzja` |
| `komentarz` | zakres | wtrącenie narratora tłumaczące coś czytelnikowi |
| `wersaliki` | zakres | słowa składane wielkimi literami — dziś imię Boże ἐγώ εἰμι w J 6,20 (razem z odniesieniem `cytat/aluzja` do Wj 3,14). Wielkie litery stosuje API (interlinia, kolumna grecka, ligatury); dane w `words` zostają nietknięte |

Narzędzie `tools/format_spans.py`: `init` (tabela), `seed-red`, `check`
(kotwice istnieją w `words`), `lint` (częściowe nakładanie się spanów),
`tekst 5,1-18` (tekst do czytania przy adnotowaniu) i `show 2,13-17`
(słowa ze spanami). Jako biblioteka daje `dodaj()` i kotwice podawane tekstem
słowa: `fs.slowo(2, 17, "ζῆλος")`. `FS_DB=kopia.sqlite` pozwala próbować na kopii.
W przeglądarce spany rysuje część „Tekst do czytania" (`czescCzytanie`), a cała
Ewangelia jako ciągły tekst z formatowaniem leży na osobnej podstronie
**`czytaj.html`** (`browser/czytaj.html`, dane z `/api/czytanie` → `api/czytanie.json`):
przełączniki warstw (Jezus, inni mówcy, cytaty ST, wtrącenia, numeracja, aparat),
nazwy mówców, wielkość czcionki i klikalne sigla NA28 z notą aparatu. Link „Czytaj"
jest w nagłówku głównej strony; lokalnie strona działa pod `/czytaj`.

**Uwaga o uczciwości.** Granice cytatów ST i przypisanie mówców są pracą
redakcyjną z pamięci, nie odczytem typografii NA28 — przed publikacją wymagają
sprawdzenia w wydaniu. Tabela jest w `db.sqlite`, nie w `data/*.json`, więc nie
odtwarza jej `make build`; zmiany w niej oglądaj jako zmiany binarnego pliku.

## Tekst do czytania: PDF i ePUB

Cała Ewangelia z formatowaniem ze `spans` (jak na `czytaj.html`) jest też do
pobrania jako **`ewangelia-jana.pdf`** i **`ewangelia-jana.epub`** — linki w
nagłówku `czytaj.html` (chowają się same, gdy pliku nie ma). `make czytaj` składa oba;
CI robi to przy wdrożeniu, a `tools/export_site.py` kopiuje je do `site/`.

- **PDF** (Typst, A5): `tools/export_czytaj_typst.py` → `ewangelia.typ` →
  `typst compile --font-path .`. Greka krojem RGreekL z ligaturami (z korektą
  odstępu po „μο", jak w sekcji o ligaturach), strona tytułowa, legenda i spis
  perykop; **u dołu numer strony, u góry adres tekstu widocznego na stronie**
  (`J 4,5–28`, a przy przejściu przez granicę rozdziału `J 4,50 – 5,3`). Adres
  liczy się ze znaczników `<vs>`: każdy werset ma niewidoczny znacznik początku
  i końca, a nagłówek bierze pierwszy i ostatni znacznik na stronie (bez żadnych
  położeń na stronie, więc nie zależy od układu). Werset ciągnący się przez
  stronę poprawnie otwiera następną (`J 1,1–13`, potem `J 1,13–21`).
- **ePUB** (EPUB 3, bez pandoc): `tools/export_czytaj_epub.py`. Rozdział = plik,
  spis treści z rozdziałami i perykopami, osadzony krój New Athena Unicode.
  **Bez ligatur RGreekL** — czytniki różnie obsługują osadzone kroje, a zakodowany
  tekst to znaki łacińskie, które bez kroju wyglądają jak bełkot.
- Wspólny model bloków (akapity, wiersze, klasy słów) to `tools/czytaj_blocks.py`,
  odpowiednik logiki z `czytaj.html`; oba eksporty z niego korzystają.

## Warstwy schematu

0. **Wprowadzenie**: `intro_section` (+ klucze `intro_*` w `meta`) — otwiera
   przeglądarkę (strona domyślna `#wprowadzenie`) i PDF (pierwszy rozdział)
1. **Kanon**: `book`, `verse` (tekst grecki NA28 + przekład roboczy per werset)
2. **Perykopa**: `pericope` (zakres, tytuł, motto, status opracowania)
3. **Komentarz**: `section` (drzewo sekcji I–VII), `commentary_block` (zakres
   wersetów, np. „w. 6–8"), `analysis_unit` (fraza grecka + akapit analizy —
   najmniejszy klocek egzegezy)
4. **Słowniki wielokrotnego użytku**: `lexeme` (λόγος, σάρξ…), `semitic_term`
   (dawar, Szechina…), `lexeme_semitic` (podwójne dno grecko-semickie),
   `lexeme_occurrence` (mapa wystąpień słów-kluczy)
5. **Aparat**: `scripture_ref` (odniesienia z typem relacji), `textual_note`
   (warianty i interpunkcja), `work` + `citation` (autorzy i dzieła)
6. **Katena patrystyczna**: `patristic_comment` — komentarz Ojca Kościoła
   (work + locus + treść) przypięty do bloku wersetowego; widok `v_catena`;
   sekcja VIII w eksporcie składa się z tej tabeli automatycznie
7. **Przekroje**: `theme` + `theme_link` (nici tematyczne przez całą księgę)
8. **Warsztat**: `meta`, `revision_log`, triggery `updated_at`, FTS5

## Otwieranie

- CLI: `sqlite3 data/egzegeza_jana.sqlite` (na tym środowisku: `python3 -c "import sqlite3..."`)
- GUI: DBeaver, DB Browser for SQLite, Datasette (`datasette data/egzegeza_jana.sqlite`)

## Wyszukiwanie pełnotekstowe

```sql
SELECT entity, entity_id, snippet(fts_tresc, 0, '[', ']', '…', 12)
FROM fts_tresc WHERE fts_tresc MATCH 'Szechina';
```

Uwaga: `remove_diacritics` w FTS5 zdejmuje tylko diakrytykę łacińską (ó, é…).
Grekę, hebrajski i polskie „ł" wyszukuj w pełnym zapisie: `MATCH 'λόγος'`,
`MATCH 'światłość'`. Triggery synchronizują FTS automatycznie przy każdej
zmianie w `analysis_unit`, `section`, `commentary_block`, `lexeme`.

## Przykładowe zapytania

```sql
-- spis perykop z licznikami
SELECT * FROM v_spis_perykop;

-- pełna analiza w. 14: frazy i treść
SELECT u.phrase_greek, u.body_md
FROM analysis_unit u JOIN commentary_block b ON b.id = u.block_id
WHERE b.label = 'w. 14' ORDER BY u.position;

-- mapa semantyczna słowa-klucza
SELECT * FROM v_leksykon WHERE lemma = 'φῶς';

-- wszystkie typologie ST dla perykopy
SELECT target_label, note_md FROM scripture_ref
WHERE pericope_id = 1 AND relation = 'typologia';
```

## Dodawanie kolejnej perykopy

Nie dotyka się już kodu — dopisuje się dane.

1. Dodaj perykopę jako kolejny wpis w tablicy `pericopes` w odpowiednim
   pliku `data/*.json` (albo utwórz nowy plik danych i dopisz go do listy
   `PHASES` w `tools/egzegeza_jana_build.py`). Uzupełnij `verses` i — w razie
   potrzeby — słownictwo (`lexemes`, `semitic`, `works`, `themes`); leksemy
   już istniejące zostaną pominięte (`INSERT OR IGNORE`).
2. `make build` — przebuduj bazę od zera z `data/*.json`.
3. `python3 tools/export_pericope.py 2 kana_export.md` — kontrola.

Struktura pojedynczej perykopy (`bundle`): `pericope`, `intro` (sekcja I),
`blocks` (z `units`), `sections` (II…), `refs`, `patristic`,
`textual`, `theme_links`; opcjonalnie `struktura`, `section_viii`,
`citations`, `revision_note`.

Status perykopy (`szkic` → `w_opracowaniu` → `ukonczona` → `do_rewizji`)
i `revision_log` służą do prowadzenia pracy na lata.

## Katena — przykładowe zapytania

```sql
-- wszyscy Ojcowie komentujący w. 14
SELECT autor, locus, body_md FROM v_catena WHERE blok = 'w. 14';

-- wszystkie komentarze Augustyna w całej bazie
SELECT blok, locus, body_md FROM v_catena WHERE autor = 'św. Augustyn';

-- pełnotekstowo po katenie
SELECT snippet(fts_tresc,0,'[',']','…',12) FROM fts_tresc
WHERE fts_tresc MATCH 'przebóstwieni' AND entity = 'patristic_comment';
```

## Perykopy

| Siglum | Tytuł | Status |
|---|---|---|
| J 1,1–14 | Prologus (Prolog) | ukończona |
| J 1,15–18 | Complementum Prologi (Dopełnienie Prologu) | ukończona |
| J 1,19–28 | Testimonium Ioannis Baptistae (Świadectwo Jana Chrzciciela) | ukończona |
| J 1,29–34 | Agnus Dei (Baranek Boży) | ukończona |
| J 1,35–42 | Primi discipuli (Pierwsi uczniowie) | ukończona |
| J 1,43–51 | Vocatio Philippi et Nathanaelis (Powołanie Filipa i Natanaela) | ukończona |
| J 2,1–11 | Nuptiae in Cana Galilaeae (Wesele w Kanie Galilejskiej) | ukończona |
| J 2,12–25 | Purgatio templi (Oczyszczenie świątyni) | ukończona |
| J 3,1–21 | Colloquium cum Nicodemo (Rozmowa z Nikodemem) | ukończona |
| J 3,22–36 | Amicus Sponsi (Przyjaciel Oblubieńca) | ukończona |
| J 4,1–42 | Mulier Samaritana (Samarytanka) | ukończona |
| J 4,43–54 | Filius reguli (Syn dworzanina) | ukończona |
| J 5,1–18 | Sanatio ad piscinam Bethesda (Uzdrowienie nad Betesdą) | ukończona |
| J 5,19–47 | Sermo de Filio et testimoniis (Mowa o Synu i świadectwach) | ukończona |
| J 6,1–21 | Multiplicatio panum et transitus super mare (Rozmnożenie chleba i przejście przez morze) | ukończona |
| J 6,22–71 | Sermo eucharisticus de pane vitae (Mowa eucharystyczna o chlebie życia) | ukończona |
| J 7,1–13 | Incredulitas fratrum et ascensus ad Scenopegiam (Niewiara braci i wejście na Święto Namiotów) | ukończona |
| J 7,14–36 | Doctrina in medio festo (Nauczanie w połowie święta) | ukończona |
| J 7,37–52 | Flumina aquae vivae (Rzeki wody żywej) | ukończona |
| J 7,53–8,11 | Mulier adultera (Kobieta cudzołożna) | ukończona |
| J 8,12–30 | Lux mundi (Światłość świata) | ukończona |
| J 8,31–59 | Veritas, libertas et Abraham (Prawda, wolność i Abraham) | ukończona |
| J 9,1–41 | Sanatio caeci a nativitate (Uzdrowienie niewidomego od urodzenia) | ukończona |
| J 10,1–21 | Pastor bonus (Dobry Pasterz) | ukończona |
| J 10,22–42 | Festum Encaeniorum — Ego et Pater unum sumus (Święto Poświęcenia — Ja i Ojciec jedno jesteśmy) | ukończona |
| J 11,1–44 | Resuscitatio Lazari (Wskrzeszenie Łazarza) | ukończona |
| J 11,45–57 | Consilium Synedrii et prophetia Caiaphae (Narada Sanhedrynu i proroctwo Kajfasza) | ukończona |
| J 12,1–11 | Unctio in Bethania (Namaszczenie w Betanii) | ukończona |
| J 12,12–19 | Ingressus Hierosolymam (Wjazd do Jerozolimy) | ukończona |
| J 12,20–36 | Graeci et sermo de grano frumenti — hora glorificationis (Grecy i mowa o ziarnie — godzina uwielbienia) | ukończona |
| J 12,37–50 | Summa incredulitatis et clamor novissimus (Bilans niewiary i ostatnie wołanie) | ukończona |
| J 13,1–20 | Lotio pedum (Umycie nóg) | ukończona |
| J 13,21–38 | Praedictio proditionis et mandatum novum (Zapowiedź zdrady i przykazanie nowe) | ukończona |
| J 14,1–14 | Via, veritas et vita (Droga, prawda i życie) | ukończona |
| J 14,15–31 | Paraclitus et pax (Paraklet i pokój) | ukończona |
| J 15,1–17 | Vitis et amici (Krzew winny i przyjaciele) | ukończona |
| J 15,18–16,4 | Odium mundi et testimonium Paracliti (Nienawiść świata i świadectwo Parakleta) | ukończona |
| J 16,5–15 | Opus Paracliti (Dzieło Parakleta) | ukończona |
| J 16,16–33 | Tristitia in gaudium versa (Smutek zamieniony w radość) | ukończona |
| J 17,1–26 | Oratio sacerdotalis (Modlitwa arcykapłańska) | ukończona |
| J 18,1–27 | Captio et interrogatio apud Annam (Pojmanie i przesłuchanie przed Annaszem) | ukończona |
| J 18,28–19,16 | Processus coram Pilato (Proces przed Piłatem) | ukończona |
| J 19,17–42 | Crucifixio, mors et sepultura (Ukrzyżowanie, śmierć i pogrzeb) | ukończona |
| J 20,1–31 | Resurrectio: sepulcrum vacuum et apparitiones (Zmartwychwstanie: pusty grób i spotkania) | ukończona |
| J 21,1–25 | Epilogus: piscatio, pastor et testis (Epilog: połów, pasterz i świadek) | ukończona |

Eksport pojedynczej perykopy: `make export PID=4` (lub
`python3 tools/export_pericope.py 4 baranek.md`); całości: `make export`.

## Aplikacja webowa

```bash
make serve              # startuje na http://localhost:8007
make serve PORT=9000    # inny port
# równoważnie: PORT=9000 python3 browser/app.py
```

Bez zależności zewnętrznych — tylko biblioteka standardowa Pythona; baza
otwierana w trybie tylko do odczytu (`mode=ro`), więc przeglądanie nie może
uszkodzić danych. Zatrzymanie: Ctrl+C. Port ustawia zmienna `PORT`
(domyślnie 8007 w Makefile; `python3 browser/app.py` bez make: 8000).
Jeśli baza nie istnieje, uruchom najpierw `make build`.

**Co jest w interfejsie**

Perykopa jest jednym ciągłym dokumentem (bez zakładek), ułożonym tak, jak się ją
czyta — od tekstu do szczegółu:

1. **Tekst perykopy** — trzy kolumny *paralelnie*, werset przy wersecie:
   greka NA28, przekład roboczy i **Wulgata** (z `latin_verses`), z numeracją
   na marginesie (perykopy przekraczające granicę rozdziałów dostają znaczniki
   rozdziału i numery w postaci `8,12`). Kolumnę łacińską można schować
   przyciskiem; wybór pamięta się między perykopami
2. **Komentarz** — „Struktura całości" oraz sekcje II–VII z podsekcjami
   i zakończenie; sekcję „Nota warsztatowa" przeglądarka filtruje (tak samo
   PDF — wchodzi tylko do eksportu Markdown)
3. **Ojcowie Kościoła** — katena z autorem, dziełem, miejscem (locus) i blokiem
   wersetowym, którego dotyczy
4. **Analiza wers po wersie** — blok po bloku: **interlinia** grecko-polska
   z `db.sqlite` (nad każdym słowem greka, pod nim polski odpowiednik; słowa
   Jezusa na czerwono, kliknięcie słowa otwiera Stronga i morfologię po
   polsku), pod nią przekład ciągły, jednostki analizy frazowej, *leksykon*
   słów-kluczy tego bloku, *aparat NA28* z `commentaries` oraz autorskie
   *noty tekstualne* przypisane do jego wersetów
5. **Odniesienia i motywy** — tabela odniesień biblijnych i motywy przekrojowe

Do tego: lewa kolumna z listą perykop, przyklejony spis części (podświetla
sekcję, którą właśnie czytasz), górne przyciski *Leksykon* i *Motywy*, tryb
ciemny wedle ustawień systemu, układ responsywny (na wąskim ekranie greka staje
nad przekładem) i arkusz do druku. Wyszukiwarka u góry działa pełnotekstowo po
FTS5 (analizy, sekcje, katena, leksykon); kliknięcie wyniku otwiera perykopę.
Grekę i „ł" wpisuj w pełnym zapisie.

**Punkty API** (przydatne przy własnych narzędziach):
`/api/pericopes`, `/api/pericope?id=N`, `/api/search?q=…`, `/api/lexicon`, `/api/themes`
— wszystkie zwracają JSON.

## Kroje greckie i ligatury RGreekL

Greka stoi w dwóch krojach. Kolumna grecka sekcji „Tekst perykopy" idzie
krojem **RGreekL** (`rgreek.ttf`, rodzina `Rgreekl2`), który rysuje ligatury
rękopiśmienne; cała pozostała greka — interlinia, leksykon, analiza, aparat —
zostaje na **New Athena Unicode** (`newathu.ttf`).

RGreekL nie przyjmuje Unicode: tekst trzeba zakodować na znaki z zakresów
łacińskich, które wyglądają jak greka dopiero pod tym krojem. Robi to
`tools/rgreekl.py`, wciągany jako moduł przez `browser/app.py`, i wynik idzie
do API jako `greek_rgreekl` — lista odcinków `{lig, text}`. Odcinki `lig=false`
to nawiasy edytorskie NA28, które muszą zostać poza krojem ligaturowym, bo ten
font mapuje `( )` na przydechy, a `[ ]` na litery.

Strona `czytaj.html` też idzie ligaturami (przełącznik „ligatury" w nagłówku).
Serwer koduje słowo po słowie (`segmenty_slowa` w `app.py`; wynik jest identyczny
z kodowaniem całego wersetu — sprawdzone na wszystkich 878 wersetach) i oddaje
segmenty z prefiksem: `s` znak aparatu (przycisk, zostaje Unicode), `l` grecka
zakodowana dla RGreekL, `n` nawiasy edytorskie poza krojem ligaturowym.

**Odstępy po glifach.** Glify „μο" (`ǝ`, U+01DD) i `Ʈ` mają w kroju RGreekL
ok. 0,3 / 0,24 em pustego miejsca po prawej (pozostałe glify — poniżej 0,16 em,
proporcjonalnie do szerokości), co dawało widoczną dziurę w słowie, np.
μονογενοῦς albo każde „μου". Kroju nie wolno modyfikować, więc odstęp po tych
dwóch glifach jest skracany w układzie: `margin-right` w `index.html` i
`czytaj.html` (`LUZ`) oraz `#h(-0.26em)` w Typst (`RGREEKL_LUZ` w
`tools/export_typst.py`). Liczby wymierzono z renderu każdego glifu (tusz kontra
szerokość); przy zmianie kroju trzeba je zmierzyć od nowa.

**Łamanie wierszy.** Zakodowany tekst to zwykłe znaki łacińskie (`/`, `)`, `~`,
`-`…), więc przeglądarka i Typst widzą w nim miejsca łamania i dzielą słowa
w środku (na telefonie rozpadało się ok. 3% słów). Dlatego wszędzie, gdzie
idzie tekst ligaturowy, **słowo jest jednostką nierozdzielną**: w HTML
`white-space: nowrap` na słowie (`.gw` w głównej aplikacji, `.cw` na `czytaj.html`)
i `hyphens: none` na `.lig`, a w Typst każde słowo w `#box` z `hyphenate: false`
(globalnie dokument ma `hyphenate: true` dla polskiego).

Silnik i krój **leżą w repozytorium**, bo GitHub Actions buduje stronę i PDF
z samego checkoutu. Trzymane obok repo, w `../rgreekl`, były dla runnera
niewidoczne i ligatury cicho znikały: `greek_rgreekl` schodziło do `null`,
`rgreek.ttf` nie trafiał do `site/`, a `typst` wypisywał `unknown font family:
Rgreekl2` i kończył sukcesem — Pages wdrażało się na zielono bez ligatur.
Ścieżkę nadal nadpisuje `RGREEKL_DIR`; gdy silnika nie ma, pole jest `null`
i rysuje się zwykła greka Unicode, a build, `site` i `pdf` przechodzą.

**Licencja.** RGreekL jest freeware Vernona E. Kooya: wolno go rozprowadzać
i osadzać w dokumencie, nie wolno modyfikować **ani używać komercyjnie** —
szczegóły w `rgreek.ttf.LICENSE`. Przy płatnej publikacji trzeba go zastąpić
albo uzyskać zgodę autora.

## GitHub Pages (wersja statyczna)

GitHub Pages nie uruchomi Pythona, więc przeglądarkę publikuje się w wersji
statycznej: `make site` woła `tools/export_site.py`, który importuje
`browser/app.py` i zamienia każdy endpoint API w plik JSON w `site/api/`
(perykopy, leksykon, motywy oraz `szukaj.json` — indeks dla wyszukiwarki
działającej wtedy po stronie przeglądarki, bez FTS5). Kopiowany
`index.html` dostaje atrybut `data-static` i sam przełącza się na pliki.

Publikacją zajmuje się workflow `.github/workflows/pages.yml`: przy każdym
pushu na `master` buduje bazę, generuje `site/` i wdraża na Pages.
Jednorazowo trzeba włączyć w repozytorium:
**Settings → Pages → Build and deployment → Source: „GitHub Actions"**.

Podgląd lokalny wersji statycznej: `make site && python3 -m http.server -d site 8001`.
