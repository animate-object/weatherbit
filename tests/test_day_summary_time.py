"""Timezone behavior of day bucketing and the AM/PM weather split.

NOAA emits UTC; callers pass a US zone. These tests pin the boundary between
the two, and specifically cover US DST transitions (always 2am local, so
midnight and noon are never ambiguous).
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from weatherbit.noaa.day_summary import (
    RankedWeatherPhenomena,
    SingleDayForecastSummary,
)
from weatherbit.noaa.noaa_types import Interval, require_aware, wall
from weatherbit.noaa.noaa_weather import build_day_buckets, slice_series

DENVER = ZoneInfo("America/Denver")
PHOENIX = ZoneInfo("America/Phoenix")  # no DST
UTC = timezone.utc

SPRING_FORWARD = datetime(2026, 3, 8, tzinfo=DENVER)  # 23h day
FALL_BACK = datetime(2026, 11, 1, tzinfo=DENVER)  # 25h day


def utc_entry(hour_utc: int, day: int = 22, *phenomena: str) -> dict:
    valid_time = f"2026-08-{day:02d}T{hour_utc:02d}:00:00+00:00/PT1H"
    return {
        "validTime": valid_time,
        "interval": Interval.parse(valid_time),
        "value": [
            {
                "coverage": "likely",
                "weather": p,
                "intensity": None,
                "visibility": {"unitCode": "wmoUnit:m", "value": None},
                "attributes": [],
            }
            for p in phenomena
        ],
    }


def elapsed(start: datetime, end: datetime) -> timedelta:
    """Real time between two instants.

    Subtracting same-zone aware datetimes gives the *wall-clock* difference, so
    a DST day would read as 24h; going through UTC gives the true 23h/25h.
    """
    return end.astimezone(UTC) - start.astimezone(UTC)


def summary(tz, entries: list[dict]) -> SingleDayForecastSummary:
    start = wall(datetime(2026, 8, 22).date(), 0, tz)
    empty = {"values": []}
    return SingleDayForecastSummary(
        start=start,
        end=start + timedelta(days=1),
        max_temperature=empty,
        min_temperature=empty,
        relative_humidity=empty,
        wind_speed=empty,
        wind_chill=empty,
        sky_cover=empty,
        weather={"values": entries},
    )


class TestInterval:
    def test_parses_start_and_duration(self):
        interval = Interval.parse("2026-08-22T18:00:00+00:00/PT6H")

        assert interval.start == datetime(2026, 8, 22, 18, tzinfo=UTC)
        assert interval.end == datetime(2026, 8, 23, 0, tzinfo=UTC)

    def test_parses_day_and_time_components(self):
        interval = Interval.parse("2026-08-22T00:00:00+00:00/P1DT6H")

        assert interval.end - interval.start == timedelta(days=1, hours=6)

    def test_zulu_and_offset_spellings_are_equal(self):
        """The case string comparison could never survive."""
        assert (
            Interval.parse("2026-08-22T18:00:00Z/PT1H").start
            == Interval.parse("2026-08-22T18:00:00+00:00/PT1H").start
        )

    def test_naive_start_is_rejected(self):
        with pytest.raises(ValueError, match="timezone-aware"):
            Interval.parse("2026-08-22T18:00:00/PT1H")

    def test_unsupported_duration_is_rejected(self):
        with pytest.raises(ValueError, match="duration"):
            Interval.parse("2026-08-22T18:00:00+00:00/P1Y")

    @pytest.mark.parametrize(
        "start_h,end_h,expected",
        [(0, 1, False), (1, 2, True), (2, 3, True), (3, 4, False), (0, 10, True)],
    )
    def test_overlaps_is_half_open(self, start_h, end_h, expected):
        window_start = datetime(2026, 8, 22, 1, tzinfo=UTC)
        window_end = datetime(2026, 8, 22, 3, tzinfo=UTC)
        interval = Interval(
            datetime(2026, 8, 22, start_h, tzinfo=UTC),
            datetime(2026, 8, 22, end_h, tzinfo=UTC),
        )

        assert interval.overlaps(window_start, window_end) is expected


class TestAmPmSplit:
    """Regression: string-compared ``validTime`` put every entry in PM."""

    def test_morning_utc_entry_lands_in_am(self):
        # 14:00Z == 08:00 MDT
        day = summary(DENVER, [utc_entry(14, 22, "fog")])

        assert day.most_significant_weather_am.weather is RankedWeatherPhenomena.fog
        assert day.most_significant_weather_pm.weather is RankedWeatherPhenomena.clear

    def test_afternoon_utc_entry_lands_in_pm(self):
        # 21:00Z == 15:00 MDT
        day = summary(DENVER, [utc_entry(21, 22, "hail")])

        assert day.most_significant_weather_am.weather is RankedWeatherPhenomena.clear
        assert day.most_significant_weather_pm.weather is RankedWeatherPhenomena.hail

    def test_am_and_pm_are_reported_separately(self):
        day = summary(DENVER, [utc_entry(14, 22, "fog"), utc_entry(21, 22, "hail")])

        assert day.most_significant_weather_am.weather is RankedWeatherPhenomena.fog
        assert day.most_significant_weather_pm.weather is RankedWeatherPhenomena.hail
        assert day.most_significant_weather.weather is RankedWeatherPhenomena.hail

    def test_entry_exactly_at_noon_is_pm(self):
        # 18:00Z == 12:00 MDT
        day = summary(DENVER, [utc_entry(18, 22, "snow")])

        assert day.most_significant_weather_am.weather is RankedWeatherPhenomena.clear
        assert day.most_significant_weather_pm.weather is RankedWeatherPhenomena.snow

    def test_split_follows_the_local_zone_not_utc(self):
        """19:00Z is AM in Phoenix (12:00 MST is 19:00Z) but PM in Denver."""
        entries = [utc_entry(19, 22, "rain")]

        assert (
            summary(DENVER, entries).most_significant_weather_pm.weather
            is RankedWeatherPhenomena.rain
        )
        assert (
            summary(PHOENIX, entries).most_significant_weather_pm.weather
            is RankedWeatherPhenomena.rain
        )
        # 18:00Z == 11:00 MST -> AM in Phoenix, but 12:00 MDT -> PM in Denver
        earlier = [utc_entry(18, 22, "rain")]
        assert (
            summary(PHOENIX, earlier).most_significant_weather_am.weather
            is RankedWeatherPhenomena.rain
        )
        assert (
            summary(DENVER, earlier).most_significant_weather_pm.weather
            is RankedWeatherPhenomena.rain
        )

    def test_reported_valid_times_are_localized(self):
        """UTC in, local out -- conversion happens only at the display edge."""
        day = summary(DENVER, [utc_entry(21, 22, "hail")])

        pm = day.most_significant_weather_pm

        assert pm.valid_time.tzinfo is DENVER
        assert pm.valid_time.hour == 15
        assert pm.__json__()["valid_time"] == "2026-08-22T15:00:00-06:00"

    def test_empty_split_serializes_with_null_valid_time(self):
        day = summary(DENVER, [utc_entry(21, 22, "hail")])

        assert day.most_significant_weather_am.__json__() == {
            "valid_time": None,
            "weather": "clear",
        }

    def test_noon_is_local_wall_clock(self):
        day = summary(DENVER, [])

        assert day.noon.hour == 12
        assert day.noon.tzinfo is DENVER


class TestBuildDayBuckets:
    def test_first_bucket_starts_now_and_ends_at_next_midnight(self):
        now = datetime(2026, 8, 22, 15, 30, tzinfo=DENVER)

        first_start, first_end = build_day_buckets(now)[0]

        assert first_start == now
        assert first_end == wall(datetime(2026, 8, 23).date(), 0, DENVER)

    def test_buckets_are_contiguous(self):
        buckets = build_day_buckets(datetime(2026, 8, 22, 15, tzinfo=DENVER))

        for (_, end), (next_start, _) in zip(buckets, buckets[1:]):
            assert end == next_start

    def test_requested_day_count(self):
        assert len(build_day_buckets(datetime(2026, 8, 22, tzinfo=DENVER), days=3)) == 3

    def test_every_boundary_is_local_midnight(self):
        buckets = build_day_buckets(datetime(2026, 8, 22, 15, tzinfo=DENVER))

        for start, _ in buckets[1:]:
            assert (start.hour, start.minute) == (0, 0)

    def test_spring_forward_day_is_23_hours(self):
        buckets = build_day_buckets(SPRING_FORWARD - timedelta(hours=1), days=3)
        # bucket[0] runs to midnight; bucket[1] is the full transition day
        start, end = buckets[1]

        assert elapsed(start, end) == timedelta(hours=23)

    def test_fall_back_day_is_25_hours(self):
        buckets = build_day_buckets(FALL_BACK - timedelta(hours=1), days=3)
        start, end = buckets[1]

        assert elapsed(start, end) == timedelta(hours=25)

    def test_transition_days_still_span_midnight_to_midnight(self):
        for anchor in (SPRING_FORWARD, FALL_BACK):
            _, (start, end) = build_day_buckets(anchor - timedelta(hours=1), days=3)[:2]

            assert (start.hour, end.hour) == (0, 0)
            assert end.date() - start.date() == timedelta(days=1)

    def test_non_dst_zone_days_are_all_24_hours(self):
        buckets = build_day_buckets(datetime(2026, 11, 1, tzinfo=PHOENIX), days=4)

        for start, end in buckets[1:]:
            assert elapsed(start, end) == timedelta(hours=24)

    def test_naive_now_is_rejected(self):
        with pytest.raises(ValueError, match="timezone-aware"):
            build_day_buckets(datetime(2026, 8, 22, 15))


class TestSliceSeries:
    def test_keeps_only_overlapping_entries_and_attaches_intervals(self):
        series = {
            "uom": "wmoUnit:degC",
            "values": [utc_entry(h, 22) for h in (0, 6, 12, 18)],
        }

        sliced = slice_series(
            series,
            datetime(2026, 8, 22, 6, tzinfo=UTC),
            datetime(2026, 8, 22, 13, tzinfo=UTC),
        )

        assert [e["interval"].start.hour for e in sliced["values"]] == [6, 12]
        assert all(isinstance(e["interval"], Interval) for e in sliced["values"])

    def test_valid_time_string_is_preserved_verbatim(self):
        original = utc_entry(6, 22)["validTime"]

        sliced = slice_series(
            {"values": [utc_entry(6, 22)]},
            datetime(2026, 8, 22, tzinfo=UTC),
            datetime(2026, 8, 23, tzinfo=UTC),
        )

        assert sliced["values"][0]["validTime"] == original

    def test_uom_is_carried_over_when_present(self):
        sliced = slice_series(
            {"uom": "wmoUnit:degC", "values": []},
            datetime(2026, 8, 22, tzinfo=UTC),
            datetime(2026, 8, 23, tzinfo=UTC),
        )

        assert sliced["uom"] == "wmoUnit:degC"

    def test_uom_absent_stays_absent(self):
        sliced = slice_series(
            {"values": []},
            datetime(2026, 8, 22, tzinfo=UTC),
            datetime(2026, 8, 23, tzinfo=UTC),
        )

        assert "uom" not in sliced

    def test_utc_entries_slice_against_a_local_window(self):
        """The whole point: no conversion needed, aware datetimes just compare."""
        series = {"values": [utc_entry(h, 22) for h in range(0, 24, 3)]}
        start = wall(datetime(2026, 8, 22).date(), 0, DENVER)  # 06:00Z

        sliced = slice_series(series, start, start + timedelta(days=1))

        assert [e["interval"].start.hour for e in sliced["values"]] == [
            6,
            9,
            12,
            15,
            18,
            21,
        ]


class TestRequireAware:
    def test_passes_through_aware(self):
        dt = datetime(2026, 8, 22, tzinfo=UTC)

        assert require_aware(dt, "x") is dt

    def test_rejects_naive(self):
        with pytest.raises(ValueError, match="x must be timezone-aware"):
            require_aware(datetime(2026, 8, 22), "x")
