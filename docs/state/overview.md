---
title: Przegląd projektu
type: state
status: current
updated: 2026-12-21
tags: [overview, jan]
---
Baza SQLite z pełną egzegezą Ewangelii Jana, perykopa po perykopie: **45 perykop**
(J 1,1–21,25), wszystkie statusu `ukonczona`, wszystkie przeszły recenzję naukową
(dziennik: `data/REVIEW_LOG.md`). Docelowo: książka (PDF przez Typst) i
przeszukiwalna przeglądarka webowa + statyczna wersja na GitHub Pages.
Język pracy i wszystkich treści: polski.

## Źródła prawdy — dwa, wyraźnie rozdzielone
- **`data/*.json`** (42 pliki: 41 perykop + `wprowadzenie.json`) — komentarz:
  analizy, katena, aparat autorski, leksykon, motywy. Jedyne miejsce, w którym
  wprowadza się zmiany; `data/egzegeza_jana.sqlite` jest produktem `make build`.
- **`db.sqlite`** (w korzeniu, pod gitem) — sam tekst Ewangelii (księga 500):
  interlinia NA28 (`words`), aparat krytyczny (`commentaries`), Wulgata
  (`latin_verses`), morfologia w zapisie dziesięcioznakowym MorphGNT.
  Proweniencja każdej kolumny: `ZRODLO_TEKSTU.md`.

## Stack
- Python 3, wyłącznie biblioteka standardowa (serwer, build, eksporty);
- SQLite (baza komentarza + FTS5), Typst (PDF), kroje `newathu.ttf` i
  `rgreek.ttf` (ligatury RGreekL) leżą w repozytorium — CI buduje z samego
  checkoutu;
- GitHub Actions (`.github/workflows/pages.yml`): przy pushu na `master` buduje
  bazę, PDF i `site/`, wdraża na Pages.

## Uruchomienie (szczegóły w `Makefile`)
`make build` (baza od zera) · `make serve` (web, domyślnie port 8007) ·
`make export` (Markdown) · `make site` (statycznie) · `make typst` / `make pdf`.

## Powiązane repozytorium
`../matthew` (Mateusz) dzieli z tym repozytorium `db.sqlite`, `browser/index.html`,
`export_typst.py` i zapis MorphGNT — dokumenty `NOWA_KSIEGA.md` i
`ZRODLO_TEKSTU.md` są w obu identyczne.
