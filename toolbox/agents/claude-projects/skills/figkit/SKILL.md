---
name: figkit
description: Render a publication-ready, editable, watermark-free figure on the user's own machine via `figcall` on the SSH host host-b — data plots, schematics / mechanism figures, reaction schemes and chemical structures (SMILES, ChemDraw), multi-panel figures, flowcharts (draw.io), photoreal renders (Blender). Use when the user wants a final / formal figure (定稿、定稿出图、出版用图、投稿用图、正式图、矢量图、论文图、答辩图、示意图、机理图、结构式、反应式、流程图、拼图、渲染图). Not for exploratory or report figures: plot those in your own sandbox as usual.
---

# figkit — final figures rendered on the user's machine (`~/bin/figcall` on SSH host `host-b`)

**Why there:** image files made in a cloud sandbox and handed over carry C2PA "Content Credentials" (made-by-AI
metadata). Figures rendered on host-b are clean, with the user's real fonts and GPU. The user takes the files from
their own disk: `D:\02_AI\Figures\<name>\` (one folder per figure, on the machine host-b runs on). Never try to strip
provenance metadata from a file.

**Where it works:** in a session whose shell can `ssh host-b` (the user's own computer; check with
`ssh host-b '~/bin/figcall version'`). Every `~/bin/figcall …` below runs as `ssh host-b '~/bin/figcall …'`.
A cloud session cannot reach host-b: say so and ask the user to run the figure from a thread on their own computer;
don't fall back to rendering a final figure in the cloud.

## Workflow

1. Agree the content with the user first (what each panel says; for structures, the exact compounds).
2. `~/bin/figcall new <name> --kind <kind> [--journal nature] [--width single|double|<mm>]` → a starting script that
   already renders, showing the kind's main calls, + a Chinese `README.md` skeleton (never overwrites a script).
3. Edit `<name>.py`. For any helper, read its real signature and one-line doc first:
   `~/bin/figcall api <module>` or `api <module>.<function>` (modules: `fk`, `svg`, `parts`, `chem`, `drawio`,
   `blender`; `api` alone = everything, ~12 KB). This file does not list them.
4. `~/bin/figcall render <name>` → JSON with `ok`, `errors`, `warnings`, `layout` (text off the canvas / colliding;
   `[]` = clean). `ok:false` → fix and render again; a failing script returns its traceback. Plots also get `review`:
   advice, never a failure (colour-blind clashes, rainbow colormaps, axes without unit, missing legend or panel
   letters). Fix each, or keep it on purpose and say so.
5. Look before telling the user it's done: `ssh host-b '~/bin/figcall look <name>' > look.json`, decode
   `jpeg_base64` into a local file and open it as an image (redirect to a file: the output is ~48 KB).
   `--region 0,0,0.5,0.5` (fractions x0,y0,x1,y1) zooms in to read small labels.
6. Fill in `README.md`, then tell the user where the files are and which to edit where (Rules).

**Files in and out:** the figure folder is `/mnt/d/02_AI/Figures/<name>/` on host-b. Write a script or table locally,
then `ssh host-b 'cat > /mnt/d/02_AI/Figures/<name>/<name>.py' < local.py` (no nested quoting); other files:
`scp <file> host-b:/mnt/d/02_AI/Figures/<name>/`. `D:\X` on that machine is `/mnt/d/X`. Read back with
`ssh host-b 'cat <path>' > local`. Final files are `<name>.*`; intermediate panels go in `panels/`.

| kind | for | output |
|---|---|---|
| `plot` | data figures (matplotlib; several panels via `fk.figure(..., ncols=)`) | SVG + PDF + 600-dpi PNG |
| `schematic` | mechanism / concept figures (SVG canvas in mm + parts library) | SVG (→ editable PPT shapes) + PDF + PNG |
| `structure` | reaction schemes, structures (RDKit, ACS 1996) | same as schematic |
| `composite` | panels of any kind placed on one canvas | SVG + PDF + PNG |
| `drawio` | workflows / flowcharts the user keeps editing | .drawio + SVG + PDF + PNG |
| `blender` | photoreal parts (glass, water, droplets, foam, metal) | PNG + .blend |

Other commands: `status <name>` (background renders), `check <file>... [--width-mm 89] [--ppt]` (`--ppt` checks an SVG
will convert to PowerPoint shapes; nothing makes a .pptx), `list`, `presets` (journal widths), `doctor` (what works on
this machine), `version`, `help`. Each answers in one JSON line within seconds; only Blender runs longer.

## Things the signatures don't tell you

- **Structures:** RDKit draws exactly what you pass (SMILES, or a .mol / .cdxml path keeping the ChemDraw layout);
  never draw rings or bonds by hand. If the user hasn't confirmed a structure, ask for the SMILES / ChemDraw file, or
  leave `parts.placeholder`. `scale` 0.7–0.8 suits multi-panel figures; ≥ 0.5 keeps labels ≥ 5 pt. For slides and
  homologous series see `api chem` (`line_pt`, `atom_colors="muted"`, `align="vinyl"` or a template, `halo_atoms`).
- **Schematics:** draw only the agreed content. AI-generated images may inspire layout, never chemistry. Numbers in
  a schematic are measured, or labelled 示意. Write sub/superscripts as Unicode (`SO₄²⁻`): they become real ones.
  For complex mechanism / cross-scale concept figures, follow [MECHANISM_WORKFLOW.md](MECHANISM_WORKFLOW.md):
  broad layout-exploration image-gen reference (short minimal labels allowed to guide layout) → optional tightened
  refinement → rebuild cleanly with Blender (3D base) + SVG / RDKit (editable chemistry, labels, and
  `proposed`/`possible` boundaries); never embed the generated raster in the final figure.
- **Composite:** make matplotlib panels at final size and place them unscaled. Placed SVGs stay vector with live text
  in SVG / PDF; a canvas with placed plots goes into PowerPoint as one picture (PPT can't convert their clip paths).
- **draw.io:** later edits happen in draw.io, not in the SVG. A user's own `<name>.drawio` in the folder renders too.
- **Blender:** runs in the background: `render` answers at once, poll `status <name>` every 20–30 s. Use `--draft`
  (~10 s) while setting camera and light, `look`, then render without it. Only the `fb.*` helpers, `bpy.data` and
  `bmesh`: no `bpy.ops` modelling or selection state (breaks in background mode). Labels go on top in a composite.
- **Disclosure** for an AI-assisted schematic, in the caption: *"Schematic layout drafted as code with the assistance
  of [tool, version]; all elements were edited and verified by the authors."* No generative-image tools for graphical
  abstracts; check the journal's policy (Springer Nature first).

## Rules

- **Design is yours / the approved draft's** — chart type, colours, layout, emphasis. Defaults are only defaults.
- Fixed: final print size (never `bbox_inches="tight"`), text ≥ 5 pt, lines ≥ 0.25 pt (prefer ≥ 0.5), honest data
  (bars from 0, processing written down, micrographs untouched), data read from CSV, not pasted in.
- `README.md` (Chinese) in the folder: data source, every processing step, error-bar type and n, fit model.
- Tell the user which file to edit where: SVG in Illustrator (text stays text) or PowerPoint (插入 → 转换为形状);
  `.drawio` in draw.io; `.blend` in Blender; data changes go in the script + render again.
- Something broken (missing tool, font, Blender): `~/bin/figcall doctor`, report what it says; don't work around it
  by rendering in a sandbox.
