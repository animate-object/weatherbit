from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Flask, Request, Response, jsonify
from flask_cors import CORS

from weatherbit.airnow_aqi import fetch_all_aqi_data
from weatherbit.cache import cache
from weatherbit.config import Config
from weatherbit.err import AppError
from weatherbit.noaa_weather import fetch_all_weather_data
from weatherbit.prototyping import test_image

app = Flask(__name__)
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
    header_ = version_w_h.ljust(8)

    return header_


def get_tz(request: Request) -> ZoneInfo:
    tz_name = request.headers.get("X-Timezone", Config.FALLBACK_TZ_NAME)
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return ZoneInfo(Config.FALLBACK_TZ_NAME)


def get_now(request: Request) -> ZoneInfo:
    return datetime.now(get_tz(request))


@app.get("/")
async def index():
    return Response(
        build_header() + test_image(fetch_all_aqi_data(), get_now()),
        content_type="application/octet-stream",
    )


@app.get("/debug")
def debug():
    return jsonify({"aqi": fetch_all_aqi_data(), "weather": fetch_all_weather_data()})


if __name__ == "__main__":
    app.run(debug=True, port=5001)
