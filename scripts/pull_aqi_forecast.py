"""Pull the raw AirNow forecast response and drop it in data/airnow/, timestamped.

Meant to be run periodically (e.g. via cron) to build up samples for
inspecting forecast staleness/date behavior, the way data/noaa_samples/debug
does for NOAA. Writes the untransformed API response -- no AqiBaseComponent
parsing -- so the raw shape (including forecast dateValid) is preserved.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from weatherbit.airnow_aqi import FORECAST_URL, fetch
from weatherbit.config import Config
from weatherbit.util import is_none_or_empty

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "airnow"


def pull_forecast() -> Path:
    api_key = Config.AIRNOW_API_KEY
    reporting_area = Config.REPORTING_AREA

    if is_none_or_empty(api_key):
        raise SystemExit("AIRNOW_API_KEY is not configured")
    if is_none_or_empty(reporting_area):
        raise SystemExit("AIRNOW_AQI_REPORTING_AREA_CODE is not configured")

    response = fetch(FORECAST_URL, api_key=api_key, reporting_area=reporting_area)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
    out_path = OUT_DIR / f"forecast-{timestamp}.json"
    out_path.write_text(json.dumps(response, indent=2))

    return out_path


if __name__ == "__main__":
    path = pull_forecast()
    print(path)
