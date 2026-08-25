from datetime import datetime, timezone

from weatherbit.noaa.day_summary import SummaryValue
from weatherbit.units import convert, parse_units

NOW = datetime(2026, 8, 22, tzinfo=timezone.utc)


class TestParseUnits:
    def test_defaults_to_si(self):
        assert parse_units(None) == "si"
        assert parse_units("metric") == "si"

    def test_us(self):
        assert parse_units("us") == "us"


class TestConvert:
    def test_si_only_strips_wmo_prefix(self):
        assert convert(22.8, "wmoUnit:degC", "si") == (22.8, "degC")

    def test_celsius_to_fahrenheit(self):
        value, unit = convert(0.0, "wmoUnit:degC", "us")

        assert (round(value, 2), unit) == (32.0, "degF")

    def test_kph_to_mph(self):
        value, unit = convert(100.0, "wmoUnit:km_h-1", "us")

        assert (round(value, 1), unit) == (62.1, "mph")

    def test_unconvertible_unit_passes_through(self):
        assert convert(68.5, "wmoUnit:percent", "us") == (68.5, "percent")


class TestSummaryValue:
    def test_rounds_after_converting(self):
        summary = SummaryValue.rounded(22.8, NOW, "wmoUnit:degC", "us")

        assert summary.value == 73.04
        assert summary.unit == "degF"

    def test_missing_unit(self):
        assert SummaryValue.rounded(1.0, NOW).unit == "none"
