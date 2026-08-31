"""Dashboard layout: a thin date/sunrise/sunset header band above a 3x3 grid,
with the astro cell left blank for now."""

from dataclasses import dataclass
from datetime import datetime, tzinfo

from weatherbit.airnow_aqi import AqiBaseComponent, AqiResult
from weatherbit.astral_data import AstralResult
from weatherbit.graphics.fonts import Text
from weatherbit.graphics.screen import (
    INK,
    PAPER,
    Draw,
    draw_text_rows,
    guarded,
    init_img,
)
from weatherbit.graphics.types import HAlign, Point, Region, VAlign
from weatherbit.graphics.weather import Weather, glyph_for_weather
from weatherbit.noaa.day_summary import SingleDayForecastSummary
from weatherbit.noaa.noaa_types import wall
from weatherbit.noaa.noaa_weather import WeatherResult

MAX = Point.from_coords([200, 200])

HEADER_HEIGHT = 26
DIVIDER_WIDTH = 2


@dataclass
class DashboardAltRegions:
    header: Region
    top_left: Region
    top_center: Region
    top_right: Region
    mid_left: Region
    mid_center: Region
    mid_right: Region
    bottom_left: Region
    bottom_center: Region
    bottom_right: Region


def build_regions_alt(draw: Draw) -> DashboardAltRegions:
    canvas = Region.from_size(MAX.as_coords())
    header, grid = canvas.split_rows([HEADER_HEIGHT, canvas.height - HEADER_HEIGHT])
    rows = grid.split_rows(3)

    dividers = [header.bottom - 1, *(row.bottom - 1 for row in rows[:-1])]
    for y in dividers:
        draw.line([(canvas.left, y), (canvas.right - 1, y)], INK, width=DIVIDER_WIDTH)

    cells = [row.split_columns(3) for row in rows]
    return DashboardAltRegions(
        header=header,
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
    if aqi.is_err:
        raise ValueError("AQI data unavailable")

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


def fill_current_weather(
    region: Region, draw: Draw, weather: WeatherResult, astral: AstralResult
):
    if weather.current is None:
        return

    significant = weather.current.significant_weather
    observed_at = weather.current.observed_at
    is_daytime = astral.today.sunrise <= observed_at <= astral.today.sunset
    glyph = glyph_for_weather(significant.weather.value, is_daytime)
    draw_text_rows(draw, region, [[glyph, Weather.LG]])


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
    am_glyph = glyph_for_weather(am.weather.value, True)
    pm_glyph = glyph_for_weather(pm.weather.value, False)
    draw_text_rows(
        draw,
        region,
        [[am_glyph, Weather.SM], [pm_glyph, Weather.SM]],
        gap=4,
    )


def fill_header(region: Region, draw: Draw, astral: AstralResult, tz: tzinfo) -> None:
    draw.rectangle(region.as_draw_box(), fill=INK)

    sunrise = astral.today.sunrise.astimezone(tz)
    sunset = astral.today.sunset.astimezone(tz)
    items = [
        sunrise.strftime("%-m/%-d"),
        sunrise.strftime("%H:%M"),
        sunset.strftime("%H:%M"),
    ]
    boxes = [Region.measure_text(draw, text, Text.SM) for text in items]
    placed = region.stack_columns(
        [box.dimensions for box in boxes], gap=20, h=HAlign.CENTER, v=VAlign.MIDDLE
    )
    for text, box, cell in zip(items, boxes, placed):
        draw.text((cell.anchor - box.top_left).as_coords(), text, PAPER, Text.SM)


def fill_now(region: Region, draw: Draw, tz: tzinfo) -> None:
    draw.rectangle(region.as_draw_box(), fill=INK)

    text = datetime.now(tz).strftime("%H:%M")
    box = Region.measure_text(draw, text, Text.SM)
    placed = region.stack_rows([box.dimensions], 0, HAlign.CENTER, VAlign.MIDDLE)[0]
    draw.text((placed.anchor - box.top_left).as_coords(), text, PAPER, Text.SM)


def fill_forecast_aqi(
    region: Region, draw: Draw, forecast: AqiBaseComponent | None
) -> None:
    if forecast is None:
        raise ValueError("AQI forecast unavailable")

    cat_name = forecast.short_cat_name
    font_size = Text.SM if len(cat_name) > 4 else Text.MD
    draw_text_rows(draw, region, [[cat_name, font_size]])


def pick_aqi_forecast(
    aqi: AqiResult, tz: tzinfo
) -> tuple[AqiBaseComponent | None, bool]:
    """Before noon, today's forecast is still ahead of us and worth showing.

    After noon, current conditions have likely caught up to today's forecast,
    so tomorrow's becomes the more interesting one -- falling back to today's
    if tomorrow's isn't published yet. Returns the chosen forecast and whether
    it belongs in the "today" row.
    """
    now = datetime.now(tz)
    noon = wall(now.date(), 12, tz)

    if now >= noon and aqi.forecast_tomorrow is not None:
        return aqi.forecast_tomorrow, False

    return aqi.forecast_today, True


def draw_dashboard_alt(
    aqi: AqiResult, weather: WeatherResult, astral: AstralResult, tz: tzinfo
) -> bytes:
    img, draw = init_img((200, 200))

    regions = build_regions_alt(draw)

    guarded("header", regions.header, draw, fill_header, astral, tz)
    # row 1 - current conditions
    guarded("current_aqi", regions.top_left, draw, fill_current_aqi, aqi)
    guarded("current_temp", regions.top_center, draw, fill_current_temp, weather)
    guarded(
        "current_weather",
        regions.top_right,
        draw,
        fill_current_weather,
        weather,
        astral,
    )
    # row 2/3 left cells: the AQI forecast goes in whichever row its valid date
    # actually falls on, and "now" fills the other one.
    forecast, aqi_today = pick_aqi_forecast(aqi, tz)
    aqi_cell = regions.mid_left if aqi_today else regions.bottom_left
    now_cell = regions.bottom_left if aqi_today else regions.mid_left
    guarded("forecast_aqi", aqi_cell, draw, fill_forecast_aqi, forecast)
    guarded("now", now_cell, draw, fill_now, tz)

    guarded("today_high_low", regions.mid_center, draw, fill_today_high_low, weather)
    guarded("today_weather", regions.mid_right, draw, fill_today_weather, weather)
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
