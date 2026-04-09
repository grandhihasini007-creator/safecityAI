"""
chatbot.py — SafeCity AI In-App Assistant
AI chatbot that helps new users navigate the app.
Uses Claude API (claude-sonnet-4-20250514) for intelligent responses.
Falls back to rule-based answers if API is unavailable.
"""

import streamlit as st
import requests
import json

ANTHROPIC_API = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = """You are the SafeCity AI Assistant — a friendly, helpful guide built into the SafeCity AI app.

SafeCity AI is a smart city safety platform with these features:
1. LIVE DASHBOARD — shows a real map of the selected city with accident markers, danger zones, SOS events, pollution levels, and live traffic
2. ROUTE FINDER — user enters start and destination coordinates, chooses travel mode and priority, gets 3 routes ranked by safety (crime + AQI + accident history + traffic)
3. REPORT / SOS — user can send a Women Safety SOS alert with their own name and location (full mode = police + hospital + guardians, silent mode = guardians only), report road accidents, or report traffic incidents
4. LIVE LOCATION SHARING — user can share their live GPS location with saved guardian contacts, just like Uber. The location updates every 30 seconds and guardians see it on a link.
5. LOGIN — users create an account with name, email, phone, city. They can add guardian contacts from the profile section.

How to use the app:
- Select your city from the sidebar dropdown (Hyderabad, Delhi, Mumbai, Bengaluru, Chennai, Kolkata, Pune, Ahmedabad or custom coordinates)
- Use the Route Finder tab to find the safest route between two places
- Use the Report/SOS tab to send an emergency SOS — type your name, your coordinates, choose mode, click Send
- Go to the Location tab to start sharing your live location with guardians
- Add guardians from the Profile section after logging in

Keep responses SHORT (2-4 sentences max), friendly, and practical. Always guide the user to a specific tab or action. Use simple language — assume the user is a complete beginner.
If someone asks about an emergency, immediately tell them to go to the Report/SOS tab and click the SOS button.
"""

QUICK_QUESTIONS = [
    "How do I send an SOS alert?",
    "How do I find a safe route?",
    "How do I share my live location?",
    "How do I add guardian contacts?",
    "What does the danger zone map show?",
    "What is the Route Finder?",
    "How does pollution routing work?",
    "How do I report an accident?",
]

FALLBACK_ANSWERS = {
    "sos": [
        "Go to the **Report / SOS** tab, type your name, enter your location, choose Full or Silent mode, then click **SEND SOS NOW**. Full alerts police + hospital + guardians instantly.",
        "In the **Report / SOS** tab, select 'Women Safety SOS', fill in your name and coordinates, then hit the red SOS button. Silent mode only notifies guardians quietly without alerting police.",
        "Open the **Report / SOS** tab. Type your name, pick Full SOS for full emergency or Silent for stealth. Your guardians get a Google Maps link to your exact location immediately.",
    ],
    "route": [
        "Go to the **Route Finder** tab. Type your start location and destination, choose your travel mode and priority, then click **Find routes**. You get 3 options ranked by safety.",
        "In the **Route Finder** tab, enter where you are and where you want to go, then select whether you want the safest, fastest, or cleanest air route. The app scores each option.",
        "The **Route Finder** tab gives you 3 routes — each scored by crime level, air quality, traffic, and accident history. The green one is always the safest recommendation.",
    ],
    "location": [
        "Go to the **Live Location** tab, enter your coordinates, choose a status message, then click **Start sharing**. Your guardians get a Google Maps link updated in real time.",
        "The **Live Location** tab works like Uber — your guardians see exactly where you are. Click Start sharing, then Update my location every few minutes to refresh it.",
        "Open the **Live Location** tab and click Start sharing. A Google Maps link is sent to all your saved guardians so they can track you live until you reach safely.",
    ],
    "guardian": [
        "Go to the **Live Location** tab, then click the **My guardians** tab inside it. Add their name and phone number. They will receive all your SOS alerts and location updates.",
        "In the **Live Location** tab, open **My guardians** and click Add. Enter the name, phone, email, and relation. Add at least 2 — one family member and one friend.",
        "Guardians are managed in the **Live Location → My guardians** section. Once added, they automatically receive your SOS alerts and live location whenever you share it.",
    ],
    "pollution": [
        "The **Dashboard** shows your city's current AQI with a breakdown of PM2.5, NO₂, O₃, and CO. Green means good air, red means stay indoors.",
        "In the **Route Finder**, each route shows an AQI number. Lower AQI means cleaner air. Turn on Health-sensitive mode in the sidebar if you have asthma or are pregnant.",
        "AQI above 100 means unhealthy for sensitive people. Above 200 everyone should avoid going out. The app routes you through cleaner roads automatically when you use Route Finder.",
    ],
    "accident": [
        "Go to **Report / SOS** tab, choose **Road Accident**, fill in the location, severity level, nearest hospital and police station, then click Report. It shows on the map instantly.",
        "In the **Report / SOS** tab, select Road Accident. Enter the accident coordinates, choose HIGH/MEDIUM/LOW severity, add the nearest hospital and police station, then submit.",
        "Report accidents in the **Report / SOS** tab. Once submitted, the incident appears as a red marker on the Live Dashboard map and the nearest hospital and police are notified.",
    ],
    "dashboard": [
        "The **Dashboard** tab shows your city's live map with all incidents, SOS events, danger zones, pollution levels, and traffic. Use the sidebar to change city or filter what you see.",
        "On the **Dashboard**, the map shows red markers for high accidents, orange for medium, green for low. Pink hearts are SOS events. The blue home icon is your city centre.",
        "The **Dashboard** shows 6 live stats at the top — accidents, active SOS, AQI, traffic, resolved incidents, and average response time. All update when you refresh.",
    ],
}

