from dataclasses import dataclass, replace
from datetime import datetime, tzinfo
from enum import Enum

from weatherbit.noaa.noaa_types import HazardSeries as NoaaHazardSeries
from weatherbit.noaa.noaa_types import ScalarEntry, WeatherEntry, WeatherPhenomena, wall
from weatherbit.noaa.noaa_types import ScalarSeries as NoaaScalarSeries
from weatherbit.noaa.noaa_types import WeatherSeries as NoaaWeatherSeries


@dataclass
class RankedPhenomenon:
    name: str
    rank: int


class RankedWeatherPhenomena(Enum):
    clear = RankedPhenomenon(name="clear", rank=0)

    # mundane
    cloud_cover = RankedPhenomenon(name="cloud_cover", rank=10)
    frost = RankedPhenomenon(name="frost", rank=12)
    fog = RankedPhenomenon(name="fog", rank=11)

    # dry phenomena

    high_wind = RankedPhenomenon(name="high_wind", rank=24)

    blowing_dust = RankedPhenomenon(name="blowing_dust", rank=20)
    blowing_sand = RankedPhenomenon(name="blowing_sand", rank=21)

    haze = RankedPhenomenon(name="haze", rank=22)
    smoke = RankedPhenomenon(name="smoke", rank=23)

    dangerous_windchill = RankedPhenomenon("dangerous_windchill", rank=25)

    # --- wet (or weird) line ---

    # plain old rain
    drizzle = RankedPhenomenon(name="drizzle", rank=30)
    rain_showers = RankedPhenomenon(name="rain_showers", rank=31)
    rain = RankedPhenomenon(name="rain", rank=32)

    # winter phenomena
    blowing_snow = RankedPhenomenon(name="blowing_snow", rank=40)

    freezing_fog = RankedPhenomenon(name="freezing_fog", rank=41)
    freezing_spray = RankedPhenomenon(name="freezing_spray", rank=42)

    ice_fog = RankedPhenomenon(name="ice_fog", rank=43)
    ice_crystals = RankedPhenomenon(name="ice_crystals", rank=44)

    freezing_drizzle = RankedPhenomenon(name="freezing_drizzle", rank=45)
    freezing_rain = RankedPhenomenon(name="freezing_rain", rank=46)

    sleet = RankedPhenomenon(name="sleet", rank=47)

    snow_showers = RankedPhenomenon(name="snow_showers", rank=48)
    snow = RankedPhenomenon(name="snow", rank=49)

    # severe weather
    hail = RankedPhenomenon(name="hail", rank=50)
    thunderstorms = RankedPhenomenon(name="thunderstorms", rank=51)

    # unusual phenomena
    volcanic_ash = RankedPhenomenon(name="volcanic_ash", rank=60)
    water_spouts = RankedPhenomenon(name="water_spouts", rank=61)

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


def strip_wmo_unit(unit: str) -> str:
    return unit.split(":")[-1]


@dataclass
class SignificantWeather:
    valid_time: datetime | None
    weather: RankedWeatherPhenomena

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
    def from_weather_entry(cls, entry: WeatherEntry) -> "SignificantWeather":
        valid_time = entry["interval"].start
        most_significant_condition = RankedWeatherPhenomena.clear

        for condition in entry["value"]:
            if condition["weather"] is None:
                continue

            parsed = RankedWeatherPhenomena[condition["weather"]]
            if parsed.value.rank > most_significant_condition.value.rank:
                most_significant_condition = parsed

        return cls(valid_time=valid_time, weather=most_significant_condition)

    @classmethod
    def from_weather_entries(cls, entries: list[WeatherEntry]) -> "SignificantWeather":
        entries = [entry for entry in entries if entry is not None]
        if len(entries) == 0:
            return SignificantWeather(None, RankedWeatherPhenomena.clear)

        most_significant = cls.from_weather_entry(entries[0])

        for entry in entries[1:]:
            next = cls.from_weather_entry(entry)
            if next.weather.value.rank > most_significant.weather.value.rank or (
                next.weather.value.rank == most_significant.weather.value.rank
                and next.valid_time < most_significant.valid_time
            ):
                most_significant = next
        return most_significant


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

    @classmethod
    def rounded(
        cls,
        value: float,
        valid_time: datetime,
        unit: str | None = None,
        precision: int = 2,
    ) -> "SummaryValue":
        return cls(
            value=round(value, precision),
            valid_time=valid_time,
            unit=strip_wmo_unit(unit) if unit else "none",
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

    @property
    def noon(self) -> datetime:
        return wall(self.start.date(), 12, self.start.tzinfo)

    @property
    def most_significant_weather_am(self) -> SignificantWeather:
        noon = self.noon
        return SignificantWeather.from_weather_entries(
            [
                entry
                for entry in self.weather["values"]
                if entry["interval"].start < noon
            ]
        ).in_tz(self.start.tzinfo)

    @property
    def most_significant_weather_pm(self) -> SignificantWeather:
        noon = self.noon
        return SignificantWeather.from_weather_entries(
            [
                entry
                for entry in self.weather["values"]
                if entry["interval"].start >= noon
            ]
        ).in_tz(self.start.tzinfo)

    @property
    def most_significant_weather(self):
        if (
            self.most_significant_weather_am.weather.value.rank
            > self.most_significant_weather_pm.weather.value.rank
        ):
            return self.most_significant_weather_am
        return self.most_significant_weather_pm

    @property
    def high(self) -> SummaryValue:
        high = max(self.max_temperature["values"], key=get_scalar_value)

        return SummaryValue.rounded(
            high["value"],
            high["interval"].start.astimezone(self.start.tzinfo),
            self.max_temperature["uom"],
        )

    @property
    def low(self) -> SummaryValue:
        low = min(self.min_temperature["values"], key=get_scalar_value)

        return SummaryValue.rounded(
            low["value"],
            low["interval"].start.astimezone(self.start.tzinfo),
            self.min_temperature["uom"],
        )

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
