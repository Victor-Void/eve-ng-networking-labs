# Diagram pipeline

Every topology image in this repo (and in `eve-ng-networking-portfolio`) is
generated from data. Nothing in `diagrams/` or `assets/topology/` is drawn by
hand, so the 15 diagrams cannot drift apart in style or in fact.

```
labs.py           topology facts — one entry per lab: nodes, interfaces, subnets,
                  link styles. Mirrors each lab README's Cabling block.
render.py         layout + SVG renderer. One grid, one type scale, one legend
                  grammar, role colours, orthogonal routing, label placement.
ascii_canvas.py   composes the ASCII sketches in each README (boxes + runs with
                  computed junctions), so a corner can't float.
build.py          writes diagrams/<id>.svg (+ .png) here, and
                  portfolio/assets/topology/<id>.svg.
embeds.py         normalises every image embed: one diagram per page, real alt
                  text, paths that resolve.
check_ascii.py    verifies the ASCII blocks are geometrically sound.
verify.py         the full gate — run this before committing.
```

## Everyday commands

```bash
python3 tools/diagrams/build.py                 # regenerate all 15 SVGs + PNGs
python3 tools/diagrams/build.py --only s1,v2    # a subset
python3 tools/diagrams/embeds.py                # normalise markdown image embeds
python3 tools/diagrams/verify.py                # the gate
```

`build.py` and `embeds.py` are idempotent — running them twice changes nothing.

Requires Python 3.10+ and `rsvg-convert` (`librsvg2-bin`) for the PNG companion.

## Adding or changing a lab

1. Edit the lab README's **Cabling / addressing** block — that block is the contract.
2. Mirror the change in `labs.py`.
3. `python3 tools/diagrams/build.py && python3 tools/diagrams/embeds.py`
4. `python3 tools/diagrams/verify.py` — must print `0 problem(s)`.
5. Look at the rendered PNG. The gate checks structure, not taste.

## Conventions the renderer enforces

- **Roles** decide colour and label: router, switch, firewall, host, server,
  attacker, siem. A card never uses two roles.
- **Rows** are tiers or L2 segments; `segment=True` puts the cards inside one
  shared-L2 box. `center_on=` aligns a child row under a parent, `gap=` sets
  spacing, `uniform=True` gives a diagram a single card width.
- **Links** are orthogonal. `style=` picks the line: `solid` data plane,
  `dashed` tunnel/overlay/logical, `bundle` EtherChannel pair, `attack` red.
- **Labels** are placed by the renderer: inside a horizontal run, beside a
  vertical run, never on a line, never on a card, never on another label. If a
  label has nowhere to go, `render()` reports it in `SKIPPED` and `build.py`
  should be treated as failed.
- **Bands** carry a caption above the box, so a link crossing the band edge
  cannot hide it.

## What the gate checks

- every image path and relative link resolves
- every lab has exactly one diagram in each repo, and no diagram is orphaned
- alt text describes the topology instead of saying "diagram"
- every ASCII block is geometrically sound (no floating corner, no `│` welded
  into a horizontal edge)
- every node drawn in a diagram appears in that lab's Devices table or cabling
  block
