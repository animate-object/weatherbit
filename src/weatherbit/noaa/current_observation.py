from dataclasses import dataclass
from datetime import datetime
from typing import Literal, NotRequired, TypedDict, cast

from weatherbit.cache import cache
from weatherbit.config import Config
from weatherbit.noaa.day_summary import (
    RankedWeatherPhenomena,
    SignificantWeather,
    SummaryValue,
)
from weatherbit.noaa.noaa_client import fetch
from weatherbit.noaa.noaa_stations import ObservationStation, nearest_stations
from weatherbit.noaa.noaa_types import NoaaGridData, UnitValue
from weatherbit.units import DEFAULT_UNITS, Units

OBSERVATION_CACHE_SECONDS = 60 * 10

STATIONS_TO_TRY = 5

PresentWeatherPhenomena = Literal[
    "drizzle",
    "dust",
    "dust_storm",
    "dust_whirls",
    "fog",
    "fog_mist",
    "funnel_cloud",
    "hail",
    "haze",
    "ice_crystals",
    "ice_pellets",
    "rain",
    "sand",
    "sand_storm",
    "smoke",
    "snow",
    "snow_grains",
    "snow_pellets",
    "spray",
    "squalls",
    "thunderstorms",
    "unknown",
    "volcanic_ash",
]

PresentWeatherIntensity = Literal["light", "heavy"]

PresentWeatherModifier = Literal[
    "patches", "blowing", "low_drifting", "freezing", "shallow", "partial", "showers"
]


RANKED_BY_PHENOMENON: dict[PresentWeatherPhenomena, RankedWeatherPhenomena] = {
    "drizzle": RankedWeatherPhenomena.drizzle,
    "dust": RankedWeatherPhenomena.blowing_dust,
    "dust_storm": RankedWeatherPhenomena.blowing_dust,
    "dust_whirls": RankedWeatherPhenomena.blowing_dust,
    "fog": RankedWeatherPhenomena.fog,
    "fog_mist": RankedWeatherPhenomena.fog,
    "funnel_cloud": RankedWeatherPhenomena.funnel_cloud,
    "hail": RankedWeatherPhenomena.hail,
    "haze": RankedWeatherPhenomena.haze,
    "ice_crystals": RankedWeatherPhenomena.ice_crystals,
    "ice_pellets": RankedWeatherPhenomena.hail,
    "rain": RankedWeatherPhenomena.rain,
    "sand": RankedWeatherPhenomena.blowing_sand,
    "sand_storm": RankedWeatherPhenomena.blowing_sand,
    "smoke": RankedWeatherPhenomena.smoke,
    "snow": RankedWeatherPhenomena.snow,
    "snow_grains": RankedWeatherPhenomena.snow,
    "snow_pellets": RankedWeatherPhenomena.hail,
    "spray": RankedWeatherPhenomena.freezing_spray,
    "squalls": RankedWeatherPhenomena.squalls,
    "thunderstorms": RankedWeatherPhenomena.thunderstorms,
    "volcanic_ash": RankedWeatherPhenomena.volcanic_ash,
}


class PresentWeatherCondition(TypedDict):
    intensity: PresentWeatherIntensity | None
    modifier: PresentWeatherModifier | None
    weather: PresentWeatherPhenomena
    rawString: str
    inVicinity: NotRequired[bool]


class ObservationProperties(TypedDict):
    station: str
    stationId: NotRequired[str]
    stationName: NotRequired[str]
    timestamp: str
    rawMessage: str
    textDescription: str
    presentWeather: list[PresentWeatherCondition]
    temperature: UnitValue
    dewpoint: UnitValue
    windDirection: UnitValue
    windSpeed: UnitValue
    windGust: UnitValue
    barometricPressure: UnitValue
    seaLevelPressure: UnitValue
    visibility: UnitValue
    maxTemperatureLast24Hours: UnitValue
    minTemperatureLast24Hours: UnitValue
    precipitationLastHour: UnitValue
    precipitationLast3Hours: UnitValue
    precipitationLast6Hours: UnitValue
    relativeHumidity: UnitValue
    windChill: UnitValue
    heatIndex: UnitValue


LatestObservationResponse = TypedDict(
    "LatestObservationResponse",
    {
        "@context": list,
        "id": str,
        "type": str,
        "geometry": dict | None,
        "properties": ObservationProperties,
    },
)


