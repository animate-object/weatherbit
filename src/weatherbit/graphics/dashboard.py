"""Draws a dashboard for the day with AQI and Weather data"""

from dataclasses import dataclass
from datetime import datetime

from weatherbit.airnow_aqi import AqiResult
from weatherbit.graphics.fonts import Text
from weatherbit.graphics.screen import Draw, draw_text_rows, guarded, init_img
from weatherbit.graphics.types import Point, Region
from weatherbit.graphics.weather import Weather, glyph_for_weather
from weatherbit.noaa.day_summary import SingleDayForecastSummary
from weatherbit.noaa.noaa_types import wall
from weatherbit.noaa.noaa_weather import WeatherResult

# No sunrise/sunset data at hand here, so am/pm icons use a fixed representative
# hour when a half-day has no reported weather to pin a valid_time to.
AM_APPROX_HOUR = 9
PM_APPROX_HOUR = 15

INK = 1

ORIGIN = Point.from_coords([0, 0])
MAX = Point.from_coords([200, 200])


@dataclass
class DashboardRegions:
    top_left: Region
    top_center: Region
    top_right: Region
    mid_left: Region
    mid_center: Region
    mid_right: Region
    bottom_left: Region
    bottom_center: Region
    bottom_right: Region


def build_regions(draw: Draw) -> DashboardRegions:
    canvas = Region.from_size(MAX.as_coords())
    rows = canvas.split_rows(3)

    for row in rows[:-1]:
        y = row.bottom - 1
        draw.line([(canvas.left, y), (canvas.right - 1, y)], INK, width=3)

    cells = [row.split_columns(3) for row in rows]
    return DashboardRegions(
        top_left=cells[0][0],
        top_center=cells[0][1],
        top_right=cells[0][2],
        mid_left=cells[1][0],
        mid_center=cells[1][1],
        mid_right=cells[1][2],
        bottom_left=cells[2][0],
        bottom_center=cells[2][1],
        bottom_right=cells[2][2],
    )


def fill_current_aqi(region: Region, draw: Draw, aqi: AqiResult):
    draw_text_rows(
        draw,
        region,
        [
            [str(aqi.primary.aqi), Text.LG],
            [aqi.primary.short_cat_name, Text.SM],
        ],
        4,
    )


def fill_current_temp(region: Region, draw: Draw, weather: WeatherResult):
    current_temp = weather.current.temperature
    draw_text_rows(
        draw,
        region,
        [[f"{current_temp.value:.0f}{current_temp.friendly_unit}", Text.MD]],
        4,
    )


def fill_current_weather(region: Region, draw: Draw, weather: WeatherResult):
    if weather.current is None:
        return

    significant = weather.current.significant_weather
    glyph = glyph_for_weather(significant.weather.value, weather.current.observed_at)
    draw_text_rows(draw, region, [[glyph, Weather.LG]])


def fill_today_astro(region: Region, draw: Draw, weather: WeatherResult):
    astro = weather.astro
    clock_sunrise = astro.sunrise
    clock_sunset = astro.sunset
    draw_text_rows(
        draw,
        region,
        [
            [clock_sunrise.strftime("%-m/%-d"), Text.SM],
            [clock_sunrise.strftime("%H:%M"), Text.SM],
            [clock_sunset.strftime("%H:%M"), Text.SM],
        ],
        4,
    )


def fill_today_high_low(region: Region, draw: Draw, weather: WeatherResult):
    today = weather.days[0]
    high = today.high or "err"
    low = today.low or "err"
    draw_text_rows(
        draw,
        region,
        [
            [f"{high.value:.0f}{high.friendly_unit}", Text.MD],
            [f"{low.value:.0f}{low.friendly_unit}", Text.MD],
        ],
        4,
    )


def fill_today_weather(region: Region, draw: Draw, weather: WeatherResult):
    fill_am_pm_weather(region, draw, weather.days[0])


def fill_tomorrow_aqi(region: Region, draw: Draw, aqi: AqiResult):
    primary = aqi.forecast_aqi
    cat_name = primary.short_cat_name
    font_size = Text.SM if len(cat_name) > 4 else Text.MD
    draw_text_rows(
        draw,
        region,
        [
            [primary.short_cat_name, font_size],
        ],
    )


def fill_tomorrow_high_low(region: Region, draw: Draw, weather: WeatherResult):
    tomorrow = weather.days[1]
    high = tomorrow.high
    low = tomorrow.low
    draw_text_rows(
        draw,
        region,
        [
            [f"{high.value:.0f}{high.friendly_unit}", Text.MD],
            [f"{low.value:.0f}{low.friendly_unit}", Text.MD],
        ],
        4,
    )


def fill_tomorrow_weather(region: Region, draw: Draw, weather: WeatherResult):
    fill_am_pm_weather(region, draw, weather.days[1])


def fill_am_pm_weather(
    region: Region, draw: Draw, day: SingleDayForecastSummary
) -> None:
    am = day.most_significant_weather_am
    pm = day.most_significant_weather_pm
    am_glyph = glyph_for_weather(am.weather.value, _approx_tod(day, AM_APPROX_HOUR))
    pm_glyph = glyph_for_weather(pm.weather.value, _approx_tod(day, PM_APPROX_HOUR))
    draw_text_rows(
        draw,
        region,
        [[am_glyph, Weather.SM], [pm_glyph, Weather.SM]],
        gap=4,
    )


def _approx_tod(day: SingleDayForecastSummary, hour: int) -> datetime:
    return wall(day.start.date(), hour, day.start.tzinfo)


def draw_dashboard(
    aqi: AqiResult,
    weather: WeatherResult,
) -> bytes:
    img, draw = init_img((200, 200))

    regions = build_regions(draw)

    # row 1 - current conditions
    guarded("current_aqi", regions.top_left, draw, fill_current_aqi, aqi)
    guarded("current_temp", regions.top_center, draw, fill_current_temp, weather)
    guarded("current_weather", regions.top_right, draw, fill_current_weather, weather)
    # row 2 - today's forecast
    guarded("today_astro", regions.mid_left, draw, fill_today_astro, weather)
    guarded("today_high_low", regions.mid_center, draw, fill_today_high_low, weather)
    guarded("today_weather", regions.mid_right, draw, fill_today_weather, weather)
    # row 3 - tomorrow in brief
    guarded("tomorrow_aqi", regions.bottom_left, draw, fill_tomorrow_aqi, aqi)
    guarded(
        "tomorrow_high_low",
        regions.bottom_center,
        draw,
        fill_tomorrow_high_low,
        weather,
    )
    guarded(
        "tomorrow_weather", regions.bottom_right, draw, fill_tomorrow_weather, weather
    )

    return img.tobytes()
