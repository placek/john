#!/usr/bin/env python3
"""Lint data/introduction.json and data/pericopes/*.json against project conventions.

Checks: JSON formatting (json.dumps(ensure_ascii=False, indent=1), optional
trailing newline), hyphen instead of en dash in numeric ranges, Polish quotes
(„ must be closed by ASCII "), stray foreign quotes/apostrophes, detached Greek
breathing marks, and block-label / section-title anchors in patristic, refs and
theme_links (char for char). Exit status 1 on any violation.

Usage: python3 src/lint_data.py
"""
import json
import re
import sys

import book
from build_db import SECTION_I_TITLE

RANGE_HYPHEN = re.compile(r"(?<=\d)-(?=\d)")
ISO_DATE = re.compile(r"\d{4}-\d\d(?:-\d\d)?")
BAD_BREATHING = re.compile("[᾽᾿῏](?=[^\\W\\d_])")   # standalone mark before a letter
FOREIGN_QUOTES = {"”": "closing quote ” (use ASCII \")", "’": "apostrophe ’"}
errors = []
warnings = 0


def err(file, path, msg):
    errors.append(f"{file}:{path}: {msg}")
    print(errors[-1])


def warn(file, path, msg):
    """Known data debt: reported, but does not fail the check."""
    global warnings
    warnings += 1
    print(f"{file}:{path}: warning: {msg}")


def strings(node, path=""):
    """Yield (path, string) for every string value in a JSON tree."""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, list):
        for i, x in enumerate(node):
            yield from strings(x, f"{path}[{i}]")
    elif isinstance(node, dict):
        for k, x in node.items():
            yield from strings(x, f"{path}.{k}" if path else k)


def check_text(file, path, s):
    if path.endswith(".source_url"):
        return
    dates = [d.span() for d in ISO_DATE.finditer(s)]
    for m in RANGE_HYPHEN.finditer(s):
        if not any(a <= m.start() < b for a, b in dates):
            around = s[max(0, m.start() - 6):m.end() + 6]
            err(file, path, f"hyphen in numeric range, use en dash: ...{around!r}...")
    for m in BAD_BREATHING.finditer(s):
        warn(file, path, f"detached Greek breathing mark: {s[max(0, m.start() - 8):m.end() + 8]!r}")
    opening, closing = s.count("„"), s.count('"')
    if opening != closing:
        err(file, path, f"unbalanced Polish quotes: {opening} „ vs {closing} \" ({s[:40]!r})")
    for ch, what in FOREIGN_QUOTES.items():
        if ch in s:
            err(file, path, f"foreign {what}")


def check_anchors(file, i, bundle):
    base = f"pericopes[{i}]"
    blocks = {b["label"]: len(b["units"]) for b in bundle.get("blocks", [])}
    if len(blocks) != len(bundle.get("blocks", [])):
        err(file, f"{base}.blocks", "duplicate block label")
    titles = {SECTION_I_TITLE} | {s["title"] for s in bundle.get("sections", [])}
    titles |= {c[0] for s in bundle.get("sections", []) for c in s["children"]}
    if "section_viii" in bundle:
        titles |= {bundle["section_viii"]["title"]} | {c[0] for c in bundle["section_viii"]["children"]}
    if "structure" in bundle:
        titles.add("Struktura całości")

    def anchor(path, src):
        kind = src[0]
        if kind == "block" and src[1] not in blocks:
            err(file, path, f"unknown block label {src[1]!r}")
        elif kind == "unit":
            if src[1] not in blocks:
                err(file, path, f"unknown block label {src[1]!r}")
            elif not 0 <= src[2] < blocks[src[1]]:
                err(file, path, f"unit index {src[2]} out of range for {src[1]!r}")
        elif kind == "section" and src[1] not in titles:
            err(file, path, f"unknown section title {src[1]!r}")
        elif kind not in ("pericope", "block", "unit", "section"):
            err(file, path, f"unknown anchor kind {kind!r}")

    for j, p in enumerate(bundle.get("patristic", [])):
        if p[0] not in blocks:
            err(file, f"{base}.patristic[{j}]", f"unknown block label {p[0]!r}")
    for j, r in enumerate(bundle.get("refs", [])):
        anchor(f"{base}.refs[{j}]", r[0])
    for j, c in enumerate(bundle.get("citations", [])):
        anchor(f"{base}.citations[{j}]", c[2])
    for j, t in enumerate(bundle.get("theme_links", [])):
        anchor(f"{base}.theme_links[{j}]", t[1])


def main():
    files = [book.INTRODUCTION] + sorted(book.PERICOPES.glob("*.json"))
    for path in files:
        name = str(path.relative_to(book.ROOT))
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        canonical = json.dumps(data, ensure_ascii=False, indent=1)
        if raw not in (canonical, canonical + "\n"):
            err(name, "", "not in canonical json.dumps(ensure_ascii=False, indent=1) format")
        for p, s in strings(data):
            check_text(name, p, s)
        for i, bundle in enumerate(data.get("pericopes", [])):
            check_anchors(name, i, bundle)
    print(f"lint_data: {len(files)} files, {len(errors)} violations, {warnings} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
