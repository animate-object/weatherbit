from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast

from weatherbit.cache import cache
from weatherbit.config import Config
from weatherbit.noaa.current_observation import (
    CurrentObservation,
    PresentWeather,
    current_observation,
)
from weatherbit.noaa.day_summary import SingleDayForecastSummary, SummaryValue
from weatherbit.noaa.noaa_client import NOAA_PROD_SERVER, fetch
from weatherbit.noaa.noaa_stations import ObservationStation
from weatherbit.noaa.noaa_types import (
    AstronomicalData,
    GridpointResponse,
    Interval,
    NoaaGridData,
    require_aware,
    wall,
)
from weatherbit.units import DEFAULT_UNITS, Units


@cache.cached(60 * 60 * 12, "noaa.points_for_lat_lng")
def fetch_grid_data(lat: float, lng: float) -> tuple[NoaaGridData, AstronomicalData]:
    response = fetch(f"{NOAA_PROD_SERVER}/points/{lat},{lng}")

    properties = response.json()["properties"]

    return NoaaGridData(
        x=properties["gridX"],
        y=properties["gridY"],
        forecastOfficeCode=properties["gridId"],
        forecastOfficeUri=properties["forecastOffice"],
    ), AstronomicalData.parse(properties["astronomicalData"])


@cache.cached(60 * 60, "noaa.24h_raw")
def fetch_gridpoint_raw_forecast(grid_data: NoaaGridData) -> GridpointResponse:
    response = fetch(
        f"{NOAA_PROD_SERVER}/gridpoints/{grid_data.forecastOfficeCode}/{grid_data.x},{grid_data.y}"
    )
    response_json = response.json()

    data = cast(GridpointResponse, response_json)

    return data


FORECAST_DAYS = 7


def build_day_buckets(
    now_: datetime, days: int = FORECAST_DAYS
) -> list[tuple[datetime, datetime]]:
    """Wall-clock day boundaries in ``now_``'s zone, starting from ``now_``.

    Boundaries are derived from the calendar date rather than by adding 24h, so
    the 23h and 25h days at a US DST transition come out right.
    """
    require_aware(now_, "now")
    tz = now_.tzinfo

    midnight = wall(now_.date() + timedelta(days=1), 0, tz)

    buckets = [(now_, midnight)]
    for _ in range(days - 1):
        start = buckets[-1][1]
        buckets.append((start, wall(start.date() + timedelta(days=1), 0, tz)))

    return buckets


def slice_series[NoaaSeries](
    series: NoaaSeries, start: datetime, end: datetime
) -> NoaaSeries:
    """Every entry overlapping ``[start, end)``, with its interval parsed.

    No timezone conversion happens here: aware datetimes compare correctly
    across offsets, so NOAA's UTC and the caller's US zone need no reconciling.
    Converting for display is ``__json__``'s job.
    """
    sliced = cast(NoaaSeries, {"values": []})
    if "uom" in series:
        sliced["uom"] = series["uom"]

    for entry in series.get("values", []):
        interval = Interval.parse(entry["validTime"])
        if interval.overlaps(start, end):
            sliced["values"].append({**entry, "interval": interval})

    return sliced


def build_weather_days_summary(
    gridpoint_forecast_response: GridpointResponse,
    now: datetime,
    units: Units = DEFAULT_UNITS,
) -> list[SingleDayForecastSummary]:
    properties = gridpoint_forecast_response["properties"]

    return [
        SingleDayForecastSummary(
            start=start,
            end=end,
            max_temperature=slice_series(properties["maxTemperature"], start, end),
            min_temperature=slice_series(properties["minTemperature"], start, end),
            relative_humidity=slice_series(properties["relativeHumidity"], start, end),
            wind_speed=slice_series(properties["windSpeed"], start, end),
            wind_chill=slice_series(properties["windChill"], start, end),
            sky_cover=slice_series(properties["skyCover"], start, end),
            weather=slice_series(properties["weather"], start, end),
            units=units,
        )
        for start, end in build_day_buckets(now)
    ]


@dataclass
class WeatherResult:
    grid: NoaaGridData
    units: Units
    astro: AstronomicalData
    days: list[SingleDayForecastSummary]
    current: CurrentObservation | None


FAKE_DAY_PROFILES = [
    {"high": 28, "low": 14, "sky": 15, "wind": 10, "weather": None},
    {"high": 25, "low": 13, "sky": 65, "wind": 12, "weather": None},
    {"high": 18, "low": 10, "sky": 90, "wind": 20, "weather": "rain"},
    {"high": 22, "low": 15, "sky": 85, "wind": 25, "weather": "thunderstorms"},
    {"high": 16, "low": 9, "sky": 95, "wind": 5, "weather": "fog"},
    {"high": -2, "low": -8, "sky": 90, "wind": 15, "weather": "snow"},
    {"high": 20, "low": 8, "sky": 30, "wind": 45, "weather": None},
]


def _fake_scalar_entry(dt: datetime, duration: str, value: float) -> dict:
    return {"validTime": f"{dt.isoformat()}/{duration}", "value": value}


def _fake_weather_entry(dt: datetime, duration: str, phenomenon: str | None) -> dict:
    condition = {
        "coverage": "likely" if phenomenon else None,
        "weather": phenomenon,
        "intensity": None,
        "visibility": {"unitCode": "wmoUnit:km", "value": None},
        "attributes": [],
    }
    return {"validTime": f"{dt.isoformat()}/{duration}", "value": [condition]}


