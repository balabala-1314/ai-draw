"""Starting scripts for `figcall new <name> --kind ...`. Each renders as-is; replace the content, keep the frame."""

PLOT = '''"""{name} - <what this figure shows>.   Render: ~/bin/figcall render {name}
Data: CSV files next to this script, read here (no numbers pasted into code)."""
import csv

import figkit as fk

fk.setup("{journal}")
fig, ax = fk.figure("{journal}", "{width}", height_mm=65)

# rows = list(csv.DictReader(open("data.csv", encoding="utf-8-sig")))
ax.plot([0, 1, 2, 3], [0, 1.1, 3.9, 9.2], marker="o", label="Sample A")
ax.set_xlabel("Strain (%)")
ax.set_ylabel("Stress (MPa)")
ax.legend()

fk.save(fig, "{name}")
'''

SCHEMATIC = '''"""{name} - <one message per panel>.   Render: ~/bin/figcall render {name}
Positions / sizes in mm, font and line sizes in pt. Content agreed with the user first."""
from figkit import parts, svg
from figkit.svg import P

d = svg.Canvas("{journal}", "{width}", height_mm=60)
W = d.w                                                    # canvas width in mm: lay out relative to it

d.panel_label(2, 2, "a")
cx = 6 + W * 0.25                                         # droplet centre
a = parts.cap_size(60, 150)[0]                             # its contact half-width (mm)
with d.group("substrate"):
    parts.substrate(d, 6, 40, W * 0.5, 6, groups="OH", label="Substrate", exclude=[(cx - a - 4, cx + a + 4)])
parts.droplet(d, cx, 40, theta=60, volume=150)
parts.contact_angle(d, cx, 40, a, theta=60)
d.arrow((W * 0.6, 30), (W * 0.74, 30))
d.text(W * 0.67, 26, "treatment", size=6, anchor="middle")
parts.label_box(d, W * 0.86, 30, "Result")

d.save("{name}")
'''

STRUCTURE = '''"""{name} - reaction / structures from SMILES or ChemDraw files.   Render: ~/bin/figcall render {name}
Structures: only what the user confirmed (SMILES, .mol, .cdxml next to this script). ACS 1996 at scale=1."""
from figkit import chem, svg

d = svg.Canvas("{journal}", "{width}", height_mm=35)
s = 0.8 if d.w > 120 else 0.55                             # structure scale; 0.55 keeps labels >= 5.5 pt
y, x, gap = 17, 3, 2.5                                     # placed left to right from x (mm)


def mol(src, name):
    global x
    m = chem.Structure(src, scale=s)
    m.draw(d, x + m.w / 2, y, name=name)
    x += m.w + gap


def txt(t, size=8):
    global x
    d.text(x, y, t, size=size)
    x += svg.text_width(t, size) / svg.PT + gap


mol("OB(O)c1ccccc1", "reactant")
txt("+", 10)
mol("OCCO", "diol")
d.arrow((x, y), (x + 12, y), sw=0.6)
x += 12 + gap
mol("B1(OCCO1)c1ccccc1", "product")
txt("+ 2 H₂O")

d.save("{name}")
'''

COMPOSITE = '''"""{name} - multi-panel figure: schematic + render/photo + plot on one canvas.   Render: ~/bin/figcall render {name}
Panels made elsewhere are placed by top-left corner (mm); matplotlib panels are made here at final size."""
import os

import figkit as fk
from figkit import parts, svg

d = svg.Canvas("{journal}", "{width}", height_mm=60)
W = d.w
pw = W / 2 - 8                                        # panel width (mm): two panels side by side

fk.setup("{journal}", pt=6)
fig, ax = fk.figure("{journal}", pw, height_mm=50)    # made at its final size, placed unscaled
ax.plot([0, 1, 2, 3], [0, 1, 4, 9], marker="o")
ax.set_xlabel("x")
ax.set_ylabel("y")
fk.save(fig, "panel_b", outdir="panels", formats=("svg",))   # intermediate panels go in panels/

d.panel_label(2, 2, "a")
picture = "../other_figure/other_figure.png"          # e.g. a Blender render or a micrograph
if os.path.exists(picture):
    d.place(picture, 6, 6, w=pw)
else:
    parts.placeholder(d, 6, 6, pw, 50, "picture")
d.panel_label(W / 2 + 2, 2, "b")
d.place("panels/panel_b.svg", W / 2 + 6, 6)

d.save("{name}")
'''

BLENDER = '''"""{name} - photoreal render (Blender, user's GPU).   Render: ~/bin/figcall render {name} [--draft]
Runs in the background: poll ~/bin/figcall status {name}. Units mm. Labels go on top in SVG, not here."""
import bpy  # noqa: F401  (marks this as a Blender script)

from figkit import blender as fb

fb.reset()
fb.scene(width_mm=89, height_mm=45, samples=256)
fb.backdrop(mat=fb.gradient_matte("#E4EAF0", "#3E4A56", z0=1, z1=12))
fb.slab("slide", (76, 26, 1.2), location=(0, 0, 1.2), mat=fb.glass(), bevel=0.15)
fb.droplet("drop", theta=90, volume=60, base=(0, 0, 1.2), mat=fb.water(fb.hex_rgb("#DDEBF7")))
fb.camera((0, -125, 16), look_at=(0, 0, 3.0), lens=100)
fb.studio_lights(target=(0, 0, 2), key=0.45, fill=0.12, rim=0.6)
fb.render("{name}")
'''

DRAWIO = '''"""{name} - workflow / flowchart as an editable draw.io file.   Render: ~/bin/figcall render {name}
The user keeps editing {name}.drawio in draw.io; figcall exports SVG / PDF / PNG."""
from figkit import drawio

g = drawio.Diagram(font_pt=7)
steps = ["Step 1", "Step 2\\n(condition)", "Step 3"]
ids = [g.box(f"s{{i}}", s, 2 + 42 * i, 2, 32, 12) for i, s in enumerate(steps)]
for a, b in zip(ids, ids[1:]):
    g.edge(a, b)
g.save("{name}")
'''

KINDS = {"plot": PLOT, "schematic": SCHEMATIC, "structure": STRUCTURE, "composite": COMPOSITE,
         "blender": BLENDER, "drawio": DRAWIO}
