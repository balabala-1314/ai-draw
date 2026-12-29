import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import figkit as fk  # noqa: E402
from figkit import check  # noqa: E402


def _draw(tmp, name="f", **savekw):
    plt = fk.setup("nature")
    fig, ax = fk.figure("nature", "single", height_mm=60)
    ax.errorbar([1, 2, 3], [1, 4, 9], yerr=[0.2, 0.3, 0.5], marker="o", label="样品 A")
    ax.set_xlabel("Strain (%)")
    ax.set_ylabel("Stress (MPa)")
    ax.legend()
    out = fk.save(fig, name, outdir=str(tmp))
    plt.close(fig)
    return out


@pytest.mark.filterwarnings("error:Glyph")
def test_good_figure_passes(tmp_path):
    out = _draw(tmp_path)
    res = check.check(out, width_mm=89)
    assert res["ok"], res
    svg = next(f for f in res["files"] if f["file"].endswith(".svg"))
    assert svg["info"]["size_mm"][0] == pytest.approx(89, abs=0.3)
    assert svg["info"]["text_objects"] > 0
    pdf = next(f for f in res["files"] if f["file"].endswith(".pdf"))
    assert any("Arial" in x for x in pdf["info"]["fonts"]), pdf


def test_deterministic(tmp_path):
    a = _draw(tmp_path / "a")
    b = _draw(tmp_path / "b")
    for x, y in zip(a, b):
        assert open(x, "rb").read() == open(y, "rb").read(), x


def test_tight_bbox_caught(tmp_path):
    plt = fk.setup()
    fig, ax = fk.figure()
    ax.plot([0, 1])
    p = str(tmp_path / "t.svg")
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    assert any("width" in e for e in check.check_file(p, width_mm=89)["errors"])


def test_outlined_text_and_type3_caught(tmp_path):
    plt = fk.setup()
    plt.rcParams.update({"svg.fonttype": "path", "pdf.fonttype": 3})
    fig, ax = fk.figure()
    ax.set_xlabel("x")
    fig.savefig(tmp_path / "o.svg")
    fig.savefig(tmp_path / "o.pdf")
    plt.close(fig)
    assert check.check_file(str(tmp_path / "o.svg"))["errors"]
    assert any("Type 3" in e for e in check.check_file(str(tmp_path / "o.pdf"))["errors"])


def test_c2pa_and_ppt(tmp_path):
    p = tmp_path / "s.svg"
    p.write_text('<svg width="89mm" height="60mm"><filter id="f"/><text font-size="7">a</text>'
                 '<!-- c2pa --></svg>', encoding="utf-8")
    errs = check.check_file(str(p), ppt=True)["errors"]
    assert any("C2PA" in e for e in errs) and any("PPT" in e for e in errs)


