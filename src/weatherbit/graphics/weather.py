"""Weather Icons font, addressed by glyph name (see ``glyphs.py``)."""

from __future__ import annotations

from datetime import datetime, time
from typing import Final

from weatherbit.graphics import fonts
from weatherbit.graphics.fonts import Loaded
from weatherbit.graphics.glyphs import GLYPHS
from weatherbit.noaa.day_summary import RankedPhenomenon

DAYTIME_START = time(6, 0)
DAYTIME_END = time(18, 0)


class Weather:
    SM: Final[Loaded] = fonts.load(fonts.ICON_FILE, fonts.SM)
    MD: Final[Loaded] = fonts.load(fonts.ICON_FILE, 24)
    LG: Final[Loaded] = fonts.load(fonts.ICON_FILE, fonts.LG)

    @staticmethod
    def glyph(name: str) -> str:
        try:
            return GLYPHS[name]
        except KeyError:
            raise KeyError(f"unknown weather glyph: {name!r}") from None


def is_daytime(now: datetime) -> bool:
    """Crude clock-hours heuristic -- no sunrise/sunset data available here."""
    return DAYTIME_START <= now.time() < DAYTIME_END


def glyph_for_now(phenomenon: RankedPhenomenon, now: datetime) -> str:
    """Like ``Weather.glyph``, but picks the day/night variant for ``clear``."""
    return glyph_for_weather(phenomenon, is_daytime(now))


def glyph_for_weather(phenomenon: RankedPhenomenon, is_am: bool):
    if phenomenon.name == "clear":
        return Weather.glyph("day-sunny" if is_am else "night-clear")
    return Weather.glyph(phenomenon.icon)
