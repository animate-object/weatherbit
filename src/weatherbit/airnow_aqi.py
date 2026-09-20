# sample data

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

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


def parse_day(value) -> date | None:
    """AirNow dates are ISO days, but the field is occasionally blank or padded."""
    if not isinstance(value, str) or is_none_or_empty(value):
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def parse_local_time(day_value, hour_value=None) -> datetime | None:
    """AirNow reports a day plus, for observations, an integer local hour.

    Times are local to the reporting area and carry only an unparseable zone
    abbreviation, so these stay naive -- they describe wall clock, not an
    instant. A missing or unusable hour degrades to midnight.
    """
    day = parse_day(day_value)
    if day is None:
        return None
    try:
        hour = int(hour_value)
    except (TypeError, ValueError):
        hour = 0
    if not 0 <= hour <= 23:
        hour = 0
    return datetime.combine(day, time(hour=hour))


@dataclass(frozen=True)
class AqiBaseComponent:
    date: datetime | None
    name: str
    short_name: str
    category: str
    category_code: int

    @property
    def short_cat_name(self):
        return short_cat_for_category_code(self.category_code)

    @property
    def day(self) -> date | None:
        """The calendar day this reading belongs to, local to the reporting area."""
        return self.date.date() if self.date is not None else None


@dataclass(frozen=True)
class AqiComponent(AqiBaseComponent):
    aqi: int


@dataclass(frozen=True)
class AqiResult:
    reporting_area: str
    current: list[AqiComponent]
    forecast: list[AqiBaseComponent]
    ok: bool = True

    @property
    def is_err(self) -> bool:
        return not self.ok

    @property
    def primary(self) -> AqiComponent:
        return max(self.current, key=lambda c: c.aqi)

    @property
    def forecast_dates(self) -> list[date]:
        """The distinct days covered by the forecast, soonest first."""
        return sorted({c.day for c in self.forecast if c.day is not None})

    def forecast_for(self, day: date) -> AqiBaseComponent | None:
        """The day's headline forecast: whichever pollutant reads worst."""
        return _worst_category([c for c in self.forecast if c.day == day])

    def _forecast_day(self, index: int) -> AqiBaseComponent | None:
        dates = self.forecast_dates
        if len(dates) <= index:
            return None
        return self.forecast_for(dates[index])

    @property
    def forecast_today(self) -> AqiBaseComponent | None:
        return self._forecast_day(0)

    @property
    def forecast_tomorrow(self) -> AqiBaseComponent | None:
        """AirNow forecasts at most one day past today."""
        return self._forecast_day(1)

    @staticmethod
    def err(reporting_area: str = "") -> "AqiResult":
        """Placeholder result for when AQI data couldn't be fetched; cells
        rendering it should show an error state rather than fake data."""
        return AqiResult(
            reporting_area=reporting_area,
            current=[],
            forecast=[],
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
            date=parse_local_time(entry.get("dateObserved"), entry.get("hourObserved")),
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
) -> list[AqiBaseComponent]:
    """Every forecast entry AirNow publishes: one per pollutant per day."""
    forecast_response = fetch(
        FORECAST_URL, api_key=api_key, reporting_area=reporting_area
    )
    return [
        AqiBaseComponent(
            date=parse_local_time(entry.get("dateValid")),
            name=entry["parameterName"],
            short_name=short_name(entry["parameterName"]),
            category=entry["categoryName"],
            category_code=entry["categoryNumber"],
        )
        for entry in forecast_response
    ]


def fake_aqi_result(now: datetime) -> AqiResult:
    """Static stand-in for AqiResult, for prototyping when AirNow is patchy."""
    today = datetime.combine(now.date(), time(hour=now.hour))
    tomorrow = datetime.combine(now.date() + timedelta(days=1), time())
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
        forecast=[
            AqiBaseComponent(
                date=today,
                name="PM2.5",
                short_name=short_name("PM2.5"),
                category="Moderate",
                category_code=category_number_from_name("Moderate"),
            ),
            AqiBaseComponent(
                date=today,
                name="OZONE",
                short_name=short_name("OZONE"),
                category="Good",
                category_code=category_number_from_name("Good"),
            ),
            AqiBaseComponent(
                date=tomorrow,
                name="OZONE",
                short_name=short_name("OZONE"),
                category="Unhealthy for Sensitive Groups",
                category_code=category_number_from_name(
                    "Unhealthy for Sensitive Groups"
                ),
            ),
        ],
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

    return AqiResult(
        reporting_area=reporting_area,
        current=fetch_current_aqi_data(api_key=api_key, reporting_area=reporting_area),
        forecast=fetch_forecast_aqi_data(
            api_key=api_key, reporting_area=reporting_area
        ),
    )
