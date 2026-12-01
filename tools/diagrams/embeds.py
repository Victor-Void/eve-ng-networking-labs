#!/usr/bin/env python3
"""Normalise the diagram embeds in both repos.

One image per page, one alt-text convention, paths that resolve:

    labs       ../../diagrams/<id>.svg
    portfolio  ../assets/topology/<id>.svg

Alt text is derived from the topology itself, so it describes the picture
("Campus Core — S1": CORE1, CORE2, ACC1, ...) instead of saying "diagram".

    python3 tools/diagrams/embeds.py [--check]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from labs import BY_ID  # noqa: E402

HERE = Path(__file__).resolve().parent
LABS_REPO = HERE.parent.parent
PORTFOLIO = LABS_REPO.parent / "eve-ng-networking-portfolio"

IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def alt_for(lab_id: str) -> str:
    lab = BY_ID[lab_id]
    names = ", ".join(n.name for n in lab.nodes)
    return f"{lab.title}: {names}"


def rewrite(md: Path, prefix: str, check: bool) -> list[str]:
    lab_id = md.parent.name.removeprefix("lab-") if md.parent.name.startswith("lab-") else md.stem
    if lab_id not in BY_ID:
        return []
    text = md.read_text(encoding="utf-8")
    want = f"![{alt_for(lab_id)}]({prefix}/{lab_id}.svg)"
    found = IMG.findall(text)
    problems = []
    if not found:
        problems.append(f"{md.relative_to(md.parents[2])}: no diagram embed")
        return problems
    if found == [want]:
        return problems
    if check:
        problems.append(f"{md.relative_to(md.parents[2])}: embed is not canonical")
        return problems
    # collapse every image line into the single canonical embed, in place
    first = True
    out = []
    for line in text.splitlines():
        if IMG.search(line):
            if first:
                out.append(want)
                first = False
            continue
        out.append(line)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out))
    md.write_text(text + "\n", encoding="utf-8")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    problems: list[str] = []
    for md in sorted(LABS_REPO.glob("*/*/README.md")):
        problems += rewrite(md, "../../diagrams", args.check)
    for md in sorted((PORTFOLIO / "projects").glob("*.md")):
        problems += rewrite(md, "../assets/topology", args.check)

    for p in problems:
        print(("FAIL " if args.check else "warn ") + p)
    return 1 if (args.check and problems) else 0


if __name__ == "__main__":
    raise SystemExit(main())
