"""
firebase_client.py
Firestore client for SafeCity AI.
Runs in demo mode (console logs only) if credentials are missing.

Setup:
  1. Firebase console → Project Settings → Service accounts → Generate key
  2. Save JSON as firebase_credentials.json in project root
  3. Set FIREBASE_CREDENTIALS_PATH=firebase_credentials.json in .env
"""

import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

CREDS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH", "firebase_credentials.json")
_db        = None
_DEMO      = False


def _init():
    global _db, _DEMO
    if _db is not None:
        return
    if not os.path.exists(CREDS_PATH):
        print(f"[Firebase] No credentials at '{CREDS_PATH}' — demo mode.")
        _DEMO = True
        return
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore
        if not firebase_admin._apps:
            firebase_admin.initialize_app(credentials.Certificate(CREDS_PATH))
        _db = firestore.client()
        print("[Firebase] Connected.")
    except Exception as e:
        print(f"[Firebase] {e} — demo mode.")
        _DEMO = True


def save_incident(incident: dict) -> str:
    _init()
    incident["created_at"] = datetime.utcnow().isoformat()
    if _DEMO:
        print(f"[Firebase DEMO] save_incident: {incident['id']}")
        return incident["id"]
    _db.collection("incidents").document(incident["id"]).set(incident)
    return incident["id"]


def update_incident_status(incident_id: str, status: str) -> bool:
    _init()
    if _DEMO:
        print(f"[Firebase DEMO] update: {incident_id} → {status}")
        return True
    try:
        _db.collection("incidents").document(incident_id).update(
            {"status": status, "updated_at": datetime.utcnow().isoformat()}
        )
        return True
    except Exception as e:
        print(f"[Firebase] {e}")
        return False


def get_incidents(limit: int = 50) -> list:
    _init()
    if _DEMO:
        return []
    try:
        return [doc.to_dict() for doc in
                _db.collection("incidents")
                   .order_by("created_at", direction="DESCENDING")
                   .limit(limit).stream()]
    except Exception as e:
        print(f"[Firebase] {e}")
        return []


def save_user_location(user_id: str, lat: float, lon: float):
    _init()
    data = {"lat": lat, "lon": lon,
            "timestamp": datetime.utcnow().isoformat(),
            "maps_link": f"https://maps.google.com/?q={lat},{lon}"}
    if _DEMO:
        print(f"[Firebase DEMO] location: {user_id} → {lat},{lon}")
        return
    _db.collection("user_locations").document(user_id).set(data)


def get_user_guardians(user_id: str) -> list:
    _init()
    if _DEMO:
        return []
    try:
        doc = _db.collection("guardians").document(user_id).get()
        return doc.to_dict().get("contacts", []) if doc.exists else []
    except Exception as e:
        print(f"[Firebase] {e}")
        return []


def save_panic_event(user_id: str, lat: float, lon: float, mode: str):
    _init()
    event = {"user_id": user_id, "lat": lat, "lon": lon,
             "mode": mode, "timestamp": datetime.utcnow().isoformat()}
    if _DEMO:
        print(f"[Firebase DEMO] panic: {user_id} ({mode})")
        return
    _db.collection("panic_events").add(event)
