"""Shared primitives for 1-bit e-ink screens: canvas setup, text layout, and
per-cell error isolation. Screen-specific layouts (dashboard, etc.) build on
top of these rather than redefining them."""

import logging
from collections.abc import Callable, Sequence
from enum import Enum
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

if TYPE_CHECKING:
    from datetime import datetime

    from PIL import ImageFont

from weatherbit.graphics.fonts import Text
from weatherbit.graphics.types import HAlign, Region, VAlign

Draw = ImageDraw.ImageDraw
Img = Image.Image

PAPER = 0
INK = 1

LINE_WIDTH = 1

logger = logging.getLogger(__name__)

TextLine = tuple[str, "ImageFont.ImageFont | ImageFont.FreeTypeFont"]


def init_img(size: tuple[int, int]) -> tuple[Img, ImageDraw.ImageDraw]:
    img = Image.new("1", size, color=PAPER)
    draw = ImageDraw.Draw(img)

    return img, draw


def draw_text_rows(
    draw: Draw,
    region: Region,
    lines: Sequence[TextLine],
    gap: int = 0,
    h: HAlign = HAlign.CENTER,
    v: VAlign = VAlign.MIDDLE,
    color: int = INK,
) -> None:
    ink = [Region.measure_text(draw, text, font) for text, font in lines]
    rows = region.stack_rows([box.dimensions for box in ink], gap, h, v)
    for (text, font), box, row in zip(lines, ink, rows):
        draw.text((row.anchor - box.top_left).as_coords(), text, color, font)


def guarded(
    label: str, region: Region, draw: Draw, fill: Callable[..., None], *args: object
) -> None:
    """Run a cell's ``fill_*`` function, rendering an "Err" cell on failure.

    A single bad cell (missing data, a bug) shouldn't blank the whole
    screen, so failures are caught, logged, and replaced with a fallback.
    """
    try:
        fill(region, draw, *args)
    except Exception:
        logger.exception("failed to render %s", label)
        draw_text_rows(draw, region, [("Err", Text.MD)])


class LabelPlacement(str, Enum):
    """Where a secondary screen's name sits in its header band."""

    RIGHT = "right"
    RIGHT_COLUMN = "right_column"
    RIGHT_TWO_COLUMNS = "right_two_columns"


def fill_header(
    region: Region,
    draw: Draw,
    name: str,
    when: "datetime",
    placement: LabelPlacement = LabelPlacement.RIGHT,
    fmt: str = "%-m/%-d",
) -> None:
    """Header band for the secondary screens: date centred over the left grid
    column, screen name placed per ``placement``"""
    draw.rectangle(region.as_draw_box(), fill=INK)

    columns = region.split_columns(3)

    if placement is LabelPlacement.RIGHT_COLUMN:
        name_region, name_align = columns[2], HAlign.CENTER
    elif placement is LabelPlacement.RIGHT_TWO_COLUMNS:
        name_box = columns[1].bounding_box().union(columns[2].bounding_box())
        name_region, name_align = name_box.to_region(), HAlign.CENTER
    else:
        name_region, name_align = region, HAlign.RIGHT

    date_text = when.strftime(fmt)
    xy = columns[0].text_anchor(draw, date_text, Text.SM, HAlign.CENTER, VAlign.MIDDLE)
    draw.text(xy, date_text, PAPER, Text.SM)

    # A name wider than its column would centre itself off the edge of the
    # band, so keep it inside the header even if that breaks the centring.
    name_ink = Region.measure_text(draw, name, Text.SM)
    x, y = name_region.text_anchor(draw, name, Text.SM, name_align, VAlign.MIDDLE)
    x = min(max(x, region.left - name_ink.left), region.right - name_ink.right)
    draw.text((x, y), name, PAPER, Text.SM)
