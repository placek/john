---
title: Indeks dokumentacji
type: index
status: current
updated: 2026-12-21
tags: [index]
---
Start tu. Jeden wiersz na dokument, pogrupowane po folderach.

## Jak się rozglądać
- Co jest prawdziwe teraz → `state/`
- Dlaczego wybrano X → `decisions/` (jeszcze puste)
- Co zrobiono i kiedy → `log/` (jeszcze puste)
- Pułapki i odkrycia → `findings/` (jeszcze puste — stałe pułapki są w `CLAUDE.md`)
- Jak to uruchamiać → `runbooks/` (jeszcze puste — procedury są w dokumentach korzeniowych poniżej)
- Zadania: `docs/issues/` nie istnieje jeszcze
- Wyszukuj: `grep -ril "słowo" docs/`
- Który commit wprowadził dokument: `git log --diff-filter=A -- <ścieżka>`

## Stan
- [Przegląd](state/overview.md) — czym jest projekt, stack, źródła prawdy, jak uruchomić
- [Status](state/status.md) — w toku / następne / zablokowane

## Dokumenty korzeniowe (mają własne miejsce — nie kopiowane do `docs/`)
- `README.md` — dokumentacja techniczna: układ repozytorium, schemat, 45 perykop, API
- `CLAUDE.md` — zasady warsztatu: konwencje treści, uczciwość patrystyczna, pułapki techniczne
- `SKILL.md` — procedura dodania perykopy (skill „perykopa”)
- `NOWA_KSIEGA.md` — jak postawić takie repozytorium dla innej księgi + lekcje z Mateusza
- `ZRODLO_TEKSTU.md` — proveniencja `db.sqlite` (tekst NA28, MorphGNT, Wulgata)
- `humanizer.md` — procedura usuwania wzorców pisania AI
- `data/REVIEW_LOG.md` — dziennik recenzji naukowej, wiersz na plik
