from flask import Flask, Response
from flask_cors import CORS
from PIL import Image, ImageDraw, ImageFont

app = Flask(__name__)
CORS(app, origins=["http://localhost:5174"])

def build_header() -> bytes:
    """8 byte header:
    0         1    2    3   4    5   6   7
    version  |16 bit w |16 bit h| 3x reserved
    """
    version_w_h: bytes = (1).to_bytes(1, 'little') + (200).to_bytes(2, 'little') + (200).to_bytes(2, 'little')
    header_ = version_w_h.ljust(8)
    return header_

def test_image() -> bytes:
    img = Image.new('1', (200, 200), color=0)  # mode '1' = 1-bit, 1=white
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 190, 50], fill=0, outline=1, width=2)
    draw.text((20, 60), "72°F", fill=1)
    packed_bytes = img.tobytes()  # already packed 1bpp, row-major!
    return packed_bytes

@app.get("/")
def index():
    return Response(build_header() + test_image(), content_type="application/octet-stream")


if __name__ == "__main__":
    app.run(debug=True, port=5001)
