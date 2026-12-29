"""Chemical structures from SMILES / molfile / CDXML, drawn by RDKit in ACS 1996 style and placed as live SVG.

    from figkit import svg, chem
    d = svg.Canvas("nature", "double", height_mm=60)
    w, h = d.structure("OB(O)c1ccccc1", x=30, y=20)          # centred at (30, 20) mm; ACS 1996 at 100 %
    d.structure("mol/ligand.mol", 90, 20, scale=0.7)          # ChemDraw export keeps its own 2D layout
    chem.save("C1=CC=CC=C1", "benzene")                       # a structure on its own (svg + png [+ pdf])

The chemistry is exactly what you pass in (RDKit parses and lays it out, nothing is invented). ACS 1996: bond 5.08 mm,
labels 10 pt Arial, lines 0.6 pt; `scale` shrinks all three together (0.7-0.8 is common in multi-panel figures).
For slides or homologous series: `line_pt` overrides bond thickness, `atom_colors="muted"` uses low-saturation CPK,
`align="vinyl"` (or a template SMILES / Mol) aligns shared backbones, and `halo_atoms` adds PPT-safe highlight pills.
"""
import math
import os
import re
import xml.etree.ElementTree as ET

ACS_BOND_MM = 5.08          # 0.508 cm = 14.4 pt
MIN_LINE_PT = 0.5           # ACS lines are 0.6 pt at scale 1; never thinner than this
_RD_BOND = 14.0             # RDKit ACS1996 mode draws a mean bond of ~14 units with 10-unit labels

# Low-saturation heteroatom palette suited to light slides and print figures (RGB 0..1 for RDKit)
MUTED_ATOMS = {
    5: (0.17, 0.42, 0.69),   # B  #2B6CB0
    7: (0.11, 0.36, 0.65),   # N  #1C5CA6
    8: (0.72, 0.22, 0.20),   # O  #B83833
    9: (0.18, 0.49, 0.31),   # F  #2E7D4F
    15: (0.77, 0.38, 0.10),  # P  #C4621A
    16: (0.71, 0.52, 0.11),  # S  #B5851D
    17: (0.18, 0.49, 0.31),  # Cl #2E7D4F
    35: (0.55, 0.23, 0.17),  # Br #8C3B2B
}
_SUB_IN = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")
_SUP_IN = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")


def mol(src, align=None):
    """RDKit Mol from a SMILES string, a .mol/.sdf/.cdxml path, or a Mol. `align`: 'vinyl' or template Mol/SMILES."""
    from rdkit import Chem
    from rdkit.Chem import rdDepictor
    if isinstance(src, Chem.Mol):
        m = Chem.Mol(src)
    elif isinstance(src, str) and os.path.exists(src):
        ext = os.path.splitext(src)[1].lower()
        if ext == ".cdxml":
            ms = list(Chem.MolsFromCDXMLFile(src))
            if not ms:
                raise ValueError(f"no molecule in {src}")
            m = ms[0]
        elif ext in (".sdf", ".sd"):
            m = next(iter(Chem.SDMolSupplier(src)))
        else:
            m = Chem.MolFromMolFile(src)
    else:
        m = Chem.MolFromSmiles(src)
    if m is None:
        raise ValueError(f"RDKit could not read {src!r}")
    if align == "vinyl":
        _align_vinyl(m)
    elif align is not None:
        ref = align if isinstance(align, Chem.Mol) else mol(align)
        rdDepictor.SetPreferCoordGen(True)
        rdDepictor.GenerateDepictionMatching2DStructure(m, ref, acceptFailure=True)
    elif not m.GetNumConformers() or m.GetConformer().Is3D():
        rdDepictor.SetPreferCoordGen(True)
        rdDepictor.Compute2DCoords(m)
    return m


