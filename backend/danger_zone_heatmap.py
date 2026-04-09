"""
danger_zone_heatmap.py
Generates time-aware danger zone heatmaps.
Zones get ×1.5 weight during their peak dangerous hours.

Run:
    python danger_zone_heatmap.py --city hyderabad --hour 22
    python danger_zone_heatmap.py --city hyderabad --hour 10
"""

import json
import argparse
import os
from datetime import datetime

try:
    import folium
    from folium.plugins import HeatMap
    FOLIUM_OK = True
except ImportError:
    FOLIUM_OK = False
    print("[WARNING] Run: pip install folium")

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "dashboard")
DATA_DIR   = os.path.join(os.path.dirname(__file__), "..", "data")

CITY_CONFIG = {
    "hyderabad": {"center": [17.3850, 78.4867], "zoom": 12},
    "delhi":     {"center": [28.6139, 77.2090], "zoom": 11},
    "mumbai":    {"center": [19.0760, 72.8777], "zoom": 12},
}

# (lat, lon, base_weight, peak_dangerous_hours)
DEMO_INCIDENTS = [
    (17.3929, 78.4940, 9.0, [21, 22, 23, 0, 1]),
    (17.4062, 78.4691, 7.5, [20, 21, 22, 23]),
    (17.3616, 78.4747, 6.0, [21, 22, 23, 0]),
    (17.4400, 78.3489, 5.5, [22, 23, 0, 1, 2]),
    (17.3476, 78.5494, 6.5, [19, 20, 21, 22]),
    (17.3762, 78.4749, 4.0, [7, 8, 9, 17, 18, 19]),
    (17.4933, 78.3774, 3.5, [21, 22, 23]),
    (17.3300, 78.5500, 7.0, [20, 21, 22, 23, 0]),
    (17.4500, 78.4100, 5.0, [17, 18, 19, 20, 21]),
    (17.3800, 78.5100, 4.5, [22, 23, 0, 1]),
    (17.4200, 78.4700, 3.0, [8, 9, 10, 17, 18]),
    (17.3600, 78.4400, 6.0, [21, 22, 23, 0, 1, 2]),
]


def compute_weight(base_weight, peak_hours, hour):
    if hour in peak_hours:
        return base_weight * 1.5
    for ph in peak_hours:
        if abs(hour - ph) == 1 or abs(hour - ph - 24) == 1:
            return base_weight * 1.2
    return base_weight * 0.6


def generate_map(city: str = "hyderabad", hour: int = None) -> str:
    if hour is None:
        hour = datetime.now().hour

    cfg        = CITY_CONFIG.get(city, CITY_CONFIG["hyderabad"])
    incidents  = DEMO_INCIDENTS
    hm_data    = [[lat, lon, compute_weight(w, ph, hour)]
                  for lat, lon, w, ph in incidents]

    # Save zone JSON
    zones = []
    for lat, lon, weight in hm_data:
        level = "HIGH" if weight >= 9 else "MEDIUM" if weight >= 5 else "LOW"
        zones.append({
            "lat": lat, "lon": lon,
            "weight": round(weight, 2),
            "level": level,
            "color": {"HIGH":"#E24B4A","MEDIUM":"#EF9F27","LOW":"#639922"}[level],
            "hour": hour,
        })
    json_path = os.path.join(DATA_DIR, "danger_zones.json")
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(json_path, "w") as f:
        json.dump(zones, f, indent=2)
    print(f"[OK] Zone JSON: {json_path}")

    if not FOLIUM_OK:
        return json_path

    time_label = "Night" if (hour >= 21 or hour <= 5) else "Evening" if hour >= 17 else "Day"
    m = folium.Map(location=cfg["center"], zoom_start=cfg["zoom"],
                   tiles="CartoDB dark_matter")

    HeatMap(hm_data, min_opacity=0.3, max_zoom=14, radius=40, blur=25,
            gradient={"0.2":"#639922","0.5":"#EF9F27","0.8":"#D85A30","1.0":"#E24B4A"}
            ).add_to(m)

    for zone in zones:
        if zone["level"] == "HIGH":
            folium.CircleMarker(
                location=[zone["lat"], zone["lon"]], radius=18,
                color=zone["color"], fill=True, fill_opacity=0.25, weight=1,
                tooltip=f"HIGH risk — weight {zone['weight']}",
            ).add_to(m)

    title = (f'<div style="position:fixed;top:10px;left:50%;transform:translateX(-50%);'
             f'background:#1e2130;color:#e8e8e8;padding:8px 18px;border-radius:8px;'
             f'font-family:sans-serif;font-size:14px;border:1px solid #2d3147;z-index:1000;">'
             f'SafeCity AI · {city.title()} · {time_label} ({hour:02d}:00)</div>')
    m.get_root().html.add_child(folium.Element(title))

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    html_path = os.path.join(OUTPUT_DIR, f"danger_zones_{city}_{hour:02d}h.html")
    m.save(html_path)
    print(f"[OK] Heatmap HTML: {html_path}")
    return html_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--city", default="hyderabad", choices=list(CITY_CONFIG.keys()))
    parser.add_argument("--hour", type=int, default=datetime.now().hour)
    args = parser.parse_args()

    incidents  = DEMO_INCIDENTS
    hm_data    = [[lat, lon, compute_weight(w, ph, args.hour)]
                  for lat, lon, w, ph in incidents]
    zones      = [{"level": "HIGH" if compute_weight(w, ph, args.hour) >= 9
                   else "MEDIUM" if compute_weight(w, ph, args.hour) >= 5 else "LOW"}
                  for _, _, w, ph in incidents]

    high   = sum(1 for z in zones if z["level"] == "HIGH")
    medium = sum(1 for z in zones if z["level"] == "MEDIUM")
    low    = sum(1 for z in zones if z["level"] == "LOW")

    print(f"\n{'='*40}")
    print(f"  City: {args.city.title()} | Hour: {args.hour:02d}:00")
    print(f"  HIGH: {high}  MEDIUM: {medium}  LOW: {low}")
    print(f"{'='*40}")

    output = generate_map(args.city, args.hour)
    print(f"\nOpen: {output}")
