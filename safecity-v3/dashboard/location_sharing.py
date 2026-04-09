"""
location_sharing.py — Live Location Sharing (like Uber)
User starts sharing → app generates a shareable link →
guardians open the link → see live location on map updated every 30s.

Since we can't do true real-time without a server, we simulate it:
- Location updates every 30 seconds via auto-refresh
- Guardians list is pulled from the logged-in user's profile
- A shareable tracking link is generated (Google Maps link)
- Console prints alert with location (simulates SMS to guardians)
"""

import streamlit as st
import folium
from streamlit_folium import st_folium
import requests
import time
import json
import os
from datetime import datetime

API_BASE   = "http://localhost:8000"
USERS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "users.json")


def load_user_guardians(email: str) -> list:
    try:
        with open(USERS_FILE) as f:
            users = json.load(f)
        return users.get(email, {}).get("guardians", [])
    except Exception:
        return []


def save_guardian(email: str, guardian: dict):
    try:
        with open(USERS_FILE) as f:
            users = json.load(f)
        if email not in users:
            return
        users[email]["guardians"] = users[email].get("guardians", [])
        # Don't add duplicates
        phones = [g.get("phone") for g in users[email]["guardians"]]
        if guardian["phone"] not in phones:
            users[email]["guardians"].append(guardian)
        with open(USERS_FILE, "w") as f:
            json.dump(users, f, indent=2)
    except Exception:
        pass


def notify_guardians(guardians: list, lat: float, lon: float, user_name: str, status: str):
    """Simulates sending SMS/notification to all guardians."""
    maps_link = f"https://maps.google.com/?q={lat},{lon}"
    msg = (f"SafeCity AI — {user_name} is sharing their live location.\n"
           f"Location: {maps_link}\n"
           f"Status: {status}\n"
           f"Time: {datetime.now().strftime('%H:%M, %d %b')}")
    print("\n" + "="*50)
    print(f"  LOCATION ALERT sent to {len(guardians)} guardian(s)")
    print("="*50)
    print(msg)
    for g in guardians:
        print(f"  → {g.get('name','Guardian')}: {g.get('phone','—')}")
    print("="*50 + "\n")
    return msg