@dataclass(frozen=True)
class PresentWeather:
    weather: PresentWeatherPhenomena
    intensity: PresentWeatherIntensity | None
    modifier: PresentWeatherModifier | None
    in_vicinity: bool
    raw: str

    @property
    def ranked(self) -> RankedWeatherPhenomena:
        return RANKED_BY_PHENOMENON.get(self.weather, RankedWeatherPhenomena.clear)

    def __json__(self) -> dict:
        return {
            "weather": self.weather,
            "ranked": self.ranked,
            "intensity": self.intensity,
            "modifier": self.modifier,
            "in_vicinity": self.in_vicinity,
            "raw": self.raw,
        }

    @classmethod
    def from_condition(cls, condition: PresentWeatherCondition) -> "PresentWeather":
        return cls(
            weather=condition["weather"],
            intensity=condition.get("intensity"),
            modifier=condition.get("modifier"),
            in_vicinity=bool(condition.get("inVicinity")),
            raw=condition.get("rawString", ""),
        )


@dataclass(frozen=True)
class CurrentObservation:
    station: ObservationStation
    observed_at: datetime
    present_weather: list[PresentWeather]
    temperature: SummaryValue | None
    wind_chill: SummaryValue | None
    relative_humidity: SummaryValue | None
    precipitation_last_hour: SummaryValue | None
    wind_speed: SummaryValue | None

    @property
    def significant_weather(self) -> SignificantWeather:
        return max(
            (
                SignificantWeather(self.observed_at, condition.ranked)
                for condition in self.present_weather
            ),
            default=SignificantWeather(self.observed_at, RankedWeatherPhenomena.clear),
        )

    def __json__(self) -> dict:
        return {
            "station": {
                "identifier": self.station.identifier,
                "name": self.station.name,
                "distance_meters": round(self.station.distance_meters),
            },
            "observed_at": self.observed_at.isoformat(),
            "present_weather": self.present_weather,
            "significant_weather": self.significant_weather,
            "temperature": self.temperature,
            "wind_chill": self.wind_chill,
            "relative_humidity": self.relative_humidity,
            "precipitation_last_hour": self.precipitation_last_hour,
            "wind_speed": self.wind_speed,
        }


@cache.memoize(OBSERVATION_CACHE_SECONDS)
def fetch_latest_observation(station_uri: str) -> LatestObservationResponse:
    response = fetch(f"{station_uri}/observations/latest")

    return cast(LatestObservationResponse, response.json())


def to_summary_value(
    measurement: UnitValue | None, observed_at: datetime, units: Units
) -> SummaryValue | None:
    if measurement is None or measurement.get("value") is None:
        return None

    return SummaryValue.rounded(
        measurement["value"], observed_at, measurement.get("unitCode"), units
    )


def to_observation(
    station: ObservationStation,
    response: LatestObservationResponse,
    units: Units = DEFAULT_UNITS,
) -> CurrentObservation:
    properties = response["properties"]
    observed_at = datetime.fromisoformat(properties["timestamp"])

    return CurrentObservation(
        station=station,
        observed_at=observed_at,
        present_weather=[
            PresentWeather.from_condition(condition)
            for condition in properties.get("presentWeather", [])
        ],
        temperature=to_summary_value(properties.get("temperature"), observed_at, units),
        wind_chill=to_summary_value(properties.get("windChill"), observed_at, units),
        relative_humidity=to_summary_value(
            properties.get("relativeHumidity"), observed_at, units
        ),
        precipitation_last_hour=to_summary_value(
            properties.get("precipitationLastHour"), observed_at, units
        ),
        wind_speed=to_summary_value(properties.get("windSpeed"), observed_at, units),
    )


def has_sufficient_data(observation: CurrentObservation) -> bool:
    return observation.temperature is not None


def current_observation(
    grid_data: NoaaGridData,
    lat: float = Config.LAT,
    lng: float = Config.LNG,
    units: Units = DEFAULT_UNITS,
    stations_to_try: int = STATIONS_TO_TRY,
) -> CurrentObservation | None:
    for station in nearest_stations(grid_data, stations_to_try, lat, lng):
        try:
            observation = to_observation(
                station, fetch_latest_observation(station.uri), units
            )
        except (KeyError, ValueError):
            continue

        if has_sufficient_data(observation):
            return observation

    return None
