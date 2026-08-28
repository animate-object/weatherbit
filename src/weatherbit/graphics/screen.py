"""Shared primitives for 1-bit e-ink screens: canvas setup, text layout, and
per-cell error isolation. Screen-specific layouts (dashboard, etc.) build on
top of these rather than redefining them."""

import logging
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

if TYPE_CHECKING:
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
) -> None:
    ink = [Region.measure_text(draw, text, font) for text, font in lines]
    rows = region.stack_rows([box.dimensions for box in ink], gap, h, v)
    for (text, font), box, row in zip(lines, ink, rows):
        draw.text((row.anchor - box.top_left).as_coords(), text, INK, font)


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
