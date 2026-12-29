"""schematic_demo - exercise the parts library (generic content, not a real mechanism).
Render: figcall render schematic_demo   (or python schematic_demo.py)"""
from figkit import parts, svg
from figkit.svg import P

d = svg.Canvas("nature", "double", height_mm=78)

# ---- a: wetting, equal-volume droplets ----------------------------------------------------
d.panel_label(2, 2, "a")
VOL = 220.0                                   # mm³ at drawing scale: same for both drops
TOP = 40                                      # substrate top
for i, (theta, name, surf) in enumerate([(35, "亲水表面", "OH"), (115, "疏水表面", "CH₃")]):
    cx = 27 + i * 48
    a, h = parts.cap_size(theta, VOL)[:2]
    parts.substrate(d, cx - 20, TOP, 40, 5, groups=surf, n_groups=8, exclude=[(cx - a, cx + a)],
                    id=f"substrate-{i}")
    parts.droplet(d, cx, TOP, theta=theta, volume=VOL, id=f"droplet-{i}")
    parts.contact_angle(d, cx, TOP, a, theta, id=f"angle-{i}")
    d.text(cx, 50, f"{name}  θ = {theta}°（示意）", size=6.5, anchor="middle")
d.arrow((47.5, 30), (54.5, 30), id="arrow-a")
d.text(51, 26, "改性", size=6, anchor="middle")
parts.placeholder(d, 20, 58, 62, 13, label="结构式（ChemDraw 导出后放这里）")

# ---- b: three foaming outcomes ----------------------------------------------------------------
d.panel_label(94, 2, "b")
cases = [
    ("交联先于膨胀", 3.6, (0.8, 1.2), False),
    ("匹配", 5.5, (1.8, 2.8), True),
    ("膨胀先于交联", 9.0, (3.0, 4.6), False),
]
for i, (name, spacing, rr, ok) in enumerate(cases):
    x0 = 97 + i * 28.5
    with d.group(f"case-{i}"):
        d.rect(x0, 18, 25, 34, fill="#FFFFFF", stroke=P["line"], sw=0.6, r=1)
        parts.network(d, x0 + 1.5, 19.5, 22, 31, spacing=spacing, seed=i + 1, sw=0.45, node_r=0.4,
                      wavy=0.3, color=P["grey"], id=f"net-{i}")
        parts.cells(d, x0 + 2, 21, 21, 28, n=5 if ok else 4, r_range=rr, seed=7 + i, fill=P["blue_l"],
                    stroke=P["blue"], id=f"cells-{i}")
        d.text(x0 + 12.5, 57, name, size=6.5, anchor="middle")
        parts.mark(d, x0 + 12.5, 63, ok=ok, size=3.2, id=f"mark-{i}")
parts.heat(d, 137, 13, n=3, h=6, id="heat")
d.text(142.5, 9.5, "加热", size=6.5, color=P["red"])

d.save("schematic_demo", title="figkit schematic demo")
