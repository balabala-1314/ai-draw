"""Journal figure sizes (mm). Confirm in the journal's author guide before submitting."""

JOURNALS = {
    # name: column widths, max height, default text size (pt)
    "nature":   {"widths": {"single": 89, "onehalf": 120, "double": 183}, "max_h": 170, "pt": 7},
    "elsevier": {"widths": {"single": 90, "onehalf": 140, "double": 190}, "max_h": 240, "pt": 7},
    "acs":      {"widths": {"single": 82.5, "double": 178}, "max_h": 240, "pt": 7},
    "wiley":    {"widths": {"single": 85, "double": 175}, "max_h": 230, "pt": 7},
    "rsc":      {"widths": {"single": 83, "double": 171}, "max_h": 233, "pt": 7},
    # thesis / slides: no column grid, sensible defaults
    "thesis":   {"widths": {"single": 150, "double": 150, "half": 75}, "max_h": 230, "pt": 9},
    "slide":    {"widths": {"single": 160, "double": 254}, "max_h": 143, "pt": 14},
}

DEFAULT = "nature"


def width_mm(journal=DEFAULT, width="single"):
    """`width` is a column name ('single', 'double', ...) or a number in mm."""
    if isinstance(width, (int, float)):
        return float(width)
    j = JOURNALS[journal]
    if width not in j["widths"]:
        raise ValueError(f"{journal} has widths {list(j['widths'])}, not {width!r}")
    return float(j["widths"][width])
