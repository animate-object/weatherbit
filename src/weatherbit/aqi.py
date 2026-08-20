# sample data

from dataclasses import dataclass
from datetime import date


def short_name(api_name) -> str:
    if api_name == "OZONE":
        return "O3"
    elif api_name == "PM2.5":
        return "PM2.5"
    else:
        return api_name


def category_number_from_name(name) -> str:
    if name == "Good":
        return 1
    elif name == "Moderate":
        return 2
    # TODO
    return 3


current_obvs_co001 = [
    {
        "dateObserved": "2026-08-16",
        "hourObserved": "22:00",
        "localTimeZone": "MDT",
        "reportingAreaName": "Denver-Boulder",
        "reportingAreaAgency": "Colorado Department of Public Health and Environment",
        "reportingAreaCode": "co001",
        "aqiCategoryName": "Good",
        "parameterName": "OZONE",
        "nowcastAQI": 46,
    },
    {
        "dateObserved": "2026-08-16",
        "hourObserved": "22:00",
        "localTimeZone": "MDT",
        "reportingAreaName": "Denver-Boulder",
        "reportingAreaAgency": "Colorado Department of Public Health and Environment",
        "reportingAreaCode": "co001",
        "aqiCategoryName": "Good",
        "parameterName": "PM2.5",
        "nowcastAQI": 22,
    },
    {
        "dateObserved": "2026-08-16",
        "hourObserved": "22:00",
        "localTimeZone": "MDT",
        "reportingAreaName": "Denver-Boulder",
        "reportingAreaAgency": "Colorado Department of Public Health and Environment",
        "reportingAreaCode": "co001",
        "aqiCategoryName": "Good",
        "parameterName": "PM10",
        "nowcastAQI": 10,
    },
]

forecast_co001 = [
    {
        "dateIssue": "2026-08-16",
        "dateValid": "2026-08-16",
        "reportingArea": "Denver-Boulder",
        "reportingAreaCode": "co001",
        "stateCode": "CO",
        "parameterName": "PM2.5",
        "aqi": -1,
        "forecastAgency": "Colorado Department of Public Health and Environment",
        "categoryNumber": 2,
        "categoryName": "Moderate",
        "actionDay": False,
        "discussion": "",
    },
    {
        "dateIssue": "2026-08-16",
        "dateValid": "2026-08-16",
        "reportingArea": "Denver-Boulder",
        "reportingAreaCode": "co001",
        "stateCode": "CO",
        "parameterName": "OZONE",
        "aqi": -1,
        "forecastAgency": "Colorado Department of Public Health and Environment",
        "categoryNumber": 2,
        "categoryName": "Moderate",
        "actionDay": False,
        "discussion": "",
    },
    {
        "dateIssue": "2026-08-16",
        "dateValid": "2026-08-17",
        "reportingArea": "Denver-Boulder",
        "reportingAreaCode": "co001",
        "stateCode": "CO",
        "parameterName": "PM2.5",
        "aqi": -1,
        "forecastAgency": "Colorado Department of Public Health and Environment",
        "categoryNumber": 2,
        "categoryName": "Moderate",
        "actionDay": False,
        "discussion": "",
    },
    {
        "dateIssue": "2026-08-16",
        "dateValid": "2026-08-17",
        "reportingArea": "Denver-Boulder",
        "reportingAreaCode": "co001",
        "stateCode": "CO",
        "parameterName": "OZONE",
        "aqi": -1,
        "forecastAgency": "Colorado Department of Public Health and Environment",
        "categoryNumber": 2,
        "categoryName": "Moderate",
        "actionDay": False,
        "discussion": "",
    },
]


@dataclass(frozen=True)
class AqiBaseComponent:
    date: str
    name: str
    short_name: str
    category: str
    category_code: int


@dataclass(frozen=True)
class AqiComponent(AqiBaseComponent):
    aqi: int


@dataclass(frozen=True)
class AqiResult:
    reporting_area: str
    current: list[AqiComponent]
    forecast: list[AqiBaseComponent]

    @property
    def aqi(self) -> AqiComponent:
        return max(self.current, key=lambda c: c.aqi)

    @property
    def forecast_aqi(self) -> AqiBaseComponent | None:
        if len(self.forecast) < 1:
            return None

        return max(self.forecast, key=lambda c: c.category_code)


def fake_aqi_result() -> AqiResult:
    current: list[AqiComponent] = []
    forecast: list[AqiBaseComponent] = []
    for comp in current_obvs_co001:
        current.append(
            AqiComponent(
                date=date.fromisoformat(comp["dateObserved"]),
                name=comp["parameterName"],
                short_name=short_name(comp["parameterName"]),
                category=comp["aqiCategoryName"],
                category_code=category_number_from_name(comp["aqiCategoryName"]),
                aqi=comp["nowcastAQI"],
            )
        )
    for comp in forecast_co001:
        forecast.append(
            AqiBaseComponent(
                date=date.fromisoformat(comp["dateValid"]),
                name=comp["parameterName"],
                short_name=short_name(comp["parameterName"]),
                category=comp["categoryName"],
                category_code=comp["categoryNumber"],
            )
        )

    return AqiResult(current=current, forecast=forecast, reporting_area="co001")


def get_aqi() -> AqiResult:
    return fake_aqi_result()
