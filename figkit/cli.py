"""figcall — render and check figures on the user's machine (called over `ssh host-b` by a Claude session on the user's computer).

    figcall help | version | doctor                            doctor = what works on this machine
    figcall api [parts | svg | fk | chem | drawio | blender | parts.droplet]   real signatures + one-line docs
    figcall new <name> [--kind plot|schematic|structure|composite|blender|drawio]
                       [--journal nature] [--width single]     start a figure folder from a template
    figcall render <name | path/to/script.py>                 run the script, check outputs, make a preview
                   [--draft] [--wait]                         Blender scripts run in the background by default
    figcall status <name>                                      state of a background render (result when done)
    figcall look <name> [--region x0,y0,x1,y1]                 the figure as a small base64 JPEG (zoom: fractions)
    figcall check <file>... [--width-mm 89] [--ppt] [--allow-raster]   --ppt: also check the SVG converts to
                                                               PowerPoint shapes (a check; no .pptx is made)
    figcall list                                               figure folders
    figcall presets                                            journal widths

Output is one JSON object on stdout. Figures live in $FIGKIT_HOME (one folder per figure).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

from . import check as checker
from . import presets

OUT_EXT = (".svg", ".pdf", ".png", ".tif", ".tiff", ".eps", ".drawio", ".blend")


def home():
    h = os.environ.get("FIGKIT_HOME")
    if not h:
        h = "/mnt/d/02_AI/Figures" if os.path.isdir("/mnt/d") else os.path.expanduser("~/figures")
    os.makedirs(h, exist_ok=True)
    return h


def emit(obj, code=0):
    line = json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"
    sys.stdout.flush()
    sys.stdout.buffer.write(line.encode("utf-8"))           # UTF-8 whatever the console code page
    sys.stdout.flush()
    sys.exit(code)


def cmd_new(a):
    from .templates import KINDS
    if not re.fullmatch(r"[\w.\-]+", a.name):
        emit({"ok": False, "error": "name: letters, digits, _ - . only (it becomes a folder and file name)"}, 2)
    d = os.path.join(home(), a.name)
    os.makedirs(d, exist_ok=True)
    s = os.path.join(d, a.name + ".py")
    created = not os.path.exists(s)
    if created:
        with open(s, "w", encoding="utf-8", newline="\n") as f:
            f.write(KINDS[a.kind].format(name=a.name, journal=a.journal, width=a.width))
    readme = os.path.join(d, "README.md")
    if not os.path.exists(readme):
        with open(readme, "w", encoding="utf-8", newline="\n") as f:
            f.write(README.format(name=a.name, kind=a.kind))
    emit({"ok": True, "dir": d, "script": s, "readme": readme, "created": created, "kind": a.kind,
          "next": f"edit {s}, then ~/bin/figcall render {a.name}; fill in README.md before handing over"})


README = """# {name}

<!-- 交付前填好：每节一两句，没有的写“无”。 -->

**内容**：这张图说明什么（每个面板一句）。

**文件**（定稿 = 本目录下的 `{name}.*`；`panels/` 里是拼图用的中间面板，不单独交付）

| 文件 | 用途 | 在哪改 |
|---|---|---|
| `{name}.svg` | 矢量定稿 | Illustrator；或 PPT 插入后「转换为形状」 |
| `{name}.pdf` | 投稿 / 打印 | 不直接改，改脚本重渲 |
| `{name}.png` | 600 dpi 位图 | 不直接改 |
| `{name}.py` | 生成脚本（{kind}） | 改数据 / 文字后 `~/bin/figcall render {name}` |

**数据来源**：CSV 文件名、出处（实验 / 文献 DOI）。

**处理步骤**：归一化、平滑、扣背景、拟合模型（无则写“未处理”）。

**误差棒**：SD / SEM / 95% CI，n = ？（无则删去）

