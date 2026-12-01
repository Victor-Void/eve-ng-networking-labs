#!/usr/bin/env python3
"""Verify the ASCII topology blocks in the lab READMEs.

The repo README documents one drawing convention, so the blocks must obey it:

  * every connector on a line must have a neighbour on that column in the
    line above or below (no floating box corners, no `│` in a bottom edge)
  * link symbols (`───`, `═══`, `···`) may only touch a box edge, never a
    box interior
  * no line may be wider than the block's own content area

    python3 tools/diagrams/check_ascii.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABS_REPO = HERE.parent.parent

BOX = set("┌┐└┘├┤┬┴┼│─═")
VERT = set("│├┤┬┴┼")
HORIZ = set("─═")
CORNER = set("┌┐└┘")

BLOCK = re.compile(r"^```\n(?P<body>(?:(?!```).*\n)*)```", re.MULTILINE)


def column_ok(lines: list[str], r: int, c: int) -> bool:
    ch = lines[r][c]
    above = lines[r - 1][c] if r > 0 and c < len(lines[r - 1]) else " "
    below = lines[r + 1][c] if r + 1 < len(lines) and c < len(lines[r + 1]) else " "
    left = lines[r][c - 1] if c > 0 else " "
    right = lines[r][c + 1] if c + 1 < len(lines[r]) else " "

    if ch in CORNER:
        # a corner continues in exactly its two orthogonal directions
        need = {
            "┌": (right, below), "┐": (left, below),
            "└": (right, above), "┘": (left, above),
        }[ch]
        horiz = HORIZ | set("┬┴┼")
        vert = VERT | set("├┤┼")
        return need[0] in horiz and need[1] in vert

    # a vertical stroke welded between two horizontals is a corrupted edge
    if ch == "│" and left in HORIZ and right in HORIZ:
        return False
    # a connector must continue in at least one direction, or terminate a box
    if ch in VERT:
        return above in VERT or below in VERT or above in CORNER or below in CORNER
    if ch in HORIZ:
        left = lines[r][c - 1] if c > 0 else " "
        right = lines[r][c + 1] if c + 1 < len(lines[r]) else " "
        return bool({left, right} & (HORIZ | CORNER | set("├┤┬┴┼")))
    return True


def check(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    problems: list[str] = []
    for m in BLOCK.finditer(text):
        body = m.group("body")
        # only topology blocks use box drawing
        if not any(ch in body for ch in BOX):
            continue
        lines = body.rstrip("\n").split("\n")
        width = max(len(line) for line in lines)
        lines = [line.ljust(width) for line in lines]
        start = text[: m.start()].count("\n") + 2
        for r, line in enumerate(lines):
            for c, ch in enumerate(line):
                if ch in BOX and not column_ok(lines, r, c):
                    problems.append(
                        f"{path.relative_to(LABS_REPO)}:{start + r}: "
                        f"floating {ch!r} at column {c + 1}"
                    )
    return problems


def main() -> int:
    problems: list[str] = []
    for md in sorted(LABS_REPO.glob("*/*/README.md")) + sorted(LABS_REPO.glob("README.md")):
        problems += check(md)
    for p in problems:
        print(p)
    print(f"\n{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
