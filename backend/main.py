"""
main.py — SafeCity AI Backend API
All 4 modules wired together:
  1. Accident detection (CCTV + YOLO)
  2. Women safety (panic SOS, guardians)
  3. Pollution monitoring (OpenAQ AQI)
  4. Traffic info & safe routing (TomTom / HERE / simulation)

Start with: python main.py
Docs at:    http://localhost:8000/docs
"""

from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import uvicorn
from datetime import datetime

from accident_detector  import detect_accident
from severity_scorer    import score_severity
from nearest_finder     import find_nearest
from alert_dispatcher   import send_alert
from panic_handler      import handle_panic
from pollution_service  import get_route_aqi, get_pollution_summary
from traffic_service    import (get_traffic_for_location,
                                get_traffic_incidents,
                                get_route_traffic)
from risk_router        import compute_route_risk

app = FastAPI(
    title       = "SafeCity AI — Complete API",
    description = "Accident Detection · Women Safety · Pollution · Traffic",
    version     = "3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

# In-memory store (replace with Firebase in production)
incidents = []


# ══════════════════════════════════════════
#  REQUEST MODELS
# ══════════════════════════════════════════

class VideoRequest(BaseModel):
    video_path:  str
    camera_id:   str
    camera_lat:  float
    camera_lon:  float

class PanicRequest(BaseModel):
    user_id:   str
    lat:       float
    lon:       float
    mode:      str = "full"     # "full" | "silent"
    user_name: Optional[str] = "User"

class RouteRequest(BaseModel):
    start_lat:        float
    start_lon:        float
    end_lat:          float
    end_lon:          float
    hour:             int  = 12
    health_sensitive: bool = False

class IncidentUpdate(BaseModel):
    incident_id: str
    status:      str   # "pending" | "dispatched" | "resolved"


# ══════════════════════════════════════════
#  MODULE 1 — ACCIDENT DETECTION
# ══════════════════════════════════════════

@app.post("/api/detect-accident", tags=["Accident Detection"])
async def detect(req: VideoRequest, background_tasks: BackgroundTasks):
    """
    Analyse a video file for accidents.
    Auto-alerts nearest hospital + police when detected.
    """
    result = detect_accident(req.video_path)

    if not result["accident_detected"]:
        return {"status": "clear", "message": "No accident detected in video."}

    hospital = find_nearest(req.camera_lat, req.camera_lon, "hospitals")
    police   = find_nearest(req.camera_lat, req.camera_lon, "police_stations")

    incident = {
        "id":         f"INC-{len(incidents)+1:04d}",
        "camera_id":  req.camera_id,
        "lat":        req.camera_lat,
        "lon":        req.camera_lon,
        "severity":   result["severity"],
        "confidence": result.get("confidence", 0.0),
        "status":     "pending",
        "hospital":   hospital["name"],
        "police":     police["name"],
        "timestamp":  datetime.utcnow().isoformat(),
    }
    incidents.append(incident)

    payload = {**incident, "hospital_detail": hospital, "police_detail": police}
    background_tasks.add_task(send_alert, hospital, payload, "MEDICAL")
    background_tasks.add_task(send_alert, police,   payload, "POLICE")

    return {
        "status":           "accident_detected",
        "incident":         incident,
        "nearest_hospital": hospital,
        "nearest_police":   police,
    }

@app.get("/api/incidents", tags=["Accident Detection"])
def get_all_incidents():
    """Get all recorded incidents for the dashboard."""
    return {"incidents": incidents, "total": len(incidents)}

@app.patch("/api/incidents/update", tags=["Accident Detection"])
def update_incident(req: IncidentUpdate):
    """Update incident status: pending → dispatched → resolved."""
    for inc in incidents:
        if inc["id"] == req.incident_id:
            inc["status"] = req.status
            return {"updated": True, "incident": inc}
    raise HTTPException(404, "Incident not found")


# ══════════════════════════════════════════
#  MODULE 2 — WOMEN SAFETY
# ══════════════════════════════════════════

@app.post("/api/panic", tags=["Women Safety"])
async def panic(req: PanicRequest):
    """
    Trigger SOS alert.
    mode=full   → alerts police + hospital + guardians
    mode=silent → alerts guardians only (stealth)
    """
    return await handle_panic(
        user_id   = req.user_id,
        lat       = req.lat,
        lon       = req.lon,
        mode      = req.mode,
        user_name = req.user_name,
    )

@app.get("/api/safe-zones", tags=["Women Safety"])
async def safe_zones(lat: float, lon: float):
    """
    Returns danger zone levels near a location based on
    time-of-day crime patterns.
    """
    from danger_zone_heatmap import generate_map
    import json, os
    generate_map("hyderabad", datetime.now().hour)
    zones_path = os.path.join(
        os.path.dirname(__file__), "..", "data", "danger_zones.json"
    )
    if os.path.exists(zones_path):
        with open(zones_path) as f:
            zones = json.load(f)
        # Return only zones within ~5 km of the user
        from nearest_finder import haversine
        nearby = [z for z in zones
                  if haversine(lat, lon, z["lat"], z["lon"]) < 5]
        return {"zones": nearby, "total": len(nearby),
                "hour": datetime.now().hour}
    return {"zones": [], "total": 0}


# ══════════════════════════════════════════
#  MODULE 3 — POLLUTION MONITORING
# ══════════════════════════════════════════

@app.get("/api/pollution", tags=["Pollution Monitoring"])
async def pollution(lat: float, lon: float):
    """
    Get live AQI and pollutant breakdown for a location.
    Uses OpenAQ API (free, no key needed).
    """
    return await get_pollution_summary(lat, lon)

@app.get("/api/pollution/simple", tags=["Pollution Monitoring"])
async def pollution_simple(lat: float, lon: float):
    """Quick AQI check for a route segment."""
    return await get_route_aqi(lat, lon)


# ══════════════════════════════════════════
#  MODULE 4 — TRAFFIC INFO
# ══════════════════════════════════════════

@app.get("/api/traffic", tags=["Traffic"])
async def traffic(lat: float, lon: float):
    """
    Get live traffic conditions at a location.
    Returns congestion level, speed, delay estimate.
    Uses TomTom → HERE → simulation (automatic fallback).
    """
    return await get_traffic_for_location(lat, lon)

@app.get("/api/traffic/incidents", tags=["Traffic"])
async def traffic_incidents(lat: float, lon: float, radius_km: float = 3.0):
    """
    Get traffic incidents (accidents, road works, closures)
    within radius_km of a location.
    """
    return {
        "incidents": await get_traffic_incidents(lat, lon, radius_km),
        "location":  {"lat": lat, "lon": lon},
        "radius_km": radius_km,
    }


# ══════════════════════════════════════════
#  SAFE ROUTING — combines all 4 modules
# ══════════════════════════════════════════

@app.post("/api/safe-route", tags=["Safe Routing"])
async def safe_route(req: RouteRequest):
    """
    THE MAIN FEATURE — returns the safest route combining:
      - Crime/safety zone scores
      - Live AQI pollution levels
      - Historical accident data
      - Live traffic congestion

    Returns 3 route options ranked by combined risk score.
    """
    segments = _build_route_segments(
        req.start_lat, req.start_lon, req.end_lat, req.end_lon
    )

    # Fetch AQI and traffic for all segments concurrently
    import asyncio
    aqi_task     = get_aqi_for_segments_wrapper(segments)
    traffic_task = get_route_traffic(segments)
    segments, _  = await asyncio.gather(aqi_task, traffic_task)

    user_profile = {"health_sensitive": req.health_sensitive}
    result       = compute_route_risk(segments, user_profile, req.hour)

    # Attach traffic incidents near the destination
    dest_incidents = await get_traffic_incidents(req.end_lat, req.end_lon)
    result["traffic_incidents_near_destination"] = dest_incidents

    return result


async def get_aqi_for_segments_wrapper(segments):
    from pollution_service import get_aqi_for_segments
    return await get_aqi_for_segments(segments)


def _build_route_segments(slat, slon, elat, elon) -> list:
    """
    Builds mock route segments between start and end.
    Replace with Google Maps Directions API for production.
    """
    import random

    routes = [
        {"name": "Main road",       "crime_score": random.randint(4, 9),
         "accident_history": random.randint(3, 8), "distance_km": 4.2, "duration_min": 11},
        {"name": "Side streets",    "crime_score": random.randint(1, 4),
         "accident_history": random.randint(0, 3), "distance_km": 4.8, "duration_min": 14},
        {"name": "Highway bypass",  "crime_score": random.randint(2, 6),
         "accident_history": random.randint(1, 5), "distance_km": 6.1, "duration_min": 13},
    ]

    for i, r in enumerate(routes):
        r["mid_lat"] = (slat + elat) / 2 + random.uniform(-0.015, 0.015)
        r["mid_lon"] = (slon + elon) / 2 + random.uniform(-0.015, 0.015)
        # Defaults — will be overwritten by live data
        r["aqi"]           = 80
        r["aqi_label"]     = "Moderate"
        r["traffic_level"] = 2
        r["delay_minutes"] = 0

    return routes


# ══════════════════════════════════════════
#  HEALTH CHECK
# ══════════════════════════════════════════

@app.get("/", tags=["Health"])
def root():
    return {
        "message": "SafeCity AI backend running",
        "version": "3.0.0",
        "modules": [
            "accident_detection",
            "women_safety",
            "pollution_monitoring",
            "traffic_info",
            "safe_routing",
        ],
    }


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
