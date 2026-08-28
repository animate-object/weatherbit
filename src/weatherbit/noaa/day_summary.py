from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, tzinfo
from enum import Enum
from functools import total_ordering

from weatherbit.noaa.noaa_types import ScalarEntry, WeatherEntry, wall
from weatherbit.noaa.noaa_types import ScalarSeries as NoaaScalarSeries
from weatherbit.noaa.noaa_types import WeatherSeries as NoaaWeatherSeries
from weatherbit.units import DEFAULT_UNITS, Units, convert


@total_ordering
@dataclass
class RankedPhenomenon:
    name: str
    rank: int
    icon: str

    def __lt__(self, other: "RankedPhenomenon") -> bool:
        return self.rank < other.rank


class RankedWeatherPhenomena(Enum):
    clear = RankedPhenomenon(name="clear", rank=0, icon="day-sunny")

    # mundane
    cloud_cover = RankedPhenomenon(name="cloud_cover", rank=10, icon="cloudy")
    frost = RankedPhenomenon(name="frost", rank=12, icon="snowflake-cold")
    fog = RankedPhenomenon(name="fog", rank=11, icon="fog")

    # dry phenomena

    high_wind = RankedPhenomenon(name="high_wind", rank=24, icon="strong-wind")

    blowing_dust = RankedPhenomenon(name="blowing_dust", rank=20, icon="dust")
    blowing_sand = RankedPhenomenon(name="blowing_sand", rank=21, icon="sandstorm")

    haze = RankedPhenomenon(name="haze", rank=22, icon="smog")
    smoke = RankedPhenomenon(name="smoke", rank=23, icon="smoke")

    dangerous_windchill = RankedPhenomenon(
        "dangerous_windchill", rank=25, icon="snowflake-cold"
    )
    squalls = RankedPhenomenon(name="squalls", rank=26, icon="cloudy-gusts")

    # --- wet (or weird) line ---

    # plain old rain
    drizzle = RankedPhenomenon(name="drizzle", rank=30, icon="sprinkle")
    rain_showers = RankedPhenomenon(name="rain_showers", rank=31, icon="showers")
    rain = RankedPhenomenon(name="rain", rank=32, icon="rain")

    # winter phenomena
    blowing_snow = RankedPhenomenon(name="blowing_snow", rank=40, icon="snow-wind")

    freezing_fog = RankedPhenomenon(name="freezing_fog", rank=41, icon="fog")
    freezing_spray = RankedPhenomenon(name="freezing_spray", rank=42, icon="raindrops")

    ice_fog = RankedPhenomenon(name="ice_fog", rank=43, icon="fog")
    ice_crystals = RankedPhenomenon(name="ice_crystals", rank=44, icon="snowflake-cold")

    freezing_drizzle = RankedPhenomenon(
        name="freezing_drizzle", rank=45, icon="rain-mix"
    )
    freezing_rain = RankedPhenomenon(name="freezing_rain", rank=46, icon="rain-mix")

    sleet = RankedPhenomenon(name="sleet", rank=47, icon="sleet")

    snow_showers = RankedPhenomenon(name="snow_showers", rank=48, icon="snow")
    snow = RankedPhenomenon(name="snow", rank=49, icon="snow")

    # severe weather
    hail = RankedPhenomenon(name="hail", rank=50, icon="hail")
    thunderstorms = RankedPhenomenon(name="thunderstorms", rank=51, icon="thunderstorm")

    # unusual phenomena
    volcanic_ash = RankedPhenomenon(name="volcanic_ash", rank=60, icon="volcano")
    water_spouts = RankedPhenomenon(name="water_spouts", rank=61, icon="tornado")
    funnel_cloud = RankedPhenomenon(name="funnel_cloud", rank=62, icon="tornado")

    def __lt__(self, other: "RankedWeatherPhenomena") -> bool:
        return self.value < other.value

    def __json__(self):
        return self.name


def dow_name(dow: int) -> str:
    return {
        0: "monday",
        1: "tuesday",
        2: "wednesday",
        3: "thursday",
        4: "friday",
        5: "saturday",
        6: "sunday",
    }[dow]


def get_scalar_value(entry: ScalarEntry) -> float:
    return entry["value"]


@total_ordering
@dataclass
class SignificantWeather:
    valid_time: datetime | None
    weather: RankedWeatherPhenomena

    def __lt__(self, other: "SignificantWeather") -> bool:
        """Order by significance: higher rank wins, earlier valid_time breaks ties."""
        if self.weather != other.weather:
            return self.weather < other.weather
        if self.valid_time is None or other.valid_time is None:
            return other.valid_time is not None
        return self.valid_time > other.valid_time

    def in_tz(self, tz: tzinfo) -> "SignificantWeather":
        if self.valid_time is None:
            return self
        return replace(self, valid_time=self.valid_time.astimezone(tz))

    def __json__(self) -> dict:
        return {
            "valid_time": self.valid_time.isoformat() if self.valid_time else None,
            "weather": self.weather.__json__(),
        }

    @classmethod
    def no_weather(cls):
        return cls(weather=RankedWeatherPhenomena.clear)

    @classmethod
    def from_weather_entry(cls, entry: WeatherEntry) -> "SignificantWeather":
        valid_time = entry["interval"].start
        most_significant_condition = RankedWeatherPhenomena.clear

        for condition in entry["value"]:
            if condition["weather"] is None:
                continue

            parsed = RankedWeatherPhenomena[condition["weather"]]
            most_significant_condition = max(most_significant_condition, parsed)

        return cls(valid_time=valid_time, weather=most_significant_condition)

    @classmethod
    def from_weather_entries(cls, entries: list[WeatherEntry]) -> "SignificantWeather":
        entries = [entry for entry in entries if entry is not None]
        if len(entries) == 0:
            return SignificantWeather(None, RankedWeatherPhenomena.clear)

        return max(cls.from_weather_entry(entry) for entry in entries)


