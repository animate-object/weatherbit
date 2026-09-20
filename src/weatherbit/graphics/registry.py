"""Registry of screens the API can render, keyed by id."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from weatherbit.airnow_aqi import AqiResult
from weatherbit.astral_data import AstralResult
from weatherbit.graphics.screens.aqi import draw_aqi_detail
from weatherbit.graphics.screens.dashboard import draw_dashboard
from weatherbit.noaa.noaa_weather import WeatherResult

DrawFn = Callable[[AqiResult, WeatherResult, AstralResult, datetime], bytes]


@dataclass(frozen=True)
class ScreenSpec:
    id: str
    label: str
    draw: DrawFn


_SCREENS = [
    ScreenSpec("dashboard", "Dashboard", draw_dashboard),
    ScreenSpec("aqi", "AQI Detail", draw_aqi_detail),
]

SCREENS: dict[str, ScreenSpec] = {screen.id: screen for screen in _SCREENS}

DEFAULT_SCREEN = "dashboard"


SCREEN_ORDER: tuple[str, ...] = tuple(screen.id for screen in _SCREENS)

ALL_SCREENS = "all"


class UnknownScreenError(ValueError):
    """Raised when a requested screen id isn't in the registry."""

    def __init__(self, screen_id: str) -> None:
        super().__init__(f"unknown screen: {screen_id}")
        self.screen_id = screen_id


def resolve_screens(param: str) -> list[ScreenSpec]:
    """Resolve a ``?screens`` value into the specs to render, in order.

    Accepts ``all`` — which yields every screen in canonical (``_SCREENS``)
    order — or a comma-delimited list of screen ids, which keeps the caller's
    order. Repeats are dropped, so a list renders each screen at most once.
    """
    requested = [part.strip() for part in param.split(",")]
    requested = [part for part in requested if part]

    if requested == [ALL_SCREENS]:
        return list(_SCREENS)

    resolved: list[ScreenSpec] = []
    seen: set[str] = set()
    for screen_id in requested:
        screen = SCREENS.get(screen_id)
        if screen is None:
            raise UnknownScreenError(screen_id)
        if screen_id not in seen:
            seen.add(screen_id)
            resolved.append(screen)

    return resolved
