"""Hand-built schematic SVG, standard library only: editable in Illustrator and convertible to PowerPoint shapes.

    from figkit import svg
    d = svg.Canvas("nature", "double", height_mm=70)     # positions in mm, sizes (font, line) in pt
    with d.group("substrate"):
        d.rect(10, 50, 80, 8, fill=svg.P["fill"])
    d.text(50, 62, "Si–OH", size=7)
    d.arrow((20, 20), (60, 20))
    d.save("fig3")          # fig3.svg + fig3.png (600 dpi preview) + fig3.lint.json

Rules baked in: every part in its own <g id>, real <text>, coordinates rounded to 0.1 pt, no transforms; filters /
<use> / clipPath / masks only when effects=True (then the SVG is a "textured" version, inserted into PPT as a picture).
"""
import json
import math
import os
import re
from contextlib import contextmanager
from xml.sax.saxutils import escape

from . import fonts, presets

PT = 72 / 25.4          # pt per mm

# neutral flat palette (lines, fills); override freely
P = {
    "line": "#3E4A56", "fill": "#EEF1F4", "fill2": "#CDD3D9",
    "blue": "#3F6E9A", "blue_l": "#E1EAF3", "red": "#B4584A", "red_l": "#F3E2DE",
    "green": "#4E8A5B", "green_l": "#E2EFE4", "amber": "#C98A2B", "amber_l": "#F6EBD6",
    "text": "#1F2328", "grey": "#8A949E",
}
FONT = "Arial, 'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', sans-serif"
FONT_CJK = "'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', Arial, sans-serif"   # text containing Chinese
_CJK = re.compile(r"[⺀-鿿豈-﫿＀-￯]")


def _n(v):
    """Round to 0.1 and drop a trailing .0."""
    s = f"{round(v, 1):.1f}"
    return s[:-2] if s.endswith(".0") else ("0" if s == "-0" else s)


def _attrs(d):
    out = []
    for k, v in d.items():
        if v is None or v is False:
            continue
        k = k.rstrip("_").replace("_", "-")
        out.append(f'{k}="{escape(str(v), {chr(34): "&quot;"})}"')
    return " ".join(out)


def _slug(s):
    s = re.sub(r"[^\w\-]+", "-", str(s), flags=re.UNICODE).strip("-")
    return s or "g"


