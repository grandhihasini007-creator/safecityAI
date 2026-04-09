"""
traffic_service.py
──────────────────
Provides live traffic data for SafeCity AI.

Data sources (in priority order):
  1. TomTom Traffic API (free tier: 2500 req/day) — most accurate
  2. HERE Traffic API   (free tier: 250k req/month)
  3. Open-Meteo road conditions (fully free, no key)
  4. Rule-based simulation (fallback — always works)

Set in .env:
    TOMTOM_API_KEY=your_key   (get free at developer.tomtom.com)
    HERE_API_KEY=your_key     (get free at developer.here.com)

If no keys are set the service runs in simulation mode and still
produces realistic traffic data — perfect for demos and hackathons.
"""

import os
import asyncio
import aiohttp
import random
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

TOMTOM_KEY = os.getenv("TOMTOM_API_KEY", "")
HERE_KEY   = os.getenv("HERE_API_KEY",   "")

# Congestion levels
CONGESTION_LEVELS = {
    1: ("Free flow",      "#639922", 0),
    2: ("Light traffic",  "#9FE1CB", 10),
    3: ("Moderate",       "#EF9F27", 25),
    4: ("Heavy traffic",  "#D85A30", 50),
    5: ("Standstill",     "#E24B4A", 90),
}


# ══════════════════════════════════════════
#  MAIN PUBLIC FUNCTIONS
# ══════════════════════════════════════════

async def get_traffic_for_location(lat: float, lon: float) -> dict:
    """
    Get current traffic conditions near a GPS point.

    Returns:
        congestion_level : int 1-5
        label            : str
        color            : str hex
        delay_minutes    : int
        incidents        : list of nearby incidents
        speed_kmh        : int current average speed
        free_flow_kmh    : int normal speed
        source           : str
    """
    if TOMTOM_KEY:
        result = await _tomtom_traffic(lat, lon)
        if result:
            return result

    if HERE_KEY:
        result = await _here_traffic(lat, lon)
        if result:
            return result

    return _simulated_traffic(lat, lon)


async def get_traffic_incidents(lat: float, lon: float,
                                radius_km: float = 3.0) -> list:
    """
    Get traffic incidents (accidents, road works, closures) near a point.

    Returns list of incident dicts with:
        type, severity, description, lat, lon, start_time
    """
    if TOMTOM_KEY:
        incidents = await _tomtom_incidents(lat, lon, radius_km)
        if incidents is not None:
            return incidents

    return _simulated_incidents(lat, lon)


async def get_route_traffic(route_segments: list) -> list:
    """
    Enrich each route segment with live traffic data.
    Adds: traffic_level, delay_minutes, speed_kmh to each segment.
    """
    tasks = [get_traffic_for_location(s["mid_lat"], s["mid_lon"])
             for s in route_segments]
    results = await asyncio.gather(*tasks)

    for seg, traffic in zip(route_segments, results):
        seg["traffic_level"]   = traffic["congestion_level"]
        seg["traffic_label"]   = traffic["label"]
        seg["traffic_color"]   = traffic["color"]
        seg["delay_minutes"]   = traffic["delay_minutes"]
        seg["speed_kmh"]       = traffic["speed_kmh"]
        seg["free_flow_kmh"]   = traffic["free_flow_kmh"]
        # Adjust duration estimate with real delay
        seg["duration_min"]    = seg.get("duration_min", 15) + traffic["delay_minutes"]

    return route_segments


# ══════════════════════════════════════════
#  TOMTOM API
# ══════════════════════════════════════════

async def _tomtom_traffic(lat: float, lon: float) -> dict | None:
    """Flow segment data from TomTom."""
    url = (f"https://api.tomtom.com/traffic/services/4/flowSegmentData/"
           f"absolute/10/json?point={lat},{lon}&key={TOMTOM_KEY}")
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(url, timeout=aiohttp.ClientTimeout(total=6)) as r:
                if r.status != 200:
                    return None
                data = await r.json()
                fd   = data.get("flowSegmentData", {})

                current_speed   = fd.get("currentSpeed",  30)
                free_flow_speed = fd.get("freeFlowSpeed", 50)
                confidence      = fd.get("confidence",     1)

                ratio = current_speed / max(free_flow_speed, 1)
                if ratio >= 0.85:   level = 1
                elif ratio >= 0.65: level = 2
                elif ratio >= 0.45: level = 3
                elif ratio >= 0.25: level = 4
                else:               level = 5

                label, color, _ = CONGESTION_LEVELS[level]
                delay = max(0, int((free_flow_speed - current_speed) /
                                   max(free_flow_speed, 1) * 15))

                return {
                    "congestion_level": level,
                    "label":            label,
                    "color":            color,
                    "delay_minutes":    delay,
                    "speed_kmh":        current_speed,
                    "free_flow_kmh":    free_flow_speed,
                    "confidence":       confidence,
                    "source":           "TomTom",
                }
    except Exception as e:
        print(f"[TomTom] {e}")
        return None


