#!/usr/bin/env python3
"""Build every topology SVG (and a PNG companion) for both repos.

    python3 tools/diagrams/build.py
    python3 tools/diagrams/build.py --only s1,v2 --no-png

Writes one canonical asset per repo:
    eve-ng-networking-labs/diagrams/<id>.svg      (+ .png raster companion)
    eve-ng-networking-portfolio/assets/topology/<id>.svg
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from labs import LABS  # noqa: E402
from render import render  # noqa: E402

HERE = Path(__file__).resolve().parent
LABS_REPO = HERE.parent.parent
PORTFOLIO = LABS_REPO.parent / "eve-ng-networking-portfolio"

PNG_SCALE = 2


def png(svg_path: Path, png_path: Path) -> bool:
    try:
        subprocess.run(
            ["rsvg-convert", "-z", str(PNG_SCALE), str(svg_path), "-o", str(png_path)],
            check=True,
            capture_output=True,
        )
        return True
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        print(f"  ! png skipped ({exc.__class__.__name__})", file=sys.stderr)
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated lab id prefixes")
    ap.add_argument("--no-png", action="store_true")
    args = ap.parse_args()

    wanted = [w.strip() for w in args.only.split(",")] if args.only else None
    labs = [lab for lab in LABS if not wanted or any(lab.id.startswith(w) for w in wanted)]
    if not labs:
        print(f"no lab matched {args.only!r}", file=sys.stderr)
        return 1

    lab_dirs = [LABS_REPO / "diagrams"]
    port_svg = [PORTFOLIO / "assets" / "topology"]
    for d in lab_dirs + port_svg:
        d.mkdir(parents=True, exist_ok=True)

    for lab in labs:
        svg, w, h = render(lab)
        for d in [*lab_dirs, *port_svg]:
            (d / f"{lab.id}.svg").write_text(svg, encoding="utf-8")
        line = f"  {lab.id:<34} {w:>4}×{h:<4}"
        if not args.no_png:
            made = png(lab_dirs[0] / f"{lab.id}.svg", lab_dirs[0] / f"{lab.id}.png")
            line += " svg+png" if made else " svg"
        print(line)

    print(f"\n{len(labs)} diagram(s) written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
