"""Reusable schematic parts. Each draws one named group onto a `svg.Canvas` (mm positions, pt sizes).

The parts carry geometry and drawing conventions only — never chemistry. What a surface group, bond or atom
*is* comes from the caller (the agreed content list), not from defaults here.
"""
import math
import random

from .svg import P, PT  # noqa: F401  (PT re-exported for scripts)


# ---- geometry helpers ------------------------------------------------------------
def smooth(points, closed=False):
    """Catmull-Rom through `points` -> path commands (cubic Béziers)."""
    pts = list(points)
    if closed:
        pts = [pts[-1]] + pts + [pts[0], pts[1]]
    else:
        pts = [pts[0]] + pts + [pts[-1]]
    cmds = [("M", *pts[1])]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        cmds.append(("C", *c1, *c2, *p2))
    if closed:
        cmds.append(("Z",))
    return cmds


def cap_size(theta_deg, volume):
    """Spherical cap with contact angle θ and volume V (mm³) -> (contact radius a, height h, sphere radius R)."""
    t = math.radians(theta_deg)
    c = math.cos(t)
    R = (3 * volume / (math.pi * (2 - 3 * c + c ** 3))) ** (1 / 3)
    return R * math.sin(t), R * (1 - c), R


# ---- surfaces & droplets -------------------------------------------------------------
def substrate(d, x, y, w, h, fill=P["fill2"], stroke=P["line"], label=None, label_size=7,
              groups=None, n_groups=8, group_size=5.5, exclude=(), id="substrate"):
    """Slab with top edge at y. `groups`: text drawn on short stems along the top (e.g. 'OH', 'NH₂') — caller decides.
    `exclude`: [(x_from, x_to), ...] spans left free of groups (e.g. under a droplet)."""
    with d.group(id):
        d.rect(x, y, w, h, fill=fill, stroke=stroke, sw=0.75)
        if groups:
            with d.group(id + "-groups"):
                step = w / n_groups
                stem = group_size / PT * 0.9
                half = group_size / PT * 0.9      # roughly half a label width
                for i in range(n_groups):
                    gx = x + step * (i + 0.5)
                    if any(a - half < gx < b + half for a, b in exclude):
                        continue
                    d.line((gx, y), (gx, y - stem), stroke=stroke, sw=0.6)
                    d.text(gx, y - stem - group_size / PT * 0.55, groups, size=group_size, anchor="middle",
                           color=stroke)
        if label:
            d.text(x + w / 2, y + h / 2, label, size=label_size, anchor="middle")


def droplet(d, cx, base_y, theta=60, volume=None, width=None, fill=P["blue_l"], stroke=P["blue"], sw=0.75,
            highlight=True, id="droplet"):
    """Sessile drop with contact angle `theta` (deg). Give `volume` (mm³, keeps drops comparable) or contact `width`.
    Returns (a, h): contact half-width and height in mm."""
    t = math.radians(theta)
    if volume is not None:
        a, h, R = cap_size(theta, volume)
    else:
        a = (width or 10) / 2
        R = a / math.sin(t)
        h = R * (1 - math.cos(t))
    with d.group(id):
        d.path([("M", cx - a, base_y), ("A", R, R, 0, theta > 90, 1, cx + a, base_y), ("Z",)],
               fill=fill, stroke=stroke, sw=sw)
        if highlight and h > 1.2:
            hx, hy = cx - a * 0.38, base_y - h * 0.68
            d.ellipse(hx, hy, max(0.35, a * 0.12), max(0.25, h * 0.08), fill="#FFFFFF", stroke="none",
                      opacity=0.85, id=id + "-highlight")
    return a, h


def contact_angle(d, cx, base_y, a=None, theta=90, side="right", r=None, color=P["text"], size=6, label="θ",
                  id="contact-angle", volume=None):
    """Tangent line + arc + label at the contact line of a droplet drawn by `droplet`.
    a = contact half-width (first value droplet() returns), or give the same volume= as the droplet."""
    if a is None:
        if volume is None:
            raise TypeError("contact_angle needs a= (a, h = parts.droplet(...)) or volume= (same as the droplet)")
        a = cap_size(theta, volume)[0]
    t = math.radians(theta)
    sgn = 1 if side == "right" else -1
    vx, vy = cx + sgn * a, base_y
    L = max(3.0, a * 0.9)
    r = r or L * 0.45
    # tangent direction at the right contact point points up-left at angle θ from the baseline (inside the drop)
    tx, ty = vx - sgn * math.cos(t) * L, vy - math.sin(t) * L
    with d.group(id):
        d.line((vx, vy), (tx, ty), stroke=color, sw=0.5, dash="2 1.5")
        d.line((vx, vy), (vx - sgn * L, vy), stroke=color, sw=0.5)
        steps = 12
        arc = [(vx - sgn * math.cos(t * k / steps) * r, vy - math.sin(t * k / steps) * r) for k in range(steps + 1)]
        d.polyline(arc, stroke=color, sw=0.5)
        m = t / 2
        d.text(vx - sgn * math.cos(m) * (r + 1.4), vy - math.sin(m) * (r + 1.4), label, size=size,
               anchor="middle", italic=True, color=color)


