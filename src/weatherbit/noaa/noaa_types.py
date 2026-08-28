import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from typing import Literal, NotRequired, TypedDict, TypeVar

ValidTime = str

_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


def require_aware(dt: datetime, what: str) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{what} must be timezone-aware, got {dt!r}")
    return dt


def wall(day: date, hour: int, tz: tzinfo) -> datetime:
    """The instant at wall-clock ``hour`` on ``day`` in ``tz``.

    US DST transitions happen at 2am local, so hours 0 and 12 always exist and
    are never ambiguous. Do not reach for this with a non-US zone.
    """
    return datetime.combine(day, time(hour), tzinfo=tz)


def parse_duration(duration: str) -> timedelta:
    """Parse the restricted ISO 8601 durations NOAA emits, e.g. ``P1DT6H``."""
    match = _DURATION_RE.match(duration)
    if match is None:
        raise ValueError(f"unsupported ISO 8601 duration: {duration!r}")

    return timedelta(
        **{key: int(value) for key, value in match.groupdict().items() if value}
    )


@dataclass(frozen=True, slots=True)
class Interval:
    """A half-open ``[start, end)`` span of real time."""

    start: datetime
    end: datetime

    @classmethod
    def parse(cls, valid_time: ValidTime) -> "Interval":
        """``"2026-08-22T18:00:00+00:00/PT6H"`` -> Interval(start, end)."""
        start_raw, _, duration_raw = valid_time.partition("/")
        start = require_aware(datetime.fromisoformat(start_raw), "validTime start")
        return cls(start=start, end=start + parse_duration(duration_raw))

    def overlaps(self, start: datetime, end: datetime) -> bool:
        return self.start < end and self.end > start


@dataclass
class NoaaGridData:
    x: int
    y: int
    forecastOfficeCode: str
    forecastOfficeUri: str


@dataclass
class AstronomicalData:
    sunrise: datetime
    sunset: datetime
    transit: datetime
    civilTwilightBegin: datetime
    civilTwilightEnd: datetime
    nauticalTwilightBegin: datetime
    nauticalTwilightEnd: datetime
    astronomicalTwilightBegin: datetime
    astronomicalTwilightEnd: datetime

    @classmethod
    def parse(cls, data: dict[str, str]) -> "AstronomicalData":
        """NOAA sends astronomical times as ISO 8601 strings, not datetimes."""
        return cls(
            **{
                key: require_aware(datetime.fromisoformat(value), key)
                for key, value in data.items()
            }
        )


class UnitValue(TypedDict):
    unitCode: str
    value: float | None


class ScalarEntry(TypedDict):
    validTime: ValidTime
    interval: Interval
    value: float | None


class ScalarSeries(TypedDict):
    uom: NotRequired[str]
    values: list[ScalarEntry]


Coverage = Literal[
    "areas",
    "brief",
    "chance",
    "definite",
    "few",
    "frequent",
    "intermittent",
    "isolated",
    "likely",
    "numerous",
    "occasional",
    "patchy",
    "periods",
    "scattered",
    "slight_chance",
    "widespread",
]

Intensity = Literal["very_light", "light", "moderate", "heavy"]

WeatherPhenomena = Literal[
    "blowing_dust",
    "blowing_sand",
    "blowing_snow",
    "drizzle",
    "fog",
    "freezing_fog",
    "freezing_drizzle",
    "freezing_rain",
    "freezing_spray",
    "frost",
    "hail",
    "haze",
    "ice_crystals",
    "ice_fog",
    "rain",
    "rain_showers",
    "sleet",
    "smoke",
    "snow",
    "snow_showers",
    "thunderstorms",
    "volcanic_ash",
    "water_spouts",
]


class WeatherCondition(TypedDict):
    """One phenomenon within a ``weather`` interval.

    An all-null record (``weather`` is None) means "no weather" -- clear, not
    missing data.
    """

    coverage: Coverage | None
    weather: WeatherPhenomena | None
    intensity: Intensity | None
    visibility: UnitValue
    attributes: list[str]


class WeatherEntry(TypedDict):
    """Multiple phenomena can be in effect at once, ordered by prominence.

    ``interval`` is attached when the series is sliced; ``validTime`` is kept
    verbatim so the raw NOAA payload can still be round-tripped.
    """

    validTime: ValidTime
    interval: Interval
    value: list[WeatherCondition]


