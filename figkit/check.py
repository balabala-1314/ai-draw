"""Pre-flight checks for a finished figure file. Returns structured results (short: they go into an LLM's context).

errors   = must fix before submitting
warnings = look at it
"""
import os
import re

PT_PER_MM = 72 / 25.4
PROVENANCE = (b"c2pa", b"jumbf", b"contentcredentials")
PPT_UNSAFE = ("<filter", "<use", "<clipPath", "<mask", "<pattern")


def check_file(path, width_mm=0, max_height_mm=240, min_pt=5, min_line=0.25,
               allow_raster=False, ppt=False):
    r = {"file": os.path.basename(path), "errors": [], "warnings": [], "info": {}}
    if not os.path.exists(path):
        r["errors"].append("missing")
        return r
    raw = open(path, "rb").read()
    if _provenance(raw, path):
        r["errors"].append("C2PA/Content Credentials metadata found: re-render locally from the script")
    ext = os.path.splitext(path)[1].lower()
    if ext == ".svg":
        _svg(raw.decode("utf-8", "replace"), r, width_mm, max_height_mm, min_pt, min_line, allow_raster, ppt)
    elif ext == ".pdf":
        _pdf(path, r, width_mm)
    elif ext in (".png", ".tif", ".tiff", ".jpg", ".jpeg"):
        _raster(path, r, width_mm)
    return r


_DATA_URI = re.compile(rb"data:[\w/+.-]+;base64,([A-Za-z0-9+/=\s]+)")


def _provenance(raw, path):
    """C2PA markers in the file; for SVG, look inside embedded images (base64 text itself can spell 'c2pa').
    Byte scan always; the official c2patool too when installed (reads the manifest store properly)."""
    blobs = [raw]
    if path.lower().endswith(".svg"):
        import base64
        blobs = [base64.b64decode(b"".join(m.group(1).split())) for m in _DATA_URI.finditer(raw)]
        blobs.append(_DATA_URI.sub(b"data:,", raw))
    if any(k in b.lower() for b in blobs for k in PROVENANCE):
        return True
    return any(_c2patool(b, os.path.splitext(path)[1] if b is raw else None) for b in blobs)


C2PA_MAGIC = ((b"\x89PNG", ".png"), (b"\xff\xd8", ".jpg"), (b"%PDF", ".pdf"), (b"RIFF", ".webp"), (b"II*\x00", ".tif"),
              (b"MM\x00*", ".tif"))


def c2patool_exe():
    import shutil
    for c in (os.environ.get("FIGKIT_C2PATOOL"), os.path.expanduser("~/apps/c2patool/c2patool"),
              shutil.which("c2patool")):
        if c and os.path.exists(c):
            return c
    return None


def _c2patool(data, ext=None):
    """True if c2patool finds a manifest store in these bytes; False if none or the tool is absent."""
    exe = c2patool_exe()
    ext = ext or next((e for m, e in C2PA_MAGIC if data.startswith(m)), ".svg" if b"<svg" in data[:2000] else None)
    if not exe or not ext:
        return False
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "probe" + ext)
        with open(f, "wb") as fh:
            fh.write(data)
        try:
            p = subprocess.run([exe, f], capture_output=True, text=True, timeout=60, errors="replace")
        except (OSError, subprocess.TimeoutExpired):
            return False
    return p.returncode == 0 and "manifest" in p.stdout.lower()


def _size_mm(val):
    m = re.match(r"([\d.]+)\s*(pt|mm|px|in|cm)?", val or "")
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2) or "px"
    return {"pt": v / PT_PER_MM, "mm": v, "px": v * 25.4 / 96, "in": v * 25.4, "cm": v * 10}[u]