class Structure:
    """A drawn structure in local mm coordinates: .w, .h, .paths [(cmds, fill, stroke, sw)], .texts [(x, y, s, pt, color)]."""

    def __init__(self, src, scale=1.0, bond_mm=None, line_pt=None, color="#000000", atom_colors=False,
                 align=None, halo_atoms=None, halo_color="#DCEAF7", halo_r=2.0, rotate=0, legend=None):
        from rdkit.Chem import Draw
        from rdkit.Chem.Draw import rdMolDraw2D
        m = mol(src, align=align)
        self.mol = m
        dr = rdMolDraw2D.MolDraw2DSVG(-1, -1, -1, -1, True)        # noFreetype: real <text>, not glyph outlines
        o = dr.drawOptions()
        rdMolDraw2D.SetACS1996Mode(o, Draw.MeanBondLength(m) or 1.0)
        if atom_colors == "muted":
            o.useBWAtomPalette()
            o.updateAtomPalette(MUTED_ATOMS)
        elif isinstance(atom_colors, dict):
            o.useBWAtomPalette()
            o.updateAtomPalette(atom_colors)
        elif atom_colors:
            o.useDefaultAtomPalette()
        else:
            o.useBWAtomPalette()
        if rotate:
            o.rotate = float(rotate)
        o.padding = 0.04 if halo_atoms else 0.02
        dr.DrawMolecule(m, legend=legend or "")
        dr.FinishDrawing()
        rd_bond = _mean_bond(dr, m) or _RD_BOND
        k = (bond_mm or ACS_BOND_MM * scale) / rd_bond            # RDKit unit -> mm
        self.k = k
        self.paths, self.texts, self.halos = [], [], []
        root = ET.fromstring(dr.GetDrawingText().encode("latin-1", "replace"))
        mono = None if atom_colors else color
        for el in root.iter():
            tag = el.tag.split("}")[-1]
            st = _style(el.get("style", ""))
            if tag == "path":
                cmds = _path_cmds(el.get("d", ""), k)
                fill = st.get("fill", "none")
                stroke = st.get("stroke", "none")
                sw = float(st.get("stroke-width", "0").rstrip("px") or 0) * k * 72 / 25.4
                if stroke != "none" and sw:
                    sw = float(line_pt) if line_pt is not None else max(sw, MIN_LINE_PT)
                if mono:
                    fill = mono if fill not in ("none", "#FFFFFF") else fill
                    stroke = mono if stroke not in ("none", "#FFFFFF") else stroke
                else:
                    if fill == "#000000":
                        fill = color
                    if stroke == "#000000":
                        stroke = color
                self.paths.append((cmds, fill, stroke, sw))
            elif tag == "ellipse":
                cx, cy, rx, ry = (float(el.get(a)) * k for a in ("cx", "cy", "rx", "ry"))
                efill = st.get("fill", "none")
                if mono and efill not in ("none", "#FFFFFF"):
                    efill = mono
                elif efill == "#000000":
                    efill = color
                self.paths.append(([("M", cx - rx, cy), ("A", rx, ry, 0, 0, 1, cx + rx, cy),
                                    ("A", rx, ry, 0, 0, 1, cx - rx, cy), ("Z",)],
                                   efill, "none", 0))
            elif tag == "text" and (el.text or "").strip():
                pt = float(st.get("font-size", "10px").rstrip("px")) * k * 72 / 25.4
                tcol = st.get("fill", "#000000")
                tcol = mono if mono else (color if tcol == "#000000" else tcol)
                self.texts.append([float(el.get("x")) * k, float(el.get("y")) * k, el.text.strip(), pt,
                                   tcol, el.get("class", "")])
        self.texts = _merge_runs(self.texts)
        if halo_atoms:
            self.halos = _build_halos(dr, m, self.texts, k, halo_atoms, halo_color, float(halo_r))
        self.w = float(root.get("width", "0").rstrip("px")) * k
        self.h = float(root.get("height", "0").rstrip("px")) * k

    def draw(self, canvas, x, y, anchor="center", name="structure"):
        """Emit into a figkit.svg.Canvas. anchor: center | topleft. Returns (w, h) in mm."""
        ox, oy = (x - self.w / 2, y - self.h / 2) if anchor == "center" else (x, y)
        with canvas.group(name):
            for kind, vals, hcol, hr in self.halos:
                if kind == "circle":
                    canvas.circle(ox + vals[0], oy + vals[1], hr, fill=hcol, stroke="none")
                else:
                    canvas.line((ox + vals[0], oy + vals[1]), (ox + vals[2], oy + vals[3]),
                                stroke=hcol, sw=hr * 2 * 72 / 25.4, cap="round")
            for cmds, fill, stroke, sw in self.paths:
                moved = [(c[0],) + _shift(c, ox, oy) for c in cmds]
                canvas.path(moved, fill=fill, stroke=stroke, sw=max(sw, 0.01) if stroke != "none" else 0.75)
            for tx, ty, s, pt, col, _ in self.texts:
                canvas.text(ox + tx, oy + ty, s, size=round(pt, 2), color=col, baseline="alphabetic",
                            kind="chemtext")
        return self.w, self.h


