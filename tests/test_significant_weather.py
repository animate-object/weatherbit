import pytest

from weatherbit.noaa.day_summary import RankedWeatherPhenomena, SignificantWeather
from weatherbit.noaa.noaa_types import Interval, WeatherCondition, WeatherEntry


def condition(weather: str | None) -> WeatherCondition:
    return {
        "coverage": None if weather is None else "likely",
        "weather": weather,
        "intensity": None,
        "visibility": {"unitCode": "wmoUnit:m", "value": None},
        "attributes": [],
    }


def entry(valid_time: str, *phenomena: str | None) -> WeatherEntry:
    """A sliced entry -- ``interval`` attached, as ``slice_series`` leaves it."""
    return {
        "validTime": valid_time,
        "interval": Interval.parse(valid_time),
        "value": [condition(p) for p in phenomena],
    }


T0 = "2026-08-22T00:00:00+00:00/PT1H"
T1 = "2026-08-22T01:00:00+00:00/PT1H"
T2 = "2026-08-22T02:00:00+00:00/PT1H"

START0 = Interval.parse(T0).start
START1 = Interval.parse(T1).start
START2 = Interval.parse(T2).start


class TestFromWeatherEntry:
    def test_empty_value_list_is_clear(self):
        result = SignificantWeather.from_weather_entry(entry(T0))

        assert result.valid_time == START0
        assert result.weather is RankedWeatherPhenomena.clear

    def test_null_weather_is_clear_not_missing(self):
        result = SignificantWeather.from_weather_entry(entry(T0, None))

        assert result.weather is RankedWeatherPhenomena.clear

    def test_single_phenomenon(self):
        result = SignificantWeather.from_weather_entry(entry(T0, "fog"))

        assert result.valid_time == START0
        assert result.weather is RankedWeatherPhenomena.fog

    def test_picks_highest_ranked_of_concurrent_phenomena(self):
        result = SignificantWeather.from_weather_entry(
            entry(T0, "fog", "thunderstorms", "rain")
        )

        assert result.weather is RankedWeatherPhenomena.thunderstorms

    def test_ordering_within_entry_does_not_matter(self):
        forward = SignificantWeather.from_weather_entry(entry(T0, "snow", "drizzle"))
        reverse = SignificantWeather.from_weather_entry(entry(T0, "drizzle", "snow"))

        assert forward.weather is reverse.weather is RankedWeatherPhenomena.snow

    def test_null_conditions_are_skipped_among_real_ones(self):
        result = SignificantWeather.from_weather_entry(entry(T0, None, "hail", None))

        assert result.weather is RankedWeatherPhenomena.hail

    def test_unknown_phenomenon_raises(self):
        with pytest.raises(KeyError):
            SignificantWeather.from_weather_entry(entry(T0, "sharknado"))


class TestFromWeatherEntries:
    def test_no_entries_is_clear_with_blank_valid_time(self):
        result = SignificantWeather.from_weather_entries([])

        assert result.valid_time is None
        assert result.weather is RankedWeatherPhenomena.clear

    def test_all_none_entries_is_clear(self):
        result = SignificantWeather.from_weather_entries([None, None])

        assert result.valid_time is None
        assert result.weather is RankedWeatherPhenomena.clear

    def test_none_entries_are_filtered_out(self):
        result = SignificantWeather.from_weather_entries(
            [None, entry(T1, "snow"), None]
        )

        assert result.valid_time == START1
        assert result.weather is RankedWeatherPhenomena.snow

    def test_picks_highest_ranked_across_entries(self):
        result = SignificantWeather.from_weather_entries(
            [entry(T0, "fog"), entry(T1, "thunderstorms"), entry(T2, "rain")]
        )

        assert result.valid_time == START1
        assert result.weather is RankedWeatherPhenomena.thunderstorms

    def test_ties_resolve_to_earliest_valid_time(self):
        result = SignificantWeather.from_weather_entries(
            [entry(T2, "rain"), entry(T0, "rain"), entry(T1, "rain")]
        )

        assert result.valid_time == START0
        assert result.weather is RankedWeatherPhenomena.rain

    def test_first_entry_wins_a_tie_with_a_later_one(self):
        result = SignificantWeather.from_weather_entries(
            [entry(T0, "snow"), entry(T2, "snow")]
        )

        assert result.valid_time == START0

    def test_all_clear_entries_stay_clear(self):
        result = SignificantWeather.from_weather_entries(
            [entry(T1, None), entry(T0, None)]
        )

        assert result.weather is RankedWeatherPhenomena.clear
        assert result.valid_time == START0

    def test_significant_weather_beats_earlier_clear_entry(self):
        result = SignificantWeather.from_weather_entries(
            [entry(T0, None), entry(T2, "freezing_rain")]
        )

        assert result.valid_time == START2
        assert result.weather is RankedWeatherPhenomena.freezing_rain


class TestRanking:
    @pytest.mark.parametrize(
        "lower,higher",
        [
            ("clear", "cloud_cover"),
            ("cloud_cover", "fog"),
            ("fog", "frost"),
            ("smoke", "high_wind"),
            ("high_wind", "drizzle"),
            ("drizzle", "rain"),
            ("rain", "snow"),
            ("snow", "thunderstorms"),
            ("thunderstorms", "volcanic_ash"),
        ],
    )
    def test_relative_severity(self, lower, higher):
        assert (
            RankedWeatherPhenomena[lower].value.rank
            < RankedWeatherPhenomena[higher].value.rank
        )

    def test_ranks_are_unique(self):
        ranks = [member.value.rank for member in RankedWeatherPhenomena]

        assert len(ranks) == len(set(ranks))

    def test_member_name_matches_phenomenon_name(self):
        for member in RankedWeatherPhenomena:
            assert member.name == member.value.name
