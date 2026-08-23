from typing import Any

from flask.json.provider import DefaultJSONProvider


class DunderJSONProvider(DefaultJSONProvider):
    """JSON provider that defers to an object's ``__json__`` method."""

    @staticmethod
    def default(o: Any) -> Any:
        to_json = getattr(o, "__json__", None)
        if callable(to_json):
            return to_json()

        return DefaultJSONProvider.default(o)
