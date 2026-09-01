"""Registry of screens the API can render, keyed by id."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from weatherbit.airnow_aqi import AqiResult
from weatherbit.astral_data import AstralResult
from weatherbit.graphics.dashboard_alt import draw_dashboard_alt
from weatherbit.noaa.noaa_weather import WeatherResult

DrawFn = Callable[[AqiResult, WeatherResult, AstralResult, datetime], bytes]


@dataclass(frozen=True)
class ScreenSpec:
    id: str
    label: str
    draw: DrawFn


_SCREENS = [
    ScreenSpec("dashboard", "Dashboard", draw_dashboard_alt),
    ScreenSpec("dashboard_alt", "Dashboard (alt)", draw_dashboard_alt),
]

SCREENS: dict[str, ScreenSpec] = {screen.id: screen for screen in _SCREENS}

DEFAULT_SCREEN = "dashboard"
