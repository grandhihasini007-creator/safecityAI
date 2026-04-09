"""
risk_router.py
──────────────
Combines ALL four safety factors into one risk score per route segment:

  Safety (crime)       : 35%  — crime zone score 0-10
  Pollution (AQI)      : 25%  — normalised AQI
  Accident history     : 20%  — past incidents on this road
  Live traffic         : 20%  — congestion level 1-5

Time multipliers:
  Night (21:00-05:00)  : ×1.5 on safety score
  Health sensitive     : ×1.4 on pollution score
  Rush hour            : ×1.3 on traffic score
"""

from datetime import datetime


def compute_route_risk(route_segments: list, user_profile: dict,
                       hour: int = None) -> dict:
    """
    Parameters
    ----------
    route_segments : list of segment dicts. Each should have:
        name, distance_km, duration_min,
        crime_score (0-10), aqi (0-500), accident_history (0-10),
        traffic_level (1-5), delay_minutes (int)
    user_profile   : dict with optional keys:
        health_sensitive (bool)
    hour           : hour of day 0-23 (defaults to current)

    Returns
    -------
    dict: recommended, alternatives, context, reason, warning
    """
    if hour is None:
        hour = datetime.now().hour

    is_night    = (hour >= 21 or hour <= 5)
    is_rush     = (8 <= hour <= 10) or (17 <= hour <= 20)
    time_factor   = 1.5 if is_night  else 1.0
    traffic_factor= 1.3 if is_rush   else 1.0
    health_factor = 1.4 if user_profile.get("health_sensitive") else 1.0

    scored = []
    for seg in route_segments:
        crime    = float(seg.get("crime_score",      0))
        aqi_norm = min(float(seg.get("aqi",          50)) / 50, 10)
        accident = float(seg.get("accident_history",  0))
        traffic  = float(seg.get("traffic_level",     1))   # 1-5

        combined = (
            crime    * 0.35 * time_factor    +
            aqi_norm * 0.25 * health_factor  +
            accident * 0.20                  +
            traffic  * 0.20 * traffic_factor
        )

        scored.append({
            **seg,
            "risk_score":  round(combined, 2),
            "risk_level":  _risk_level(combined),
            "risk_color":  _risk_color(combined),
            "breakdown": {
                "safety":    round(crime    * 0.35 * time_factor,    2),
                "pollution": round(aqi_norm * 0.25 * health_factor,  2),
                "accident":  round(accident * 0.20,                   2),
                "traffic":   round(traffic  * 0.20 * traffic_factor,  2),
            },
        })

    scored.sort(key=lambda x: x["risk_score"])
    best = scored[0]

    return {
        "recommended":   best,
        "alternatives":  scored[1:],
        "total_options": len(scored),
        "context": {
            "hour":           hour,
            "is_night":       is_night,
            "is_rush_hour":   is_rush,
            "health_mode":    user_profile.get("health_sensitive", False),
            "time_factor":    time_factor,
            "health_factor":  health_factor,
            "traffic_factor": traffic_factor,
        },
        "reason":  _build_reason(best, is_night, is_rush),
        "warning": _build_warning(best, is_night, is_rush, user_profile),
    }


def _risk_level(score: float) -> str:
    if score >= 7: return "HIGH"
    if score >= 4: return "MEDIUM"
    return "LOW"


def _risk_color(score: float) -> str:
    if score >= 7: return "#E24B4A"
    if score >= 4: return "#EF9F27"
    return "#639922"


def _build_reason(seg: dict, is_night: bool, is_rush: bool) -> str:
    reasons = []
    if seg.get("crime_score", 0)       < 3:  reasons.append("low crime area")
    if seg.get("aqi", 50)              < 50: reasons.append(f"clean air (AQI {seg.get('aqi',0)})")
    if seg.get("accident_history", 0)  < 2:  reasons.append("low accident history")
    if seg.get("traffic_level", 1)     <= 2: reasons.append(f"light traffic ({seg.get('traffic_label','free flow')})")
    if not reasons:
        reasons.append("lowest combined risk of available routes")
    return "Recommended: " + ", ".join(reasons) + "."


def _build_warning(seg: dict, is_night: bool, is_rush: bool,
                   profile: dict) -> str | None:
    w = []
    if is_night and seg.get("crime_score", 0) > 5:
        w.append("Elevated crime risk at night on this route.")
    if seg.get("aqi", 0) > 100 and profile.get("health_sensitive"):
        w.append("Air quality may affect health-sensitive individuals.")
    if seg.get("accident_history", 0) > 6:
        w.append("High historical accident rate on this route.")
    if seg.get("traffic_level", 1) >= 4:
        w.append(f"Heavy traffic — expect {seg.get('delay_minutes', 0)} min delay.")
    if is_rush:
        w.append("Rush hour active — traffic scores weighted higher.")
    return " ".join(w) if w else None
