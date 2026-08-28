"""Registry of screens the API can render, keyed by id."""

from collections.abc import Callable
from dataclasses import dataclass

from weatherbit.airnow_aqi import AqiResult
from weatherbit.graphics.dashboard import draw_dashboard
from weatherbit.graphics.dashboard_alt import draw_dashboard_alt
from weatherbit.noaa.noaa_weather import WeatherResult

DrawFn = Callable[[AqiResult, WeatherResult], bytes]


@dataclass(frozen=True)
class ScreenSpec:
    id: str
    label: str
    draw: DrawFn


_SCREENS = [
    ScreenSpec("dashboard", "Dashboard", draw_dashboard),
    ScreenSpec("dashboard_alt", "Dashboard (alt)", draw_dashboard_alt),
]

SCREENS: dict[str, ScreenSpec] = {screen.id: screen for screen in _SCREENS}

DEFAULT_SCREEN = "dashboard"