# Track which answer index to use per topic
def get_fallback_answer(question: str) -> str:
    q = question.lower()
    if any(w in q for w in ["sos","panic","help","emergency","alert","safe","unsafe"]):
        topic = "sos"
    elif any(w in q for w in ["route","path","way","road","navigate","direction","find"]):
        topic = "route"
    elif any(w in q for w in ["location","share","live","track","uber","gps","coordinate"]):
        topic = "location"
    elif any(w in q for w in ["guardian","contact","family","friend","add","notify"]):
        topic = "guardian"
    elif any(w in q for w in ["pollution","aqi","air","breathe","health","pm2","no2"]):
        topic = "pollution"
    elif any(w in q for w in ["accident","crash","report","incident","cctv","camera"]):
        topic = "accident"
    else:
        topic = "dashboard"

    answers = FALLBACK_ANSWERS[topic]
    # Rotate through answers so same question gives different response each time
    count_key = f"fallback_count_{topic}"
    if count_key not in st.session_state:
        st.session_state[count_key] = 0
    idx = st.session_state[count_key] % len(answers)
    st.session_state[count_key] += 1
    return answers[idx]


def ask_claude(messages: list) -> str:
    try:
        resp = requests.post(
            ANTHROPIC_API,
            headers={"Content-Type": "application/json"},
            json={
                "model":      "claude-sonnet-4-20250514",
                "max_tokens": 300,
                "system":     SYSTEM_PROMPT,
                "messages":   messages,
            },
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            return data["content"][0]["text"]
        return None
    except Exception:
        return None


def show_chatbot():
    """Renders the floating chatbot panel."""

    st.markdown("""
    <style>
    .chat-wrap{background:#1e2130;border-radius:16px;border:0.5px solid #2d3147;
               padding:0;overflow:hidden;margin-bottom:1rem}
    .chat-header{background:#12192a;padding:14px 18px;display:flex;
                 align-items:center;gap:10px;border-bottom:0.5px solid #2d3147}
    .chat-avatar{width:36px;height:36px;border-radius:50%;background:#378ADD22;
                 display:flex;align-items:center;justify-content:center;
                 font-size:18px;flex-shrink:0}
    .chat-title{font-size:14px;font-weight:600;color:#e8e8e8;margin:0}
    .chat-status{font-size:11px;color:#1D9E75;margin:0}
    .chat-body{padding:14px 16px;max-height:360px;overflow-y:auto}
    .msg-user{background:#378ADD22;border-radius:12px 12px 2px 12px;
              padding:8px 12px;margin:6px 0 6px 40px;font-size:13px;color:#e8e8e8;line-height:1.5}
    .msg-bot{background:#12192a;border-radius:12px 12px 12px 2px;
             padding:8px 12px;margin:6px 40px 6px 0;font-size:13px;color:#ccc;line-height:1.5}
    .msg-time{font-size:10px;color:#555;margin:2px 4px}
    .quick-wrap{display:flex;flex-wrap:wrap;gap:6px;padding:0 16px 14px}
    .quick-btn{background:#12192a;border:0.5px solid #2d3147;border-radius:20px;
               padding:4px 12px;font-size:12px;color:#888;cursor:pointer;
               white-space:nowrap;transition:all .15s}
    .quick-btn:hover{border-color:#378ADD;color:#378ADD}
    </style>
    """, unsafe_allow_html=True)

    # Init chat history
    if "chat_history" not in st.session_state:
        user_name = st.session_state.get("user", {}).get("name", "there")
        st.session_state.chat_history = [
            {
                "role":    "assistant",
                "content": f"Hi {user_name}! I'm your SafeCity AI assistant. I can help you send an SOS, find safe routes, share your location with guardians, and anything else in the app. What do you need help with?",
                "time":    "now",
            }
        ]

    # Header
    st.markdown("""
    <div class="chat-wrap">
      <div class="chat-header">
        <div class="chat-avatar">🤖</div>
        <div>
          <div class="chat-title">SafeCity Assistant</div>
          <div class="chat-status">● Online — always ready</div>
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # Chat messages
    for msg in st.session_state.chat_history:
        if msg["role"] == "user":
            st.markdown(f'<div class="msg-user">{msg["content"]}</div>'
                        f'<div class="msg-time" style="text-align:right">{msg["time"]}</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="msg-bot">🤖 {msg["content"]}</div>'
                        f'<div class="msg-time">{msg["time"]}</div>',
                        unsafe_allow_html=True)

    # Quick question buttons
    st.markdown("**Quick questions:**")
    cols = st.columns(2)
    for i, q in enumerate(QUICK_QUESTIONS[:6]):
        with cols[i % 2]:
            if st.button(q, key=f"quick_{i}", use_container_width=True):
                _handle_message(q)
                st.rerun()

    # Free text input
    with st.form("chat_form", clear_on_submit=True):
        c1, c2 = st.columns([5, 1])
        with c1:
            user_input = st.text_input("Ask me anything about SafeCity AI...",
                                       label_visibility="collapsed",
                                       placeholder="Type your question here...")
        with c2:
            send = st.form_submit_button("Send", use_container_width=True)

    if send and user_input.strip():
        _handle_message(user_input.strip())
        st.rerun()

    if st.button("Clear chat", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()


def _handle_message(text: str):
    from datetime import datetime
    now = datetime.now().strftime("%H:%M")

    st.session_state.chat_history.append(
        {"role": "user", "content": text, "time": now}
    )

    # Build messages for Claude API
    api_msgs = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.chat_history
        if m["role"] in ("user", "assistant")
    ]

    reply = ask_claude(api_msgs) or get_fallback_answer(text)

    st.session_state.chat_history.append(
        {"role": "assistant", "content": reply, "time": now}
    )
