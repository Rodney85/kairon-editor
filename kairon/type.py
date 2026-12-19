"""Type: the house fonts, measured from the real files, so every word can be placed and moved on its own."""
from __future__ import annotations

from functools import lru_cache

from fontTools.ttLib import TTFont

from .media import ROOT

FONTS = ROOT / "graphics" / "remotion" / "public" / "fonts"
FILES = {"Poppins SemiBold": "Poppins-SemiBold.ttf", "Poppins Medium": "Poppins-Medium.ttf", "Poppins ExtraBold": "Poppins-ExtraBold.ttf",
         "Instrument Serif": "InstrumentSerif-Italic.ttf", "Pinyon Script": "PinyonScript-Regular.ttf", "Anton": "Anton-Regular.ttf",
         "Caveat Brush": "CaveatBrush-Regular.ttf"}


@lru_cache
def _font(name: str) -> tuple:
    f = TTFont(FONTS / FILES[name])
    o, upm = f["OS/2"], f["head"].unitsPerEm
    return f.getBestCmap(), f["hmtx"], upm, (o.usWinAscent + o.usWinDescent) / upm, (o.usWinAscent - o.usWinDescent) / 2 / upm, \
        (getattr(o, "sxHeight", 0) or upm * 0.5) / upm


def ass_size(name: str, em: float) -> int:
    """Subtitle renderers size a font by its line, not its em; this makes sizes mean the same for every font."""
    return round(em * _font(name)[3])


def width(name: str, em: float, text: str) -> float:
    cmap, hmtx, upm, *_ = _font(name)
    return sum(hmtx[cmap.get(ord(c), ".notdef")][0] for c in text) * em / upm


def centre(name: str, em: float, baseline: float) -> float:
    """The y to give a centred (an5) line so its letters stand on `baseline`."""
    return baseline - _font(name)[4] * em


def x_height(name: str, em: float) -> float:
    return _font(name)[5] * em


def family(name: str) -> str:
    return name.rsplit(" ", 1)[0] if name.split(" ")[-1] in ("Medium", "SemiBold", "ExtraBold", "Bold", "Regular") else name
