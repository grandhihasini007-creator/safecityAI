# SafeCity AI — Complete Project

AI-powered Smart City Safety System combining:
- Real-time accident detection via CCTV (YOLOv8 + OpenCV)
- Women safety SOS with stealth mode + fake call
- Pollution-aware safe routing (OpenAQ API)
- Live operations dashboard (Streamlit + Folium)

---

## Quick start

```bash
# 1. Create virtual environment
python -m venv venv
source venv/bin/activate        # Mac/Linux
venv\Scripts\activate           # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set up environment
cp .env.example .env
# Edit .env with your credentials (all optional for demo)

# 4. Start the backend API
cd backend
python main.py
# → http://localhost:8000
# → http://localhost:8000/docs  (Swagger UI)

# 5. Start the dashboard (new terminal)
cd dashboard
streamlit run app.py
# → http://localhost:8501

# 6. Test accident detection
cd backend
python accident_detector.py --video path/to/video.mp4

# 7. Generate danger zone heatmap
cd backend
python danger_zone_heatmap.py --city hyderabad --hour 22
```

---

## Project structure

```
safecity-ai/
├── backend/
│   ├── main.py                  # FastAPI — all API routes
│   ├── accident_detector.py     # YOLOv8 + OpenCV detection
│   ├── severity_scorer.py       # LOW/MEDIUM/HIGH scoring
│   ├── nearest_finder.py        # Haversine hospital/police finder
│   ├── alert_dispatcher.py      # SMS + email + console alerts
│   ├── panic_handler.py         # Women safety SOS handler
│   ├── pollution_service.py     # OpenAQ live AQI fetching
│   ├── risk_router.py           # Unified route risk AI
│   ├── danger_zone_heatmap.py   # Time-aware heatmap generator
│   └── firebase_client.py       # Firestore integration
├── dashboard/
│   └── app.py                   # Streamlit live dashboard
├── mobile_app/
│   ├── PanicButton.js           # React Native SOS screen
│   ├── SafeRoute.js             # Route finder screen
│   └── GuardianTrack.js         # Guardian management screen
├── data/
│   ├── hospitals.json           # Hyderabad hospitals
│   ├── police_stations.json     # Police stations
│   └── guardians.json           # User guardian contacts
├── requirements.txt
├── .env.example
└── README.md
```

---

## API endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/detect-accident` | Analyse video for accidents |
| GET  | `/api/incidents` | Get all incidents |
| PATCH| `/api/incidents/update` | Update incident status |
| POST | `/api/panic` | Trigger women safety SOS |
| POST | `/api/safe-route` | Get risk-scored routes |
| GET  | `/api/pollution?lat=&lon=` | Get AQI for location |

Full docs: `http://localhost:8000/docs`

---

## Team division

| Member | Owns | Files |
|--------|------|-------|
| M1 — AI Vision | Accident detection | `accident_detector.py`, `severity_scorer.py` |
| M2 — Backend | API + alerts | `main.py`, `nearest_finder.py`, `alert_dispatcher.py`, `firebase_client.py` |
| M3 — Safety & Routing | Panic + routing | `panic_handler.py`, `pollution_service.py`, `risk_router.py`, `danger_zone_heatmap.py` |
| M4 — Dashboard | UI + presentation | `dashboard/app.py`, slides, demo script |

---

## SDG alignment

| SDG | Addressed by |
|-----|-------------|
| SDG 3 — Good Health | Faster accident response; clean air routing |
| SDG 5 — Gender Equality | Women SOS + safe routing + guardian tracking |
| SDG 9 — Innovation | AI infrastructure without hardware |
| SDG 11 — Sustainable Cities | Smarter, safer, cleaner urban mobility |

---

## Demo script (5 minutes)

1. Open slides (1 min) — problem, solution, SDGs
2. Show live dashboard (1 min) — map, incident pins, KPIs
3. Run accident_detector.py on a video (1 min) — live terminal output
4. POST to /api/panic (1 min) — show alert firing in terminal
5. Show safe route result (1 min) — 3 options with risk scores

---

MIT License
