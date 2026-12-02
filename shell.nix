# Toolchain for every Makefile target (the Makefile enters this shell itself).
{ pkgs ? import <nixpkgs> { } }:

pkgs.mkShell {
  packages = [
    pkgs.python3   # standard library only
    pkgs.typst     # PDF
    pkgs.pandoc    # ePUB
  ];
}
