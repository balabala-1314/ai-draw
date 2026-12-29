"""workflow_demo - preparation workflow as an editable draw.io diagram.   Render: figcall render workflow_demo
Writes workflow_demo.drawio (open it in draw.io to keep editing); figcall exports SVG / PDF / 600-dpi PNG and checks them."""
from figkit import drawio

g = drawio.Diagram(font_pt=7)
steps = [("clean", "Glass slide\nPiranha clean", "#EEF1F4"),
         ("silane", "Silanization\n(APTES, 2 h)", "#E1EAF3"),
         ("pba", "PBA grafting\n(EDC/NHS)", "#E1EAF3"),
         ("test", "Contact angle\n& XPS", "#E2EFE4")]
ids = [g.box(k, label, 2 + 42 * i, 2, 32, 12, fill=fill) for i, (k, label, fill) in enumerate(steps)]
for a, b in zip(ids, ids[1:]):
    g.edge(a, b)
g.text("note", "示意流程，条件以实验记录为准", 2, 17, 158, 5, size=6, align="left")
g.save("workflow_demo")