class Canvas:
    """Hand-built figure at print size: positions / sizes in mm (origin top-left), fonts and lines in pt.
    effects=True allows gradients / filters (then PPT takes it as one picture)."""

    def __init__(self, journal=presets.DEFAULT, width="single", height_mm=None, width_mm=None,
                 effects=False, background=None):
        self.w = float(width_mm or presets.width_mm(journal, width))
        self.h = float(height_mm or round(self.w * 0.6, 1))
        self.effects = effects
        self.defs = []
        self.body = []
        self._ids = set()
        self._stack = []
        self.items = []          # (kind, bbox_mm, label) for lint
        self.raster = False      # an embedded bitmap (Blender render, micrograph)
        self.complex = False     # placed SVG with clipPath/<use>/... (inserted into PPT as a picture)
        self._placed = 0
        self._flat = {}          # body index -> same text as absolutely placed runs (for cairosvg / PDF)
        if background:
            self.rect(0, 0, self.w, self.h, fill=background, stroke="none", id="background")

    # ---- structure --------------------------------------------------------
    def _uid(self, name):
        base = _slug(name)
        i, u = 1, base
        while u in self._ids:
            i += 1
            u = f"{base}-{i}"
        self._ids.add(u)
        return u

    @contextmanager
    def group(self, name, **attrs):
        """with d.group('name'): ... -> one <g id> per part (ids made unique)."""
        gid = self._uid(name)
        self.body.append("  " * len(self._stack) + f'<g id="{gid}"' + (" " + _attrs(attrs) if attrs else "") + ">")
        self._stack.append(gid)
        try:
            yield gid
        finally:
            self._stack.pop()
            self.body.append("  " * len(self._stack) + "</g>")

    def _emit(self, tag, attrs, bbox=None, kind="shape", content=None, label=None):
        if "id" in attrs and attrs["id"]:
            attrs["id"] = self._uid(attrs["id"])
        pad = "  " * len(self._stack)
        a = _attrs(attrs)
        self.body.append(f"{pad}<{tag} {a}>{content}</{tag}>" if content is not None else f"{pad}<{tag} {a}/>")
        if bbox:
            self.items.append((kind, bbox, label or attrs.get("id") or tag, "/".join(self._stack)))

    @staticmethod
    def _style(fill, stroke, sw, dash=None, opacity=None, cap=None, join=None):
        return {"fill": fill, "stroke": stroke, "stroke_width": _n(sw) if stroke not in (None, "none") else None,
                "stroke_dasharray": dash, "opacity": opacity, "stroke_linecap": cap, "stroke_linejoin": join}

    # ---- primitives (mm in, pt out) ----------------------------------------
    def rect(self, x, y, w, h, fill=P["fill"], stroke=P["line"], sw=0.75, r=0, dash=None, opacity=None, id=None):
        """Rectangle, top-left (x, y), size w x h in mm; r = corner radius mm; sw = line pt."""
        a = {"id": id, "x": _n(x * PT), "y": _n(y * PT), "width": _n(w * PT), "height": _n(h * PT),
             "rx": _n(r * PT) if r else None}
        a.update(self._style(fill, stroke, sw, dash, opacity))
        self._emit("rect", a, (x, y, x + w, y + h))

    def circle(self, cx, cy, r, fill=P["fill"], stroke=P["line"], sw=0.75, dash=None, opacity=None, id=None):
        """Circle, centre and radius in mm."""
        a = {"id": id, "cx": _n(cx * PT), "cy": _n(cy * PT), "r": _n(r * PT)}
        a.update(self._style(fill, stroke, sw, dash, opacity))
        self._emit("circle", a, (cx - r, cy - r, cx + r, cy + r))

    def ellipse(self, cx, cy, rx, ry, fill=P["fill"], stroke=P["line"], sw=0.75, opacity=None, id=None):
        """Ellipse, centre and radii in mm."""
        a = {"id": id, "cx": _n(cx * PT), "cy": _n(cy * PT), "rx": _n(rx * PT), "ry": _n(ry * PT)}
        a.update(self._style(fill, stroke, sw, None, opacity))
        self._emit("ellipse", a, (cx - rx, cy - ry, cx + rx, cy + ry))

    def line(self, p1, p2, stroke=P["line"], sw=0.75, dash=None, cap="round", id=None):
        """Straight line p1 -> p2 (mm tuples); dash e.g. '2 1.5' (pt)."""
        a = {"id": id, "x1": _n(p1[0] * PT), "y1": _n(p1[1] * PT), "x2": _n(p2[0] * PT), "y2": _n(p2[1] * PT)}
        a.update(self._style(None, stroke, sw, dash, None, cap))
        self._emit("line", a, (min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])))

    def polyline(self, pts, stroke=P["line"], sw=0.75, fill="none", closed=False, dash=None, join="round", id=None):
        """Open (or closed=True) line through [(x, y), ...] mm."""
        a = {"id": id, "points": " ".join(f"{_n(x * PT)},{_n(y * PT)}" for x, y in pts)}
        a.update(self._style(fill, stroke, sw, dash, None, "round", join))
        self._emit("polygon" if closed else "polyline", a, _bbox(pts))

    def polygon(self, pts, fill=P["fill"], stroke=P["line"], sw=0.75, id=None):
        """Closed filled polygon through [(x, y), ...] mm."""
        self.polyline(pts, stroke=stroke, sw=sw, fill=fill, closed=True, id=id)

    def path(self, cmds, fill="none", stroke=P["line"], sw=0.75, dash=None, opacity=None, id=None):
        """`cmds`: list like [("M", x, y), ("C", x1, y1, x2, y2, x, y), ("A", rx, ry, rot, large, sweep, x, y), ("Z",)]
        with coordinates in mm (arc flags/rotation unchanged)."""
        parts, pts = [], []
        for c in cmds:
            op, *v = c
            if op.upper() == "A":
                rx, ry, rot, large, sweep, x, y = v
                parts.append(f"A{_n(rx * PT)} {_n(ry * PT)} {_n(rot)} {int(large)} {int(sweep)} {_n(x * PT)} {_n(y * PT)}")
                pts.append((x, y))
            else:
                parts.append(op + " ".join(_n(t * PT) for t in v))
                pts += list(zip(v[0::2], v[1::2]))
        a = {"id": id, "d": " ".join(parts)}
        a.update(self._style(fill, stroke, sw, dash, opacity, "round", "round"))
        self._emit("path", a, _bbox(pts) if pts else None)

    def text(self, x, y, s, size=7, color=P["text"], anchor="start", weight=None, italic=False,
             baseline="middle", id=None, kind="text"):
        """Real <text>. `baseline` middle/top/bottom/alphabetic refers to the given y.
        Sub/superscripts: write Unicode (H₂O, Ca²⁺, SO₄²⁻); they become real smaller, shifted <tspan>s
        (Arial has no glyphs for most of them)."""
        s = re.sub(r"\s+", " ", str(s)).strip()       # SVG collapses whitespace; measure what is drawn
        content, runs = _rich(s, size)
        w = sum(text_width(t, sz, bold=weight == "bold") for t, sz, _ in runs) / PT
        h = size * 1.15 / PT
        dy = {"middle": 0.35, "top": 0.8, "bottom": -0.1, "alphabetic": 0.0}[baseline] * size / PT
        x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
        y0 = y + dy - size * 0.8 / PT
        a = {"id": id, "x": _n(x * PT), "y": _n((y + dy) * PT), "font_family": FONT_CJK if _CJK.search(s) else FONT,
             "font_size": f"{round(size, 2):g}",
             "font_weight": weight, "font_style": "italic" if italic else None,
             "text_anchor": anchor if anchor != "start" else None, "fill": color}
        self._emit("text", a, (x0, y0, x0 + w, y0 + h), kind=kind, content=content, label=s)
        if len(runs) > 1:                     # cairosvg ignores baseline-shift: PDF gets explicit positions
            pad = "  " * len(self._stack)
            flat, cx, base = [], x0 * PT, (y + dy) * PT
            for t, sz, m in runs:
                yy = base + {0: 0, 1: size * 0.22, 2: -size * 0.36}[m]
                b = dict(a, id=None, x=_n(cx), y=_n(yy), font_size=f"{sz:g}", text_anchor=None)
                flat.append(f"{pad}<text {_attrs(b)}>{escape(t)}</text>")
                cx += text_width(t, sz, bold=weight == "bold")
            self._flat[len(self.body) - 1] = "\n".join(flat)

    def arrow(self, p1, p2, color=P["line"], sw=1.0, head=None, double=False, dash=None, id="arrow"):
        """Straight arrow; head drawn as a filled triangle (no <marker>, so PPT converts it)."""
        head = head or max(1.6, sw * 1.9)       # head length in mm
        with self.group(id):
            ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
            s = (p1[0] + math.cos(ang) * head * 0.8, p1[1] + math.sin(ang) * head * 0.8) if double else p1
            e = (p2[0] - math.cos(ang) * head * 0.8, p2[1] - math.sin(ang) * head * 0.8)
            self.line(s, e, stroke=color, sw=sw, dash=dash, cap="butt")
            self._head(p2, ang, head, color)
            if double:
                self._head(p1, ang + math.pi, head, color)

    def curved_arrow(self, p1, p2, bend=0.3, color=P["line"], sw=1.0, head=None, dash=None, id="arrow"):
        """Quadratic-looking arc from p1 to p2; bend > 0 bulges to the left of the travel direction."""
        head = head or max(1.6, sw * 1.9)
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        c = (mx + dy * bend, my - dx * bend)
        ang = math.atan2(p2[1] - c[1], p2[0] - c[0])
        e = (p2[0] - math.cos(ang) * head * 0.8, p2[1] - math.sin(ang) * head * 0.8)
        c1 = (p1[0] + (c[0] - p1[0]) * 2 / 3, p1[1] + (c[1] - p1[1]) * 2 / 3)
        c2 = (e[0] + (c[0] - e[0]) * 2 / 3, e[1] + (c[1] - e[1]) * 2 / 3)
        with self.group(id):
            self.path([("M", *p1), ("C", *c1, *c2, *e)], stroke=color, sw=sw, dash=dash)
            self._head(p2, ang, head, color)

    def _head(self, tip, ang, L, color):
        wdt = L * 0.42
        bx, by = tip[0] - math.cos(ang) * L, tip[1] - math.sin(ang) * L
        nx, ny = -math.sin(ang) * wdt, math.cos(ang) * wdt
        self.polygon([tip, (bx + nx, by + ny), (bx - nx, by - ny)], fill=color, stroke="none")

    def panel_label(self, x, y, s, size=8):
        """Bold panel letter, top-left at (x, y) mm."""
        self.text(x, y, s, size=size, weight="bold", baseline="top", id=f"label-{s}")

    # ---- composition ---------------------------------------------------------
    def structure(self, src, x, y, anchor="center", scale=1.0, name="structure", **kw):
        """Chemical structure (SMILES, .mol, .cdxml) drawn by RDKit in ACS 1996 style, live text. Returns (w, h) mm.
        See figkit.chem for options (bond_mm, line_pt, color, atom_colors, align, halo_atoms, rotate)."""
        from . import chem
        return chem.Structure(src, scale=scale, **kw).draw(self, x, y, anchor=anchor, name=name)

    def place(self, path, x, y, w=None, h=None, name=None):
        """Put another figure in: a PNG/JPEG (Blender render, micrograph) or an SVG (matplotlib panel, structure).
        (x, y) is the top-left corner. Give w or h in mm (aspect kept); with neither, the file's own print size.
        Returns (w, h)."""
        ext = os.path.splitext(path)[1].lower()
        name = name or os.path.splitext(os.path.basename(path))[0]
        if ext == ".svg":
            src = open(path, encoding="utf-8").read()
            nw, nh, vb = _svg_size(src)
        else:
            nw, nh = _raster_size(path)
        if w is None and h is None:
            w, h = nw, nh
        elif h is None:
            h = w * nh / nw
        elif w is None:
            w = h * nw / nh
        pad = "  " * (len(self._stack) + 1)
        with self.group(name):
            box = f'x="{_n(x * PT)}" y="{_n(y * PT)}" width="{_n(w * PT)}" height="{_n(h * PT)}"'
            if ext == ".svg":
                self._placed += 1
                inner = _svg_inner(src, f"p{self._placed}")
                if re.search(r"<(clipPath|use|filter|mask|pattern|linearGradient|radialGradient|image)\b", inner):
                    self.complex = True
                if "<image" in inner:
                    self.raster = True
                self.body.append(f'{pad}<svg {box} viewBox="{vb}" preserveAspectRatio="xMidYMid meet">{inner}</svg>')
            else:
                import base64
                mime = "image/png" if ext == ".png" else "image/jpeg"
                data = base64.b64encode(open(path, "rb").read()).decode()
                self.raster = True
                self.body.append(f'{pad}<image {box} preserveAspectRatio="none" href="data:{mime};base64,{data}"/>')
            self.items.append(("image", (x, y, x + w, y + h), name, "/".join(self._stack)))
        return w, h

    # ---- effects (textured version only) -----------------------------------
    def linear_gradient(self, gid, stops, vertical=True):
        """stops: [(offset 0..1, color[, opacity])]. Returns 'url(#id)'. Needs effects=True."""
        if not self.effects:
            raise ValueError("gradients need Canvas(effects=True): that version is inserted into PPT as a picture")
        x2, y2 = ("0", "1") if vertical else ("1", "0")
        st = "".join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{s[0]}"' if s else "") + "/>"
                     for o, c, *s in stops)
        self.defs.append(f'<linearGradient id="{gid}" x1="0" y1="0" x2="{x2}" y2="{y2}">{st}</linearGradient>')
        return f"url(#{gid})"

    # ---- output -------------------------------------------------------------
    def to_string(self, title=None, flat=False):
        w, h = self.w * PT, self.h * PT
        xl = ' xmlns:xlink="http://www.w3.org/1999/xlink"' if any("xlink:" in b for b in self.body) else ""
        head = (f'<svg xmlns="http://www.w3.org/2000/svg"{xl} width="{_n(w)}pt" height="{_n(h)}pt" '
                f'viewBox="0 0 {_n(w)} {_n(h)}">')
        out = ['<?xml version="1.0" encoding="UTF-8"?>', head]
        if title:
            out.append(f"<title>{escape(title)}</title>")
        if self.defs:
            out.append("<defs>" + "".join(self.defs) + "</defs>")
        out += [self._flat.get(i, b) for i, b in enumerate(self.body)] if flat else self.body
        out.append("</svg>")
        return "\n".join(out) + "\n"

    def lint(self):
        """Layout problems a picture hides from a language model: things off the canvas, labels colliding."""
        issues = []
        eps = 0.2
        off = {}                                       # one message per group: a structure is 30 paths
        for kind, (x0, y0, x1, y1), label, where in self.items:
            if x0 < -eps or y0 < -eps or x1 > self.w + eps or y1 > self.h + eps:
                key = where if where and kind != "text" else (kind, label, where)
                b = off.get(key, (kind, label, where, [x0, y0, x1, y1], 0))
                bb = b[3]
                off[key] = (b[0], b[1], b[2], [min(bb[0], x0), min(bb[1], y0), max(bb[2], x1), max(bb[3], y1)], b[4] + 1)
        for kind, label, where, (x0, y0, x1, y1), n in off.values():
            what = f"group '{where}' ({n} items)" if n > 1 else f"{kind} '{label}' ({where or 'top'})"
            issues.append(f"{what} extends off the canvas [{x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}] mm "
                          f"vs {self.w}x{self.h}")
        texts = [it for it in self.items if it[0] in ("text", "chemtext")]
        for i in range(len(texts)):
            for j in range(i + 1, len(texts)):
                if texts[i][0] == texts[j][0] == "chemtext" and texts[i][3] == texts[j][3]:
                    continue                          # labels inside one structure: RDKit placed them
                a, b = texts[i][1], texts[j][1]
                ox = min(a[2], b[2]) - max(a[0], b[0])
                oy = min(a[3], b[3]) - max(a[1], b[1])
                if ox > 0.3 and oy > 0.3:
                    issues.append(f"text '{texts[i][2]}' overlaps text '{texts[j][2]}' "
                                  f"[{max(a[0], b[0]):.1f},{max(a[1], b[1]):.1f}] mm")
        return issues[:12] + ([f"... {len(issues) - 12} more"] if len(issues) > 12 else [])

    def save(self, name, outdir=".", png_dpi=600, title=None, pdf=True):
        """name.svg (edit this) + name.png (600 dpi) + name.pdf (vector, fonts embedded; needs cairosvg) + lint."""
        os.makedirs(outdir, exist_ok=True)
        p = os.path.join(outdir, name + ".svg")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(self.to_string(title))
        out = [p]
        png = render_png(p, os.path.join(outdir, name + ".png"), dpi=png_dpi)
        if png:
            out.append(png)
        if pdf:
            q = render_pdf(self.to_string(title, flat=True), os.path.join(outdir, name + ".pdf"))
            if q:
                out.append(q)
        issues = self.lint()
        with open(os.path.join(outdir, name + ".lint.json"), "w", encoding="utf-8") as f:
            json.dump({"size_mm": [self.w, self.h], "effects": self.effects, "raster": self.raster,
                       "complex": self.complex, "issues": issues}, f, ensure_ascii=False, indent=1)
        return out


