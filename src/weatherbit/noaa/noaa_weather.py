from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast

from weatherbit.cache import cache
from weatherbit.config import Config
from weatherbit.noaa.current_observation import CurrentObservation, current_observation
from weatherbit.noaa.day_summary import SingleDayForecastSummary
from weatherbit.noaa.noaa_client import NOAA_PROD_SERVER, fetch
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
    ), AstronomicalData(**properties["astronomicalData"])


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
class WeatherData:
    grid: NoaaGridData
    astro: AstronomicalData
    days: list[SingleDayForecastSummary]
    current: CurrentObservation | None


def fetch_all_weather_data(
    now: datetime,
    units: Units = DEFAULT_UNITS,
    lat: float = Config.LAT,
    lng: float = Config.LNG,
):
    grid_data, astro_data = fetch_grid_data(lat, lng)
    forecast_raw = fetch_gridpoint_raw_forecast(grid_data)
    days_summary = build_weather_days_summary(forecast_raw, now, units)
    current = current_observation(grid_data, lat, lng, units)

    return {
        "grid_data": grid_data,
        "units": units,
        "days_summary": days_summary,
        "astro_data": astro_data,
        "current_observation": current,
    }