**AI 辅助声明**（示意图类，图注用）：Schematic layout drafted as code with the assistance of figkit; all
elements were edited and verified by the authors.
"""


LOOK_MAX = 36000     # base64 grows by 1/3 -> ~48 KB of JSON: small enough to pass through a shell / tool result


def cmd_look(a):
    """The rendered figure as a small JPEG in the output (base64): one command, no file transfer.
    --region x0,y0,x1,y1 (fractions of width/height) zooms into a part, e.g. to read small labels."""
    import base64
    import io
    from PIL import Image
    d = os.path.join(home(), a.target)
    cands = [os.path.join(d, a.target + ".png")] + sorted(
        os.path.join(d, f) for f in os.listdir(d) if f.endswith(".png") and ".preview." not in f) \
        if os.path.isdir(d) else [a.target]
    src = next((c for c in cands if os.path.exists(c)), None)
    if not src:
        emit({"ok": False, "error": f"no PNG for {a.target}; render it first"}, 2)
    with Image.open(src) as im:
        im = im.convert("RGB")
        full = im.size
        if a.region:
            x0, y0, x1, y1 = (float(t) for t in a.region.split(","))
            im = im.crop((int(x0 * full[0]), int(y0 * full[1]), int(x1 * full[0]), int(y1 * full[1])))
        im.thumbnail((a.max_px, a.max_px))
        data = b""
        while True:
            for q in (85, 75, 60, 45):
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=q, optimize=True)
                data = buf.getvalue()
                if len(data) <= LOOK_MAX:
                    break
            if len(data) <= LOOK_MAX or min(im.size) < 200:
                break
            im = im.resize((im.width * 3 // 4, im.height * 3 // 4))
    emit({"ok": True, "file": src, "full_px": list(full), "shown_px": list(im.size), "region": a.region,
          "jpeg_base64": base64.b64encode(data).decode()})


def cmd_doctor(a):
    """What this machine can do right now (run when something fails)."""
    from . import __version__, drawio, fonts
    rep = {"figkit": __version__, "home": home(), "python": sys.version.split()[0]}
    for mod in ("matplotlib", "rdkit", "cairosvg", "resvg_py", "pypdf", "PIL"):
        try:
            m = __import__(mod)
            rep[mod] = getattr(m, "__version__", "ok")
        except Exception as e:
            rep[mod] = f"MISSING ({type(e).__name__})"
    fonts.register()
    rep["fonts"] = {f: fonts.available(f) for f in ("Arial", "Microsoft YaHei", "Times New Roman")}
    rep["blender"] = _blender_exe() or "MISSING"
    rep["drawio"] = drawio.exe() or "MISSING"
    rep["pdf_from_svg"] = _cairo_ok()
    rep["c2patool"] = checker.c2patool_exe() or "absent (C2PA byte scan only)"
    rep["ok"] = not any(str(v).startswith("MISSING") for v in rep.values()) and all(rep["fonts"].values() or [False])
    emit(rep, 0 if rep["ok"] else 1)


def _cairo_ok():
    try:
        import cairosvg  # noqa: F401
        return True
    except Exception:
        return False


def _resolve(target):
    if target.endswith(".py") and os.path.exists(target):
        return os.path.abspath(target)
    d = os.path.join(home(), target)
    s = os.path.join(d, target + ".py")
    if os.path.exists(s):
        return s
    if os.path.exists(os.path.join(d, target + ".drawio")):      # a diagram with no script: just export it
        return os.path.join(d, target + ".drawio")
    emit({"ok": False, "error": f"no script {s}; use `~/bin/figcall new {target}` first"}, 2)


def _preview(outputs, d, name):
    """Small PNG for the caller to look at (not a deliverable)."""
    pngs = [p for p in outputs if p.endswith(".png") and ".preview." not in p]
    src = next((p for p in pngs if os.path.basename(p) == name + ".png"), pngs[0] if pngs else None)
    if not src:
        return None
    try:
        from PIL import Image
        with Image.open(src) as im:
            im = im.convert("RGB")
            im.thumbnail((1000, 1000))
            p = os.path.join(d, name + ".preview.png")
            im.save(p, optimize=True)
            return p
    except Exception:
        return None


def _blender_exe():
    for c in (os.environ.get("FIGKIT_BLENDER"), os.path.expanduser("~/apps/blender/blender"),
              shutil.which("blender")):
        if c and os.path.exists(c):
            return c
    return None


def do_render(script, a):
    """Run one figure script and check what it wrote. Returns (result dict, exit code)."""
    d, name = os.path.dirname(script), os.path.splitext(os.path.basename(script))[0]
    t0 = time.time() - 1
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # so the script can `import figkit`
    env = dict(os.environ, MPLBACKEND="Agg", FIGKIT_DRAFT="1" if a.draft else "0",
               PYTHONPATH=os.pathsep.join(filter(None, [root, os.environ.get("PYTHONPATH")])))
    if script.endswith(".drawio"):
        cmd = None
    elif _is_blender(script):
        exe = _blender_exe()
        if not exe:
            return {"ok": False, "error": "Blender not installed on this machine"}, 2
        cmd = [exe, "-b", "--factory-startup", "--python-exit-code", "1",
               "--python-expr", f"import sys; sys.path.insert(0, {root!r})", "-P", script]
        timeout = a.timeout or 1800
    else:
        cmd = [sys.executable, script]
        timeout = a.timeout or 120
    if cmd is None:
        p = subprocess.CompletedProcess([], 0, "", "")
        os.utime(script)                         # counts as a fresh output
    else:
        try:
            p = subprocess.run(cmd, cwd=d, env=env, capture_output=True, text=True, timeout=timeout,
                               errors="replace")
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"script ran over {timeout}s"}, 1
        if p.returncode != 0:
            return {"ok": False, "error": "script failed", "stderr": (p.stderr or p.stdout)[-1500:]}, 1
    for dio in [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".drawio")
                and os.path.getmtime(os.path.join(d, f)) >= t0]:
        from . import drawio
        _, err = drawio.export(dio)
        if err:
            return {"ok": False, "error": err}, 1
    pan = os.path.join(d, "panels")                # intermediate panels of a composite live here
    found = [os.path.join(d, f) for f in os.listdir(d)]
    found += [os.path.join(pan, f) for f in os.listdir(pan)] if os.path.isdir(pan) else []
    outputs = sorted(f for f in found if f.lower().endswith(OUT_EXT) and ".preview." not in f
                     and os.path.getmtime(f) >= t0)
    if not outputs:
        return {"ok": False, "error": "script ran but wrote no figure files", "stdout": p.stdout[-500:]}, 1

    def fresh_json(suffix):
        f = os.path.join(d, name + suffix)
        if os.path.exists(f) and os.path.getmtime(f) >= t0:
            return json.load(open(f, encoding="utf-8"))
        return None

    def fresh_json_for(path):                    # width of a panel written by fk.save / Canvas.save
        for suf in (".build.json", ".lint.json"):
            f = os.path.splitext(path)[0] + suf
            if os.path.exists(f) and os.path.getmtime(f) >= t0:
                return (json.load(open(f, encoding="utf-8")).get("size_mm") or [0])[0]
        return 0

    build = fresh_json(".build.json")            # matplotlib (fk.save) or Blender (fb.render)
    lint = fresh_json(".lint.json")              # hand-built schematic (svg.Canvas.save)
    width = (build or lint or {}).get("size_mm", [0])[0] or 0
    flat = bool(lint and not lint.get("effects") and not lint.get("complex"))
    ppt = a.ppt or flat                          # flat schematics must convert to PPT shapes
    raster_ok = a.allow_raster or bool(lint and lint.get("raster"))   # a placed render/micrograph is intended
    files = [o for o in outputs if not o.endswith((".drawio", ".blend"))]
    main = [o for o in files if os.path.splitext(os.path.basename(o))[0] == name]
    res = checker.check(main or files, width_mm=width, ppt=ppt, allow_raster=raster_ok)
    out_ppt = ppt and any(o.endswith(".svg") for o in (main or files))
    for o in files:                              # intermediate panels: checked at their own size
        if o in (main or files):
            continue
        own = fresh_json_for(o)
        res["files"].append(checker.check_file(o, width_mm=own, allow_raster=True))
    res["ok"] = not any(f["errors"] for f in res["files"])
    ok = res["ok"]
    out = {"ok": ok, "dir": d, "outputs": [os.path.relpath(o, d).replace(os.sep, "/") for o in outputs],
           "preview": _preview(outputs, d, name), "check": res["files"]}
    if out_ppt:
        out["ppt"] = "SVG checked for PowerPoint 转换为形状 (no .pptx is made)"
    if build and "blender" in build:
        out["render"] = {k: build[k] for k in ("blender", "backend", "samples", "pixels", "draft") if k in build}
        if build.get("draft"):
            out["note"] = "draft render (150 dpi, few samples): fine for layout; render again without --draft"
            for f in res["files"]:                  # low ppi is expected in a draft
                low = [e for e in f["errors"] if "ppi" in e]
                f["errors"] = [e for e in f["errors"] if e not in low]
                f["warnings"] += low
            out["ok"] = ok = not any(f["errors"] for f in res["files"])
    issues = (lint or {}).get("issues") or (build or {}).get("issues") or []
    out["layout"] = issues                      # [] = checked, nothing off the canvas or colliding
    if issues:
        out["ok"] = ok = False
    review = list((build or {}).get("review", []))   # advisory: fix or consciously keep; never fails the render
    for o in files:                              # matplotlib panels placed into a composite
        b = os.path.splitext(o)[0] + ".build.json"
        if o.endswith(".svg") and o not in main and os.path.exists(b) and os.path.getmtime(b) >= t0:
            review += [f"{os.path.basename(o)}: {x}" for x in json.load(open(b, encoding="utf-8")).get("review", [])]
    if build and "review" in build or review:
        out["review"] = review
    if p.stdout.strip() and not _is_blender(script):
        out["stdout"] = p.stdout[-300:]
    return out, 0 if ok else 1


def _is_blender(script):
    try:
        return bool(re.search(r"^\s*import bpy|^\s*from figkit import blender", open(script, encoding="utf-8").read(), re.M))
    except OSError:
        return False


def _job_file(script):
    return os.path.splitext(script)[0] + ".job.json"


def cmd_render(a):
    script = _resolve(a.target)
    if a.wait or not (a.background or _is_blender(script)):
        out, code = do_render(script, a)
        emit(out, code)
    # long job (Blender): run detached, answer at once
    jf = _job_file(script)
    log = os.path.splitext(script)[0] + ".job.log"
    with open(jf, "w", encoding="utf-8") as f:
        json.dump({"state": "running", "started": time.time()}, f)
    args = [sys.executable, "-m", "figkit", "_job", script] + (["--draft"] if a.draft else []) \
        + (["--ppt"] if a.ppt else []) + (["--allow-raster"] if a.allow_raster else []) \
        + (["--timeout", str(a.timeout)] if a.timeout else [])
    with open(log, "w") as lf:
        subprocess.Popen(args, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True,
                         cwd=os.path.dirname(script))
    name = os.path.splitext(os.path.basename(script))[0]
    emit({"ok": True, "state": "running", "poll": f"~/bin/figcall status {name}",
          "hint": "Blender renders take ~0.5-5 min; poll every 20-30 s (use --draft first for layout)"})


def cmd_job(a):
    out, code = do_render(os.path.abspath(a.target), a)
    out["state"] = "done"
    out["finished"] = time.time()
    with open(_job_file(os.path.abspath(a.target)), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    sys.exit(code)


def cmd_status(a):
    script = _resolve(a.target)
    jf = _job_file(script)
    if not os.path.exists(jf):
        emit({"ok": False, "error": "no background job for this figure"}, 2)
    st = json.load(open(jf, encoding="utf-8"))
    if st.get("state") == "running":
        st["elapsed_s"] = round(time.time() - st["started"])
        log = os.path.splitext(script)[0] + ".job.log"
        if os.path.exists(log):
            tail = open(log, encoding="utf-8", errors="replace").read()[-2000:]
            prog = re.findall(r"Sample \d+/\d+", tail)
            st["progress"] = prog[-1] if prog else None
        emit(st)
    emit(st, 0 if st.get("ok") else 1)


def cmd_check(a):
    res = checker.check(a.files, width_mm=a.width_mm, ppt=a.ppt, allow_raster=a.allow_raster)
    emit(res, 0 if res["ok"] else 1)


def cmd_list(a):
    h = home()
    emit({"home": h, "figures": sorted(f for f in os.listdir(h) if os.path.isdir(os.path.join(h, f)))})


def cmd_presets(a):
    emit({k: v for k, v in presets.JOURNALS.items()})


def main(argv=None):
    ap = argparse.ArgumentParser(prog="figcall", add_help=False)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("help")
    n = sub.add_parser("new")
    n.add_argument("name")
    n.add_argument("--journal", default=presets.DEFAULT, choices=list(presets.JOURNALS))
    n.add_argument("--width", default="single")
    n.add_argument("--kind", default="plot", choices=["plot", "schematic", "structure", "composite", "blender",
                                                       "drawio"])
    sub.add_parser("doctor")
    lk = sub.add_parser("look")
    lk.add_argument("target")
    lk.add_argument("--region", default=None, help="x0,y0,x1,y1 as fractions, e.g. 0,0,0.5,0.5")
    lk.add_argument("--max-px", type=int, default=1200)
    sub.add_parser("version")
    ap_ = sub.add_parser("api")
    ap_.add_argument("target", nargs="?")
    r = sub.add_parser("render")
    j = sub.add_parser("_job")
    for p in (r, j):
        p.add_argument("target")
        p.add_argument("--timeout", type=int, default=0)
        p.add_argument("--draft", action="store_true", help="Blender: 150 dpi, few samples")
    r.add_argument("--wait", action="store_true", help="run in the foreground even for Blender")
    r.add_argument("--background", action="store_true", help="run detached even for matplotlib/SVG")
    st = sub.add_parser("status")
    st.add_argument("target")
    for p in (r, j, c := sub.add_parser("check")):
        p.add_argument("--ppt", action="store_true", help="SVG must convert to PowerPoint shapes")
        p.add_argument("--allow-raster", action="store_true")
    c.add_argument("files", nargs="+")
    c.add_argument("--width-mm", type=float, default=0)
    sub.add_parser("list")
    sub.add_parser("presets")
    a = ap.parse_args(argv)
    if a.cmd in (None, "help"):
        sys.stdout.write(__doc__)
        return
    if a.cmd == "version":
        from . import __version__
        emit({"figkit": __version__})
    if a.cmd == "api":
        from .api import api
        res = api(a.target)
        emit(res, 1 if res.get("ok") is False else 0)
    {"new": cmd_new, "render": cmd_render, "_job": cmd_job, "status": cmd_status, "check": cmd_check,
     "list": cmd_list, "presets": cmd_presets, "doctor": cmd_doctor, "look": cmd_look}[a.cmd](a)


if __name__ == "__main__":
    main()
