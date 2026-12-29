"""Set up matplotlib for a print-ready, editable figure and save it deterministically."""
import json
import os
import platform

from . import fonts, presets

MM = 1 / 25.4
OKABE_ITO = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#000000"]


def setup(journal=presets.DEFAULT, pt=None, font="Arial"):
    """Global rcParams for a finished figure: live text, embedded TrueType, print-size lines."""
    import matplotlib
    if os.environ.get("MPLBACKEND") is None:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fonts.register()
    size = pt or presets.JOURNALS[journal]["pt"]
    latin = [font] + [f for f in fonts.LATIN if f != font]
    plt.rcParams.update({
        "svg.fonttype": "none",                # text stays <text> in SVG
        "pdf.fonttype": 42, "ps.fonttype": 42,  # TrueType, never Type 3
        # a list of real family names: matplotlib falls back glyph by glyph (Chinese -> YaHei)
        "font.family": latin + fonts.CJK,
        "font.sans-serif": latin + fonts.CJK,
        "axes.unicode_minus": False,
        "font.size": size, "axes.titlesize": size, "axes.labelsize": size,
        "xtick.labelsize": size, "ytick.labelsize": size, "legend.fontsize": size,
        "axes.linewidth": 0.75, "lines.linewidth": 1.0, "lines.markersize": 4,
        "xtick.major.width": 0.75, "ytick.major.width": 0.75,
        "xtick.minor.width": 0.5, "ytick.minor.width": 0.5,
        "xtick.direction": "in", "ytick.direction": "in",
        "errorbar.capsize": 2, "legend.frameon": False,
        # default only (colour-blind safe Okabe–Ito); any colours the figure sets win
        "axes.prop_cycle": matplotlib.cycler(color=OKABE_ITO),
        "savefig.dpi": 600,
    })
    return plt


def figure(journal=presets.DEFAULT, width="single", height_mm=None, nrows=1, ncols=1, **kw):
    """A figure at final print size. `width`: 'single' / 'double' / ... or mm."""
    import matplotlib.pyplot as plt
    w = presets.width_mm(journal, width)
    h = height_mm or round(w * 0.73, 1)
    kw.setdefault("layout", "constrained")
    return plt.subplots(nrows, ncols, figsize=(w * MM, h * MM), **kw)


def panel_labels(axes, labels="abcdefgh", pt=8, dx=-0.02, dy=1.02):
    """Bold lowercase panel letters at the top-left of each axes."""
    for ax, lab in zip(getattr(axes, "flat", axes), labels):
        ax.text(dx, dy, lab, transform=ax.transAxes, fontsize=pt, fontweight="bold",
                ha="right", va="bottom")


def save(fig, name, outdir=".", formats=("svg", "pdf", "png"), dpi=600):
    """Write name.svg / .pdf / .png with no timestamps (same input -> same bytes).
    Never uses bbox_inches='tight' (it changes the print size)."""
    import matplotlib
    import matplotlib.pyplot as plt
    os.makedirs(outdir, exist_ok=True)
    plt.rcParams["svg.hashsalt"] = name
    meta = {
        "svg": {"Date": None},
        "pdf": {"CreationDate": None, "ModDate": None},
        "png": {},
    }
    out = []
    for ext in formats:
        p = os.path.join(outdir, f"{name}.{ext}")
        fig.savefig(p, metadata=meta.get(ext), dpi=dpi if ext == "png" else None)
        out.append(p)
    w, h = fig.get_size_inches()
    with open(os.path.join(outdir, f"{name}.build.json"), "w", encoding="utf-8") as f:
        json.dump({"name": name, "size_mm": [round(w * 25.4, 1), round(h * 25.4, 1)],
                   "matplotlib": matplotlib.__version__, "python": platform.python_version(),
                   "files": [os.path.basename(p) for p in out], "issues": layout_issues(fig),
                   "review": _review(fig)},
                  f, ensure_ascii=False, indent=1)
    return out


def _review(fig):
    """Advisory (colour-blind clashes, rainbow maps, missing labels/units/legend/panel letters); never fails a save."""
    try:
        from .review import review
        return review(fig)
    except Exception as e:                              # a review bug must not cost the figure
        return [f"review skipped ({type(e).__name__}: {e})"[:120]]


def layout_issues(fig):
    """Text that leaves the figure or collides with other text (tick labels, axis labels, legend, annotations,
    panel letters) - what a small preview hides. Boxes in mm from the top-left, like svg.Canvas.lint."""
    from matplotlib.text import Text
    fig.canvas.draw()                                   # final layout (constrained) and tick positions
    r = fig.canvas.get_renderer()
    px_mm = 25.4 / fig.dpi
    H = fig.bbox.height
    skip, drawn = set(), set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            ticks = axis.get_major_ticks() + axis.get_minor_ticks()
            skip.update(t for k in ticks for t in (k.label1, k.label2))
            if ax.axison and axis.get_visible():
                drawn.update(t for k in axis._update_ticks() for t in (k.label1, k.label2) if k.get_visible())
            else:
                skip.update((axis.label, axis.offsetText))
    items = []
    for t in fig.findobj(Text):
        if (t in skip and t not in drawn) or not t.get_visible() or not t.get_text().strip():
            continue
        if t.axes is not None:                         # a hidden axes / legend hides its texts
            leg = t.axes.get_legend()
            if not t.axes.get_visible() or (leg is not None and not leg.get_visible() and t in leg.get_texts()):
                continue
        bb = t.get_window_extent(r)
        if bb.width <= 0 or bb.height <= 0:
            continue
        box = (bb.x0 * px_mm, (H - bb.y1) * px_mm, bb.x1 * px_mm, (H - bb.y0) * px_mm)
        items.append((" ".join(t.get_text().split())[:40], box))
    W, Hm = fig.bbox.width * px_mm, H * px_mm
    issues, eps = [], 0.2
    for s, (x0, y0, x1, y1) in items:
        if x0 < -eps or y0 < -eps or x1 > W + eps or y1 > Hm + eps:
            issues.append(f"text '{s}' extends off the figure [{x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}] mm "
                          f"vs {W:.1f}x{Hm:.1f}")
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i][1], items[j][1]
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            if ox > 0.3 and oy > 0.3:
                issues.append(f"text '{items[i][0]}' overlaps text '{items[j][0]}' "
                              f"[{max(a[0], b[0]):.1f},{max(a[1], b[1]):.1f}] mm")
    return issues[:12] + ([f"... {len(issues) - 12} more"] if len(issues) > 12 else [])
