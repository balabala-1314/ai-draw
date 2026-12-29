"""Flowcharts / process diagrams as draw.io files: the user keeps editing them in draw.io; figcall exports SVG/PDF/PNG.

    from figkit import drawio
    g = drawio.Diagram()                                   # positions/sizes in mm, fonts in pt (Arial)
    a = g.box("prep", "Sample prep", 0, 0, 30, 10)
    b = g.box("coat", "Dip coating\\n(5 min)", 45, 0, 30, 10, fill="#E1EAF3")
    g.edge(a, b, "dry")
    g.save("workflow")                                     # workflow.drawio; `figcall render` exports + checks it

A hand-written or user-supplied <name>.drawio in the figure folder is exported too (no script needed).
"""
import os
import shutil
import subprocess
from xml.sax.saxutils import quoteattr

PX = 96 / 25.4            # draw.io units are CSS px (1/96 in)
EXE_CANDIDATES = ["/mnt/d/03_Software/drawio/draw.io.exe", "D:/03_Software/drawio/draw.io.exe"]
BASE = "fontFamily=Arial;fontColor=#1F2328;strokeColor=#3E4A56;html=0;whiteSpace=wrap;"   # html=0: plain <text>, no foreignObject


def _pt(v):
    """Line width in draw.io units (px) for a width in pt."""
    return round(v * 96 / 72, 2)


def _fpx(v):
    """Font size in whole px (draw.io's plain-SVG text rounds to integers): 6 pt -> 8 px, 7 pt -> 9 px (6.75 pt)."""
    return max(1, round(v * 96 / 72))


class Diagram:
    def __init__(self, font_pt=7, line_pt=0.75):
        self.font, self.line = font_pt, line_pt
        self.cells = []
        self._n = 0

    def _id(self, name):
        self._n += 1
        return f"{name or 'c'}-{self._n}"

    def box(self, name, label, x, y, w, h, fill="#EEF1F4", rounded=True, bold=False, size=None, style=""):
        """Labelled box, top-left (x, y), size w x h in mm; '\n' in label = line break. Returns its id."""
        cid = self._id(name)
        st = (BASE + f"rounded={int(rounded)};fillColor={fill};fontSize={_fpx(size or self.font)};"
              f"strokeWidth={_pt(self.line)};" + ("fontStyle=1;" if bold else "") + style)
        self.cells.append(f'<mxCell id="{cid}" value={quoteattr(_html(label))} style="{st}" vertex="1" parent="1">'
                          f'<mxGeometry x="{x * PX:.1f}" y="{y * PX:.1f}" width="{w * PX:.1f}" height="{h * PX:.1f}" '
                          f'as="geometry"/></mxCell>')
        return cid

    def text(self, name, label, x, y, w, h, size=None, align="center", style=""):
        """Free text (no border) in a w x h mm box. Returns its id."""
        return self.box(name, label, x, y, w, h, fill="none",
                        style=f"strokeColor=none;align={align};" + style, size=size)

    def edge(self, src, dst, label="", dashed=False, orthogonal=True, style=""):
        """Arrow between two ids returned by box / text."""
        cid = self._id("edge")
        st = (BASE + f"endArrow=block;endFill=1;endSize=4;strokeWidth={_pt(self.line)};fontSize={_fpx(self.font)};"
              + ("edgeStyle=orthogonalEdgeStyle;" if orthogonal else "") + ("dashed=1;" if dashed else "")
              + "labelBackgroundColor=#FFFFFF;" + style)
        self.cells.append(f'<mxCell id="{cid}" value={quoteattr(_html(label))} style="{st}" edge="1" parent="1" '
                          f'source="{src}" target="{dst}"><mxGeometry relative="1" as="geometry"/></mxCell>')
        return cid

    def to_string(self):
        body = "".join(self.cells)
        return ('<mxfile host="figkit"><diagram name="Page-1" id="p1"><mxGraphModel grid="0" page="0">'
                f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}</root></mxGraphModel></diagram></mxfile>\n')

    def save(self, name, outdir="."):
        """Write <name>.drawio; `figcall render` exports SVG / PDF / PNG."""
        p = os.path.join(outdir, name + ".drawio")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(self.to_string())
        return p


def _html(s):
    return s              # plain label (html=0); quoteattr keeps line breaks as &#10;


# ---- export (draw.io desktop CLI) -------------------------------------------------------------------
def exe():
    """Path of draw.io desktop, or None."""
    for c in [os.environ.get("FIGKIT_DRAWIO")] + EXE_CANDIDATES + [shutil.which("draw.io"), shutil.which("drawio")]:
        if c and os.path.exists(c):
            return c
    return None


def _winpath(p):
    if os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop") or os.path.exists("/mnt/c"):
        return subprocess.run(["wslpath", "-w", os.path.abspath(p)], capture_output=True, text=True).stdout.strip()
    return os.path.abspath(p)


def export(path, dpi=600, timeout=90):
    """.drawio -> publication SVG / PDF / PNG next to it. draw.io desktop writes the SVG; it is then cleaned (plain <text>
    only, no foreignObject or dark-mode CSS, size in pt, CJK text on a CJK font) and the PNG and PDF are rendered from
    the cleaned SVG with figkit's own renderers. Returns (written paths, error or None)."""
    from . import svg as fsvg
    x = exe()
    if not x:
        return [], "draw.io desktop not installed (expected D:/03_Software/drawio/draw.io.exe)"
    stem = os.path.splitext(path)[0]
    dst = stem + ".svg"
    args = [x, "-x", "-f", "svg", "-b", "2", "--embed-svg-fonts", "false", "--svg-theme", "light",
            "-o", _winpath(dst), _winpath(path)]
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, errors="replace")
    except subprocess.TimeoutExpired:
        return [], f"draw.io export ran over {timeout}s"
    if p.returncode != 0 or not os.path.exists(dst):
        return [], f"draw.io export failed: {(p.stderr or p.stdout)[-400:]}"
    raw = open(dst, encoding="utf-8").read()
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(clean_svg(raw))
    out = [dst]
    png = fsvg.render_png(dst, stem + ".png", dpi=dpi)
    pdf = fsvg.render_pdf(dst, stem + ".pdf")
    return out + [q for q in (png, pdf) if q], None


def clean_svg(s):
    """draw.io SVG -> plain, print-sized SVG that Illustrator / PowerPoint / cairosvg read the same way."""
    import re
    from . import svg as fsvg
    s = re.sub(r"<!DOCTYPE[^>]*>", "", s)
    s = re.sub(r"<foreignObject\b.*?</foreignObject>", "", s, flags=re.S)
    s = re.sub(r"</?switch>", "", s)
    s = re.sub(r"<a\b[^>]*svg-export-text-problems.*?</a>", "", s, flags=re.S)   # "Text is not SVG" notice
    s = re.sub(r'\s(?:style|pointer-events|requiredFeatures|data-cell-id|content)="[^"]*"', "", s)

    def size(m):                                    # px (1/96 in) -> pt, keep the px viewBox
        w, h = float(m.group(1)), float(m.group(2))
        return f'width="{w * 0.75:.2f}pt" height="{h * 0.75:.2f}pt"'
    s = re.sub(r'width="([\d.]+)px" height="([\d.]+)px"', size, s, count=1)

    def text(m):
        t = m.group(0)
        fam = fsvg.FONT_CJK if fsvg._CJK.search(t) else fsvg.FONT
        return re.sub(r'font-family="[^"]*"', 'font-family="' + fam.replace('"', "'") + '"', t)
    return re.sub(r"<text\b.*?</text>", text, s, flags=re.S)
