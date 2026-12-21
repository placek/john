{ pkgs ? import <nixpkgs> { } }:

# Świadome pominięcia:
# - display/GUI daje host — sqlitebrowser to GUI, w shellu leży tylko binarka;
# - zero zależności poza stdlib Pythona — skrypty importują wyłącznie
#   bibliotekę standardową, więc nic więcej do instalacji.

pkgs.mkShell {
  packages = [
    pkgs.sqlite          # CLI: sqlite3 data/egzegeza_jana.sqlite (README „Otwieranie")
    pkgs.sqlitebrowser
    pkgs.python3
    pkgs.typst           # make pdf → egzegeza.pdf
    pkgs.pandoc          # make epub → egzegeza.epub
  ];
}