class WeatherSeries(TypedDict):
    uom: NotRequired[str]
    values: list[WeatherEntry]


class HazardCondition(TypedDict):
    """A watch/warning/advisory, e.g. phenomenon "HT" + significance "Y"."""

    phenomenon: str
    significance: str
    event_number: int | None


class HazardEntry(TypedDict):
    validTime: ValidTime
    interval: Interval
    value: list[HazardCondition]


class HazardSeries(TypedDict):
    uom: NotRequired[str]
    values: list[HazardEntry]


class _GridpointProps(TypedDict):
    updateTime: str
    validTimes: ValidTime
    elevation: UnitValue
    forecastOffice: str
    gridId: str
    gridX: int
    gridY: int

    weather: WeatherSeries
    hazards: HazardSeries

    temperature: ScalarSeries
    dewpoint: ScalarSeries
    maxTemperature: ScalarSeries
    minTemperature: ScalarSeries
    relativeHumidity: ScalarSeries
    apparentTemperature: ScalarSeries
    wetBulbGlobeTemperature: ScalarSeries
    heatIndex: ScalarSeries
    windChill: ScalarSeries
    skyCover: ScalarSeries
    windDirection: ScalarSeries
    windSpeed: ScalarSeries
    windGust: ScalarSeries
    heatRisk: ScalarSeries
    probabilityOfPrecipitation: ScalarSeries
    quantitativePrecipitation: ScalarSeries
    iceAccumulation: ScalarSeries
    snowfallAmount: ScalarSeries
    snowLevel: ScalarSeries
    ceilingHeight: ScalarSeries
    visibility: ScalarSeries
    transportWindSpeed: ScalarSeries
    transportWindDirection: ScalarSeries
    mixingHeight: ScalarSeries
    hainesIndex: ScalarSeries
    lightningActivityLevel: ScalarSeries
    twentyFootWindSpeed: ScalarSeries
    twentyFootWindDirection: ScalarSeries
    waveHeight: ScalarSeries
    wavePeriod: ScalarSeries
    waveDirection: ScalarSeries
    primarySwellHeight: ScalarSeries
    primarySwellDirection: ScalarSeries
    secondarySwellHeight: ScalarSeries
    secondarySwellDirection: ScalarSeries
    wavePeriod2: ScalarSeries
    windWaveHeight: ScalarSeries
    dispersionIndex: ScalarSeries
    pressure: ScalarSeries
    probabilityOfTropicalStormWinds: ScalarSeries
    probabilityOfHurricaneWinds: ScalarSeries
    potentialOf15mphWinds: ScalarSeries
    potentialOf25mphWinds: ScalarSeries
    potentialOf35mphWinds: ScalarSeries
    potentialOf45mphWinds: ScalarSeries
    potentialOf20mphWindGusts: ScalarSeries
    potentialOf30mphWindGusts: ScalarSeries
    potentialOf40mphWindGusts: ScalarSeries
    potentialOf50mphWindGusts: ScalarSeries
    potentialOf60mphWindGusts: ScalarSeries
    grasslandFireDangerIndex: ScalarSeries
    probabilityOfThunder: ScalarSeries
    davisStabilityIndex: ScalarSeries
    atmosphericDispersionIndex: ScalarSeries
    lowVisibilityOccurrenceRiskIndex: ScalarSeries
    stability: ScalarSeries
    redFlagThreatIndex: ScalarSeries


class Geometry(TypedDict):
    type: str
    coordinates: list


# "@context" is not an identifier, so the functional form is
# required here.
GridpointProperties = TypedDict(
    "GridpointProperties",
    {"@id": str, "@type": str},
)


class GridpointProperties(_GridpointProps, GridpointProperties):  # type: ignore[no-redef]
    pass


GridpointResponse = TypedDict(
    "GridpointResponse",
    {
        "@context": list,
        "id": str,
        "type": str,
        "geometry": Geometry,
        "properties": GridpointProperties,
    },
)


NoaaSeries = TypeVar("NoaaSeries", ScalarSeries, WeatherSeries, HazardSeries)
