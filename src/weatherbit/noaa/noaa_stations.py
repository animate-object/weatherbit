from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt
from typing import TypedDict

from weatherbit.cache import cache
from weatherbit.config import Config
from weatherbit.noaa.noaa_client import NOAA_PROD_SERVER, fetch
from weatherbit.noaa.noaa_types import NoaaGridData, UnitValue

EARTH_RADIUS_METERS = 6_371_008.8

STATIONS_CACHE_SECONDS = 60 * 60 * 24 * 7


class PointGeometry(TypedDict):
    type: str
    coordinates: list[float]


class ObservationStationProperties(TypedDict):
    stationIdentifier: str
    name: str
    timeZone: str
    elevation: UnitValue


class ObservationStationFeature(TypedDict):
    id: str
    type: str
    geometry: PointGeometry
    properties: ObservationStationProperties


ObservationStationsResponse = TypedDict(
    "ObservationStationsResponse",
    {
        "@context": list,
        "type": str,
        "features": list[ObservationStationFeature],
        "observationStations": list[str],
    },
)


@dataclass(frozen=True)
class ObservationStation:
    identifier: str
    name: str
    uri: str
    lat: float
    lng: float
    time_zone: str
    elevation_meters: float | None
    distance_meters: float


def distance_meters(
    lat: float, lng: float, other_lat: float, other_lng: float
) -> float:
    lat_radians, other_lat_radians = radians(lat), radians(other_lat)
    delta_lat = other_lat_radians - lat_radians
    delta_lng = radians(other_lng - lng)

    haversine = (
        sin(delta_lat / 2) ** 2
        + cos(lat_radians) * cos(other_lat_radians) * sin(delta_lng / 2) ** 2
    )

    return 2 * EARTH_RADIUS_METERS * asin(sqrt(haversine))


@cache.cached(STATIONS_CACHE_SECONDS, "noaa.stations_for_gridpoint")
def fetch_gridpoint_stations(grid_data: NoaaGridData) -> ObservationStationsResponse:
    response = fetch(
        f"{NOAA_PROD_SERVER}/gridpoints/{grid_data.forecastOfficeCode}"
        f"/{grid_data.x},{grid_data.y}/stations"
    )

    return response.json()


def to_station(
    feature: ObservationStationFeature, lat: float, lng: float
) -> ObservationStation:
    station_lng, station_lat = feature["geometry"]["coordinates"][:2]
    properties = feature["properties"]

    return ObservationStation(
        identifier=properties["stationIdentifier"],
        name=properties["name"],
        uri=feature["id"],
        lat=station_lat,
        lng=station_lng,
        time_zone=properties["timeZone"],
        elevation_meters=properties.get("elevation", {}).get("value"),
        distance_meters=distance_meters(lat, lng, station_lat, station_lng),
    )


def nearest_stations(
    grid_data: NoaaGridData,
    count: int = 1,
    lat: float = Config.LAT,
    lng: float = Config.LNG,
) -> list[ObservationStation]:
    if count < 1:
        raise ValueError(f"count must be at least 1, got {count}")

    features = fetch_gridpoint_stations(grid_data)["features"]
    if not features:
        raise ValueError(f"no observation stations for gridpoint {grid_data}")

    stations = sorted(
        (to_station(feature, lat, lng) for feature in features),
        key=lambda station: station.distance_meters,
    )

    return stations[:count]


def nearest_station(
    grid_data: NoaaGridData,
    lat: float = Config.LAT,
    lng: float = Config.LNG,
) -> ObservationStation:
    return nearest_stations(grid_data, 1, lat, lng)[0]
