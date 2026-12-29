"""figkit — print-ready, editable, watermark-free figures rendered on the user's own machine."""
from .core import MM, figure, panel_labels, save, setup
from .presets import JOURNALS, width_mm

__version__ = "0.3.0"
__all__ = ["MM", "figure", "panel_labels", "save", "setup", "JOURNALS", "width_mm"]
