"""composite_demo - three kinds of panel on one canvas: a = reaction scheme (RDKit structures, live text),
b = Blender render placed as a picture, c = matplotlib plot placed as vector.   Render: figcall render composite_demo
Needs ../droplet_render/droplet_render.png (render that example first); panel b is a placeholder otherwise."""
import os

import figkit as fk
from figkit import parts, svg

# panel c: an ordinary matplotlib figure at its final size, saved next to this script
fk.setup("nature", pt=6)
fig, ax = fk.figure("nature", 55, height_mm=38)
t = [0, 10, 20, 30, 45, 60]
ax.plot(t, [115, 112, 108, 101, 96, 93], marker="o", label="PBA-coated")
ax.plot(t, [35, 36, 35, 37, 36, 36], marker="s", label="bare glass")
ax.set_xlabel("Time (min)")
ax.set_ylabel("Contact angle (°)")
ax.set_ylim(0, 130)
ax.legend(loc="center right")
fk.save(fig, "panel_c", formats=("svg",))

d = svg.Canvas("nature", "double", height_mm=88)

# a: reaction scheme
d.panel_label(2, 2, "a")
d.structure("OB(O)c1ccccc1", 22, 18, scale=0.8, name="phenylboronic-acid")
d.text(42, 18, "+", size=10, anchor="middle")
d.structure("OCCO", 56, 18, scale=0.8, name="ethylene-glycol")
d.arrow((70, 16.5), (88, 16.5), sw=0.6)
d.arrow((88, 19.5), (70, 19.5), sw=0.6)
d.structure("B1(OCCO1)c1ccccc1", 110, 18, scale=0.8, name="boronate-ester")
d.text(135, 18, "+ 2 H₂O", size=8)
d.text(79, 24, "−H₂O", size=7, anchor="middle", color=svg.P["grey"])

# b: photoreal render as a picture
d.panel_label(2, 38, "b")
render = os.path.join("..", "droplet_render", "droplet_render.png")
if os.path.exists(render):
    d.place(render, 6, 42, w=89, name="droplet-render")
else:
    parts.placeholder(d, 6, 42, 89, 45, "droplet_render.png")

# c: vector plot
d.panel_label(110, 38, "c")
d.place("panel_c.svg", 116, 42, name="contact-angle-plot")

d.save("composite_demo")