_SUB = dict(zip("₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₓ", "0123456789+−=()x"))
_SUP = dict(zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ", "0123456789+−=()n"))


def _rich(s, size):
    """Text content with Unicode sub/superscripts as <tspan>s. Returns (xml, [(run, pt, 0 normal|1 sub|2 sup)])."""
    if not any(c in _SUB or c in _SUP for c in s):
        return escape(s), [(s, size, 0)]
    runs, cur, mode = [], "", 0                       # mode 0 normal, 1 sub, 2 sup
    for c in s:
        m = 1 if c in _SUB else 2 if c in _SUP else 0
        if m != mode and cur:
            runs.append((mode, cur))
            cur = ""
        mode = m
        cur += _SUB.get(c) or _SUP.get(c) or c
    runs.append((mode, cur))
    small = round(max(size * 0.75, min(size, 5.0)), 2)     # never below the 5 pt print minimum
    out = []
    for m, t in runs:       # baseline-shift (not dy): PowerPoint maps it to sub/superscript formatting
        out.append(f'<tspan baseline-shift="{"sub" if m == 1 else "super"}" font-size="{small:g}">{escape(t)}</tspan>'
                   if m else escape(t))
    return "".join(out), [(t, small if m else size, m) for m, t in runs]


_LEN = {"pt": 1, "mm": PT, "cm": 10 * PT, "in": 72, "px": 0.75, "": 0.75}


def _len_mm(v):
    m = re.match(r"\s*([\d.]+)\s*(pt|mm|cm|in|px)?\s*$", v or "")
    return float(m.group(1)) * _LEN[m.group(2) or ""] / PT if m else None


def _svg_size(src):
    """(width_mm, height_mm, viewBox) of an SVG file's root element."""
    root = re.search(r"<svg\b[^>]*>", src, re.S).group(0)

    def attr(a):
        m = re.search(rf'\s{a}\s*=\s*["\']([^"\']*)', root)
        return m.group(1) if m else None
    vb = attr("viewBox")
    w, h = _len_mm(attr("width")), _len_mm(attr("height"))
    if vb:
        vw, vh = (float(t) for t in re.split(r"[\s,]+", vb.strip())[2:4])
        if not w or not h:
            w, h = vw * 0.75 / PT, vh * 0.75 / PT
    else:
        vb = f"0 0 {_n(w * PT)} {_n(h * PT)}"
    return w, h, vb


def _svg_inner(src, prefix):
    """Children of the root <svg>, with ids prefixed so several placed files cannot collide."""
    body = re.sub(r"^.*?<svg\b[^>]*>", "", src, count=1, flags=re.S)
    body = body[:body.rfind("</svg>")]
    body = re.sub(r"<metadata\b.*?</metadata>", "", body, flags=re.S)
    body = re.sub(r"<title\b.*?</title>", "", body, count=1, flags=re.S)
    body = re.sub(r'\bid=(["\'])', rf"id=\1{prefix}-", body)
    body = body.replace("url(#", f"url(#{prefix}-")
    body = re.sub(r'(href=["\'])#', rf"\1#{prefix}-", body)
    return body.strip()


def _raster_size(path):
    """Print size in mm: <name>.build.json next to it (figkit / Blender renders), else the file's dpi, else 300 dpi."""
    bj = os.path.splitext(path)[0] + ".build.json"
    if os.path.exists(bj):
        sz = json.load(open(bj, encoding="utf-8")).get("size_mm")
        if sz:
            return float(sz[0]), float(sz[1])
    from PIL import Image
    with Image.open(path) as im:
        dpi = (im.info.get("dpi") or (300, 300))[0] or 300
        return im.width / dpi * 25.4, im.height / dpi * 25.4


def _bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


# ---- text metrics & rendering ------------------------------------------------
_FONT_CACHE = {}


def _font_file(cjk, bold):
    names = (["msyhbd.ttc", "msyh.ttc"] if bold else ["msyh.ttc"]) if cjk else (["arialbd.ttf"] if bold else ["arial.ttf"])
    for d in fonts.WINDOWS_FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return p
    return None


def text_width(s, size_pt, bold=False):
    """Width in pt using the real Arial / YaHei metrics when available, else an estimate."""
    try:
        from PIL import ImageFont
    except ImportError:
        ImageFont = None
    total = 0.0
    for ch in s:
        cjk = ord(ch) > 0x2E80
        key = (cjk, bold)
        if key not in _FONT_CACHE:
            f = _font_file(cjk, bold)
            _FONT_CACHE[key] = ImageFont.truetype(f, 100) if (f and ImageFont) else None
        font = _FONT_CACHE[key]
        if font is not None:
            total += font.getlength(ch) / 100 * size_pt
        else:
            total += size_pt * (1.0 if cjk else 0.55)
    return total


def render_png(svg_path, png_path, dpi=600):
    """Rasterize with resvg using the Windows fonts. Returns the path, or None if resvg is missing."""
    try:
        import resvg_py
    except ImportError:
        return None
    files = [f for f in (_font_file(False, False), _font_file(False, True), _font_file(True, False),
                         _font_file(True, True)) if f]
    data = resvg_py.svg_to_bytes(svg_path=svg_path, dpi=float(dpi), background="#ffffff",
                                 font_files=files or None, sans_serif_family="Arial")
    with open(png_path, "wb") as f:
        f.write(bytes(data))
    return png_path


def render_pdf(svg, pdf_path):
    """Vector PDF with the Windows fonts embedded (cairosvg + fontconfig). `svg`: file path or SVG text.
    Returns the path, or None if cairosvg / libcairo is unavailable."""
    if not os.environ.get("FONTCONFIG_FILE"):
        conf = _fontconfig()
        if conf:
            os.environ["FONTCONFIG_FILE"] = conf
    try:
        import cairosvg
    except Exception:          # cairosvg missing, or no libcairo (Windows dev box)
        return None
    if svg.lstrip().startswith("<"):
        cairosvg.svg2pdf(bytestring=svg.encode("utf-8"), write_to=pdf_path)
    else:
        cairosvg.svg2pdf(url=svg, write_to=pdf_path)
    return pdf_path


def _fontconfig():
    """A fonts.conf that adds the Windows font folder to the system fontconfig (WSL)."""
    dirs = [d for d in fonts.WINDOWS_FONT_DIRS if os.path.isdir(d)]
    if not dirs or not os.path.exists("/etc/fonts/fonts.conf"):
        return None
    p = os.path.join(os.path.expanduser("~/.cache/figkit"), "fonts.conf")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    xml = ('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
           '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
           + "".join(f"<dir>{d}</dir>" for d in dirs)
           + f"<cachedir>{os.path.dirname(p)}/fc-cache</cachedir></fontconfig>\n")
    if not os.path.exists(p) or open(p).read() != xml:
        with open(p, "w") as f:
            f.write(xml)
    return p