def save(src, name, outdir=".", pad_mm=1.0, pdf=True, **kw):
    """One structure on its own canvas (ACS size unless scale/bond_mm given)."""
    from . import svg
    s = Structure(src, **kw)
    d = svg.Canvas(width_mm=round(s.w + 2 * pad_mm, 1), height_mm=round(s.h + 2 * pad_mm, 1))
    s.draw(d, pad_mm, pad_mm, anchor="topleft", name=name)
    return d.save(name, outdir, pdf=pdf)


# ---- helpers -------------------------------------------------------------------------------------------
def _align_vinyl(m):
    """Align a vinyl monomer H2C=C(R)-X so C=C sits bottom-left (-30 deg), alpha-R points up, and X extends right."""
    from rdkit import Chem
    from rdkit.Chem import rdDepictor
    from rdkit.Geometry import Point3D
    L = 1.5
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    c3x, c3y = c30 * L, -s30 * L

    def _ref(smi, coords):
        r = Chem.MolFromSmiles(smi)
        rdDepictor.Compute2DCoords(r)
        rc = r.GetConformer()
        for i, (px, py) in enumerate(coords):
            rc.SetAtomPosition(i, Point3D(px, py, 0.0))
        return r

    patt_co = Chem.MolFromSmarts("[CH2]=[C][C](=[O])[!#1]")
    if m.HasSubstructMatch(patt_co):
        match = m.GetSubstructMatch(patt_co)
        other = [nb.GetIdx() for nb in m.GetAtomWithIdx(match[1]).GetNeighbors() if nb.GetIdx() not in (match[0], match[2])]
        if other:
            ref = _ref("C=C(C)C(=O)C", [(-c30 * L, -s30 * L), (0.0, 0.0), (0.0, L),
                                        (c3x, c3y), (c3x, c3y - L), (c3x + c30 * L, c3y + s30 * L)])
            amap = [(0, match[0]), (1, match[1]), (2, other[0]), (3, match[2]), (4, match[3]), (5, match[4])]
        else:
            ref = _ref("C=CC(=O)C", [(-c30 * L, -s30 * L), (0.0, 0.0),
                                     (c3x, c3y), (c3x, c3y - L), (c3x + c30 * L, c3y + s30 * L)])
            amap = [(i, match[i]) for i in range(5)]
        rdDepictor.GenerateDepictionMatching2DStructure(m, ref, amap, -1, True)
        return

    patt_v = Chem.MolFromSmarts("[CH2]=[C][!#1;!H3]")
    if m.HasSubstructMatch(patt_v):
        match = m.GetSubstructMatch(patt_v)
        other = [nb.GetIdx() for nb in m.GetAtomWithIdx(match[1]).GetNeighbors() if nb.GetIdx() not in (match[0], match[2])]
        if other:
            ref = _ref("C=C(C)C", [(-c30 * L, -s30 * L), (0.0, 0.0), (0.0, L), (c3x, c3y)])
            amap = [(0, match[0]), (1, match[1]), (2, other[0]), (3, match[2])]
        else:
            ref = _ref("C=CC", [(-c30 * L, -s30 * L), (0.0, 0.0), (c3x, c3y)])
            amap = [(0, match[0]), (1, match[1]), (2, match[2])]
        rdDepictor.GenerateDepictionMatching2DStructure(m, ref, amap, -1, True)
        return

    rdDepictor.SetPreferCoordGen(True)
    rdDepictor.Compute2DCoords(m)


