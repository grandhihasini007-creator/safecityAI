"""
panic_handler.py
Handles SOS panic events from the mobile app.

Modes:
  full   — alerts police + hospital + all guardians
  silent — alerts guardians only (no visible action on the phone)
"""

import os
import json
from datetime import datetime
from nearest_finder import find_nearest
from alert_dispatcher import send_alert

GUARDIANS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "guardians.json")


async def handle_panic(user_id: str, lat: float, lon: float,
                       mode: str = "full", user_name: str = "User") -> dict:
    hospital  = find_nearest(lat, lon, "hospitals")
    police    = find_nearest(lat, lon, "police_stations")
    guardians = _load_guardians(user_id)

    payload = {
        "id":        f"PANIC-{user_id}-{int(datetime.utcnow().timestamp())}",
        "user_id":   user_id,
        "user_name": user_name,
        "lat":       lat,
        "lon":       lon,
        "timestamp": datetime.utcnow().isoformat(),
        "type":      "PANIC_SOS",
        "mode":      mode,
    }

    dispatched = []

    if mode == "full":
        r1 = await send_alert(police,   payload, "POLICE")
        r2 = await send_alert(hospital, payload, "MEDICAL")
        dispatched.extend([r1, r2])

    for guardian in guardians:
        r = await send_alert(guardian, payload, "GUARDIAN")
        dispatched.append(r)

    return {
        "status":             "dispatched",
        "mode":               mode,
        "incident_id":        payload["id"],
        "police":             police["name"]   if mode == "full" else "not_notified",
        "hospital":           hospital["name"] if mode == "full" else "not_notified",
        "guardians_alerted":  len(guardians),
        "location":           {"lat": lat, "lon": lon},
        "maps_link":          f"https://maps.google.com/?q={lat},{lon}",
        "dispatched":         dispatched,
    }


def _load_guardians(user_id: str) -> list:
    if not os.path.exists(GUARDIANS_FILE):
        return _demo_guardians()
    with open(GUARDIANS_FILE) as f:
        all_guardians = json.load(f)
    return all_guardians.get(user_id, _demo_guardians())


def _demo_guardians():
    return [{"name": "Demo Guardian", "phone": "+91-00000-00002",
             "email": "guardian@example.com"}]
