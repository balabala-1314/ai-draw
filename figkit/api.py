"""`figcall api [module | module.name]` — real signatures + one-line docs, read from the source (no imports,
so it works for the Blender module too and stays in sync with the code)."""
import ast
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# module -> (file, how a script imports it, classes whose public methods count)
MODULES = {
    "fk": ("core.py", "import figkit as fk", ()),
    "svg": ("svg.py", "from figkit import svg   # d = svg.Canvas(...)", ("Canvas",)),
    "parts": ("parts.py", "from figkit import parts   # parts.x(d, ...), d = svg.Canvas", ()),
    "chem": ("chem.py", "from figkit import chem", ("Structure",)),
    "drawio": ("drawio.py", "from figkit import drawio   # g = drawio.Diagram(...)", ("Diagram",)),
    "blender": ("blender.py", "from figkit import blender as fb   # inside a bpy script", ()),
}
SKIP = {"core.py": {"MM"}, "svg.py": {"text_width", "render_png", "render_pdf"}, "drawio.py": {"exe", "export", "clean_svg"},
        "blender.py": {"gpu"}}


def _sig(fn, method=False):
    a = fn.args
    args = a.posonlyargs + a.args
    if method and args and args[0].arg == "self":
        args = args[1:]
    defs = [None] * (len(args) - len(a.defaults)) + list(a.defaults)
    parts = [x.arg if d is None else f"{x.arg}={ast.unparse(d)}" for x, d in zip(args, defs)]
    if a.vararg:
        parts.append("*" + a.vararg.arg)
    elif a.kwonlyargs:
        parts.append("*")
    parts += [x.arg if d is None else f"{x.arg}={ast.unparse(d)}" for x, d in zip(a.kwonlyargs, a.kw_defaults)]
    if a.kwarg:
        parts.append("**" + a.kwarg.arg)
    return f"{fn.name}({', '.join(parts)})"


def _doc(node):
    d = ast.get_docstring(node) or ""
    return " ".join(d.split("\n\n")[0].split())


def describe(module):
    f, how, classes = MODULES[module]
    tree = ast.parse(open(os.path.join(HERE, f), encoding="utf-8").read())
    out = {"import": how}
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and not n.name.startswith("_") and n.name not in SKIP.get(f, ()):
            out[_sig(n)] = _doc(n)
        elif isinstance(n, ast.ClassDef) and n.name in classes:
            init = next((m for m in n.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"), None)
            head = _sig(init, True).replace("__init__", n.name) if init else n.name + "()"
            out[head] = _doc(n) or (_doc(init) if init else "")
            for m in n.body:
                if isinstance(m, ast.FunctionDef) and not m.name.startswith("_"):
                    out["." + _sig(m, True)] = _doc(m)
    return out


def api(target=None):
    """All modules, one module ('parts'), or one name ('parts.droplet', 'svg.text')."""
    if not target:
        return {m: describe(m) for m in MODULES}
    mod, _, name = target.partition(".")
    mod = {"core": "fk", "figkit": "fk", "fb": "blender"}.get(mod, mod)
    if mod not in MODULES:
        return {"ok": False, "error": f"unknown module {mod!r}; one of {', '.join(MODULES)}"}
    d = describe(mod)
    if not name:
        return {mod: d}
    hits = {k: v for k, v in d.items() if k.lstrip(".").split("(")[0] == name}
    return {mod: hits} if hits else {"ok": False, "error": f"{mod} has no {name!r}", "names": [
        k.lstrip(".").split("(")[0] for k in d if k != "import"]}
