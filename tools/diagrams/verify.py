#!/usr/bin/env python3
"""One gate for the whole lab set. Run before every commit.

    python3 tools/diagrams/verify.py

Checks
  * every image reference resolves on disk
  * every lab has a generated diagram in both repos, and no orphan diagrams
  * every embedded image has a real alt text (not "diagram"/"image"/"topology")
  * every relative markdown link resolves
  * every ASCII topology block is geometrically sound
  * diagram node names match the lab README's device list
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from check_ascii import check as check_ascii  # noqa: E402
from labs import BY_ID  # noqa: E402

LABS_REPO = HERE.parent.parent
PORTFOLIO = LABS_REPO.parent / "eve-ng-networking-portfolio"

IMG = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<src>[^)]+)\)")
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\((?P<src>[^)#][^)]*)\)")
DEVICE_ROW = re.compile(r"^\|\s*(?P<names>[A-Z][^|]*?)\s*\|")
GENERIC_ALT = {"", "diagram", "image", "topology", "topology diagram",
               "editorial diagram", "screenshot", "picture"}


def check_images(md: Path) -> list[str]:
    out = []
    for m in IMG.finditer(md.read_text(encoding="utf-8")):
        alt, src = m.group("alt").strip().lower(), m.group("src")
        if src.startswith(("http://", "https://")):
            continue
        if not (md.parent / src).exists():
            out.append(f"{md}: broken image path {src}")
        if alt in GENERIC_ALT:
            out.append(f"{md}: unhelpful alt text {alt!r} for {src}")
    return out


def check_links(md: Path) -> list[str]:
    out = []
    for m in LINK.finditer(md.read_text(encoding="utf-8")):
        src = m.group("src")
        if src.startswith(("http://", "https://", "mailto:")):
            continue
        if not (md.parent / src).exists():
            out.append(f"{md}: broken link {src}")
    return out


def check_device_names(md: Path) -> list[str]:
    lab_id = md.parent.name.removeprefix("lab-") if md.parent.name.startswith("lab-") else md.stem
    lab = BY_ID.get(lab_id)
    if not lab:
        return []
    text = md.read_text(encoding="utf-8")
    header = re.search(r"^## Devices\n(.*?)(?=^## )", text, re.S | re.M)
    if not header:
        return [f"{md}: no Devices table"]
    listed: set[str] = set()
    for row in header.group(1).splitlines():
        m = DEVICE_ROW.match(row)
        if m and not set(m.group("names")) <= set("-: "):
            listed |= {n.strip() for n in re.split(r"[,/]", m.group("names")) if n.strip()}
    # incremental labs (S2, P2) document only the delta; their cabling block still
    # names every device on the canvas, so accept a mention there too
    fenced = " ".join(re.findall(r"```(.*?)```", text, re.S))
    missing = [n.name for n in lab.nodes
               if n.name not in listed and not re.search(rf"\b{re.escape(n.name)}\b", fenced)]
    return [f"{md}: diagram node {n!r} is not in the Devices table or cabling block"
            for n in missing]


def check_eve_labs() -> list[str]:
    """eve-labs/*.unl must match what tools/eve/gen_eve_labs.py produces today."""
    import contextlib
    import io

    sys.path.insert(0, str(HERE.parent / "eve"))
    try:
        import gen_eve_labs as eve
    except Exception as exc:                      # keep the gate usable on its own
        return [f"tools/eve: cannot import generator ({exc})"]

    problems = eve.check_data()
    out = LABS_REPO / "eve-labs"
    have = {p.stem for p in out.glob("*.unl")}
    want = {name for name, _n, _l, _c in eve.LABS}
    for name in sorted(want - have):
        problems.append(f"eve-labs: missing {name}.unl")
    for name in sorted(have - want):
        problems.append(f"eve-labs: orphan {name}.unl")

    for name, nodes, links, clouds in eve.LABS:
        path = out / f"{name}.unl"
        if not path.exists():
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            xml, fails, _warns = eve.build(name, nodes, links, clouds)
        if fails:
            problems.append(f"eve-labs/{name}.unl: {fails} label(s) could not be placed")
        if path.read_text(encoding="utf-8") != xml:
            problems.append(f"eve-labs/{name}.unl is stale — run tools/eve/gen_eve_labs.py")
    return problems


def main() -> int:
    problems: list[str] = []

    lab_ids = set(BY_ID)
    for md in sorted(LABS_REPO.glob("*/*/README.md")):
        problems += check_images(md)
        problems += check_links(md)
        problems += check_device_names(md)
        problems += check_ascii(md)
    for md in [p for p in [LABS_REPO / "README.md"] + sorted((PORTFOLIO / "projects").glob("*.md"))
               + [PORTFOLIO / "README.md"] if p.exists()]:
        problems += check_images(md)
        problems += check_links(md)

    # generated artefacts must line up with the lab list. The portfolio repo is a
    # sibling checkout, not a submodule — a lone clone of the labs repo still gates.
    for repo, sub, ext in [(LABS_REPO, "diagrams", ".svg"),
                           (PORTFOLIO, "assets/topology", ".svg")]:
        if not (repo / sub).is_dir():
            if repo is LABS_REPO:
                problems.append(f"{repo.name}/{sub}: missing directory")
            continue
        have = {p.stem for p in (repo / sub).glob(f"*{ext}")}
        for missing in sorted(lab_ids - have):
            problems.append(f"{repo.name}/{sub}: missing {missing}{ext}")
        for extra in sorted(have - lab_ids):
            problems.append(f"{repo.name}/{sub}: orphan {extra}{ext}")

    # one diagram set per repo: the old duplicate raster folder must stay gone
    if (PORTFOLIO / "diagrams").exists():
        problems.append("portfolio/diagrams: duplicate diagram set — use assets/topology only")

    problems += check_eve_labs()

    for p in problems:
        print(p)
    print(f"\n{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
