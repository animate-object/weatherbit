from os import environ


class Config:
    # TODO read from file / script derivation of
    FALLBACK_TZ_NAME = environ.get("FALLBACK_TZ_NAME", "America/Denver")
    REPORTING_AREA = environ.get("AIRNOW_AQI_REPORTING_AREA_CODE")
    AIRNOW_API_KEY = environ.get("AIRNOW_API_KEY")

    LAT = round(float(environ.get("LAT", "39")), 4)
    LNG = round(float(environ.get("LNG", "104")), 4)
