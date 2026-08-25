from typing import Callable, Literal

Units = Literal["si", "us"]

DEFAULT_UNITS: Units = "si"

US_CONVERSIONS: dict[str, tuple[str, Callable[[float], float]]] = {
    "degC": ("degF", lambda celsius: celsius * 9 / 5 + 32),
    "km_h-1": ("mph", lambda kph: kph * 0.621371),
    "m_s-1": ("mph", lambda mps: mps * 2.236936),
    "km": ("mi", lambda km: km * 0.621371),
    "m": ("ft", lambda meters: meters * 3.280840),
    "mm": ("in", lambda mm: mm / 25.4),
    "Pa": ("inHg", lambda pascals: pascals / 3386.389),
}


def parse_units(raw: str | None) -> Units:
    return "us" if raw == "us" else DEFAULT_UNITS


def strip_wmo_unit(unit: str) -> str:
    return unit.split(":")[-1]


def convert(value: float, unit: str, units: Units = DEFAULT_UNITS) -> tuple[float, str]:
    stripped = strip_wmo_unit(unit)
    if units != "us" or stripped not in US_CONVERSIONS:
        return value, stripped

    converted_unit, to_us = US_CONVERSIONS[stripped]

    return to_us(value), converted_unit