def _build_halos(dr, m, texts, k, halo_atoms, halo_color, halo_r):
    """PPT-safe soft circles / capsules behind selected atom indices."""
    from . import svg
    halos, coords = [], {}
    atoms = list(halo_atoms)
    for idx in atoms:
        p = dr.GetDrawCoords(idx)
        ax, ay = p.x * k, p.y * k
        coords[idx] = (ax, ay)
        extra = 0.0
        for tx, _, s, pt, _, cls in texts:
            if re.search(rf"\batom-{idx}\b", cls) and len(s) >= 2 and tx >= ax - 1.5:
                plain = s.translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "01234567890123456789+-"))
                extra = max(extra, svg.text_width(plain, pt * 0.92) / svg.PT - 2.1)
        if extra > 0.2:
            halos.append(("line", (ax, ay, ax + extra, ay), halo_color, halo_r))
        else:
            halos.append(("circle", (ax, ay), halo_color, halo_r))
    for i in range(len(atoms)):
        for j in range(i + 1, len(atoms)):
            if m.GetBondBetweenAtoms(atoms[i], atoms[j]) is not None:
                a, b = coords[atoms[i]], coords[atoms[j]]
                halos.append(("line", (a[0], a[1], b[0], b[1]), halo_color, halo_r))
    return halos


def _mean_bond(dr, m):
    if not m.GetNumBonds():
        return None
    tot = 0.0
    for b in m.GetBonds():
        p, q = dr.GetDrawCoords(b.GetBeginAtomIdx()), dr.GetDrawCoords(b.GetEndAtomIdx())
        tot += math.hypot(p.x - q.x, p.y - q.y)
    return tot / m.GetNumBonds()


def _style(s):
    return {k.strip(): v.strip() for k, v in (kv.split(":", 1) for kv in s.split(";") if ":" in kv)}


def _path_cmds(d, k):
    out = []
    for op, args in re.findall(r"([MLQCZmlqcz])([^MLQCZmlqcz]*)", d):
        nums = [float(t) * k for t in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", args)]
        if op in "Zz":
            out.append(("Z",))
            continue
        n = {"M": 2, "L": 2, "Q": 4, "C": 6}[op.upper()]
        for i in range(0, len(nums) - n + 1, n):         # repeated coordinate pairs after one letter
            out.append((op.upper(),) + tuple(nums[i:i + n]))
    return out


def _shift(c, ox, oy):
    op, v = c[0], c[1:]
    if op == "A":
        rx, ry, rot, large, sweep, x, y = v
        return (rx, ry, rot, large, sweep, x + ox, y + oy)
    return tuple(t + (ox if i % 2 == 0 else oy) for i, t in enumerate(v))


def _merge_runs(texts):
    """Merge per-atom character runs ('N'+'H'+'2' -> 'NH₂', 'O'+'-' -> 'O⁻') into one PPT-editable text box."""
    out = []
    for t in texts:
        tx, ty, s, pt, col, cls = t
        if out and cls and out[-1][5] == cls and out[-1][4] == col:
            px, py, _, ppt, _, _ = out[-1]
            if abs(py - ty) < 0.25 and abs(ppt - pt) < 0.35 and tx >= px - 0.5:
                out[-1][2] += s
                continue
            if pt < ppt * 0.85 and all(c in "0123456789+-" for c in s):
                if 0.1 < ty - py < 3.0:
                    out[-1][2] += s.translate(_SUB_IN)
                    continue
                if 0.1 < py - ty < 3.0:
                    out[-1][2] += s.translate(_SUP_IN)
                    continue
        out.append(list(t))
    return out
