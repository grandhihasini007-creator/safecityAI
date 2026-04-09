"""
test_all.py
───────────
Complete test suite for SafeCity AI backend.
Run with: python test_all.py

Tests every module without needing YOLO, Firebase, or API keys.
All tests should pass on a fresh install.
"""

import asyncio
import sys
import os

# Add backend directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

PASS = "  PASS"
FAIL = "  FAIL"
results = []


def test(name, fn):
    try:
        fn()
        print(f"{PASS}  {name}")
        results.append((name, True))
    except Exception as e:
        print(f"{FAIL}  {name}  →  {e}")
        results.append((name, False))


def atest(name, coro):
    try:
        asyncio.run(coro)
        print(f"{PASS}  {name}")
        results.append((name, True))
    except Exception as e:
        print(f"{FAIL}  {name}  →  {e}")
        results.append((name, False))


# ══════════════════════════════════════════
#  SEVERITY SCORER
# ══════════════════════════════════════════

print("\n── Severity scorer ──────────────────────")

def t_severity_high():
    from severity_scorer import score_severity
    sev, conf = score_severity(frames_stopped=100, vehicles_nearby=5)
    assert sev == "HIGH", f"Expected HIGH, got {sev}"
    assert 0.7 <= conf <= 1.0, f"Confidence out of range: {conf}"

def t_severity_low():
    from severity_scorer import score_severity
    sev, conf = score_severity(frames_stopped=5, vehicles_nearby=1)
    assert sev == "LOW", f"Expected LOW, got {sev}"
    assert 0.0 <= conf <= 0.6

def t_severity_medium():
    from severity_scorer import score_severity
    sev, conf = score_severity(frames_stopped=30, vehicles_nearby=2)
    assert sev in ("MEDIUM", "HIGH")

test("HIGH severity for long stop + many vehicles", t_severity_high)
test("LOW severity for brief stop + few vehicles",  t_severity_low)
test("Returns valid severity string",               t_severity_medium)


# ══════════════════════════════════════════
#  NEAREST FINDER
# ══════════════════════════════════════════

print("\n── Nearest finder ───────────────────────")

def t_nearest_hospital():
    from nearest_finder import find_nearest
    result = find_nearest(17.3850, 78.4867, "hospitals")
    assert "name"         in result
    assert "distance_km"  in result
    assert "eta_minutes"  in result
    assert result["distance_km"] >= 0

def t_nearest_police():
    from nearest_finder import find_nearest
    result = find_nearest(17.3850, 78.4867, "police_stations")
    assert "name" in result

def t_haversine_accuracy():
    from nearest_finder import haversine
    # Hyderabad to Secunderabad ≈ 8 km
    dist = haversine(17.3850, 78.4867, 17.4399, 78.4983)
    assert 5 < dist < 12, f"Unexpected distance: {dist} km"

def t_nearest_returns_closest():
    from nearest_finder import find_nearest, find_top_n
    top3 = find_top_n(17.3850, 78.4867, "hospitals", n=3)
    assert len(top3) >= 1
    # First should have smallest distance
    dists = [e["distance_km"] for e in top3]
    assert dists == sorted(dists), "Results not sorted by distance"

test("find_nearest hospitals returns valid result", t_nearest_hospital)
test("find_nearest police returns valid result",    t_nearest_police)
test("Haversine distance is accurate (~8 km)",      t_haversine_accuracy)
test("find_top_n returns sorted results",           t_nearest_returns_closest)


# ══════════════════════════════════════════
#  RISK ROUTER
# ══════════════════════════════════════════

print("\n── Risk router ──────────────────────────")

def t_risk_router_basic():
    from risk_router import compute_route_risk
    segments = [
        {"name":"Route A","mid_lat":17.38,"mid_lon":78.48,"distance_km":5,
         "duration_min":12,"crime_score":2,"aqi":40,"accident_history":1},
        {"name":"Route B","mid_lat":17.39,"mid_lon":78.49,"distance_km":6,
         "duration_min":15,"crime_score":8,"aqi":160,"accident_history":6},
    ]
    result = compute_route_risk(segments, {}, hour=10)
    assert "recommended"   in result
    assert "alternatives"  in result
    assert "reason"        in result
    assert result["recommended"]["name"] == "Route A"

def t_risk_router_night():
    from risk_router import compute_route_risk
    segments = [
        {"name":"Road","mid_lat":17.38,"mid_lon":78.48,"distance_km":5,
         "duration_min":12,"crime_score":5,"aqi":60,"accident_history":2},
    ]
    day   = compute_route_risk(segments, {}, hour=12)
    night = compute_route_risk(segments, {}, hour=23)
    assert night["recommended"]["risk_score"] > day["recommended"]["risk_score"], \
        "Night should have higher risk score"

def t_risk_router_health():
    from risk_router import compute_route_risk
    segments = [
        {"name":"Polluted","mid_lat":17.38,"mid_lon":78.48,"distance_km":5,
         "duration_min":12,"crime_score":1,"aqi":180,"accident_history":1},
    ]
    normal  = compute_route_risk(segments, {"health_sensitive": False}, hour=12)
    health  = compute_route_risk(segments, {"health_sensitive": True},  hour=12)
    assert health["recommended"]["risk_score"] > normal["recommended"]["risk_score"], \
        "Health sensitive should score higher on polluted route"

test("Recommends safer route over dangerous one",  t_risk_router_basic)
test("Night hours increase risk score",            t_risk_router_night)
test("Health sensitive mode raises pollution risk", t_risk_router_health)


# ══════════════════════════════════════════
#  POLLUTION SERVICE
# ══════════════════════════════════════════

