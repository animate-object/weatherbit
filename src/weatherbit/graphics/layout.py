from dataclasses import dataclass

from weatherbit.graphics.screen import INK, Draw
from weatherbit.graphics.types import Point, Region

MAX = Point.from_coords([200, 200])

HEADER_HEIGHT = 26
DIVIDER_WIDTH = 2


@dataclass
class ThreeByThreeLayout:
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

    @property
    def top(self) -> tuple[Region, Region, Region]:
        return self.top_left, self.top_center, self.top_right

    @property
    def mid(self) -> tuple[Region, Region, Region]:
        return self.mid_left, self.mid_center, self.mid_right

    @property
    def bottom(self) -> tuple[Region, Region, Region]:
        return self.bottom_left, self.bottom_center, self.bottom_right


def build_three_by_three_layout(draw: Draw) -> ThreeByThreeLayout:
    canvas = Region.from_size(MAX.as_coords())
    header, grid = canvas.split_rows([HEADER_HEIGHT, canvas.height - HEADER_HEIGHT])
    rows = grid.split_rows(3)

    dividers = [header.bottom - 1, *(row.bottom - 1 for row in rows[:-1])]
    for y in dividers:
        draw.line([(canvas.left, y), (canvas.right - 1, y)], INK, width=DIVIDER_WIDTH)

    cells = [row.split_columns(3) for row in rows]
    return ThreeByThreeLayout(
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