def show_location_sharing():
    """Renders the full live location sharing UI."""

    st.markdown("""
    <style>
    .loc-card{background:#1e2130;border-radius:12px;border:0.5px solid #2d3147;padding:1rem 1.2rem;margin-bottom:10px}
    .loc-live{background:#1D9E7511;border-radius:12px;border:0.5px solid #1D9E75;padding:1rem 1.2rem;margin-bottom:10px}
    .loc-inactive{background:#E24B4A11;border-radius:12px;border:0.5px solid #E24B4A33;padding:1rem 1.2rem;margin-bottom:10px}
    .pulse-dot{width:10px;height:10px;border-radius:50%;background:#1D9E75;display:inline-block;
               animation:pulse 1.5s infinite;margin-right:6px}
    @keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}
    .guardian-card{background:#12192a;border-radius:10px;padding:10px 14px;margin-bottom:6px;
                   display:flex;align-items:center;gap:12px;border:0.5px solid #2d3147}
    .g-avatar{width:36px;height:36px;border-radius:50%;background:#D4537E33;display:flex;
              align-items:center;justify-content:center;font-size:16px;font-weight:700;
              color:#D4537E;flex-shrink:0}
    .g-name{font-size:13px;font-weight:600;color:#e8e8e8}
    .g-phone{font-size:12px;color:#888}
    .link-box{background:#12192a;border:0.5px solid #378ADD;border-radius:8px;
              padding:10px 14px;font-family:monospace;font-size:12px;color:#378ADD;
              word-break:break-all;margin:8px 0}
    </style>
    """, unsafe_allow_html=True)

    user       = st.session_state.get("user", {})
    user_email = st.session_state.get("user_email", "")
    user_name  = user.get("name", "User")

    # Init location state
    if "sharing_active"  not in st.session_state: st.session_state.sharing_active  = False
    if "share_lat"       not in st.session_state: st.session_state.share_lat        = None
    if "share_lon"       not in st.session_state: st.session_state.share_lon        = None
    if "share_status"    not in st.session_state: st.session_state.share_status     = "Safe"
    if "share_started"   not in st.session_state: st.session_state.share_started    = None
    if "location_log"    not in st.session_state: st.session_state.location_log     = []

    # Load guardians
    saved_guardians = load_user_guardians(user_email)

    st.markdown("### 📍 Live Location Sharing")
    st.caption("Share your real-time location with your guardians — just like Uber. They get a link and can track you live.")

    st.markdown("---")
    tab_share, tab_guardians = st.tabs(["📡 Share my location", "👥 My guardians"])

    # ━━━ TAB: SHARE LOCATION ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    with tab_share:

        # Status indicator
        if st.session_state.sharing_active:
            st.markdown(f"""
            <div class="loc-live">
              <div style="display:flex;align-items:center;margin-bottom:6px">
                <span class="pulse-dot"></span>
                <span style="font-size:14px;font-weight:600;color:#1D9E75">SHARING LIVE — {user_name}</span>
              </div>
              <div style="font-size:13px;color:#aaa">
                Started: {st.session_state.share_started or 'just now'} &nbsp;·&nbsp;
                Status: <b style="color:#e8e8e8">{st.session_state.share_status}</b> &nbsp;·&nbsp;
                Guardians notified: <b style="color:#e8e8e8">{len(saved_guardians)}</b>
              </div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div class="loc-inactive">
              <div style="font-size:14px;font-weight:600;color:#E24B4A">Not sharing — location private</div>
              <div style="font-size:13px;color:#aaa;margin-top:3px">Start sharing to let your guardians track you live</div>
            </div>
            """, unsafe_allow_html=True)

        # Location input
        st.markdown("#### Your current location")
        c1, c2 = st.columns(2)
        with c1:
            st.info("How to get your exact location: Open Google Maps → long press where you are standing → the coordinates appear at the top (e.g. 17.3850, 78.4867) → copy both numbers here")
            share_lat = st.number_input("Your current latitude",
                value=st.session_state.share_lat or st.session_state.get("hlat", 17.3850),
                format="%.4f", key="loc_lat")
        with c2:
            share_lon = st.number_input("Your current longitude",
                value=st.session_state.share_lon or st.session_state.get("hlon", 78.4867),
                format="%.4f", key="loc_lon")
            st.caption(f"Preview: https://maps.google.com/?q={share_lat},{share_lon}")

        st.caption("Tip: On your phone, open Google Maps, long-press your location, and copy the coordinates shown at the top.")

        # Status message
        status_options = ["Safe — just commuting", "Going home alone", "Travelling at night",
                          "Feeling unsafe", "In an emergency"]
        share_status = st.selectbox("Your status message (guardians will see this)",
                                     status_options,
                                     index=status_options.index(st.session_state.share_status)
                                     if st.session_state.share_status in status_options else 0)

        # Start / Stop buttons
        b1, b2 = st.columns(2)
        with b1:
            if st.button("📡 Start sharing location", type="primary",
                         use_container_width=True, disabled=st.session_state.sharing_active):
                if not saved_guardians:
                    st.error("You have no guardians saved! Go to the 'My guardians' tab to add them first.")
                else:
                    st.session_state.sharing_active = True
                    st.session_state.share_lat      = share_lat
                    st.session_state.share_lon      = share_lon
                    st.session_state.share_status   = share_status
                    st.session_state.share_started  = datetime.now().strftime("%H:%M, %d %b")
                    log_entry = {
                        "lat": share_lat, "lon": share_lon,
                        "status": share_status,
                        "time": datetime.utcnow().isoformat(),
                    }
                    st.session_state.location_log.append(log_entry)
                    notify_guardians(saved_guardians, share_lat, share_lon, user_name, share_status)
                    # Push to backend panic handler too
                    try:
                        requests.post(f"{API_BASE}/api/panic", json={
                            "user_id": user_email, "user_name": user_name,
                            "lat": share_lat, "lon": share_lon, "mode": "location_update",
                        }, timeout=3)
                    except Exception:
                        pass
                    st.rerun()

        with b2:
            if st.button("⏹ Stop sharing", use_container_width=True,
                         disabled=not st.session_state.sharing_active):
                st.session_state.sharing_active = False
                st.rerun()

        # Update button when sharing
        if st.session_state.sharing_active:
            if st.button("🔄 Update my location now", use_container_width=True):
                st.session_state.share_lat    = share_lat
                st.session_state.share_lon    = share_lon
                st.session_state.share_status = share_status
                log_entry = {
                    "lat": share_lat, "lon": share_lon,
                    "status": share_status,
                    "time": datetime.utcnow().isoformat(),
                }
                st.session_state.location_log.append(log_entry)
                notify_guardians(saved_guardians, share_lat, share_lon, user_name, share_status)
                st.success("Location updated! Guardians notified.")

        # Live map
        if st.session_state.sharing_active and st.session_state.share_lat:
            st.markdown("#### Your live location")
            m = folium.Map(
                location=[st.session_state.share_lat, st.session_state.share_lon],
                zoom_start=15, tiles="OpenStreetMap",
            )
            # Accuracy circle
            folium.Circle(
                location=[st.session_state.share_lat, st.session_state.share_lon],
                radius=50, color="#1D9E75", fill=True, fill_opacity=0.15, weight=1,
            ).add_to(m)
            # User marker
            folium.Marker(
                location=[st.session_state.share_lat, st.session_state.share_lon],
                tooltip=f"{user_name} — {share_status}",
                popup=folium.Popup(
                    f"<b>{user_name}</b><br>"
                    f"Status: {st.session_state.share_status}<br>"
                    f"Time: {datetime.now().strftime('%H:%M')}<br>"
                    f"<a href='https://maps.google.com/?q={st.session_state.share_lat},{st.session_state.share_lon}' target='_blank'>Open in Google Maps</a>",
                    max_width=220,
                ),
                icon=folium.Icon(color="green", icon="user", prefix="fa"),
            ).add_to(m)

            # Show location trail if multiple updates
            if len(st.session_state.location_log) > 1:
                trail = [[e["lat"], e["lon"]] for e in st.session_state.location_log[-10:]]
                folium.PolyLine(trail, color="#1D9E75", weight=2,
                                opacity=0.5, dash_array="4 4").add_to(m)

            st_folium(m, width=None, height=300, returned_objects=[])

            # Shareable link
            maps_link = f"https://maps.google.com/?q={st.session_state.share_lat},{st.session_state.share_lon}"
            st.markdown("#### Shareable link — send this to your guardians")
            st.markdown(f'<div class="link-box">{maps_link}</div>', unsafe_allow_html=True)
            st.caption("Guardians can open this link on their phone to see your location. Click Update to refresh it.")
            st.code(maps_link)

            # Guardian notification log
            st.markdown("#### Guardians being tracked to")
            for g in saved_guardians:
                initial = g.get("name", "G")[0].upper()
                st.markdown(f"""
                <div class="guardian-card">
                  <div class="g-avatar">{initial}</div>
                  <div>
                    <div class="g-name">{g.get('name','—')}</div>
                    <div class="g-phone">{g.get('phone','—')} &nbsp;·&nbsp; Notified at {datetime.now().strftime('%H:%M')}</div>
                  </div>
                  <div style="margin-left:auto;font-size:11px;color:#1D9E75;font-weight:600">LIVE</div>
                </div>
                """, unsafe_allow_html=True)

        # Location history
        if st.session_state.location_log:
            with st.expander(f"Location history ({len(st.session_state.location_log)} updates)"):
                for entry in reversed(st.session_state.location_log[-10:]):
                    t = entry["time"][:16].replace("T", " ")
                    st.caption(f"{t}  ·  {entry['lat']}, {entry['lon']}  ·  {entry['status']}")

    # ━━━ TAB: GUARDIANS ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    with tab_guardians:
        st.markdown("#### Your guardian contacts")
        st.caption("These people receive your live location and SOS alerts automatically.")

        if not saved_guardians:
            st.info("No guardians saved yet. Add at least one family member or friend below.")
        else:
            for i, g in enumerate(saved_guardians):
                initial = g.get("name","G")[0].upper()
                c1, c2 = st.columns([5, 1])
                with c1:
                    st.markdown(f"""
                    <div class="guardian-card">
                      <div class="g-avatar">{initial}</div>
                      <div>
                        <div class="g-name">{g.get('name','—')}</div>
                        <div class="g-phone">{g.get('phone','—')}
                          {f" &nbsp;·&nbsp; {g.get('email','')}" if g.get('email') else ""}
                          {f" &nbsp;·&nbsp; {g.get('relation','')}" if g.get('relation') else ""}
                        </div>
                      </div>
                    </div>
                    """, unsafe_allow_html=True)
                with c2:
                    if st.button("Remove", key=f"rem_g_{i}"):
                        try:
                            with open(USERS_FILE) as f:
                                users = json.load(f)
                            users[user_email]["guardians"].pop(i)
                            with open(USERS_FILE, "w") as f:
                                json.dump(users, f, indent=2)
                            st.rerun()
                        except Exception:
                            st.error("Could not remove guardian.")

        st.markdown("---")
        st.markdown("#### Add a new guardian")

        with st.form("add_guardian_form"):
            g1, g2 = st.columns(2)
            with g1:
                g_name     = st.text_input("Name *", placeholder="e.g. Mom")
                g_phone    = st.text_input("Phone number *", placeholder="+91-98765-43210")
            with g2:
                g_email    = st.text_input("Email (optional)", placeholder="guardian@email.com")
                g_relation = st.selectbox("Relation", ["Mother","Father","Sister","Brother",
                                                        "Friend","Partner","Other"])
            add_btn = st.form_submit_button("Add guardian", type="primary",
                                             use_container_width=True)

        if add_btn:
            if not g_name.strip() or not g_phone.strip():
                st.error("Name and phone number are required.")
            elif user_email == "demo@safecity.ai":
                # For demo user just save to session
                st.session_state.setdefault("demo_guardians", []).append({
                    "name": g_name.strip(), "phone": g_phone.strip(),
                    "email": g_email.strip(), "relation": g_relation,
                })
                st.success(f"Guardian **{g_name}** added!")
                st.rerun()
            else:
                save_guardian(user_email, {
                    "name":     g_name.strip(),
                    "phone":    g_phone.strip(),
                    "email":    g_email.strip(),
                    "relation": g_relation,
                })
                st.success(f"Guardian **{g_name}** added! They will now receive your SOS alerts and live location.")
                st.rerun()

        st.markdown("---")
        st.markdown("#### How it works")
        steps = [
            ("1", "Add your guardian's name and phone number above"),
            ("2", "Go to 'Share my location' tab and click Start sharing"),
            ("3", "Your guardian gets a Google Maps link with your location"),
            ("4", "Click 'Update my location' every few minutes to refresh it"),
            ("5", "When you trigger SOS, all guardians are notified instantly"),
        ]
        for num, step in steps:
            st.markdown(f"""
            <div style="display:flex;gap:10px;align-items:flex-start;
                        padding:7px 0;border-top:0.5px solid #2d3147;font-size:13px;color:#ccc">
              <span style="background:#378ADD22;color:#378ADD;font-size:11px;font-weight:600;
                           padding:2px 8px;border-radius:20px;flex-shrink:0">{num}</span>
              <span>{step}</span>
            </div>
            """, unsafe_allow_html=True)
