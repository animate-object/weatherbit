from collections.abc import Callable
from typing import Any


def is_none_or_empty(value: Any):
    return value is None or value == ""


def first[El](
    collection: list[El], predicate: Callable[[El], bool] | None = None
) -> El | None:
    for el in collection:
        if predicate is None or predicate(el):
            return el
    return None


def first_by[El](collection: list[El], attr: str, value: object) -> El | None:
    return first(collection, lambda el: getattr(el, attr) == value)