print("\n── Pollution service ────────────────────")

async def t_pollution_fallback():
    from pollution_service import _fallback, _pm25_to_aqi, _aqi_label
    fb = _fallback()
    assert "aqi"   in fb
    assert "label" in fb
    assert "color" in fb
    assert fb["live"] == False

def t_pm25_conversion():
    from pollution_service import _pm25_to_aqi
    assert _pm25_to_aqi(0)    == 0
    assert _pm25_to_aqi(12)   <= 50
    assert _pm25_to_aqi(35.4) <= 100
    assert _pm25_to_aqi(200)  >= 201

def t_aqi_labels():
    from pollution_service import _aqi_label
    label, color = _aqi_label(30)
    assert label == "Good"
    label, color = _aqi_label(80)
    assert label == "Moderate"
    label, color = _aqi_label(160)
    assert label == "Unhealthy"

atest("Fallback returns valid AQI structure",   t_pollution_fallback())
test("PM2.5 → AQI conversion breakpoints",      t_pm25_conversion)
test("AQI label mapping is correct",            t_aqi_labels)


# ══════════════════════════════════════════
#  PANIC HANDLER
# ══════════════════════════════════════════

print("\n── Panic handler ────────────────────────")

async def t_panic_full():
    from panic_handler import handle_panic
    result = await handle_panic(
        user_id="test_user", lat=17.3850, lon=78.4867,
        mode="full", user_name="TestUser"
    )
    assert result["status"]   == "dispatched"
    assert result["mode"]     == "full"
    assert result["police"]   != "not_notified"
    assert result["hospital"] != "not_notified"
    assert "incident_id" in result
    assert "maps_link"   in result

async def t_panic_silent():
    from panic_handler import handle_panic
    result = await handle_panic(
        user_id="test_user", lat=17.3850, lon=78.4867,
        mode="silent", user_name="TestUser"
    )
    assert result["mode"]    == "silent"
    assert result["police"]  == "not_notified"
    assert result["hospital"]== "not_notified"

atest("Full SOS dispatches police + hospital",  t_panic_full())
atest("Silent SOS skips police + hospital",     t_panic_silent())


# ══════════════════════════════════════════
#  ACCIDENT DETECTOR (simulation mode)
# ══════════════════════════════════════════

print("\n── Accident detector ────────────────────")

def t_detector_simulation():
    from accident_detector import detect_accident
    # Nonexistent file triggers simulation mode
    result = detect_accident("nonexistent_video.mp4")
    assert "accident_detected" in result
    assert "severity"          in result
    assert "confidence"        in result
    assert result["confidence"] >= 0

def t_detector_severity_is_valid():
    from accident_detector import detect_accident
    result = detect_accident("nonexistent.mp4")
    if result["accident_detected"]:
        assert result["severity"] in ("LOW", "MEDIUM", "HIGH")

def t_overlap_detection():
    from accident_detector import _has_overlap
    # Two overlapping boxes
    boxes_overlap = [[100, 100, 80, 80], [120, 120, 80, 80]]
    assert _has_overlap(boxes_overlap) == True
    # Two separated boxes
    boxes_apart = [[50, 50, 40, 40], [200, 200, 40, 40]]
    assert _has_overlap(boxes_apart) == False

test("Detector runs in simulation mode",         t_detector_simulation)
test("Simulation returns valid severity",        t_detector_severity_is_valid)
test("Overlap detection works correctly",        t_overlap_detection)


# ══════════════════════════════════════════
#  DANGER ZONE HEATMAP
# ══════════════════════════════════════════

print("\n── Danger zone heatmap ──────────────────")

def t_heatmap_weight_night():
    from danger_zone_heatmap import compute_weight
    day_w   = compute_weight(5.0, [21, 22, 23], hour=12)
    night_w = compute_weight(5.0, [21, 22, 23], hour=22)
    assert night_w > day_w, "Night weight should be higher"

def t_heatmap_generates_json():
    from danger_zone_heatmap import generate_map
    path = generate_map("hyderabad", hour=22)
    assert os.path.exists(
        os.path.join(os.path.dirname(__file__), "data", "danger_zones.json")
    ), "danger_zones.json should be created"

test("Night hours produce higher zone weight",   t_heatmap_weight_night)
test("generate_map creates danger_zones.json",   t_heatmap_generates_json)


# ══════════════════════════════════════════
#  FIREBASE CLIENT (demo mode)
# ══════════════════════════════════════════

print("\n── Firebase client ──────────────────────")

def t_firebase_demo_mode():
    from firebase_client import save_incident, get_incidents
    # Should not raise even without credentials
    result = save_incident({"id": "TEST-001", "status": "pending",
                             "severity": "LOW", "lat": 17.38, "lon": 78.48})
    assert result == "TEST-001"

def t_firebase_get_incidents():
    from firebase_client import get_incidents
    result = get_incidents()
    assert isinstance(result, list)

test("save_incident works in demo mode",         t_firebase_demo_mode)
test("get_incidents returns a list",             t_firebase_get_incidents)


# ══════════════════════════════════════════
#  SUMMARY
# ══════════════════════════════════════════

passed = sum(1 for _, ok in results if ok)
failed = sum(1 for _, ok in results if not ok)
total  = len(results)

print(f"\n{'='*45}")
print(f"  Results: {passed}/{total} passed  |  {failed} failed")
print(f"{'='*45}")

if failed > 0:
    print("\nFailed tests:")
    for name, ok in results:
        if not ok:
            print(f"  ✗  {name}")

sys.exit(0 if failed == 0 else 1)
