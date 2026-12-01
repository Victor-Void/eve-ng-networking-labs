"""Deterministic SVG topology renderer for the EVE-NG lab set.

Every topology image in these repos comes from this file + labs.py: one grid,
one type scale, one legend grammar, no hand-placed pixels. SVG is the source of
truth (diffable, crisp at any zoom); PNG is rasterised from it for portability.

    python3 tools/diagrams/build.py             # regenerate all
    python3 tools/diagrams/build.py --only s1   # one lab
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from html import escape

# ---------------------------------------------------------------- design system

FONT = (
    'ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, '
    '"Liberation Mono", "Noto Sans Mono", monospace'
)
CW = 0.6  # monospace advance, in em
SAFETY = 1.06  # tolerate a slightly wider fallback font

INK = "#0f172a"
INK_2 = "#475569"
MUTED = "#94a3b8"
RULE = "#e2e8f0"
BAND_FILL = "#f8fafc"
BG = "#ffffff"
LINK = "#334155"

ROLES = {
    # role         accent     tint       label
    "router":   ("#1d4ed8", "#eff6ff", "ROUTER"),
    "switch":   ("#0f766e", "#f0fdfa", "SWITCH"),
    "firewall": ("#c2410c", "#fff7ed", "FIREWALL"),
    "host":     ("#475569", "#f1f5f9", "HOST"),
    "server":   ("#4338ca", "#eef2ff", "SERVER"),
    "attacker": ("#b91c1c", "#fef2f2", "ATTACKER"),
    "cloud":    ("#64748b", "#f8fafc", "NETWORK"),
    "siem":     ("#6d28d9", "#f5f3ff", "SIEM"),
}

T_EYEBROW, T_TITLE, T_SUBTITLE = 10.5, 27, 12.5
T_ROLE, T_NAME, T_SUB = 8.5, 13.5, 10.5
T_LINK, T_LEGEND, T_BAND = 9.5, 9.5, 9.5

PAD = 34
PAD_X = 16
PAD_Y = 12
ACCENT_W = 4
ROLE_H = 10
GAP_ROLE = 7
NAME_H = 16
GAP_SUB = 5
SUB_H = 13
ROW_GAP = 108
COL_GAP = 56
NODE_MIN_W = 132
NODE_MAX_W = 384
BAND_PAD = 24
CORNER = 7
HEADER_H = 104


def tw(s: str, size: float, track: float = 0.0) -> float:
    """Advance width of a monospace string. track = extra letter-spacing in em."""
    return len(s) * size * (CW + track) * SAFETY


# ---------------------------------------------------------------- model

@dataclass
class Node:
    id: str
    name: str
    role: str
    subs: list[str] = field(default_factory=list)
    ghost: bool = False
    w: float = 0.0
    h: float = 0.0
    x: float = 0.0
    y: float = 0.0

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def measure(self) -> None:
        widths = [tw(self.name, T_NAME), tw(ROLES[self.role][2], T_ROLE, 0.10)]
        widths += [tw(s, T_SUB) for s in self.subs]
        w = max(widths) + PAD_X + ACCENT_W + 10
        self.w = min(NODE_MAX_W, max(NODE_MIN_W, math.ceil(w / 4) * 4))
        self.h = (
            PAD_Y + ROLE_H + GAP_ROLE + NAME_H
            + ((GAP_SUB + SUB_H * len(self.subs)) if self.subs else 0)
            + PAD_Y
        )

    def text_w(self) -> float:
        widths = [tw(self.name, T_NAME), tw(ROLES[self.role][2], T_ROLE, 0.10)]
        widths += [tw(s, T_SUB) for s in self.subs]
        return max(widths)


@dataclass
class Link:
    a: str
    b: str
    label: str = ""
    style: str = "solid"  # solid | dashed | bundle
    a_side: str = "auto"
    b_side: str = "auto"
    a_t: float = 0.5
    b_t: float = 0.5
    channel: float = 0.0  # push the elbow this many px further along
    elbow: str = ""  # "" | near_a | near_b — turn next to the source/destination
    via: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class Row:
    nodes: list[str]
    band: str | None = None
    segment: bool = False  # nodes sit inside one shared-L2 box
    align: str = "center"  # center | left | right
    center_on: str | None = None
    dx: float = 0.0
    gap: float | None = None


@dataclass
class Lab:
    id: str
    code: str
    title: str
    subtitle: str
    nodes: list[Node]
    rows: list[Row]
    links: list[Link]
    legend: list[tuple[str, str]]
    uniform: bool = False


# ---------------------------------------------------------------- geometry

def _anchor(n: Node, side: str, t: float) -> tuple[float, float]:
    return {
        "n": (n.x + n.w * t, n.y),
        "s": (n.x + n.w * t, n.bottom),
        "w": (n.x, n.y + n.h * t),
        "e": (n.right, n.y + n.h * t),
    }[side]


def _auto(src: Node, dst: Node) -> tuple[str, str]:
    if abs(dst.cy - src.cy) >= abs(dst.cx - src.cx):
        return ("s", "n") if dst.cy >= src.cy else ("n", "s")
    return ("e", "w") if dst.cx >= src.cx else ("w", "e")


def _rounded(pts: list[tuple[float, float]], r: float = CORNER) -> str:
    pts = [(round(x, 2), round(y, 2)) for x, y in pts]
    if len(pts) == 2:
        return f"M{pts[0][0]},{pts[0][1]} L{pts[1][0]},{pts[1][1]}"
    d = [f"M{pts[0][0]},{pts[0][1]}"]
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        v1, v2 = (x1 - x0, y1 - y0), (x2 - x1, y2 - y1)
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 0.01 or l2 < 0.01:
            continue
        rr = min(r, l1 / 2, l2 / 2)
        ax, ay = x1 - v1[0] / l1 * rr, y1 - v1[1] / l1 * rr
        bx, by = x1 + v2[0] / l2 * rr, y1 + v2[1] / l2 * rr
        d.append(f"L{ax:.2f},{ay:.2f} Q{x1:.2f},{y1:.2f} {bx:.2f},{by:.2f}")
    d.append(f"L{pts[-1][0]},{pts[-1][1]}")
    return " ".join(d)


def _head(tip, prev, size: float = 7.0) -> str:
    vx, vy = tip[0] - prev[0], tip[1] - prev[1]
    l = math.hypot(vx, vy) or 1.0
    ux, uy = vx / l, vy / l
    px, py = -uy, ux
    bx, by = tip[0] - ux * size, tip[1] - uy * size
    w = size * 0.5
    return (
        f"M{tip[0]:.2f},{tip[1]:.2f} "
        f"L{bx + px * w:.2f},{by + py * w:.2f} "
        f"L{bx - px * w:.2f},{by - py * w:.2f} Z"
    )


def _route(src: Node, dst: Node, ln: Link) -> list[tuple[float, float]]:
    a_side, b_side = ln.a_side, ln.b_side
    if a_side == "auto" and b_side == "auto":
        a_side, b_side = _auto(src, dst)
    elif a_side == "auto":
        a_side = {"n": "s", "s": "n", "e": "w", "w": "e"}[b_side]
    elif b_side == "auto":
        b_side = {"n": "s", "s": "n", "e": "w", "w": "e"}[a_side]

    p0 = _anchor(src, a_side, ln.a_t)
    p1 = _anchor(dst, b_side, ln.b_t)
    pts = [p0]
    if ln.via:
        pts += ln.via
    elif a_side in "sn" and b_side in "sn" and abs(p0[0] - p1[0]) > 1:
        mid = (p0[1] + p1[1]) / 2 + ln.channel
        if ln.elbow == "near_a":
            mid = p0[1] + math.copysign(38.0, p1[1] - p0[1])
        elif ln.elbow == "near_b":
            mid = p1[1] - math.copysign(38.0, p1[1] - p0[1])
        pts += [(p0[0], mid), (p1[0], mid)]
    elif a_side in "ew" and b_side in "ew" and abs(p0[1] - p1[1]) > 10:
        mid = (p0[0] + p1[0]) / 2 + ln.channel
        pts += [(mid, p0[1]), (mid, p1[1])]
    elif (a_side in "ew") != (b_side in "ew"):
        pts.append((p1[0], p0[1]) if a_side in "ew" else (p0[0], p1[1]))
    pts.append(p1)
    return pts


# ---------------------------------------------------------------- layout

SKIPPED: list[str] = []


def _halo(x, y, txt, size, fill, anchor="middle", track=0.0, pad=1.7):
    """Text with a knocked-out halo. rsvg ignores paint-order, so offset copies."""
    a = f' text-anchor="{anchor}"' if anchor else ""
    out = [
        f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" font-size="{size}" fill="{BG}"'
        f'{a} letter-spacing="{track}">{escape(txt)}</text>'
        for dx, dy in ((-pad, 0), (pad, 0), (0, -pad), (0, pad))
    ]
    out.append(
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}"'
        f'{a} letter-spacing="{track}">{escape(txt)}</text>'
    )
    return "\n".join(out)


def _label_pos(label: str, pts, boxes, keep, segs, gap: float = 11.0):
    """Pick a point for a link label: clear of cards, other labels and other lines."""
    lw = tw(label, T_LINK, 0.55)
    cands = []
    for k in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[k], pts[k + 1]
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 14:
            continue
        if abs(x1 - x0) < 1:                      # vertical run: label to its right
            if seg < 26:
                continue
            cands.append((seg, (x0 + x1) / 2 + gap, (y0 + y1) / 2, "start"))
        else:                                     # horizontal run: label above it
            if seg < lw + 8:
                continue
            cands.append((seg, (x0 + x1) / 2, (y0 + y1) / 2 - 13, "middle"))
    cands.sort(key=lambda c: -c[0])
    hx = (pts[0][0] + pts[-1][0]) / 2
    hy = (pts[0][1] + pts[-1][1]) / 2
    cands += [(0.0, hx, hy - 16, "middle"), (0.0, hx, hy + 16, "middle")]

    own = {(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
           for a, b in zip(pts, pts[1:])}
    for _, mx, my, anchor in cands:
        left = mx if anchor == "start" else mx - lw / 2
        box = (left - 4, my - 10, lw + 8, 20)
        if any(_hit(box, b) for b in boxes + keep):
            continue
        if any(_hits_seg(box, sg) for sg in segs if sg not in own):
            continue
        keep.append(box)
        return mx, my, anchor
    return None


def _hits_seg(box, seg) -> bool:
    x0, y0, x1, y1 = seg
    return _hit(box, (min(x0, x1) - 2, min(y0, y1) - 2, abs(x1 - x0) + 4, abs(y1 - y0) + 4))


def _hit(a, b) -> bool:
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0]
                or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


def _layout(lab: Lab) -> None:
    by_id = {n.id: n for n in lab.nodes}
    for n in lab.nodes:
        n.measure()
    if lab.uniform:
        w = max(n.w for n in lab.nodes)
        for n in lab.nodes:
            n.w = w
            n.measure()
            n.w = w

    # rows are centred on x = 0; the whole drawing is translated at the end
    y = 0.0
    for row in lab.rows:
        ns = [by_id[i] for i in row.nodes]
        gap = COL_GAP if row.gap is None else row.gap
        inner = sum(n.w for n in ns) + gap * (len(ns) - 1)
        outer = inner + (2 * BAND_PAD if row.segment else 0)
        rh = max(n.h for n in ns) + (2 * BAND_PAD if row.segment else 0)

        if row.center_on:
            x = by_id[row.center_on].cx - inner / 2
        elif row.align == "center":
            x = -outer / 2
        elif row.align == "left":
            x = -outer / 2
        else:
            x = -outer / 2
        x += row.dx + (BAND_PAD if row.segment else 0)

        for n in ns:
            n.x = x
            n.y = y + (BAND_PAD + (rh - 2 * BAND_PAD - n.h) / 2 if row.segment else 0)
            x += n.w + gap
        y += rh + ROW_GAP


def render(lab: Lab) -> tuple[str, int, int]:
    skipped: list[str] = []
    _layout(lab)
    by_id = {n.id: n for n in lab.nodes}

    # ---- bands (as bbox sources so they are included in the canvas)
    bands = []
    for row in lab.rows:
        if not row.band:
            continue
        ns = [by_id[i] for i in row.nodes]
        pad = BAND_PAD if row.segment else BAND_PAD - 6
        bands.append((
            min(n.x for n in ns) - pad,
            min(n.y for n in ns) - pad,
            max(n.right for n in ns) + pad,
            max(n.bottom for n in ns) + pad,
            row.band,
        ))

    boxes = [(n.x, n.y, n.w, n.h) for n in lab.nodes]
    # band captions are drawn first, so link labels must dodge them too
    placed = [(x0 - 2, y0 - 18, tw(lab_.upper(), T_BAND, 1.1) + 8, 16)
              for x0, y0, _, _, lab_ in bands]

    # ---- geometry of every link
    routed = []
    for ln in lab.links:
        pts = _route(by_id[ln.a], by_id[ln.b], ln)
        routed.append((ln, pts))

    segs = [(a[0], a[1], b[0], b[1]) for _, pts in routed for a, b in zip(pts, pts[1:])]
    label_geo: list[tuple[Link, tuple[float, float, str]]] = []
    for ln, pts in routed:
        if not ln.label:
            continue
        pos = _label_pos(ln.label, pts, boxes, placed, segs)
        if pos is None:
            skipped.append(f"{lab.id}: no clear spot for {ln.label!r} ({ln.a}->{ln.b})")
        else:
            label_geo.append((ln, pos))

    xs = [n.x for n in lab.nodes] + [n.right for n in lab.nodes]
    xs += [p[0] for _, pts in routed for p in pts]
    xs += [b[0] for b in bands] + [b[2] for b in bands]
    xs += [b[0] for b in placed] + [b[0] + b[2] for b in placed]
    ys = [n.y for n in lab.nodes] + [n.bottom for n in lab.nodes]
    ys += [p[1] for _, pts in routed for p in pts]
    ys += [b[1] for b in bands] + [b[3] for b in bands]
    ys += [b[1] for b in placed] + [b[1] + b[3] for b in placed]

    topo_w = max(xs) - min(xs)
    topo_h = max(ys) - min(ys)

    legend = lab.legend
    legend_w = 0.0
    legend_h = 0.0
    if legend:
        lx = 74.0
        for style, label in legend:
            lx += 38 + tw(label, T_LEGEND, 0.7) + 34
        legend_w = lx - 34
        legend_h = 56

    head_w = max(tw(lab.title, T_TITLE), tw(lab.subtitle, T_SUBTITLE), tw(lab.code, T_EYEBROW, 1.35))
    content_w = max(topo_w, legend_w, head_w)
    total_h = HEADER_H + topo_h + legend_h

    VW = content_w + 2 * PAD
    VH = total_h + 2 * PAD

    tx = -min(xs) + (content_w - topo_w) / 2
    ty = HEADER_H - min(ys)

    out: list[str] = []
    add = out.append

    add(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{VW:.0f}" height="{VH:.0f}" '
        f'viewBox="0 0 {VW:.0f} {VH:.0f}" font-family=\'{FONT}\' role="img" aria-labelledby="t d">'
    )
    add(f'<title id="t">{escape(lab.title)} — {escape(lab.code)}</title>')
    add(f'<desc id="d">{escape(lab.subtitle)}</desc>')
    add(f'<rect width="{VW:.0f}" height="{VH:.0f}" fill="{BG}"/>')
    add(f'<g transform="translate({PAD},{PAD})">')

    # ---- header
    add(
        f'<text x="0" y="8" font-size="{T_EYEBROW}" fill="{MUTED}" '
        f'letter-spacing="1.35">{escape(lab.code)}</text>'
    )
    add(
        f'<text x="0" y="46" font-size="{T_TITLE}" font-weight="600" fill="{INK}" '
        f'letter-spacing="-0.4">{escape(lab.title)}</text>'
    )
    add(
        f'<text x="0" y="71" font-size="{T_SUBTITLE}" fill="{INK_2}" '
        f'letter-spacing="0.2">{escape(lab.subtitle)}</text>'
    )
    add(f'<line x1="0" y1="92" x2="{content_w:.1f}" y2="92" stroke="{RULE}"/>')

    add(f'<g transform="translate({tx:.2f},{ty:.2f})">')

    # ---- bands
    for x0, y0, x1, y1, label in bands:
        add(
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
            f'rx="10" fill="{BAND_FILL}" stroke="{RULE}"/>'
        )
        add(_halo(x0 + 2, y0 - 7, label.upper(), T_BAND, MUTED, anchor="start", track=1.1))

    # ---- links
    for ln, pts in routed:
        src, dst = by_id[ln.a], by_id[ln.b]
        col = ROLES["attacker"][0] if ln.style == "attack" else LINK
        dash = ' stroke-dasharray="5 4"' if ln.style == "dashed" else ""
        add(
            f'<path d="{_rounded(pts)}" fill="none" stroke="{col}" stroke-width="1.7" '
            f'stroke-linecap="round"{dash}/>'
        )
        if ln.style == "bundle":
            add(
                f'<path d="{_rounded([(x, y + 4.4) for x, y in pts])}" fill="none" '
                f'stroke="{col}" stroke-width="1.7" stroke-linecap="round"/>'
            )
        add(f'<path d="{_head(pts[-1], pts[-2])}" fill="{col}"/>')

        if ln.label:
            pos = next((q for l2, q in label_geo if l2 is ln), None)
            if pos is not None:
                mx, my, anchor = pos
                add(_halo(mx, my + 3.4, ln.label, T_LINK, INK_2, anchor=anchor, track=0.55))

    # ---- nodes
    for n in lab.nodes:
        accent, tint, role = ROLES[n.role]
        edge = MUTED if n.ghost else accent
        add(
            f'<g><rect x="{n.x:.1f}" y="{n.y:.1f}" width="{n.w:.1f}" height="{n.h:.1f}" '
            f'rx="8" fill="{BG if n.ghost else tint}" stroke="{edge}" stroke-width="1.4"'
            f'{' stroke-dasharray="4 3"' if n.ghost else ''}/>'
        )
        add(
            f'<rect x="{n.x + 0.7:.1f}" y="{n.y + 9:.1f}" width="{ACCENT_W}" '
            f'height="{n.h - 18:.1f}" rx="{ACCENT_W / 2}" fill="{edge}"/></g>'
        )
        tx2 = n.x + PAD_X + ACCENT_W - 4
        ry = n.y + PAD_Y + ROLE_H - 3
        add(
            f'<text x="{tx2:.1f}" y="{ry:.1f}" font-size="{T_ROLE}" fill="{edge}" '
            f'letter-spacing="0.9">{escape(role)}</text>'
        )
        ny = ry + GAP_ROLE + NAME_H - 4
        add(
            f'<text x="{tx2:.1f}" y="{ny:.1f}" font-size="{T_NAME}" font-weight="600" '
            f'fill="{INK}">{escape(n.name)}</text>'
        )
        sy = ny
        for s in n.subs:
            sy += GAP_SUB + SUB_H - 4
            add(
                f'<text x="{tx2:.1f}" y="{sy:.1f}" font-size="{T_SUB}" fill="{INK_2}">'
                f"{escape(s)}</text>"
            )

    add("</g>")  # topology

    # ---- legend
    if legend:
        ly = HEADER_H + topo_h + 22
        add(f'<line x1="0" y1="{ly:.1f}" x2="{content_w:.1f}" y2="{ly:.1f}" stroke="{RULE}"/>')
        ty2 = ly + 24
        lx = 0.0
        add(
            f'<text x="{lx}" y="{ty2}" font-size="{T_LEGEND}" fill="{MUTED}" '
            f'letter-spacing="1.6">LEGEND</text>'
        )
        lx += 74
        for style, label in legend:
            col = ROLES["attacker"][0] if style == "attack" else LINK
            dash = ' stroke-dasharray="5 4"' if style == "dashed" else ""
            add(
                f'<path d="M{lx},{ty2 - 3.2} L{lx + 30},{ty2 - 3.2}" stroke="{col}" '
                f'stroke-width="1.7"{dash}/>'
            )
            if style == "bundle":
                add(
                    f'<path d="M{lx},{ty2 + 1.2} L{lx + 30},{ty2 + 1.2}" stroke="{col}" '
                    f'stroke-width="1.7"/>'
                )
            lx += 38
            add(
                f'<text x="{lx}" y="{ty2}" font-size="{T_LEGEND}" fill="{INK_2}" '
                f'letter-spacing="0.7">{escape(label)}</text>'
            )
            lx += tw(label, T_LEGEND, 0.7) + 34

    add("</g></svg>")
    SKIPPED.extend(skipped)
    return "\n".join(out) + "\n", int(VW), int(VH)
