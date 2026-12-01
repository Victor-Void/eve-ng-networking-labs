"""Tiny ASCII diagram canvas.

Hand-drawn box diagrams drift: one overwritten corner and the picture lies.
Here a block is composed from boxes and orthogonal runs, and every junction is
resolved from the directions that actually meet in that cell.

    cv = Canvas()
    cv.box(0, 0, 16, 4, "CORE1", "IOSvL2")
    cv.vline(4, 4, 10)          # merges into the box edge -> ┬ / ┴
    print(cv.render())
"""

from __future__ import annotations

GLYPH = {
    frozenset(): " ",
    frozenset("L"): "─", frozenset("R"): "─", frozenset("LR"): "─",
    frozenset("U"): "│", frozenset("D"): "│", frozenset("UD"): "│",
    frozenset("RD"): "┌", frozenset("LD"): "┐",
    frozenset("RU"): "└", frozenset("LU"): "┘",
    frozenset("RUD"): "├", frozenset("LUD"): "┤",
    frozenset("LRD"): "┬", frozenset("LRU"): "┴",
    frozenset("LRUD"): "┼",
}


class Canvas:
    def __init__(self) -> None:
        self.dirs: dict[tuple[int, int], set[str]] = {}
        self.text: dict[tuple[int, int], str] = {}
        self._thick: set[tuple[int, int]] = set()

    # ---- primitives
    def _dir(self, r: int, c: int, d: str) -> None:
        self.dirs.setdefault((r, c), set()).add(d)

    def label(self, r: int, c: int, s: str) -> None:
        for i, ch in enumerate(s):
            self.text[(r, c + i)] = ch

    def center(self, r: int, c: int, w: int, s: str) -> None:
        self.label(r, c + max(0, (w - len(s)) // 2), s)

    def hline(self, r: int, c0: int, c1: int) -> None:
        lo, hi = min(c0, c1), max(c0, c1)
        for c in range(lo, hi + 1):
            if c > lo:
                self._dir(r, c, "L")
            if c < hi:
                self._dir(r, c, "R")

    def vline(self, c: int, r0: int, r1: int) -> None:
        lo, hi = min(r0, r1), max(r0, r1)
        for r in range(lo, hi + 1):
            if r > lo:
                self._dir(r, c, "U")
            if r < hi:
                self._dir(r, c, "D")

    def run(self, *points: tuple[int, int]) -> None:
        """Orthogonal polyline through (row, col) waypoints."""
        for (r0, c0), (r1, c1) in zip(points, points[1:]):
            if r0 == r1:
                self.hline(r0, c0, c1)
            elif c0 == c1:
                self.vline(c0, r0, r1)
            else:
                raise ValueError(f"segment {r0},{c0} -> {r1},{c1} is not orthogonal")

    def heavy(self, r: int, c0: int, c1: int) -> None:
        for c in range(min(c0, c1), max(c0, c1) + 1):
            self._thick.add((r, c))

    def box(self, r: int, c: int, w: int, h: int, *lines: str) -> None:
        self.hline(r, c, c + w - 1)
        self.hline(r + h - 1, c, c + w - 1)
        self.vline(c, r, r + h - 1)
        self.vline(c + w - 1, r, r + h - 1)
        for i, line in enumerate(lines):
            self.center(r + 1 + i, c + 1, w - 2, line)

    # ---- output
    def render(self) -> str:
        cells = set(self.dirs) | set(self.text) | self._thick
        if not cells:
            return ""
        rows = max(r for r, _ in cells) + 1
        cols = max(c for _, c in cells) + 1
        out = []
        for r in range(rows):
            buf = []
            for c in range(cols):
                if (r, c) in self.text:
                    buf.append(self.text[(r, c)])
                elif (r, c) in self._thick:
                    buf.append("═")
                else:
                    buf.append(GLYPH.get(frozenset(self.dirs.get((r, c), ())), "┼"))
            out.append("".join(buf).rstrip())
        return "\n".join(out)
