"""
pollution_service.py
────────────────────
Fetches live AQI data from the OpenAQ API (free, no key needed).
Provides health advice, pollutant breakdown, and zone-level summaries.
Falls back to realistic simulated data if API is unreachable.
"""

import asyncio
import aiohttp
from datetime import datetime

OPENAQ_BASE = "https://api.openaq.org/v2"

AQI_BREAKPOINTS = [
    (50,  "Good",           "#639922", "Air quality is satisfactory. Safe for everyone."),
    (100, "Moderate",       "#BA7517", "Sensitive individuals should reduce outdoor activity."),
    (150, "Sensitive",      "#D85A30", "People with respiratory issues should avoid outdoors."),
    (200, "Unhealthy",      "#A32D2D", "Everyone should reduce prolonged outdoor activity."),
    (300, "Very unhealthy", "#791F1F", "Avoid outdoor activity. Wear N95 if going out."),
    (500, "Hazardous",      "#501313", "Emergency conditions. Stay indoors."),
]


async def get_route_aqi(lat: float, lon: float, radius_m: int = 5000) -> dict:
    """Fetch latest AQI near a GPS coordinate."""
    try:
        async with aiohttp.ClientSession() as session:
            params = {"coordinates": f"{lat},{lon}", "radius": radius_m,
                      "limit": 5, "parameter": "pm25",
                      "order_by": "lastUpdated", "sort": "desc"}
            async with session.get(f"{OPENAQ_BASE}/latest", params=params,
                                   timeout=aiohttp.ClientTimeout(total=8)) as resp:
                if resp.status != 200:
                    return _fallback_aqi()
                data = await resp.json()
                results = data.get("results", [])
                if not results:
                    return _fallback_aqi()
                for m in results[0].get("measurements", []):
                    if m["parameter"] == "pm25":
                        pm25 = m["value"]
                        aqi  = _pm25_to_aqi(pm25)
                        label, color, advice = _aqi_info(aqi)
                        return {"aqi": aqi, "pm25": round(pm25, 1),
                                "label": label, "color": color,
                                "health_advice": advice,
                                "source": results[0].get("location", "OpenAQ"),
                                "timestamp": m.get("lastUpdated", ""),
                                "live": True}
        return _fallback_aqi()
    except Exception as e:
        print(f"[OpenAQ] {e}")
        return _fallback_aqi()


async def get_pollution_summary(lat: float, lon: float) -> dict:
    """Full pollution summary with multiple pollutants for the dashboard."""
    try:
        async with aiohttp.ClientSession() as session:
            params = {"coordinates": f"{lat},{lon}", "radius": 10000,
                      "limit": 10, "order_by": "lastUpdated", "sort": "desc"}
            async with session.get(f"{OPENAQ_BASE}/latest", params=params,
                                   timeout=aiohttp.ClientTimeout(total=8)) as resp:
                if resp.status != 200:
                    return _fallback_summary()
                data = await resp.json()
                results = data.get("results", [])
                if not results:
                    return _fallback_summary()
                pollutants = {}
                for loc in results:
                    for m in loc.get("measurements", []):
                        if m["parameter"] not in pollutants:
                            pollutants[m["parameter"]] = round(m["value"], 2)
                pm25 = pollutants.get("pm25", 22.0)
                aqi  = _pm25_to_aqi(pm25)
                label, color, advice = _aqi_info(aqi)
                return {"aqi": aqi, "label": label, "color": color,
                        "health_advice": advice, "pollutants": pollutants,
                        "dominant": "pm25", "live": True,
                        "timestamp": datetime.utcnow().isoformat()}
    except Exception as e:
        print(f"[OpenAQ summary] {e}")
        return _fallback_summary()


async def get_aqi_for_segments(segments: list) -> list:
    tasks   = [get_route_aqi(s["mid_lat"], s["mid_lon"]) for s in segments]
    results = await asyncio.gather(*tasks)
    for seg, aqi in zip(segments, results):
        seg["aqi"]           = aqi["aqi"]
        seg["aqi_label"]     = aqi["label"]
        seg["aqi_color"]     = aqi["color"]
        seg["health_advice"] = aqi["health_advice"]
    return segments


def _pm25_to_aqi(pm25: float) -> int:
    bps = [(0.0,12.0,0,50),(12.1,35.4,51,100),(35.5,55.4,101,150),
           (55.5,150.4,151,200),(150.5,250.4,201,300),(250.5,500.4,301,500)]
    for lo, hi, a_lo, a_hi in bps:
        if lo <= pm25 <= hi:
            return round(((a_hi-a_lo)/(hi-lo))*(pm25-lo)+a_lo)
    return 500


def _aqi_info(aqi: int) -> tuple:
    for threshold, label, color, advice in AQI_BREAKPOINTS:
        if aqi <= threshold:
            return label, color, advice
    return "Hazardous", "#501313", "Emergency conditions. Stay indoors."


def _fallback_aqi() -> dict:
    return {"aqi": 85, "pm25": 22.0, "label": "Moderate", "color": "#BA7517",
            "health_advice": "Sensitive individuals should reduce outdoor activity.",
            "source": "estimated", "timestamp": datetime.utcnow().isoformat(), "live": False}


def _fallback_summary() -> dict:
    return {"aqi": 85, "label": "Moderate", "color": "#BA7517",
            "health_advice": "Sensitive individuals should reduce outdoor activity.",
            "pollutants": {"pm25": 22.0, "no2": 35.0, "o3": 48.0, "co": 0.8},
            "dominant": "pm25", "live": False,
            "timestamp": datetime.utcnow().isoformat()}
