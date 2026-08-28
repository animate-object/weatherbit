from __future__ import annotations

import os
from importlib import resources
from pathlib import Path
from typing import Final

from PIL import ImageFont

Loaded = ImageFont.FreeTypeFont

SM: Final = 22
MD: Final = 33
LG: Final = 44

DISPLAY_LG: Final = 32  # free choice: Space Mono is not grid-bound

TEXT_FILE: Final = "scientifica/scientifica.ttf"
DISPLAY_FILE: Final = "spacemono/SpaceMono-Bold.ttf"
ICON_FILE: Final = "weathericons/weathericons-regular-webfont.ttf"


def fonts_dir() -> Path:
    override = os.environ.get("WEATHERBIT_FONTS_DIR")
    if override:
        return Path(override)

    return Path(resources.files("weatherbit.assets") / "fonts")


def load(relative_path: str, size: int) -> Loaded:
    path = fonts_dir() / relative_path
    if not path.is_file():
        raise FileNotFoundError(f"missing font file: {path}")
    return ImageFont.truetype(path, size)


class Text:
    SM: Final = load(TEXT_FILE, SM)
    MD: Final = load(TEXT_FILE, MD)
    LG: Final = load(TEXT_FILE, LG)


class Display:
    """Space Mono Bold, for the hero readouts -- big numbers, short labels."""

    LG: Final = load(DISPLAY_FILE, DISPLAY_LG)
