"""Geometry primitives for laying out the e-ink display.

Everything here is integer pixel space with the origin at the top-left, which
is what Pillow expects. Conversions to and from the tuples Pillow uses live on
each type (``as_*`` instance methods, ``from_*`` classmethods) so drawing code
can stay in these types and only convert at the call boundary.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from PIL import ImageDraw, ImageFont

# Pillow's tuple flavours, named so signatures read clearly.
Coords = tuple[int, int]
Size = tuple[int, int]
Box = tuple[int, int, int, int]


class HAlign(str, Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class VAlign(str, Enum):
    TOP = "top"
    MIDDLE = "middle"
    BOTTOM = "bottom"


class Measurable(Protocol):
    """Anything that can report its own pixel footprint (glyph, icon, image)."""

    @property
    def size(self) -> Size: ...


@dataclass(frozen=True)
class Point:
    x: int
    y: int

    # -- pillow conversion --

    def as_coords(self) -> Coords:
        return (self.x, self.y)

    @classmethod
    def from_coords(cls, coords: Sequence[float]) -> Point:
        x, y = coords
        return cls(int(x), int(y))

    # -- cartesian math --

    def __add__(self, other: Point | Coords) -> Point:
        x, y = _coords(other)
        return Point(self.x + x, self.y + y)

    __radd__ = __add__

    def __sub__(self, other: Point | Coords) -> Point:
        x, y = _coords(other)
        return Point(self.x - x, self.y - y)

    def __rsub__(self, other: Point | Coords) -> Point:
        x, y = _coords(other)
        return Point(x - self.x, y - self.y)

    def __mul__(self, factor: float) -> Point:
        return Point(int(self.x * factor), int(self.y * factor))

    __rmul__ = __mul__

    def __floordiv__(self, divisor: int) -> Point:
        return Point(self.x // divisor, self.y // divisor)

    def __neg__(self) -> Point:
        return Point(-self.x, -self.y)

    def __iter__(self) -> Iterator[int]:
        yield self.x
        yield self.y

    def offset(self, dx: int = 0, dy: int = 0) -> Point:
        return Point(self.x + dx, self.y + dy)


@dataclass(frozen=True)
class Dimensions:
    width: int
    height: int

    # -- pillow conversion --

    def as_size(self) -> Size:
        return (self.width, self.height)

    @classmethod
    def from_size(cls, size: Sequence[float]) -> Dimensions:
        width, height = size
        return cls(int(width), int(height))

    @classmethod
    def of(cls, item: Measurable | Dimensions | Size) -> Dimensions:
        """Coerce anything with a footprint into ``Dimensions``."""
        if isinstance(item, Dimensions):
            return item
        if isinstance(item, tuple):
            return cls.from_size(item)
        return cls.from_size(item.size)

    def __iter__(self) -> Iterator[int]:
        yield self.width
        yield self.height

    @property
    def center(self) -> Point:
        return Point(self.width // 2, self.height // 2)

    def scaled(self, factor: float) -> Dimensions:
        return Dimensions(int(self.width * factor), int(self.height * factor))

    def shrunk(self, dx: int = 0, dy: int = 0) -> Dimensions:
        return Dimensions(max(0, self.width - dx), max(0, self.height - dy))

    def at(self, anchor: Point | Coords) -> Region:
        return Region(_point(anchor), self)


@dataclass(frozen=True)
class BoundingBox:
    """Half-open box: ``right``/``bottom`` are one past the last pixel, matching
    Pillow's ``textbbox`` and ``Image.crop`` conventions."""

    left: int
    top: int
    right: int
    bottom: int

    # -- pillow conversion --

    def as_box(self) -> Box:
        return (self.left, self.top, self.right, self.bottom)

    @classmethod
    def from_box(cls, box: Sequence[float]) -> BoundingBox:
        left, top, right, bottom = box
        return cls(int(left), int(top), int(right), int(bottom))

    def __iter__(self) -> Iterator[int]:
        yield from self.as_box()

    # -- derived geometry --

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    @property
    def dimensions(self) -> Dimensions:
        return Dimensions(self.width, self.height)

    @property
    def top_left(self) -> Point:
        return Point(self.left, self.top)

    @property
    def top_right(self) -> Point:
        return Point(self.right, self.top)

    @property
    def bottom_left(self) -> Point:
        return Point(self.left, self.bottom)

    @property
    def bottom_right(self) -> Point:
        return Point(self.right, self.bottom)

    @property
    def corners(self) -> tuple[Point, Point, Point, Point]:
        """Clockwise from the top-left, in this box's half-open coordinates."""
        return (self.top_left, self.top_right, self.bottom_right, self.bottom_left)

    @property
    def draw_corners(self) -> tuple[Point, Point, Point, Point]:
        """``corners`` as ``ImageDraw`` wants them, for ``polygon``/``line``.

        ImageDraw paints its end coordinate, so the half-open ``right``/``bottom``
        would overshoot by a pixel on each axis. Only those two edges shift, but
        that lands differently on each corner, so it is done here once.
        """
        return self.shifted_for_draw().corners

    def as_draw_box(self) -> Box:
        """``as_box`` shifted for ``ImageDraw``'s inclusive end coordinates."""
        return self.shifted_for_draw().as_box()

    def shifted_for_draw(self) -> BoundingBox:
        """This box with ``right``/``bottom`` moved onto the last painted pixel."""
        return BoundingBox(self.left, self.top, self.right - 1, self.bottom - 1)

    @property
    def center(self) -> Point:
        return Point((self.left + self.right) // 2, (self.top + self.bottom) // 2)

    def to_region(self) -> Region:
        return Region(self.top_left, self.dimensions)

    def translated(self, delta: Point | Coords) -> BoundingBox:
        dx, dy = _coords(delta)
        return BoundingBox(
            self.left + dx, self.top + dy, self.right + dx, self.bottom + dy
        )

    def union(self, other: BoundingBox) -> BoundingBox:
        return BoundingBox(
            min(self.left, other.left),
            min(self.top, other.top),
            max(self.right, other.right),
            max(self.bottom, other.bottom),
        )

    def intersection(self, other: BoundingBox) -> BoundingBox | None:
        box = BoundingBox(
            max(self.left, other.left),
            max(self.top, other.top),
            min(self.right, other.right),
            min(self.bottom, other.bottom),
        )
        if box.width <= 0 or box.height <= 0:
            return None
        return box

    def contains(self, point: Point | Coords) -> bool:
        x, y = _coords(point)
        return self.left <= x < self.right and self.top <= y < self.bottom


@dataclass(frozen=True)
class Region:
    """A rectangle placed on the canvas: where it starts, and how big it is."""

    anchor: Point
    dimensions: Dimensions

    # -- construction / pillow conversion --

    @classmethod
    def from_box(cls, box: Sequence[float]) -> Region:
        return BoundingBox.from_box(box).to_region()

    @classmethod
    def from_size(cls, size: Sequence[float]) -> Region:
        """Whole-canvas region, e.g. ``Region.from_size(img.size)``."""
        return cls(Point(0, 0), Dimensions.from_size(size))

    def as_box(self) -> Box:
        return self.bounding_box().as_box()

    def as_coords(self) -> Coords:
        return self.anchor.as_coords()

    def as_size(self) -> Size:
        return self.dimensions.as_size()

    # -- derived geometry --

    def bounding_box(self) -> BoundingBox:
        return BoundingBox(
            self.left, self.top, self.left + self.width, self.top + self.height
        )

    @property
    def width(self) -> int:
        return self.dimensions.width

    @property
    def height(self) -> int:
        return self.dimensions.height

    @property
    def left(self) -> int:
        return self.anchor.x

    @property
    def top(self) -> int:
        return self.anchor.y

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    @property
    def top_left(self) -> Point:
        return self.anchor

    @property
    def top_right(self) -> Point:
        return self.bounding_box().top_right

    @property
    def bottom_left(self) -> Point:
        return self.bounding_box().bottom_left

    @property
    def bottom_right(self) -> Point:
        return self.bounding_box().bottom_right

    @property
    def corners(self) -> tuple[Point, Point, Point, Point]:
        """Clockwise from the top-left, in half-open coordinates."""
        return self.bounding_box().corners

    @property
    def draw_corners(self) -> tuple[Point, Point, Point, Point]:
        """``corners`` as ``ImageDraw`` wants them, for ``polygon``/``line``."""
        return self.bounding_box().draw_corners

    def as_draw_box(self) -> Box:
        """``as_box`` shifted for ``ImageDraw``'s inclusive end coordinates."""
        return self.bounding_box().as_draw_box()

    @property
    def center(self) -> Point:
        return self.bounding_box().center

    def contains(self, point: Point | Coords) -> bool:
        return self.bounding_box().contains(point)

    # -- transforms --

    def translated(self, delta: Point | Coords) -> Region:
        return Region(self.anchor + _point(delta), self.dimensions)

    def inset(self, dx: int = 0, dy: int | None = None) -> Region:
        """Shrink inwards on all sides (negative values grow outwards)."""
        dy = dx if dy is None else dy
        return Region(
            self.anchor.offset(dx, dy),
            Dimensions(max(0, self.width - 2 * dx), max(0, self.height - 2 * dy)),
        )

    def padded(
        self, left: int = 0, top: int = 0, right: int = 0, bottom: int = 0
    ) -> Region:
        """Shrink by an independent amount per side."""
        return Region(
            self.anchor.offset(left, top),
            Dimensions(
                max(0, self.width - left - right), max(0, self.height - top - bottom)
            ),
        )

    def resized(self, dimensions: Dimensions | Size) -> Region:
        return Region(self.anchor, Dimensions.of(dimensions))

    # -- alignment --
    #
    # ``align_x``/``align_y`` are the single-axis primitives; ``place`` composes
    # them so callers can centre on one axis and pin the other.

    def align_x(self, width: int, align: HAlign = HAlign.CENTER) -> int:
        if align is HAlign.LEFT:
            return self.left
        if align is HAlign.RIGHT:
            return self.right - width
        return self.left + (self.width - width) // 2

    def align_y(self, height: int, align: VAlign = VAlign.MIDDLE) -> int:
        if align is VAlign.TOP:
            return self.top
        if align is VAlign.BOTTOM:
            return self.bottom - height
        return self.top + (self.height - height) // 2

    def place(
        self,
        item: Measurable | Dimensions | Size,
        h: HAlign = HAlign.CENTER,
        v: VAlign = VAlign.MIDDLE,
    ) -> Point:
        """Top-left corner at which ``item`` sits inside this region."""
        dims = Dimensions.of(item)
        return Point(self.align_x(dims.width, h), self.align_y(dims.height, v))

    def place_region(
        self,
        item: Measurable | Dimensions | Size,
        h: HAlign = HAlign.CENTER,
        v: VAlign = VAlign.MIDDLE,
    ) -> Region:
        dims = Dimensions.of(item)
        return Region(self.place(dims, h, v), dims)

    def centered(self, item: Measurable | Dimensions | Size) -> Region:
        return self.place_region(item, HAlign.CENTER, VAlign.MIDDLE)

    # -- text --

    def text_anchor(
        self,
        draw: "ImageDraw.ImageDraw",
        text: str,
        font: "ImageFont.ImageFont | ImageFont.FreeTypeFont",
        h: HAlign = HAlign.CENTER,
        v: VAlign = VAlign.MIDDLE,
        **text_kwargs: object,
    ) -> Coords:
        """xy to hand straight to ``draw.text`` so ``text`` lands aligned here.

        Pillow measures glyphs with a non-zero origin offset (ascender space,
        left side bearing), so we measure first and subtract that offset —
        otherwise centring is off by a few pixels at small sizes, which is very
        visible on a 200x200 panel.
        """
        ink = self.measure_text(draw, text, font, **text_kwargs)
        target = self.place(ink.dimensions, h, v)
        return (target - ink.top_left).as_coords()

    @staticmethod
    def measure_text(
        draw: "ImageDraw.ImageDraw",
        text: str,
        font: "ImageFont.ImageFont | ImageFont.FreeTypeFont",
        **text_kwargs: object,
    ) -> BoundingBox:
        """Ink box of ``text`` as drawn at the origin."""
        return BoundingBox.from_box(
            draw.textbbox((0, 0), text, font=font, **text_kwargs)
        )

    # -- subdivision --

    def split_columns(
        self, weights: Sequence[int | float] | int, gap: int = 0
    ) -> list[Region]:
        """Split left-to-right. Pass a count for equal columns, or relative weights."""
        return [
            Region(Point(offset, self.top), Dimensions(size, self.height))
            for offset, size in _divide(self.left, self.width, weights, gap)
        ]

    def split_rows(
        self, weights: Sequence[int | float] | int, gap: int = 0
    ) -> list[Region]:
        """Split top-to-bottom. Pass a count for equal rows, or relative weights."""
        return [
            Region(Point(self.left, offset), Dimensions(self.width, size))
            for offset, size in _divide(self.top, self.height, weights, gap)
        ]

    def stack_rows(
        self,
        items: Iterable[Measurable | Dimensions | Size],
        gap: int = 0,
        h: HAlign = HAlign.LEFT,
        v: VAlign = VAlign.TOP,
    ) -> list[Region]:
        """Lay items out vertically inside this region, each aligned on x by ``h``.

        The stack as a whole is aligned on y by ``v``, so a column of labels can
        be centred as a block rather than pinned to the top.
        """
        dims = [Dimensions.of(item) for item in items]
        if not dims:
            return []
        total = sum(d.height for d in dims) + gap * (len(dims) - 1)
        y = self.align_y(total, v)
        placed: list[Region] = []
        for d in dims:
            placed.append(Region(Point(self.align_x(d.width, h), y), d))
            y += d.height + gap
        return placed

    def stack_columns(
        self,
        items: Iterable[Measurable | Dimensions | Size],
        gap: int = 0,
        h: HAlign = HAlign.LEFT,
        v: VAlign = VAlign.MIDDLE,
    ) -> list[Region]:
        """Lay items out horizontally; the row as a whole is aligned on x by ``h``."""
        dims = [Dimensions.of(item) for item in items]
        if not dims:
            return []
        total = sum(d.width for d in dims) + gap * (len(dims) - 1)
        x = self.align_x(total, h)
        placed: list[Region] = []
        for d in dims:
            placed.append(Region(Point(x, self.align_y(d.height, v)), d))
            x += d.width + gap
        return placed


def _coords(value: Point | Dimensions | Sequence[float]) -> Coords:
    if isinstance(value, Point):
        return (value.x, value.y)
    if isinstance(value, Dimensions):
        return (value.width, value.height)
    x, y = value
    return (int(x), int(y))


def _point(value: Point | Sequence[float]) -> Point:
    return value if isinstance(value, Point) else Point.from_coords(value)


def _divide(
    origin: int, extent: int, weights: Sequence[int | float] | int, gap: int
) -> list[tuple[int, int]]:
    """Offsets and sizes for a weighted split of ``extent``, minus the gaps."""
    if isinstance(weights, int):
        weights = [1] * weights
    if not weights:
        return []

    available = extent - gap * (len(weights) - 1)
    total = sum(weights) or 1

    spans: list[tuple[int, int]] = []
    offset = origin
    consumed = 0
    for index, weight in enumerate(weights):
        last = index == len(weights) - 1
        # Give the last slice whatever rounding left behind, so the split is exact.
        size = available - consumed if last else int(available * weight / total)
        spans.append((offset, max(0, size)))
        consumed += size
        offset += size + gap
    return spans
