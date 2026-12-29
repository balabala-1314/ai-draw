"""Advisory review of a matplotlib figure: what a reader (or a colour-blind reader) would trip over.

Not errors: the caller decides. Each line is short (it goes into an LLM's context).
- palette_issues: series told apart only by colour that look alike with colour-vision deficiency (Machado 2009,
  full severity, linear RGB; distance = CIE76 in Lab), and rainbow colormaps.
- text_hints: numeric axis without a label or unit, several series with no legend, panels without letters.
"""
import re

# Machado, Oliveira & Fernandes 2009, severity 1.0 (applied to linear RGB)
CVD = {
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritan": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}
DISTINCT = 15.0      # ΔE76 above which two colours are clearly meant to differ
CLASH = 12.0         # ΔE76 below which they read as the same (Okabe–Ito: >= 16 under all three)
RAINBOW = {"jet", "rainbow", "hsv", "gist_rainbow", "nipy_spectral", "gist_ncar", "turbo"}


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lab(lin):
    r, g, b = lin
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = [t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in (x, y, z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def _sim(lin, m):
    return tuple(min(1.0, max(0.0, sum(m[i][j] * lin[j] for j in range(3)))) for i in range(3))


def _de(a, b):
    return sum((p - q) ** 2 for p, q in zip(a, b)) ** 0.5


def clashes(colors):
    """Pairs of colours (hex) distinct for normal vision that merge under a CVD type: [(c1, c2, type), ...]."""
    from matplotlib.colors import to_rgb
    lin = {c: tuple(_lin(v) for v in to_rgb(c)) for c in colors}
    out = []
    cs = list(lin)
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)):
            a, b = lin[cs[i]], lin[cs[j]]
            if _de(_lab(a), _lab(b)) < DISTINCT:
                continue
            bad = [k for k, m in CVD.items() if _de(_lab(_sim(a, m)), _lab(_sim(b, m))) < CLASH]
            if bad:
                out.append((cs[i], cs[j], "/".join(bad)))
    return out


def _hex(rgba):
    """Colour as seen on white paper (alpha blended), as #rrggbb."""
    from matplotlib.colors import to_hex, to_rgba
    r, g, b, a = to_rgba(rgba)
    return to_hex((1 - a + a * r, 1 - a + a * g, 1 - a + a * b))


def _series(ax):
    """(colour, style) of each data series in an axes; style = what besides colour tells them apart."""
    from matplotlib.collections import PathCollection, PolyCollection
    from matplotlib.container import BarContainer
    s = []
    for ln in ax.get_lines():
        if ln.get_visible() and len(ln.get_xdata()) > 1 and ln.get_linestyle() not in ("None", "", " "):
            s.append((_hex(ln.get_color()), ("line", ln.get_linestyle(), str(ln.get_marker()))))
        elif ln.get_visible() and str(ln.get_marker()) not in ("None", "", " ", "_", "|"):
            s.append((_hex(ln.get_markerfacecolor()), ("marker", str(ln.get_marker()))))
    for c in ax.collections:
        if not c.get_visible() or c.get_array() is not None:      # colormapped: judged by its cmap
            continue
        fc = c.get_facecolor()
        if len(fc) == 1:
            kind = "scatter" if isinstance(c, PathCollection) else "fill" if isinstance(c, PolyCollection) else None
            if kind:
                s.append((_hex(fc[0]), (kind, str(getattr(c, "_paths", [None])[:1]))))
    for b in ax.containers:
        if isinstance(b, BarContainer) and len(b.patches):
            p = b.patches[0]
            s.append((_hex(p.get_facecolor()), ("bar", str(p.get_hatch()))))
    return s


def _name(ax, i, n):
    return f"panel {'abcdefghijklmnop'[i]}" if n > 1 else "plot"


def _panels(fig):
    child = {c for a in fig.axes for c in getattr(a, "child_axes", [])}
    return [a for a in fig.axes if a.get_visible() and a not in child and not hasattr(a, "_colorbar")
            and getattr(a, "_colorbar_info", None) is None and a.axison]


def palette_issues(fig):
    out = []
    panels = _panels(fig)
    for i, ax in enumerate(panels):
        ser = _series(ax)
        pairs = set()
        for c1, c2, kind in clashes(sorted({c for c, _ in ser})):
            st1 = {st for c, st in ser if c == c1}
            st2 = {st for c, st in ser if c == c2}
            if st1 & st2:                                          # same line/marker/hatch: colour is the only cue
                pairs.add((c1, c2, kind))
        for c1, c2, kind in sorted(pairs)[:3]:
            out.append(f"{_name(ax, i, len(panels))}: {c1} and {c2} look alike to {kind} readers "
                       f"(change one colour, or add marker / line style / direct labels)")
    maps = {m.get_cmap().name for a in fig.axes for m in list(a.images) + list(a.collections)
            if getattr(m, "get_array", lambda: None)() is not None}
    for name in sorted(maps):
        if name.removesuffix("_r") in RAINBOW:
            out.append(f"colormap '{name}' is a rainbow (false edges, unreadable in colour-blind/greyscale): "
                       f"use viridis / cividis, or a diverging map for signed data")
    return out


_NUM = re.compile(r"^[\s$\\{}()−\-+.,\d^eE×·]*(mathdefault|times|cdot)?[\s$\\{}()−\-+.,\d^eE×·]*$")
_UNIT = re.compile(r"[(\[/%]|a\.u\.|arb|单位|\bunits?\b", re.I)
_LETTER = re.compile(r"^\(?([a-zA-Z])\)?\.?$")


def _numeric(axis):
    labs = [t.get_text() for t in axis.get_ticklabels() if t.get_visible() and t.get_text().strip()]
    return bool(labs) and all(_NUM.match(t) and re.search(r"\d", t) for t in labs)


def text_hints(fig):
    out = []
    fig.canvas.draw()                                              # tick labels exist only after a draw
    panels = _panels(fig)
    letters = [m.group(1) for t in fig.texts + [t for a in fig.axes for t in a.texts]
               if t.get_visible() and (m := _LETTER.match(t.get_text().strip()))]
    for i, ax in enumerate(panels):
        nm = _name(ax, i, len(panels))
        for axis, xy in ((ax.xaxis, "x"), (ax.yaxis, "y")):
            if not axis.get_visible() or not _numeric(axis):
                continue
            lab = axis.label.get_text().strip()
            shared = [o for o in getattr(ax, f"get_shared_{xy}_axes")().get_siblings(ax) if o is not ax]
            if not lab and not any(getattr(o, f"get_{xy}label")().strip() for o in shared):
                out.append(f"{nm}: numeric {xy} axis has no label")
            elif lab and not _UNIT.search(lab):
                out.append(f"{nm}: {xy} label '{lab[:30]}' has no unit (fine if dimensionless)")
        colours = {c for c, _ in _series(ax)}
        texts = [t for t in ax.texts if t.get_visible() and not _LETTER.match(t.get_text().strip())]
        if len(colours) >= 2 and ax.get_legend() is None and not fig.legends and not texts:
            out.append(f"{nm}: {len(colours)} series but no legend or direct labels")
    if len(panels) >= 2:
        if not letters:
            out.append(f"{len(panels)} panels but no panel letters (fk.panel_labels(axes))")
        else:
            low = sorted(c.lower() for c in letters)
            want = [chr(ord("a") + k) for k in range(len(low))]
            if low != want:
                out.append(f"panel letters {''.join(low)}: not consecutive from a")
    return out


def review(fig):
    return palette_issues(fig) + text_hints(fig)
