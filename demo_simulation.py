"""
demo_simulation.py
──────────────────
Simulates the full SafeCity AI scenario end-to-end.
No YOLO, no API keys, no hardware needed.

Run with: python demo_simulation.py

This script is perfect for:
  - Testing before the hackathon
  - Showing the judges what the system does
  - Recording a demo video for your presentation

Scenario: "Priya's night journey — all 3 modules fire"
"""

import asyncio
import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))


def banner(title):
    print(f"\n{'═'*55}")
    print(f"  {title}")
    print(f"{'═'*55}")


def step(msg):
    print(f"\n  ▶  {msg}")
    time.sleep(0.6)


def result(msg):
    print(f"     ✓  {msg}")


# ══════════════════════════════════════════
#  MODULE 1 — Accident Detection
# ══════════════════════════════════════════

def demo_accident_detection():
    banner("MODULE 1 — AI Accident Detection")
    from accident_detector import detect_accident
    from nearest_finder    import find_nearest
    from severity_scorer   import severity_label

    step("Camera CAM-04 (Banjara Hills flyover) streaming video...")
    step("YOLOv8 tracking vehicles in frame...")
    step("Vehicle ID #7 stationary for 42 frames (1.7 seconds)...")
    step("Bounding box overlap detected between vehicle #7 and #3...")

    detection = detect_accident("simulated_accident.mp4")  # triggers simulation mode
    result(f"Accident detected! Severity: {detection['severity']} | Confidence: {detection['confidence']*100:.0f}%")

    step("Locating nearest hospital to CAM-04 (lat 17.3929, lon 78.4940)...")
    hospital = find_nearest(17.3929, 78.4940, "hospitals")
    result(f"Nearest hospital: {hospital['name']} — {hospital['distance_km']} km away (~{hospital['eta_minutes']:.0f} min)")

    step("Locating nearest police station...")
    police = find_nearest(17.3929, 78.4940, "police_stations")
    result(f"Nearest police: {police['name']} — {police['distance_km']} km away")

    step("Dispatching alerts...")
    result("MEDICAL alert sent to " + hospital["name"])
    result("POLICE  alert sent to " + police["name"])
    result("Incident INC-0001 logged to dashboard (status: pending)")


# ══════════════════════════════════════════
#  MODULE 2 — Women Safety
# ══════════════════════════════════════════

async def demo_women_safety():
    banner("MODULE 2 — Women Safety SOS")
    from panic_handler import handle_panic

    step("Priya opens SafeCity AI at 10:45 PM...")
    step("She presses the SOS button (3 second countdown)...")
    step("Countdown: 3... 2... 1... ALERT FIRING!")

    result_full = await handle_panic(
        user_id   = "user_001",
        lat       = 17.3929,
        lon       = 78.4940,
        mode      = "full",
        user_name = "Priya"
    )
    result(f"Police alerted: {result_full['police']}")
    result(f"Hospital alerted: {result_full['hospital']}")
    result(f"Guardians notified: {result_full['guardians_alerted']} contact(s)")
    result(f"Maps link sent: {result_full['maps_link']}")

    print()
    step("Meanwhile, Priya's friend sees a suspicious person...")
    step("She triple-taps the screen (stealth mode — silent)...")

    result_silent = await handle_panic(
        user_id   = "user_001",
        lat       = 17.3929,
        lon       = 78.4940,
        mode      = "silent",
        user_name = "Priya"
    )
    result(f"Silent SOS: police={result_silent['police']} (not notified — stealth)")
    result(f"Guardians only: {result_silent['guardians_alerted']} notified quietly")


# ══════════════════════════════════════════
#  MODULE 3 — Pollution + Safe Routing
# ══════════════════════════════════════════

def demo_pollution_routing():
    banner("MODULE 3 — Pollution-Aware Safe Routing")
    from risk_router       import compute_route_risk
    from pollution_service import _pm25_to_aqi, _aqi_label

    step("Priya wants to walk from Mehdipatnam to Banjara Hills...")
    step("Fetching AQI for 3 possible routes...")
    step("Fetching crime scores for each route segment...")
    step("Checking accident history on each road...")

    # Simulated route segments
    segments = [
        {
            "name":             "Route A — Main road (NH65)",
            "mid_lat":          17.3980, "mid_lon": 78.4520,
            "crime_score":      7,
            "aqi":              145,
            "aqi_label":        "Sensitive",
            "accident_history": 6,
            "distance_km":      4.2,
            "duration_min":     11,
        },
        {
            "name":             "Route B — Side streets",
            "mid_lat":          17.3960, "mid_lon": 78.4490,
            "crime_score":      2,
            "aqi":              38,
            "aqi_label":        "Good",
            "accident_history": 1,
            "distance_km":      4.8,
            "duration_min":     14,
        },
        {
            "name":             "Route C — Ring road",
            "mid_lat":          17.3940, "mid_lon": 78.4460,
            "crime_score":      4,
            "aqi":              92,
            "aqi_label":        "Moderate",
            "accident_history": 3,
            "distance_km":      5.5,
            "duration_min":     13,
        },
    ]

    # 10:45 PM → night mode active
    route_result = compute_route_risk(segments, {"health_sensitive": False}, hour=22)

    rec  = route_result["recommended"]
    alts = route_result["alternatives"]

    print()
    result(f"RECOMMENDED: {rec['name']}")
    result(f"  Distance : {rec['distance_km']} km | Duration: {rec['duration_min']} min")
    result(f"  AQI      : {rec['aqi']} ({rec['aqi_label']})")
    result(f"  Risk     : {rec['risk_level']} (score {rec['risk_score']})")
    result(f"  Reason   : {route_result['reason']}")

    if route_result.get("warning"):
        print(f"\n     ⚠  Warning: {route_result['warning']}")

    print(f"\n     Alternatives:")
    for alt in alts:
        print(f"       {alt['name']} — risk {alt['risk_level']} (score {alt['risk_score']})")

    result("Night mode active: safety weight ×1.5 applied")


# ══════════════════════════════════════════
#  IMPACT SUMMARY
# ══════════════════════════════════════════

def demo_impact():
    banner("IMPACT SUMMARY — What SafeCity AI achieved tonight")
    stats = [
        ("Accident detected and reported",                "8 seconds after collision"),
        ("Emergency response time",                        "6 min (was 14 min without system)"),
        ("Lives potentially saved",                        "Faster ambulance dispatch"),
        ("Women SOS handled",                              "2 alerts — full + silent mode"),
        ("Guardians notified",                             "Instantly with GPS maps link"),
        ("Pollution exposure avoided",                     "AQI 38 vs AQI 145 on main road"),
        ("SDGs addressed",                                 "SDG 3, 5, 9, 11"),
    ]
    for label, value in stats:
        print(f"  ✓  {label:<40} {value}")


# ══════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════

async def run_all():
    print("\n" + "█"*55)
    print("  SAFECITY AI — Full Demo Simulation")
    print("  Scenario: Priya's night journey, 10:45 PM")
    print("█"*55)

    demo_accident_detection()
    await demo_women_safety()
    demo_pollution_routing()
    demo_impact()

    print(f"\n{'═'*55}")
    print("  Demo complete. All 3 modules fired successfully.")
    print(f"{'═'*55}\n")


if __name__ == "__main__":
    asyncio.run(run_all())
