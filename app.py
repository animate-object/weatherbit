from datetime import datetime

from flask import Flask, Response
from flask_cors import CORS

from weatherbit.aqi import fake_aqi_result
from weatherbit.prototyping import test_image

app = Flask(__name__)
CORS(app, origins=["http://localhost:5173"])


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


@app.get("/")
def index():
    now_ = datetime.now()  # noqa: DTZ005
    return Response(
        build_header() + test_image(fake_aqi_result(), now_),
        content_type="application/octet-stream",
    )


if __name__ == "__main__":
    app.run(debug=True, port=5001)