@dataclass(frozen=True)
class SynthesizedPhenomenon:
    """A phenomenon NOAA does not report as ``weather``, derived from a scalar series.

    ``series`` is the attribute name on :class:`SingleDayForecastSummary`; the
    threshold is expressed in that series' NOAA unit (degC, percent, km/h).
    """

    series: str
    weather: RankedWeatherPhenomena
    is_significant: Callable[[float], bool]


SYNTHESIZED_PHENOMENA = (
    # cold enough that exposed skin is a real problem
    SynthesizedPhenomenon(
        series="wind_chill",
        weather=RankedWeatherPhenomena.dangerous_windchill,
        is_significant=lambda value: value <= -20.0,
    ),
    # more cloud than sky
    SynthesizedPhenomenon(
        series="sky_cover",
        weather=RankedWeatherPhenomena.cloud_cover,
        is_significant=lambda value: value > 50.0,
    ),
    # ~15 mph: blustery enough to want a jacket
    SynthesizedPhenomenon(
        series="wind_speed",
        weather=RankedWeatherPhenomena.high_wind,
        is_significant=lambda value: value >= 25.0,
    ),
)


@dataclass
class SummaryValue:
    value: str | float | int
    unit: str
    valid_time: datetime

    def __json__(self) -> dict:
        return {
            "value": self.value,
            "unit": self.unit,
            "valid_time": self.valid_time.isoformat(),
        }

    @property
    def friendly_unit(self):
        if self.unit == "degC":
            return "C"
        if self.unit == "degF":
            return "F"
        return self.unit

    @classmethod
    def rounded(
        cls,
        value: float,
        valid_time: datetime,
        unit: str | None = None,
        units: Units = DEFAULT_UNITS,
        precision: int = 2,
    ) -> "SummaryValue":
        converted, converted_unit = convert(value, unit or "none", units)

        return cls(
            value=round(converted, precision),
            valid_time=valid_time,
            unit=converted_unit,
        )


@dataclass
class SummaryWeather:
    weather: RankedPhenomenon
    valid_time: datetime


@dataclass
class SingleDayForecastSummary:
    """Every series entry overlapping ``[start, end)``.

    Entries are kept intact, so an interval straddling midnight appears in both
    adjacent buckets.
    """

    start: datetime
    end: datetime

    max_temperature: NoaaScalarSeries
    min_temperature: NoaaScalarSeries
    relative_humidity: NoaaScalarSeries
    wind_speed: NoaaScalarSeries
    wind_chill: NoaaScalarSeries
    sky_cover: NoaaScalarSeries
    weather: NoaaWeatherSeries

    units: Units = DEFAULT_UNITS

    @property
    def noon(self) -> datetime:
        return wall(self.start.date(), 12, self.start.tzinfo)

    def _synthesize(
        self, in_half: Callable[[datetime], bool]
    ) -> list[SignificantWeather]:
        """At most one entry per synthesized phenomenon: its earliest occurrence."""
        synthesized = []

        for phenomenon in SYNTHESIZED_PHENOMENA:
            series: NoaaScalarSeries = getattr(self, phenomenon.series)
            starts = [
                entry["interval"].start
                for entry in series["values"]
                if entry["value"] is not None
                and in_half(entry["interval"].start)
                and phenomenon.is_significant(entry["value"])
            ]
            if starts:
                synthesized.append(SignificantWeather(min(starts), phenomenon.weather))

        return synthesized

    def _most_significant_weather(
        self, in_half: Callable[[datetime], bool]
    ) -> SignificantWeather:
        reported = SignificantWeather.from_weather_entries(
            [
                entry
                for entry in self.weather["values"]
                if in_half(entry["interval"].start)
            ]
        )
        return max([reported, *self._synthesize(in_half)]).in_tz(self.start.tzinfo)

    @property
    def most_significant_weather_am(self) -> SignificantWeather:
        noon = self.noon
        return self._most_significant_weather(lambda start: start < noon)

    @property
    def most_significant_weather_pm(self) -> SignificantWeather:
        noon = self.noon
        return self._most_significant_weather(lambda start: start >= noon)

    @property
    def most_significant_weather(self):
        return max(self.most_significant_weather_pm, self.most_significant_weather_am)

    def _extreme(self, series: NoaaScalarSeries, pick: Callable) -> SummaryValue | None:
        entries = [entry for entry in series["values"] if entry["value"] is not None]
        if not entries:
            return None

        entry = pick(entries, key=get_scalar_value)

        return SummaryValue.rounded(
            entry["value"],
            entry["interval"].start.astimezone(self.start.tzinfo),
            series.get("uom"),
            self.units,
        )

    @property
    def high(self) -> SummaryValue | None:
        return self._extreme(self.max_temperature, max)

    @property
    def low(self) -> SummaryValue | None:
        return self._extreme(self.min_temperature, min)

    def __json__(self) -> dict:
        dow = self.start.weekday()
        return {
            "dow": dow,
            "dow_name": dow_name(dow),
            "low": self.low,
            "high": self.high,
            "weather": {
                "am": self.most_significant_weather_am,
                "pm": self.most_significant_weather_pm,
                "all_day": self.most_significant_weather,
            },
        }
