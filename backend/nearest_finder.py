"""
nearest_finder.py
Finds the nearest hospital or police station using Haversine distance.
"""

import json
import math
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def haversine(lat1, lon1, lat2, lon2) -> float:
    """Distance in km between two GPS coordinates."""
    R = 6371.0
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def find_nearest(incident_lat: float, incident_lon: float,
                 entity_type: str = "hospitals") -> dict:
    """
    Returns the closest entity with added distance_km and eta_minutes fields.
    entity_type: "hospitals" | "police_stations"
    """
    path = os.path.join(DATA_DIR, f"{entity_type}.json")

    if not os.path.exists(path):
        return _fallback(entity_type)

    with open(path) as f:
        entities = json.load(f)

    if not entities:
        return _fallback(entity_type)

    nearest = min(entities,
                  key=lambda e: haversine(incident_lat, incident_lon, e["lat"], e["lon"]))
    nearest = dict(nearest)
    nearest["distance_km"]  = round(haversine(incident_lat, incident_lon,
                                               nearest["lat"], nearest["lon"]), 2)
    nearest["eta_minutes"]  = round(nearest["distance_km"] / 0.5, 0)
    return nearest


def find_top_n(incident_lat, incident_lon, entity_type="hospitals", n=3) -> list:
    """Return the n closest entities sorted by distance."""
    path = os.path.join(DATA_DIR, f"{entity_type}.json")
    if not os.path.exists(path):
        return [_fallback(entity_type)]
    with open(path) as f:
        entities = json.load(f)
    ranked = sorted(entities,
                    key=lambda e: haversine(incident_lat, incident_lon, e["lat"], e["lon"]))
    for e in ranked:
        e["distance_km"] = round(haversine(incident_lat, incident_lon, e["lat"], e["lon"]), 2)
        e["eta_minutes"] = round(e["distance_km"] / 0.5, 0)
    return ranked[:n]


def _fallback(entity_type):
    if entity_type == "hospitals":
        return {"name": "City General Hospital", "lat": 17.3850, "lon": 78.4867,
                "phone": "+91-00000-00000", "distance_km": 0.0, "eta_minutes": 0}
    return {"name": "Central Police Station", "lat": 17.3850, "lon": 78.4867,
            "phone": "+91-00000-00001", "distance_km": 0.0, "eta_minutes": 0}
