import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Flask, Request, Response, jsonify, request
from flask_cors import CORS

from weatherbit.airnow_aqi import AqiResult, fetch_all_aqi_data
from weatherbit.astral_data import fetch_all_astral_data
from weatherbit.cache import cache
from weatherbit.config import Config
from weatherbit.err import AppError
from weatherbit.graphics.registry import (
    DEFAULT_SCREEN,
    SCREENS,
    ScreenSpec,
    UnknownScreenError,
    resolve_screens,
)
from weatherbit.json_provider import DunderJSONProvider
from weatherbit.noaa.noaa_weather import fetch_all_weather_data
from weatherbit.units import Units, parse_units

logger = logging.getLogger(__name__)

app = Flask(__name__)
app.json = DunderJSONProvider(app)
CORS(app, origins=["http://localhost:5173"])
cache.init_app(app)


@app.errorhandler(AppError)
def handle_app_error(err):
    response = jsonify(err.to_dict())
    response.status_code = err.status_code
    return response


def build_header() -> bytes:
    """8 byte header:
    0         1    2    3   4    5   6   7
    version  |16 bit w |16 bit h| 3x reserved
    """
    version_w_h: bytes = (
        (1).to_bytes(1, "little")
        + (200).to_bytes(2, "little")
        + (200).to_bytes(2, "little")
    )
    header_ = version_w_h.ljust(8, b"\x00")

    return header_


def build_v2_header(screenct: int) -> bytes:
    """8 byte header:
    0         1    2    3   4     5         6   7
    version  |16 bit w |16 bit h| screen_ct |2x reserved
    """
    version_w_h: bytes = (
        (2).to_bytes(1, "little")
        + (200).to_bytes(2, "little")
        + (200).to_bytes(2, "little")
        + (screenct).to_bytes(1, "little")
    )
    header_ = version_w_h.ljust(8, b"\x00")

    return header_


def get_tz(request: Request) -> ZoneInfo:
    tz_name = request.headers.get("X-Timezone", Config.FALLBACK_TZ_NAME)
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return ZoneInfo(Config.FALLBACK_TZ_NAME)


def get_now(request: Request) -> datetime:
    return datetime.now(get_tz(request))


def get_units(request: Request) -> Units:
    return parse_units(request.args.get("unit"))


def call_service[**P, T](
    fn: Callable[P, T], *args: P.args, **kwargs: P.kwargs
) -> T | dict:
    op = getattr(fn, "__name__", repr(fn))
    try:
        return fn(*args, **kwargs)
    except Exception as e:  # noqa: BLE001
        return {
            "message": "operation failed",
            "exception": f"{type(e).__name__}: {e}",
            "operation": op,
        }


@app.get("/screens")
def screens():
    return jsonify([{"id": s.id, "label": s.label} for s in SCREENS.values()])


def get_screens(request: Request) -> tuple[list[ScreenSpec], bool]:
    """Screens to render, plus whether the v2 (multi-screen) header applies.

    An absent or empty ``?screens`` keeps the v1 single-screen behavior driven
    by ``?screen``.
    """
    requested = resolve_screens(request.args.get("screens", ""))
    if requested:
        return requested, True

    screen_id = request.args.get("screen", DEFAULT_SCREEN)
    screen = SCREENS.get(screen_id)
    if screen is None:
        raise UnknownScreenError(screen_id)
    return [screen], False


@app.get("/")
def index():
    try:
        screens_, multi = get_screens(request)
    except UnknownScreenError as e:
        return jsonify({"message": str(e)}), 404

    now = get_now(request)
    aqi = call_service(fetch_all_aqi_data, now)
    if not isinstance(aqi, AqiResult):
        logger.warning("aqi service failed: %s", aqi)
        aqi = AqiResult.err()
    weather = fetch_all_weather_data(now, get_units(request))
    astral = fetch_all_astral_data(now)

    header = build_v2_header(len(screens_)) if multi else build_header()
    payload = b"".join(screen.draw(aqi, weather, astral, now) for screen in screens_)

    return Response(header + payload, content_type="application/octet-stream")


@app.get("/debug")
def debug():
    now = get_now(request)
    return jsonify(
        {
            "aqi": call_service(fetch_all_aqi_data, now),
            "weather": call_service(
                fetch_all_weather_data,
                now,
                get_units(request),
            ),
            "astral": call_service(fetch_all_astral_data, now),
        }
    )


if __name__ == "__main__":
    app.run(debug=True, port=5001)
