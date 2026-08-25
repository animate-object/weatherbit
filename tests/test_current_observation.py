import json
from datetime import datetime, timezone
from pathlib import Path

from weatherbit.noaa.current_observation import (
    PresentWeather,
    PresentWeatherCondition,
    to_observation,
)
from weatherbit.noaa.day_summary import RankedWeatherPhenomena
from weatherbit.noaa.noaa_stations import ObservationStation

SAMPLE = Path("data/noaa_samples/sample_current_obs.real.json")

STATION = ObservationStation(
    identifier="KDEN",
    name="Denver, Denver International Airport",
    uri="https://api.weather.gov/stations/KDEN",
    lat=39.86,
    lng=-104.67,
    time_zone="America/Denver",
    elevation_meters=1656,
    distance_meters=4200.4,
)


def condition(weather: str, modifier: str | None = None) -> PresentWeatherCondition:
    return {
        "intensity": None,
        "modifier": modifier,
        "weather": weather,
        "rawString": weather,
        "inVicinity": False,
    }


def present(weather: str, modifier: str | None = None) -> PresentWeather:
    return PresentWeather.from_condition(condition(weather, modifier))


class TestRankedMapping:
    def test_direct_phenomenon(self):
        assert present("thunderstorms").ranked is RankedWeatherPhenomena.thunderstorms

    def test_fog_mist_is_fog(self):
        assert present("fog_mist").ranked is RankedWeatherPhenomena.fog

    def test_unmapped_is_clear(self):
        assert present("unknown").ranked is RankedWeatherPhenomena.clear


class TestSignificantWeather:
    def observation(self, *conditions):
        return to_observation(
            STATION,
            {
                "properties": {
                    "timestamp": "2026-08-23T02:53:00+00:00",
                    "textDescription": "",
                    "presentWeather": list(conditions),
                    "temperature": {"unitCode": "wmoUnit:degC", "value": 1.0},
                }
            },
        )

    def test_no_present_weather_is_clear(self):
        result = self.observation().significant_weather

        assert result.weather is RankedWeatherPhenomena.clear
        assert result.valid_time == datetime(2026, 8, 23, 2, 53, tzinfo=timezone.utc)

    def test_most_significant_wins(self):
        result = self.observation(
            condition("haze"), condition("rain"), condition("fog")
        ).significant_weather

        assert result.weather is RankedWeatherPhenomena.rain


class TestRealSample:
    def test_parses(self):
        observation = to_observation(STATION, json.loads(SAMPLE.read_text()))

        assert observation.temperature.value == 22.8
        assert observation.wind_speed.unit == "km_h-1"
        assert observation.wind_chill is None
        assert observation.significant_weather.weather is RankedWeatherPhenomena.clear
        assert observation.station is STATION
