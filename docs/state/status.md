---
title: Status prac
type: state
status: current
updated: 2026-12-21
tags: [status]
---
Ewangelia jest domknięta: 45/45 perykop `ukonczona` (spis: `README.md`).
Bieżąca praca to rewizje, nie nowe perykopy. Drzewo biletów `docs/issues/`
nie istnieje jeszcze — pozycje poniżej są luźne.

## W toku
- (brak)

## Następne
- Wiring graft: `AGENTS.md` i `.mcp.json` nie istnieją (karta grafta w `graft/`
  jest zbudowana, ale brak bloku instrukcji agenta).
- Blok wskazujący do `docs/` w `CLAUDE.md` i `AGENTS.md` (oczekuje na zgodę).
- Makefile: cel `check` (bramka `verify`), cel `help` jako domyślny,
  `data/wprowadzenie.json` w `SOURCES` (bez tego edycja Wprowadzenia nie
  przebudowuje bazy w `serve`/`export`/`site`).
- `README.md`: port `make serve` zapisany jako 8000, w Makefile 8007
  (poprawka w toku dokumentacji).

## Zablokowane
- (brak)
