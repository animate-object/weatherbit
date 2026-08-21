from typing import Any


def is_none_or_empty(value: Any):
    return value is None or value == ""