def fake_gridpoint_forecast_response(now_: datetime) -> GridpointResponse:
    """Static stand-in for a NOAA gridpoint forecast, for prototyping when NOAA is patchy."""
    tz = now_.tzinfo
    day_start = wall(now_.date(), 0, tz)

    max_temp, min_temp, weather = [], [], []
    humidity, wind_speed, wind_chill, sky_cover = [], [], [], []

    for day_offset in range(FORECAST_DAYS + 1):
        profile = FAKE_DAY_PROFILES[day_offset % len(FAKE_DAY_PROFILES)]
        start = day_start + timedelta(days=day_offset)

        max_temp.append(_fake_scalar_entry(start, "P1D", profile["high"]))
        min_temp.append(_fake_scalar_entry(start, "P1D", profile["low"]))
        weather.append(_fake_weather_entry(start, "P1D", profile["weather"]))

        for hour in range(0, 24, 3):
            entry_time = start + timedelta(hours=hour)
            humidity.append(
                _fake_scalar_entry(entry_time, "PT3H", min(95, profile["sky"] + 20))
            )
            wind_speed.append(_fake_scalar_entry(entry_time, "PT3H", profile["wind"]))
            wind_chill.append(
                _fake_scalar_entry(
                    entry_time, "PT3H", profile["low"] - profile["wind"] / 10
                )
            )
            sky_cover.append(_fake_scalar_entry(entry_time, "PT3H", profile["sky"]))

    properties = {
        "maxTemperature": {"uom": "wmoUnit:degC", "values": max_temp},
        "minTemperature": {"uom": "wmoUnit:degC", "values": min_temp},
        "relativeHumidity": {"uom": "wmoUnit:percent", "values": humidity},
        "windSpeed": {"uom": "wmoUnit:km_h-1", "values": wind_speed},
        "windChill": {"uom": "wmoUnit:degC", "values": wind_chill},
        "skyCover": {"uom": "wmoUnit:percent", "values": sky_cover},
        "weather": {"values": weather},
    }

    return cast(GridpointResponse, {"properties": properties})


def fake_grid_data() -> NoaaGridData:
    return NoaaGridData(
        x=50,
        y=50,
        forecastOfficeCode="FAKE",
        forecastOfficeUri="https://api.weather.gov/offices/FAKE",
    )


def fake_astronomical_data(now_: datetime) -> AstronomicalData:
    tz = now_.tzinfo
    today = now_.date()
    return AstronomicalData(
        sunrise=wall(today, 6, tz),
        sunset=wall(today, 20, tz),
        transit=wall(today, 13, tz),
        civilTwilightBegin=wall(today, 5, tz) + timedelta(minutes=30),
        civilTwilightEnd=wall(today, 20, tz) + timedelta(minutes=30),
        nauticalTwilightBegin=wall(today, 5, tz),
        nauticalTwilightEnd=wall(today, 21, tz),
        astronomicalTwilightBegin=wall(today, 4, tz) + timedelta(minutes=30),
        astronomicalTwilightEnd=wall(today, 21, tz) + timedelta(minutes=30),
    )


def fake_current_observation(
    now_: datetime, units: Units = DEFAULT_UNITS
) -> CurrentObservation:
    station = ObservationStation(
        identifier="FAKE",
        name="Fake Station",
        uri="https://api.weather.gov/stations/FAKE",
        lat=Config.LAT,
        lng=Config.LNG,
        time_zone=str(now_.tzinfo),
        elevation_meters=1600.0,
        distance_meters=1200.0,
    )

    present_weather = [
        PresentWeather(
            weather="rain",
            intensity="light",
            modifier=None,
            in_vicinity=False,
            raw="-RA",
        )
    ]

    return CurrentObservation(
        station=station,
        observed_at=now_,
        present_weather=present_weather,
        temperature=SummaryValue.rounded(18.0, now_, "wmoUnit:degC", units),
        wind_chill=SummaryValue.rounded(16.5, now_, "wmoUnit:degC", units),
        relative_humidity=SummaryValue.rounded(72.0, now_, "wmoUnit:percent", units),
        precipitation_last_hour=SummaryValue.rounded(0.5, now_, "wmoUnit:mm", units),
        wind_speed=SummaryValue.rounded(14.0, now_, "wmoUnit:km_h-1", units),
    )


def fake_weather_result(now: datetime, units: Units = DEFAULT_UNITS) -> WeatherResult:
    """Static stand-in for WeatherResult, for prototyping when NOAA is patchy."""
    forecast_raw = fake_gridpoint_forecast_response(now)

    return WeatherResult(
        grid=fake_grid_data(),
        units=units,
        astro=fake_astronomical_data(now),
        days=build_weather_days_summary(forecast_raw, now, units),
        current=fake_current_observation(now, units),
    )


def fetch_all_weather_data(
    now: datetime,
    units: Units = DEFAULT_UNITS,
    lat: float = Config.LAT,
    lng: float = Config.LNG,
) -> WeatherResult:
    if Config.NOAA_USE_FAKE_DATA:
        return fake_weather_result(now, units)

    grid_data, astro_data = fetch_grid_data(lat, lng)
    forecast_raw = fetch_gridpoint_raw_forecast(grid_data)
    days_summary = build_weather_days_summary(forecast_raw, now, units)
    current = current_observation(grid_data, lat, lng, units)

    return WeatherResult(
        grid=grid_data,
        units=units,
        astro=astro_data,
        days=days_summary,
        current=current,
    )