def test_figcall_new_and_render(tmp_path):
    env = dict(os.environ, FIGKIT_HOME=str(tmp_path), PYTHONPATH=ROOT)
    run = lambda *a: subprocess.run([sys.executable, "-m", "figkit", *a], env=env,  # noqa: E731
                                    capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    r = run("new", "fig1")
    assert json.loads(r.stdout)["created"]
    r = run("render", "fig1")
    out = json.loads(r.stdout)
    assert out["ok"], out
    assert {"fig1.svg", "fig1.pdf", "fig1.png"} <= set(out["outputs"])
    assert os.path.exists(out["preview"])


def test_schematic_render_and_lint(tmp_path):
    from figkit import parts, svg
    d = svg.Canvas("nature", "single", height_mm=40)
    parts.substrate(d, 5, 30, 79, 5, groups="OH")
    parts.droplet(d, 45, 30, theta=60, volume=150)
    parts.network(d, 5, 2, 30, 20, seed=1)
    out = d.save("s", outdir=str(tmp_path))
    assert d.lint() == []
    res = check.check(out, width_mm=89, ppt=True)
    assert res["ok"], res
    d.text(85, 5, "far too long label")
    d.text(10, 10, "A")
    d.text(10.2, 10, "B")
    issues = d.lint()
    assert any("off the canvas" in i for i in issues) and any("overlaps" in i for i in issues)


def test_cap_size_equal_volume():
    from figkit import parts
    import math
    for th in (30, 90, 150):
        a, h, R = parts.cap_size(th, 100)
        assert math.pi * h * h * (3 * R - h) / 3 == pytest.approx(100, rel=1e-6)


def test_figcall_schematic(tmp_path):
    env = dict(os.environ, FIGKIT_HOME=str(tmp_path), PYTHONPATH=ROOT)
    d = tmp_path / "sch"
    d.mkdir()
    (d / "sch.py").write_text(
        "from figkit import svg, parts\nc = svg.Canvas('nature','single',height_mm=30)\n"
        "parts.heat(c, 40, 25)\nc.text(85, 5, 'overflowing label')\nc.save('sch')\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "figkit", "render", "sch"], env=env, capture_output=True, encoding="utf-8",
                       text=True, cwd=ROOT)
    out = json.loads(r.stdout)
    assert not out["ok"] and out["layout"] and out["preview"]


def test_subscripts_and_structure(tmp_path):
    from figkit import svg
    d = svg.Canvas("nature", "single", height_mm=30)
    d.text(5, 5, "SO₄²⁻ + H₂O", size=8, anchor="start")
    w, h = d.structure("OB(O)c1ccccc1", 60, 15, scale=0.8)
    assert 10 < w < 30 and 10 < h < 30
    s = d.to_string()
    assert 'baseline-shift="sub"' in s and 'baseline-shift="super"' in s
    assert "₄" not in s and "<tspan" not in d.to_string(flat=True)
    assert d.lint() == []
    out = d.save("t", str(tmp_path))
    assert any(o.endswith(".svg") for o in out)


def test_chem_vinyl_align_subscripts_and_slide_style(tmp_path):
    from figkit import svg
    d = svg.Canvas(width_mm=89.4, height_mm=40.0)
    monomers = ["C=CC#N", "CC(=C)C#N", "CC(=C)C(=O)N", "CC(=C)C(=O)OCCO"]
    pos = [(22, 10), (67, 10), (22, 29), (67, 29)]
    for i, (smi, (cx, cy)) in enumerate(zip(monomers, pos)):
        d.structure(smi, cx, cy, bond_mm=4.8, line_pt=1.2, color="#0F172A",
                    atom_colors="muted", align="vinyl", halo_atoms=[2] if i == 0 else None, name=f"m{i}")
    s = d.to_string()
    # NH2 merged into a single <text> with <tspan baseline-shift="sub">2</tspan>, passing 5 pt check even at small scale
    assert 'NH<tspan baseline-shift="sub"' in s
    assert 'stroke-width="1.2"' in s
    assert d.lint() == []
    out = d.save("monomers", str(tmp_path), pdf=False)
    res = check.check(out, width_mm=89.4, ppt=True)
    assert res["ok"] and res["files"][0]["info"]["ppt_convertible"], res


def test_place_panels(tmp_path):
    import figkit as fk
    from figkit import svg
    fk.setup("nature")
    fig, ax = fk.figure("nature", 50, height_mm=30)
    ax.plot([0, 1], [0, 1])
    fk.save(fig, "p", str(tmp_path), formats=("svg",))
    d = svg.Canvas("nature", "double", height_mm=40)
    w, h = d.place(str(tmp_path / "p.svg"), 5, 5)
    assert abs(w - 50) < 0.2 and abs(h - 30) < 0.2
    assert d.complex and 'id="p1-' in d.to_string()


def test_drawio_xml(tmp_path):
    import xml.etree.ElementTree as ET
    from figkit import drawio
    g = drawio.Diagram()
    a = g.box("a", "Step 1\nline 2", 0, 0, 30, 10)
    b = g.box("b", "Step 2", 40, 0, 30, 10)
    g.edge(a, b, "dry")
    root = ET.parse(g.save("t", str(tmp_path))).getroot()
    cells = root.findall(".//mxCell")
    assert len(cells) == 5 and cells[2].get("value") == "Step 1\nline 2"
    assert "html=0" in cells[2].get("style")


def test_templates_render(tmp_path):
    """Every template that needs no GPU / draw.io renders as created (Windows dev box: no PDF from SVG)."""
    env = dict(os.environ, FIGKIT_HOME=str(tmp_path), PYTHONPATH=ROOT)
    run = lambda *a: subprocess.run([sys.executable, "-m", "figkit", *a], env=env,  # noqa: E731
                                    capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    for kind in ("plot", "schematic", "structure", "composite"):
        for width in ("single", "double"):              # templates lay out relative to the canvas width
            name = f"t_{kind}_{width}"
            assert json.loads(run("new", name, "--kind", kind, "--width", width).stdout)["created"]
            out = json.loads(run("render", name).stdout)
            assert out["ok"] and out["layout"] == [], (kind, width, out)
    assert json.loads(run("new", "bad name").stdout)["ok"] is False


def test_api_signatures():
    from figkit.api import api
    p = api("parts.contact_angle")["parts"]
    assert any(k.startswith("contact_angle(d, cx, base_y, a=None") for k in p)
    assert "cap_size(theta_deg, volume)" in api("parts")["parts"]
    allm = api()
    assert {"fk", "svg", "parts", "chem", "drawio", "blender"} <= set(allm)
    assert any(k.startswith("droplet(name, theta=90") for k in allm["blender"])   # read without importing bpy
    assert any(k.startswith("figure(") and "ncols=1" in k for k in allm["fk"])
    assert api("parts.nope")["ok"] is False


def test_plot_layout_issues(tmp_path):
    fk.setup("nature")
    fig, ax = fk.figure("nature", "single", height_mm=50, layout=None)
    ax.bar(range(8), range(8))
    ax.set_xticks(range(8), [f"Sample {i} long" for i in range(8)])
    ax.text(1.05, 0.5, "note far right", transform=ax.transAxes)
    fk.save(fig, "bad", str(tmp_path), formats=("svg",))
    issues = json.load(open(tmp_path / "bad.build.json", encoding="utf-8"))["issues"]
    assert any("off the figure" in i for i in issues) and any("overlaps" in i for i in issues)
    fig, axs = fk.figure("nature", "double", height_mm=60, ncols=3)
    for a in axs:
        a.plot([0, 1], [0, 1])
        a.set_xlabel("x label")
    fk.panel_labels(axs)
    assert fk.core.layout_issues(fig) == []


def test_new_writes_readme(tmp_path):
    env = dict(os.environ, FIGKIT_HOME=str(tmp_path), PYTHONPATH=ROOT)
    r = subprocess.run([sys.executable, "-m", "figkit", "new", "r1", "--kind", "schematic"], env=env,
                       capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    out = json.loads(r.stdout)
    assert "数据来源" in open(out["readme"], encoding="utf-8").read()


def test_review_palette_and_text(tmp_path):
    from figkit import review
    assert review.clashes(fk.core.OKABE_ITO) == []
    assert review.clashes(["#d62728", "#2ca02c"])            # tab10 red / green: deutan
    fk.setup("nature")
    fig, axs = fk.figure("nature", "double", height_mm=50, ncols=2)
    axs[0].plot([0, 1], [0, 1], color="#d62728")
    axs[0].plot([0, 1], [1, 0], color="#2ca02c")
    axs[0].set_xlabel("Time")
    axs[1].imshow([[0, 1], [1, 0]], cmap="jet")
    fk.save(fig, "rv", str(tmp_path), formats=("svg",))
    rv = json.load(open(tmp_path / "rv.build.json", encoding="utf-8"))["review"]
    txt = "\n".join(rv)
    assert "deutan" in txt and "'jet'" in txt
    assert "no unit" in txt and "y axis has no label" in txt
    assert "no legend" in txt and "no panel letters" in txt
    # same colours told apart by line style + legend + letters + units: only nothing to say about colour
    fig, axs = fk.figure("nature", "double", height_mm=50, ncols=2)
    for a in axs:
        a.plot([0, 1], [0, 1], color="#d62728", label="A")
        a.plot([0, 1], [1, 0], color="#2ca02c", ls="--", label="B")
        a.set_xlabel("Time (s)")
        a.set_ylabel("Stress (MPa)")
        a.legend()
    fk.panel_labels(axs)
    assert review.review(fig) == []
    assert _draw(tmp_path) and json.load(open(tmp_path / "f.build.json", encoding="utf-8"))["review"] == []
