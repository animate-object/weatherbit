"""Locally-computed sun/twilight data, independent of NOAA.

NOAA's ``/points`` endpoint publishes its own ``astronomicalData``, but that
field lags real time by roughly a day (a batch job on their side, it seems),
so we compute sunrise/sunset/twilight ourselves from lat/lng instead.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo

from astral import Depression, Observer
from astral.sun import dawn, dusk, noon, sunrise, sunset

from weatherbit.config import Config
from weatherbit.noaa.noaa_types import require_aware

FORECAST_DAYS = 7


@dataclass(frozen=True)
class AstralDaySummary:
    date: date
    sunrise: datetime
    sunset: datetime
    transit: datetime
    civil_twilight_begin: datetime
    civil_twilight_end: datetime
    nautical_twilight_begin: datetime
    nautical_twilight_end: datetime
    astronomical_twilight_begin: datetime
    astronomical_twilight_end: datetime

    def __json__(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "sunrise": self.sunrise.isoformat(),
            "sunset": self.sunset.isoformat(),
            "transit": self.transit.isoformat(),
            "civil_twilight_begin": self.civil_twilight_begin.isoformat(),
            "civil_twilight_end": self.civil_twilight_end.isoformat(),
            "nautical_twilight_begin": self.nautical_twilight_begin.isoformat(),
            "nautical_twilight_end": self.nautical_twilight_end.isoformat(),
            "astronomical_twilight_begin": self.astronomical_twilight_begin.isoformat(),
            "astronomical_twilight_end": self.astronomical_twilight_end.isoformat(),
        }


@dataclass(frozen=True)
class AstralResult:
    days: list[AstralDaySummary]

    @property
    def today(self) -> AstralDaySummary:
        return self.days[0]

    def __json__(self) -> dict:
        return {"days": self.days}


def _day_summary(observer: Observer, day: date, tz: tzinfo) -> AstralDaySummary:
    return AstralDaySummary(
        date=day,
        sunrise=sunrise(observer, day, tz),
        sunset=sunset(observer, day, tz),
        transit=noon(observer, day, tz),
        civil_twilight_begin=dawn(observer, day, Depression.CIVIL, tz),
        civil_twilight_end=dusk(observer, day, Depression.CIVIL, tz),
        nautical_twilight_begin=dawn(observer, day, Depression.NAUTICAL, tz),
        nautical_twilight_end=dusk(observer, day, Depression.NAUTICAL, tz),
        astronomical_twilight_begin=dawn(observer, day, Depression.ASTRONOMICAL, tz),
        astronomical_twilight_end=dusk(observer, day, Depression.ASTRONOMICAL, tz),
    )


def fetch_all_astral_data(
    now: datetime,
    days: int = FORECAST_DAYS,
    lat: float = Config.LAT,
    lng: float = Config.LNG,
) -> AstralResult:
    require_aware(now, "now")
    tz = now.tzinfo
    observer = Observer(latitude=lat, longitude=lng)

    return AstralResult(
        days=[
            _day_summary(observer, now.date() + timedelta(days=offset), tz)
            for offset in range(days)
        ]
    )