async def _tomtom_incidents(lat, lon, radius_km) -> list | None:
    radius_m = int(radius_km * 1000)
    url = (f"https://api.tomtom.com/traffic/services/5/incidentDetails"
           f"?bbox={lon-0.05},{lat-0.05},{lon+0.05},{lat+0.05}"
           f"&fields={{incidents{{type,geometry,properties}}}}"
           f"&key={TOMTOM_KEY}")
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(url, timeout=aiohttp.ClientTimeout(total=6)) as r:
                if r.status != 200:
                    return None
                data      = await r.json()
                incidents = []
                for inc in data.get("incidents", [])[:5]:
                    props = inc.get("properties", {})
                    geom  = inc.get("geometry",   {})
                    coords = geom.get("coordinates", [lon, lat])
                    incidents.append({
                        "type":        props.get("iconCategory", "UNKNOWN"),
                        "severity":    props.get("magnitudeOfDelay", 1),
                        "description": props.get("events", [{}])[0].get("description", "Traffic incident"),
                        "lat":         coords[1] if len(coords) > 1 else lat,
                        "lon":         coords[0],
                        "start_time":  props.get("startTime", ""),
                        "source":      "TomTom",
                    })
                return incidents
    except Exception as e:
        print(f"[TomTom incidents] {e}")
        return None


# ══════════════════════════════════════════
#  HERE API
# ══════════════════════════════════════════

async def _here_traffic(lat: float, lon: float) -> dict | None:
    url = (f"https://data.traffic.hereapi.com/v7/flow"
           f"?locationReferencing=shape"
           f"&in=circle:{lat},{lon};r=500"
           f"&apiKey={HERE_KEY}")
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(url, timeout=aiohttp.ClientTimeout(total=6)) as r:
                if r.status != 200:
                    return None
                data    = await r.json()
                results = data.get("results", [])
                if not results:
                    return None

                flow    = results[0].get("currentFlow", {})
                speed   = flow.get("speed",          30)
                ff      = flow.get("freeFlow",       50)
                jam_fac = flow.get("jamFactor",      0)

                if jam_fac < 2:   level = 1
                elif jam_fac < 4: level = 2
                elif jam_fac < 6: level = 3
                elif jam_fac < 8: level = 4
                else:             level = 5

                label, color, _ = CONGESTION_LEVELS[level]
                return {
                    "congestion_level": level,
                    "label":            label,
                    "color":            color,
                    "delay_minutes":    int(jam_fac * 2),
                    "speed_kmh":        int(speed),
                    "free_flow_kmh":    int(ff),
                    "confidence":       0.9,
                    "source":           "HERE",
                }
    except Exception as e:
        print(f"[HERE] {e}")
        return None


# ══════════════════════════════════════════
#  SIMULATION (always works — no API key)
# ══════════════════════════════════════════

def _simulated_traffic(lat: float, lon: float) -> dict:
    """
    Realistic simulation based on time-of-day traffic patterns.
    Rush hours (8-10am, 5-8pm) produce heavier traffic.
    """
    hour = datetime.now().hour

    # Rush hour multiplier
    if   8  <= hour <= 10: rush = 0.7
    elif 17 <= hour <= 20: rush = 0.65
    elif 23 <= hour or hour <= 5: rush = 0.15
    else:                  rush = 0.35

    # Add slight randomness per location
    seed  = int(lat * 100 + lon * 100) % 100
    noise = (seed % 20 - 10) / 100
    ratio = max(0.1, min(1.0, rush + noise))

    free_flow = random.randint(40, 60)
    current   = max(5, int(free_flow * ratio))

    if ratio >= 0.85:   level = 1
    elif ratio >= 0.65: level = 2
    elif ratio >= 0.45: level = 3
    elif ratio >= 0.25: level = 4
    else:               level = 5

    label, color, _ = CONGESTION_LEVELS[level]
    delay = max(0, int((1 - ratio) * 20))

    return {
        "congestion_level": level,
        "label":            label,
        "color":            color,
        "delay_minutes":    delay,
        "speed_kmh":        current,
        "free_flow_kmh":    free_flow,
        "confidence":       0.7,
        "source":           "simulated",
    }


def _simulated_incidents(lat: float, lon: float) -> list:
    """Returns realistic simulated incidents near a location."""
    hour = datetime.now().hour
    incidents = []

    # More incidents during rush hour and night
    if 7 <= hour <= 10 or 17 <= hour <= 21 or hour >= 22 or hour <= 4:
        incidents = [
            {
                "type":        "ACCIDENT",
                "severity":    2,
                "description": "Minor collision reported — right lane blocked",
                "lat":         lat + random.uniform(-0.02, 0.02),
                "lon":         lon + random.uniform(-0.02, 0.02),
                "start_time":  datetime.utcnow().isoformat(),
                "source":      "simulated",
            },
            {
                "type":        "ROAD_WORKS",
                "severity":    1,
                "description": "Road works — lane reduction ahead",
                "lat":         lat + random.uniform(-0.03, 0.03),
                "lon":         lon + random.uniform(-0.03, 0.03),
                "start_time":  datetime.utcnow().isoformat(),
                "source":      "simulated",
            },
        ]
    return incidents
