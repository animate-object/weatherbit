## Detailed dashboard for AQI data


from datetime import datetime

from weatherbit.airnow_aqi import AqiBaseComponent, AqiComponent, AqiResult
from weatherbit.astral_data import AstralResult
from weatherbit.graphics.fonts import Text
from weatherbit.graphics.layout import build_three_by_three_layout
from weatherbit.graphics.screen import (
    INK,
    PAPER,
    Draw,
    LabelPlacement,
    draw_text_rows,
    fill_header,
    guarded,
    init_img,
)
from weatherbit.graphics.types import Region
from weatherbit.noaa.noaa_weather import WeatherResult
from weatherbit.util import first

AQI_COMPONENT_NAMES = ["OZONE", "PM2.5", "PM10"]


def forecast_day_label(forecast: AqiBaseComponent, now: datetime) -> str:
    if forecast.day is None:
        return ""
    if forecast.day == now.date():
        return "today"
    return forecast.day.strftime("%a").lower()


def fill_aqi_row(
    current: AqiComponent | None,
    forecast: AqiBaseComponent | None,
    is_primary: bool,
    now: datetime,
    draw: Draw,
    left: Region,
    mid: Region,
    right: Region,
):
    if is_primary:
        draw.rectangle(left.as_draw_box(), fill=INK),

    draw_text_rows(
        draw,
        left,
        [[current.name, Text.SM]],
        color=PAPER if is_primary else INK,
    )
    draw_text_rows(
        draw,
        mid,
        [
            [str(current.aqi), Text.LG],
            [current.short_cat_name, Text.SM],
        ],
        4,
    )
    if forecast:
        draw_text_rows(
            draw,
            right,
            [
                [forecast.short_cat_name, Text.SM],
                [forecast_day_label(forecast, now), Text.SM],
            ],
            4,
        )
    else:
        draw_text_rows(draw, right, [["n/a", Text.SM]])


def draw_aqi_detail(
    aqi: AqiResult,
    _weather: WeatherResult,
    _astral: AstralResult,
    now: datetime,
) -> bytes:
    img, draw = init_img((200, 200))
    layout = build_three_by_three_layout(draw)

    guarded(
        "header",
        layout.header,
        draw,
        fill_header,
        "aqi detail",
        now,
        LabelPlacement.RIGHT_TWO_COLUMNS,
    )

    rows = [layout.top, layout.mid, layout.bottom]

    for i, component in enumerate(AQI_COMPONENT_NAMES):
        current = first(aqi.current, lambda c, name=component: c.name == name)
        forecast = max(
            [c for c in aqi.forecast if c.name == component and c.date is not None],
            key=lambda forecast: forecast.date,
            default=None,
        )
        fill_aqi_row(
            current,
            forecast,
            current.name == aqi.primary.name,
            now,
            draw,
            *rows[i],
        )

    return img.tobytes()
