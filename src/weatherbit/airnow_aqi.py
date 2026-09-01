# sample data

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import requests

from weatherbit.cache import cache
from weatherbit.config import Config
from weatherbit.err import AppError
from weatherbit.util import is_none_or_empty

OBSERVATION_URL = "https://www.airnowapi.org/aq/observation/current/racode/"
FORECAST_URL = "https://www.airnowapi.org/aq/forecast/current/"


def short_name(api_name) -> str:
    if api_name == "OZONE":
        return "OZ3"
    elif api_name == "PM2.5":
        return "P25"
    else:
        return "P10"


def category_number_from_name(name) -> int:
    if name == "Good":
        return 1
    elif name == "Moderate":
        return 2
    elif name == "Unhealthy for Sensitive Groups":
        return 3
    elif name == "Unhealthy":
        return 4
    elif name == "Very Unhealthy":
        return 5
    elif name == "Hazardous":
        return 6
    return -1


def short_cat_for_category_code(code: int) -> str:
    short_cat = {
        1: "GOOD",
        2: "MOD",
        3: "UNH-SG",
        4: "UNH",
        5: "V-UNH",
        6: "HAZARD",
    }
    if not code in short_cat:
        return "UNKNOWN"
    return short_cat[code]


@dataclass(frozen=True)
class AqiBaseComponent:
    date: str
    name: str
    short_name: str
    category: str
    category_code: int

    @property
    def short_cat_name(self):
        return short_cat_for_category_code(self.category_code)


@dataclass(frozen=True)
class AqiComponent(AqiBaseComponent):
    aqi: int


@dataclass(frozen=True)
class AqiResult:
    reporting_area: str
    current: list[AqiComponent]
    forecast_today: AqiBaseComponent | None
    forecast_tomorrow: AqiBaseComponent | None
    ok: bool = True

    @property
    def is_err(self) -> bool:
        return not self.ok

    @property
    def primary(self) -> AqiComponent:
        return max(self.current, key=lambda c: c.aqi)

    @staticmethod
    def err(reporting_area: str = "") -> "AqiResult":
        """Placeholder result for when AQI data couldn't be fetched; cells
        rendering it should show an error state rather than fake data."""
        return AqiResult(
            reporting_area=reporting_area,
            current=[],
            forecast_today=None,
            forecast_tomorrow=None,
            ok=False,
        )


def fetch(url: str, api_key: str, reporting_area: str):
    resp = requests.get(
        url,
        params={
            "format": "application/json",
            "reportingAreaCode": reporting_area,
            "API_KEY": api_key,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


@cache.cached(timeout=3600, key_prefix="aqi_current")
def fetch_current_aqi_data(api_key: str, reporting_area: str) -> list[AqiComponent]:
    observations_response = fetch(
        OBSERVATION_URL, api_key=api_key, reporting_area=reporting_area
    )
    observations = []
    for entry in observations_response:
        aqi_component = AqiComponent(
            date=date.fromisoformat(entry["dateObserved"]),
            name=entry["parameterName"],
            short_name=short_name(entry["parameterName"]),
            category=entry["aqiCategoryName"],
            category_code=category_number_from_name(entry["aqiCategoryName"]),
            aqi=entry["nowcastAQI"],
        )
        observations.append(aqi_component)
    return observations


def _worst_category(entries: list[AqiBaseComponent]) -> AqiBaseComponent | None:
    """The definition of "the" AQI: whichever pollutant reads worst wins."""
    if not entries:
        return None
    return max(entries, key=lambda c: c.category_code)


@cache.cached(timeout=3600, key_prefix="aqi_forecast")
def fetch_forecast_aqi_data(
    api_key: str, reporting_area: str
) -> tuple[AqiBaseComponent | None, AqiBaseComponent | None]:
    """AirNow forecasts at most one day out: (today, tomorrow), either possibly None."""
    forecast_response = fetch(
        FORECAST_URL, api_key=api_key, reporting_area=reporting_area
    )
    forecast = [
        AqiBaseComponent(
            date=date.fromisoformat(entry["dateValid"]),
            name=entry["parameterName"],
            short_name=short_name(entry["parameterName"]),
            category=entry["categoryName"],
            category_code=entry["categoryNumber"],
        )
        for entry in forecast_response
    ]

    dates = sorted({component.date for component in forecast})
    forecast_today = (
        _worst_category([c for c in forecast if c.date == dates[0]]) if dates else None
    )
    forecast_tomorrow = (
        _worst_category([c for c in forecast if c.date == dates[1]])
        if len(dates) > 1
        else None
    )
    return forecast_today, forecast_tomorrow


def fake_aqi_result(now: datetime) -> AqiResult:
    """Static stand-in for AqiResult, for prototyping when AirNow is patchy."""
    today = now.date().isoformat()
    tomorrow = (now.date() + timedelta(days=1)).isoformat()
    return AqiResult(
        reporting_area="FAKE",
        current=[
            AqiComponent(
                date=today,
                name="PM2.5",
                short_name=short_name("PM2.5"),
                category="Unhealthy for Sensitive Groups",
                category_code=category_number_from_name(
                    "Unhealthy for Sensitive Groups"
                ),
                aqi=101,
            ),
            AqiComponent(
                date=today,
                name="OZONE",
                short_name=short_name("OZONE"),
                category="Good",
                category_code=category_number_from_name("Good"),
                aqi=28,
            ),
        ],
        forecast_today=AqiBaseComponent(
            date=today,
            name="PM2.5",
            short_name=short_name("PM2.5"),
            category="Moderate",
            category_code=category_number_from_name("Moderate"),
        ),
        forecast_tomorrow=AqiBaseComponent(
            date=tomorrow,
            name="OZONE",
            short_name=short_name("OZONE"),
            category="Unhealthy for Sensitive Groups",
            category_code=category_number_from_name("Unhealthy for Sensitive Groups"),
        ),
    )


def fetch_all_aqi_data(now: datetime) -> AqiResult:
    if Config.AIRNOW_USE_FAKE_DATA:
        return fake_aqi_result(now)

    api_key = Config.AIRNOW_API_KEY
    reporting_area = Config.REPORTING_AREA
    if is_none_or_empty(api_key):
        raise AppError(
            "AIRNOW_API_KEY is not configured. Cannot fetch AQI data",
            "missing_airnow_key",
            500,
        )

    if is_none_or_empty(reporting_area):
        raise AppError(
            "REPORTING_AREA is not configured. Cannot fetch AQI data",
            "missing_airnow_reportingarea",
            500,
        )

    forecast_today, forecast_tomorrow = fetch_forecast_aqi_data(
        api_key=api_key, reporting_area=reporting_area
    )
    return AqiResult(
        reporting_area=reporting_area,
        current=fetch_current_aqi_data(api_key=api_key, reporting_area=reporting_area),
        forecast_today=forecast_today,
        forecast_tomorrow=forecast_tomorrow,
    )
