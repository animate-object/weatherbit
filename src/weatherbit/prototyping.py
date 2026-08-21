from datetime import datetime

from PIL import Image, ImageDraw, ImageFont

from weatherbit.airnow_aqi import AqiResult

Draw = ImageDraw.ImageDraw
Img = Image.Image
Coords = tuple[float, float]
Vector = list[Coords]


BOTTOM_LINE: Vector = [[0, 132], [200, 132]]
EDGE_COL_1: Vector = [[0, 0], [0, BOTTOM_LINE[0][1]]]
EDGE_COL_2: Vector = [[66, 0], [66, BOTTOM_LINE[0][1]]]
EDGE_COL_3: Vector = [[134, 0], [134, BOTTOM_LINE[0][1]]]

PAPER = 0
INK = 1

LINE_WIDTH = 2


class Font:
    SM = ImageFont.load_default(10)
    MD = ImageFont.load_default(18)
    LG = ImageFont.load_default(36)


def point_add(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    return (a[0] + b[0], a[1] + b[1])


def draw_lines(draw: ImageDraw.ImageDraw, lines: list[Vector]) -> None:
    for line in lines:
        draw.line(line, fill=INK, width=LINE_WIDTH)


def draw_date_headers(
    draw: ImageDraw.ImageDraw,
    date: datetime,
    offset1: Coords,
    offset2: Coords,
    offset3: Coords,
) -> None:
    dow = date.strftime("%a")
    mon = date.strftime("%b")
    day = date.strftime("%d")

    draw.text(offset1, dow, INK, Font.SM)
    draw.text(offset2, mon, INK, Font.SM)
    draw.text(offset3, day, INK, Font.SM)


def init_img(size: tuple[int, int]) -> tuple[Img, ImageDraw.ImageDraw]:
    img = Image.new("1", size, color=PAPER)
    draw = ImageDraw.Draw(img)

    return img, draw


def draw_aqi_col(draw: ImageDraw.ImageDraw, aqi_result: AqiResult) -> None:
    aqi = aqi_result.aqi

    y_offset = 12 + 4  # accounts for date header
    x_offset = 2

    draw.text((x_offset, y_offset), str(aqi.aqi), INK, Font.LG)

    y_offset = y_offset + 36 + 2

    draw.text((x_offset, y_offset), aqi.category, INK, Font.SM)

    y_offset = y_offset + 12 + 20

    for component in sorted(aqi_result.current, key=lambda c: c.name):
        draw.text(
            (x_offset, y_offset),
            f"{component.short_name}: {component.aqi}",
            INK,
            Font.SM,
        )
        y_offset += 12 + 2


def test_image(aqi_result: AqiResult, now_: datetime) -> bytes:
    img, draw = init_img((200, 200))

    draw_lines(
        draw,
        [BOTTOM_LINE, EDGE_COL_2, EDGE_COL_3],
    )

    draw_date_headers(
        draw,
        date=now_,
        offset1=point_add(EDGE_COL_1[0], [2, 1]),
        offset2=point_add(EDGE_COL_2[0], [LINE_WIDTH + 2, 1]),
        offset3=point_add(EDGE_COL_3[0], [LINE_WIDTH + 2, 1]),
    )

    draw_aqi_col(draw, aqi_result)

    packed_bytes = img.tobytes()
    return packed_bytes
