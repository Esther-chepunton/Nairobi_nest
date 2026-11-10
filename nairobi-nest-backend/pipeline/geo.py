"""Kenya boundary checks and Nairobi-first region tiers.

Boundaries live in data/regions.geojson (OpenStreetMap, simplified via Nominatim):
Kenya's national border, Nairobi County, and the three counties that border Nairobi
(Kiambu, Kajiado, Machakos).

Tiers, used to rank places Nairobi-first:
  1  Nairobi County
  2  A county bordering Nairobi
  3  Elsewhere in Kenya within DAY_TRIP_KM of the Nairobi CBD
  4  Rest of Kenya
  None  Outside Kenya (never stored or shown)
"""

from __future__ import annotations

import json
import math
import os
from functools import lru_cache
from typing import Optional

NAIROBI_CBD = (-1.286389, 36.817223)
DAY_TRIP_KM = 150

_REGIONS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "regions.geojson"
)


def _ring_contains(ring, lon: float, lat: float) -> bool:
    """Ray casting; ring is a list of [lon, lat]."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _polygon_contains(polygon, lon: float, lat: float) -> bool:
    # polygon[0] is the outer ring, the rest are holes.
    if not _ring_contains(polygon[0], lon, lat):
        return False
    return not any(_ring_contains(hole, lon, lat) for hole in polygon[1:])


class _Shape:
    def __init__(self, geometry):
        kind, coords = geometry["type"], geometry["coordinates"]
        self.polygons = [coords] if kind == "Polygon" else coords
        xs = [p[0] for poly in self.polygons for p in poly[0]]
        ys = [p[1] for poly in self.polygons for p in poly[0]]
        self.bbox = (min(xs), min(ys), max(xs), max(ys))

    def contains(self, lat: float, lon: float) -> bool:
        x0, y0, x1, y1 = self.bbox
        if not (x0 <= lon <= x1 and y0 <= lat <= y1):
            return False
        return any(_polygon_contains(poly, lon, lat) for poly in self.polygons)


@lru_cache(maxsize=1)
def _regions():
    with open(_REGIONS_PATH, encoding="utf-8") as f:
        data = json.load(f)
    kenya, home, neighbours = None, None, []
    for feat in data["features"]:
        shape = _Shape(feat["geometry"])
        role = feat["properties"]["role"]
        name = feat["properties"]["name"]
        if role == "country":
            kenya = shape
        elif role == "home":
            home = (name, shape)
        else:
            neighbours.append((name, shape))
    return kenya, home, neighbours


def _valid(lat, lon) -> bool:
    try:
        return lat is not None and lon is not None and -90 <= float(lat) <= 90 and -180 <= float(lon) <= 180
    except (TypeError, ValueError):
        return False


def distance_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def in_kenya(lat, lon) -> bool:
    if not _valid(lat, lon):
        return False
    kenya, _, _ = _regions()
    return kenya.contains(float(lat), float(lon))


def region_for(lat, lon) -> Optional[dict]:
    """Return {"tier", "label", "county"} for a point in Kenya, or None outside Kenya."""
    if not in_kenya(lat, lon):
        return None
    lat, lon = float(lat), float(lon)
    _, (home_name, home), neighbours = _regions()
    if home.contains(lat, lon):
        return {"tier": 1, "label": "In Nairobi", "county": home_name}
    for name, shape in neighbours:
        if shape.contains(lat, lon):
            return {"tier": 2, "label": f"Near Nairobi ({name})", "county": name}
    if distance_km(lat, lon, *NAIROBI_CBD) <= DAY_TRIP_KM:
        return {"tier": 3, "label": "Day trip from Nairobi", "county": None}
    return {"tier": 4, "label": "Further afield in Kenya", "county": None}


GENERIC_LOCATIONS = {"", "kenya", "ke"}


def display_location(lat, lon, current: str | None = None) -> str | None:
    """A readable location for a place whose source only said "Kenya" (or nothing).

    Keeps a specific existing label (e.g. "Westlands, Nairobi"); otherwise uses the
    county from the boundary data: "Nairobi", "Kiambu County", ...
    """
    if current and current.strip().lower() not in GENERIC_LOCATIONS:
        return current
    region = region_for(lat, lon)
    if not region:
        return current
    county = region.get("county")
    if county == "Nairobi":
        return "Nairobi"
    if county:
        return f"{county} County"
    return current or "Kenya"


def location_or_nairobi(lat, lon) -> tuple[float, float]:
    """Use the given point if it's in Kenya, otherwise the Nairobi CBD.

    Visitors browsing from abroad (or with a wrong browser location) still get a
    Nairobi-centred experience instead of distances measured from another country.
    """
    if in_kenya(lat, lon):
        return float(lat), float(lon)
    return NAIROBI_CBD