# ---- polymers & networks ---------------------------------------------------------------
def chain(d, p1, p2, amp=1.0, waves=3, seed=0, color=P["line"], sw=0.9, jitter=0.25, id="chain"):
    """Wavy polymer chain between two points."""
    rnd = random.Random(seed)
    L = math.dist(p1, p2)
    n = max(4, int(waves * 4))
    ux, uy = (p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L
    pts = []
    for i in range(n + 1):
        s = i / n
        off = amp * math.sin(s * waves * 2 * math.pi) * (1 if 0 < i < n else 0)
        off += rnd.uniform(-jitter, jitter) * amp * (1 if 0 < i < n else 0)
        pts.append((p1[0] + ux * L * s - uy * off, p1[1] + uy * L * s + ux * off))
    d.path(smooth(pts), stroke=color, sw=sw, id=id)


def coil(d, cx, cy, r, turns=7, seed=0, color=P["line"], sw=0.8, id="coil"):
    """Random polymer coil (a smooth wandering line inside radius r)."""
    rnd = random.Random(seed)
    pts = []
    for i in range(turns * 3):
        ang = rnd.uniform(0, 2 * math.pi)
        rr = r * math.sqrt(rnd.uniform(0.05, 1))
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    d.path(smooth(pts), stroke=color, sw=sw, id=id)


def network(d, x, y, w, h, spacing=6.0, seed=0, color=P["line"], sw=0.7, node_r=0.6,
            node_fill=P["red"], wavy=0.5, id="network"):
    """Cross-linked network filling a box: jittered nodes, wavy strands to neighbours, dots at cross-links.
    Smaller `spacing` = denser network."""
    rnd = random.Random(seed)
    cols, rows = max(2, int(w / spacing) + 1), max(2, int(h / spacing) + 1)
    sx, sy = w / (cols - 1), h / (rows - 1)
    nodes = {}
    for i in range(cols):
        for j in range(rows):
            jx = rnd.uniform(-0.3, 0.3) * sx if 0 < i < cols - 1 else 0
            jy = rnd.uniform(-0.3, 0.3) * sy if 0 < j < rows - 1 else 0
            nodes[i, j] = (x + i * sx + jx, y + j * sy + jy)
    with d.group(id):
        with d.group(id + "-strands"):
            k = 0
            for (i, j), p in nodes.items():
                for di, dj in ((1, 0), (0, 1)):
                    q = nodes.get((i + di, j + dj))
                    if q and rnd.random() > 0.12:
                        chain(d, p, q, amp=wavy, waves=1.5, seed=seed * 1000 + k, color=color, sw=sw,
                              id=f"strand-{k}")
                        k += 1
        if node_r:
            with d.group(id + "-crosslinks"):
                for (i, j), p in nodes.items():
                    if 0 < i < cols - 1 and 0 < j < rows - 1:
                        d.circle(*p, node_r, fill=node_fill, stroke="none", id="xl")


# ---- particles, cells ---------------------------------------------------------------------
def sphere(d, cx, cy, r, fill=P["blue_l"], stroke=P["blue"], sw=0.75, shine=True, id="sphere"):
    """Shaded-looking sphere (flat fill + highlight), centre / radius in mm."""
    with d.group(id):
        d.circle(cx, cy, r, fill=fill, stroke=stroke, sw=sw)
        if shine and r > 1.2:
            d.ellipse(cx - r * 0.35, cy - r * 0.38, r * 0.22, r * 0.14, fill="#FFFFFF", stroke="none", opacity=0.8)


def microsphere(d, cx, cy, r, shell=0.14, fill=P["blue_l"], shell_color=P["blue"], expanded=False,
                id="microsphere"):
    """Core–shell (e.g. expandable) microsphere. `shell` = shell thickness / radius; expanded -> thinner shell."""
    t = r * (shell * (0.35 if expanded else 1))
    with d.group(id):
        d.circle(cx, cy, r - t / 2, fill=fill, stroke=shell_color, sw=max(0.5, t * PT))


def cells(d, x, y, w, h, n=12, r_range=(1.5, 3.0), seed=0, fill="#FFFFFF", stroke=P["line"], sw=0.6,
          gap=0.4, id="cells"):
    """Non-overlapping round pores (foam cells) inside a box; returns their (cx, cy, r)."""
    rnd = random.Random(seed)
    placed = []
    tries = 0
    while len(placed) < n and tries < n * 400:
        tries += 1
        r = rnd.uniform(*r_range)
        cx, cy = rnd.uniform(x + r, x + w - r), rnd.uniform(y + r, y + h - r)
        if all(math.dist((cx, cy), (px, py)) > r + pr + gap for px, py, pr in placed):
            placed.append((cx, cy, r))
    with d.group(id):
        for i, (cx, cy, r) in enumerate(placed):
            d.circle(cx, cy, r, fill=fill, stroke=stroke, sw=sw, id=f"cell-{i}")
    return placed


def atom(d, x, y, symbol, r=1.6, fill="#FFFFFF", stroke=P["line"], size=None, color=P["text"], id=None):
    """Ball with an element letter. Colours are the caller's choice."""
    with d.group(id or f"atom-{symbol}"):
        d.circle(x, y, r, fill=fill, stroke=stroke, sw=0.6)
        d.text(x, y, symbol, size=size or max(5, r * PT * 0.95), anchor="middle", color=color)


def bond(d, p1, p2, kind="single", color=P["line"], sw=0.75, trim=0.0, id="bond"):
    """kind: single | double | dashed (e.g. H-bond) | dative (arrow p1 -> p2, donor to acceptor).
    `trim` shortens both ends (mm) so the bond stops at atom balls."""
    L = math.dist(p1, p2)
    ux, uy = (p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L
    a = (p1[0] + ux * trim, p1[1] + uy * trim)
    b = (p2[0] - ux * trim, p2[1] - uy * trim)
    if kind == "dative":
        d.arrow(a, b, color=color, sw=sw, head=max(1.2, sw * 1.6), id=id)
    elif kind == "double":
        o = 0.45
        with d.group(id):
            d.line((a[0] - uy * o, a[1] + ux * o), (b[0] - uy * o, b[1] + ux * o), stroke=color, sw=sw)
            d.line((a[0] + uy * o, a[1] - ux * o), (b[0] + uy * o, b[1] - ux * o), stroke=color, sw=sw)
    else:
        d.line(a, b, stroke=color, sw=sw, dash="1.5 1.2" if kind == "dashed" else None, id=id)


# ---- annotations ---------------------------------------------------------------------------
def heat(d, x, y, n=3, h=6.0, gap=2.2, color=P["red"], sw=0.9, id="heat"):
    """Rising wavy lines centred on x with their bottoms at y (the usual 'heating' sign)."""
    with d.group(id):
        for i in range(n):
            bx = x + (i - (n - 1) / 2) * gap
            pts = [(bx + 0.55 * math.sin(k / 8 * 2 * math.pi), y - h * k / 16) for k in range(17)]
            d.path(smooth(pts), stroke=color, sw=sw, id=f"heat-{i}")


def mark(d, x, y, ok=True, size=3.0, color=None, sw=1.2, id=None):
    """✓ (ok) or × (fail) drawn as strokes, centred at (x, y)."""
    s = size / 2
    if ok:
        d.polyline([(x - s, y), (x - s * 0.25, y + s * 0.7), (x + s, y - s * 0.8)], stroke=color or P["blue"],
                   sw=sw, id=id or "mark-ok")
    else:
        with d.group(id or "mark-fail"):
            d.line((x - s * 0.8, y - s * 0.8), (x + s * 0.8, y + s * 0.8), stroke=color or P["red"], sw=sw)
            d.line((x - s * 0.8, y + s * 0.8), (x + s * 0.8, y - s * 0.8), stroke=color or P["red"], sw=sw)


def label_box(d, x, y, text, size=7, pad=1.2, fill="#FFFFFF", stroke=P["line"], anchor="middle", r=0.8,
              weight=None, color=P["text"], id="label"):
    """Text in a rounded box, centred (anchor=middle) on (x, y)."""
    from .svg import text_width
    w = text_width(text, size, bold=weight == "bold") / PT + 2 * pad
    h = size * 1.2 / PT + 2 * pad * 0.6
    x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
    with d.group(id):
        d.rect(x0, y - h / 2, w, h, fill=fill, stroke=stroke, sw=0.6, r=r)
        d.text(x0 + w / 2, y, text, size=size, anchor="middle", weight=weight, color=color)
    return w, h


def placeholder(d, x, y, w, h, label="ChemDraw structure", size=6, id="placeholder"):
    """Dashed box where a structure from ChemDraw / RDKit goes. Never draw chemistry freehand."""
    with d.group(id):
        d.rect(x, y, w, h, fill="none", stroke=P["grey"], sw=0.6, dash="2 1.5", r=0.6)
        d.text(x + w / 2, y + h / 2, label, size=size, anchor="middle", color=P["grey"])
