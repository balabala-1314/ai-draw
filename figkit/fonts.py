"""Make the user's Windows fonts (Arial, Microsoft YaHei...) visible to matplotlib, also from WSL."""
import os

WINDOWS_FONT_DIRS = ["/mnt/c/Windows/Fonts", "C:/Windows/Fonts"]
WANTED = [
    "arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf",
    "times.ttf", "timesbd.ttf", "timesi.ttf",
    "msyh.ttc", "msyhbd.ttc", "simhei.ttf", "simsun.ttc",
]

LATIN = ["Arial", "Liberation Sans", "Helvetica", "DejaVu Sans"]
CJK = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "WenQuanYi Zen Hei"]

_done = False


def register():
    """Add the Windows fonts to matplotlib's font manager once. Returns the files added."""
    global _done
    if _done:
        return []
    _done = True
    from matplotlib import font_manager
    known = {os.path.basename(f.fname).lower() for f in font_manager.fontManager.ttflist}
    added = []
    for d in WINDOWS_FONT_DIRS:
        if not os.path.isdir(d):
            continue
        for name in WANTED:
            p = os.path.join(d, name)
            if name.lower() in known or not os.path.exists(p):
                continue
            try:
                font_manager.fontManager.addfont(p)
                added.append(p)
            except Exception:
                pass
        break
    return added


def available(family):
    from matplotlib import font_manager
    return any(f.name == family for f in font_manager.fontManager.ttflist)
