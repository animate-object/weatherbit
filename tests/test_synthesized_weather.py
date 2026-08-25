"""Phenomena derived from scalar series (wind chill, sky cover, wind speed).

NOAA never reports these under ``weather``; we synthesize them and let them
compete with the reported phenomena on rank.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from weatherbit.noaa.day_summary import (
    RankedWeatherPhenomena,
    SingleDayForecastSummary,
)
from weatherbit.noaa.noaa_types import Interval, wall

DENVER = ZoneInfo("America/Denver")


def scalar_entry(hour_utc: int, value: float | None) -> dict:
    valid_time = f"2026-08-22T{hour_utc:02d}:00:00+00:00/PT1H"
    return {
        "validTime": valid_time,
        "interval": Interval.parse(valid_time),
        "value": value,
    }


def weather_entry(hour_utc: int, *phenomena: str) -> dict:
    valid_time = f"2026-08-22T{hour_utc:02d}:00:00+00:00/PT1H"
    return {
        "validTime": valid_time,
        "interval": Interval.parse(valid_time),
        "value": [
            {
                "coverage": "likely",
                "weather": p,
                "intensity": None,
                "visibility": {"unitCode": "wmoUnit:m", "value": None},
                "attributes": [],
            }
            for p in phenomena
        ],
    }


def summary(**series) -> SingleDayForecastSummary:
    start = wall(datetime(2026, 8, 22).date(), 0, DENVER)
    empty = {"values": []}
    kwargs = {
        name: {"values": series.get(name, [])}
        for name in ("wind_speed", "wind_chill", "sky_cover", "weather")
    }
    return SingleDayForecastSummary(
        start=start,
        end=start + timedelta(days=1),
        max_temperature=empty,
        min_temperature=empty,
        relative_humidity=empty,
        **kwargs,
    )


class TestThresholds:
    @pytest.mark.parametrize(
        "series,value,expected",
        [
            ("wind_chill", -21.0, RankedWeatherPhenomena.dangerous_windchill),
            ("wind_chill", -20.0, RankedWeatherPhenomena.dangerous_windchill),
            ("wind_chill", -19.9, RankedWeatherPhenomena.clear),
            ("sky_cover", 50.1, RankedWeatherPhenomena.cloud_cover),
            ("sky_cover", 50.0, RankedWeatherPhenomena.clear),
            ("wind_speed", 25.0, RankedWeatherPhenomena.high_wind),
            ("wind_speed", 24.9, RankedWeatherPhenomena.clear),
        ],
    )
    def test_threshold_boundaries(self, series, value, expected):
        # 14:00Z == 08:00 MDT
        day = summary(**{series: [scalar_entry(14, value)]})

        assert day.most_significant_weather_am.weather is expected

    def test_null_values_are_ignored(self):
        day = summary(wind_speed=[scalar_entry(14, None)])

        assert day.most_significant_weather_am.weather is RankedWeatherPhenomena.clear


class TestAmPmAndCompetition:
    def test_afternoon_wind_does_not_leak_into_the_morning(self):
        # 21:00Z == 15:00 MDT
        day = summary(wind_speed=[scalar_entry(21, 40.0)])

        assert day.most_significant_weather_am.weather is RankedWeatherPhenomena.clear
        assert (
            day.most_significant_weather_pm.weather is RankedWeatherPhenomena.high_wind
        )

    def test_earliest_crossing_in_the_half_is_reported(self):
        day = summary(
            wind_speed=[scalar_entry(14, 40.0), scalar_entry(15, 60.0)],
        )

        assert day.most_significant_weather_am.valid_time == datetime(
            2026, 8, 22, 8, tzinfo=DENVER
        )

    def test_reported_weather_outranks_a_synthesized_phenomenon(self):
        day = summary(
            sky_cover=[scalar_entry(14, 90.0)],
            weather=[weather_entry(15, "snow")],
        )

        assert day.most_significant_weather_am.weather is RankedWeatherPhenomena.snow

    def test_synthesized_phenomenon_outranks_lesser_reported_weather(self):
        day = summary(
            wind_speed=[scalar_entry(14, 40.0)],
            weather=[weather_entry(15, "fog")],
        )

        assert (
            day.most_significant_weather_am.weather is RankedWeatherPhenomena.high_wind
        )

    def test_all_day_takes_the_more_significant_half(self):
        day = summary(
            sky_cover=[scalar_entry(14, 90.0)],
            wind_speed=[scalar_entry(21, 40.0)],
        )

        assert day.most_significant_weather.weather is RankedWeatherPhenomena.high_wind