def _svg(s, r, width_mm, max_h, min_pt, min_line, allow_raster, ppt):
    head = re.search(r"<svg\b[^>]*>", s)
    head = head.group(0) if head else ""
    w = re.search(r'\bwidth="([^"]+)"', head)
    h = re.search(r'\bheight="([^"]+)"', head)
    w_mm, h_mm = _size_mm(w.group(1)) if w else None, _size_mm(h.group(1)) if h else None
    if w_mm:
        r["info"]["size_mm"] = [round(w_mm, 1), round(h_mm or 0, 1)]
        if width_mm and abs(w_mm - width_mm) > 0.5:
            r["errors"].append(f"width {w_mm:.1f} mm, expected {width_mm} (bbox_inches='tight'?)")
        if h_mm and h_mm > max_h:
            r["errors"].append(f"height {h_mm:.1f} mm > {max_h} mm")
    else:
        r["warnings"].append("no absolute width/height on <svg>: print size undefined")
    k = 1.0                       # user unit -> pt (draw.io: viewBox in px, size in pt)
    vb = re.search(r'viewBox="[\d.\-]+[\s,]+[\d.\-]+[\s,]+([\d.]+)', head)
    if vb and w_mm and float(vb.group(1)) > 0:
        k = w_mm * PT_PER_MM / float(vb.group(1))
    n_text = s.count("<text")
    r["info"]["text_objects"] = n_text
    if n_text == 0:
        r["errors"].append("no <text>: text was converted to outlines (not editable)")
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)(?:px|pt)?", s)]
    sizes += [float(x) for x in re.findall(r"\bfont:\s*(?:[a-z]+\s+)*([\d.]+)px", s)]
    sizes += [float(x) for x in re.findall(r'font-size="([\d.]+)', s)]
    sizes = [round(v * k, 2) for v in sizes]
    if sizes:
        r["info"]["font_pt"] = [min(sizes), max(sizes)]
        if min(sizes) < min_pt:
            r["errors"].append(f"text {min(sizes):g} pt < {min_pt} pt")
    widths = [round(float(x) * k, 3) for x in re.findall(r'stroke-width[:=]\s*"?([\d.]+)', s) if float(x) > 0]
    if widths:
        r["info"]["thinnest_line_pt"] = min(widths)
        if min(widths) < min_line:
            r["errors"].append(f"line {min(widths):g} pt < {min_line} pt (vanishes in print)")
    n_img = s.count("<image")
    if n_img and not allow_raster:
        r["warnings"].append(f"{n_img} embedded raster image(s)")
    if ppt:
        bad = [t[1:] for t in PPT_UNSAFE if t in s]
        if bad:
            r["errors"].append("not PPT-convertible: uses " + ", ".join(bad))
        r["info"]["ppt_convertible"] = not bad
    own = re.sub(r"<svg\b.*?</svg>", "", s[s.find(head) + len(head):], flags=re.S)   # placed panels: not hand-edited
    long_floats = len(re.findall(r"\d+\.\d{4,}", own))
    if long_floats > 50 and "matplotlib" not in s[:3000].lower():   # hand-written SVG only
        r["warnings"].append(f"{long_floats} long decimals (round coordinates to 1 place for hand editing)")


def _pdf(path, r, width_mm):
    try:
        from pypdf import PdfReader
    except ImportError:
        r["warnings"].append("pypdf not installed: PDF not checked")
        return
    page = PdfReader(path).pages[0]
    w_mm = float(page.mediabox.width) / PT_PER_MM
    h_mm = float(page.mediabox.height) / PT_PER_MM
    r["info"]["size_mm"] = [round(w_mm, 1), round(h_mm, 1)]
    if width_mm and abs(w_mm - width_mm) > 0.5:
        r["errors"].append(f"width {w_mm:.1f} mm, expected {width_mm}")
    fonts = []
    res = page.get("/Resources", {})
    for key, ref in (res.get("/Font", {}) or {}).items():
        f = ref.get_object()
        sub, name = str(f.get("/Subtype")), str(f.get("/BaseFont"))
        desc = f.get("/FontDescriptor")
        if desc is None and "/DescendantFonts" in f:
            desc = f["/DescendantFonts"][0].get_object().get("/FontDescriptor")
        desc = desc.get_object() if desc is not None else {}
        embedded = any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))
        fonts.append(name.lstrip("/"))
        if sub == "/Type3":
            r["errors"].append(f"Type 3 font {name} (journals reject; pdf.fonttype must be 42)")
        elif not embedded:
            r["errors"].append(f"font {name} not embedded")
    r["info"]["fonts"] = fonts


def _raster(path, r, width_mm):
    try:
        from PIL import Image
    except ImportError:
        return
    with Image.open(path) as im:
        px = im.size
        r["info"]["pixels"] = list(px)
        if im.mode == "CMYK":
            r["warnings"].append("CMYK image: most journals want RGB")
    if width_mm:
        ppi = px[0] / (width_mm / 25.4)
        r["info"]["ppi_at_width"] = round(ppi)
        if ppi < 300:
            r["errors"].append(f"{ppi:.0f} ppi at {width_mm} mm wide (< 300)")


def check(paths, **kw):
    results = [check_file(p, **kw) for p in paths]
    return {"ok": not any(x["errors"] for x in results), "files": results}
