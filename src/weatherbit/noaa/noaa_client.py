import requests

NOAA_PROD_SERVER = "https://api.weather.gov"


def fetch(url: str) -> requests.Response:
    return requests.get(
        url,
        headers={
            "Accepts": "application/json",
            "User-Agent": "Weatherbit IoT/1.0 (non-commercial;)",
        },
    )
