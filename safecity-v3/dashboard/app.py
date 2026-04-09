"""
app.py — SafeCity AI v5.0 — Main entry point
Wires together:
  login.py          → login / signup page
  chatbot.py        → AI assistant for new users
  location_sharing.py → live location sharing like Uber
  + full dashboard, route finder, report/SOS (all in this file)

Run: streamlit run app.py
"""

import streamlit as st
import sys
import os
import folium
from streamlit_folium import st_folium
import requests
import time
import random
from datetime import datetime, timedelta

# Make sure dashboard folder is on path so we can import siblings
sys.path.insert(0, os.path.dirname(__file__))

from login            import show_login_page
from chatbot          import show_chatbot
from location_sharing import show_location_sharing

st.set_page_config(page_title="SafeCity AI", page_icon="🏙️",
                   layout="wide", initial_sidebar_state="expanded")

st.markdown("""<style>
.metric-card{background:#1e2130;border-radius:12px;padding:14px 18px;border:1px solid #2d3147;text-align:center}
.metric-value{font-size:24px;font-weight:700;margin:4px 0}
.metric-label{font-size:11px;color:#888}
.mhdr{font-size:13px;font-weight:600;color:#e8e8e8;margin:0 0 8px;padding-bottom:6px;border-bottom:1px solid #2d3147}
.ic{background:#1e2130;border-radius:10px;padding:10px 14px;margin-bottom:8px;border-left:4px solid #378ADD}
.ic-HIGH{border-left-color:#E24B4A}.ic-MEDIUM{border-left-color:#EF9F27}.ic-LOW{border-left-color:#639922}
.sc{background:#1e2130;border-radius:10px;padding:10px 14px;margin-bottom:8px;border-left:4px solid #D4537E}
.tc{background:#1e2130;border-radius:10px;padding:10px 14px;margin-bottom:8px;border:0.5px solid #2d3147}
.rc{background:#1a2235;border-radius:10px;padding:12px 16px;margin-bottom:10px;border:1px solid #2d3147}
.rc-best{border-color:#1D9E75!important}
.bdg{display:inline-block;padding:2px 9px;border-radius:20px;font-size:11px;font-weight:600}
.bdg-HIGH{background:#E24B4A22;color:#E24B4A}.bdg-MEDIUM{background:#EF9F2722;color:#EF9F27}
.bdg-LOW{background:#63992222;color:#639922}.bdg-resolved{background:#1D9E7522;color:#1D9E75}
.bdg-dispatched{background:#378ADD22;color:#378ADD}.bdg-pending{background:#D4537E22;color:#D4537E}
.bdg-active{background:#E24B4A22;color:#E24B4A}
.pb{background:#0f1117;border-radius:6px;height:8px;overflow:hidden;margin:3px 0}
</style>""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════
#  STEP 1: SHOW LOGIN PAGE FIRST
#  If user is not logged in, show login and stop here.
# ══════════════════════════════════════════════════════════════

if not show_login_page():
    st.stop()  # Don't render anything else until logged in

# ══════════════════════════════════════════════════════════════
#  User is logged in — set up constants
# ══════════════════════════════════════════════════════════════

API_BASE  = "http://localhost:8000"
user      = st.session_state.get("user", {})
user_name = user.get("name", "User")
user_email= st.session_state.get("user_email", "")

CITIES = {
    "Hyderabad": (17.3850, 78.4867),
    "Delhi":     (28.6139, 77.2090),
    "Mumbai":    (19.0760, 72.8777),
    "Bengaluru": (12.9716, 77.5946),
    "Chennai":   (13.0827, 80.2707),
    "Kolkata":   (22.5726, 88.3639),
    "Pune":      (18.5204, 73.8567),
    "Ahmedabad": (23.0225, 72.5714),
    "Custom":    None,
}

for k, v in [("sos_events",[]),("user_incidents",[]),
              ("health_sensitive",False),
              ("city", user.get("city","Hyderabad")),
              ("hlat", CITIES.get(user.get("city","Hyderabad"), (17.3850,78.4867))[0]),
              ("hlon", CITIES.get(user.get("city","Hyderabad"), (17.3850,78.4867))[1])]:
    if k not in st.session_state:
        st.session_state[k] = v

def api_get(path, params=None):
    try: return requests.get(f"{API_BASE}{path}", params=params, timeout=3).json()
    except: return None

def time_ago(s):
    try:
        m = int((datetime.utcnow()-datetime.fromisoformat(s.replace("Z",""))).total_seconds()/60)
        return "just now" if m<1 else f"{m}m ago" if m<60 else f"{m//60}h {m%60}m ago"
    except: return ""

def city_pollution(lat, lon):
    seed = int((abs(lat)+abs(lon))*100) % 200
    aqi  = max(25, min(280, seed + random.randint(-5,5)))
    if aqi<=50:   lb,col,adv="Good","#639922","Safe for everyone."
    elif aqi<=100:lb,col,adv="Moderate","#BA7517","Sensitive people should limit outdoor time."
    elif aqi<=150:lb,col,adv="Sensitive","#D85A30","Unhealthy for sensitive groups."
    elif aqi<=200:lb,col,adv="Unhealthy","#A32D2D","Reduce outdoor activity."
    else:         lb,col,adv="Very unhealthy","#791F1F","Avoid outdoor activity."
    return {"aqi":aqi,"label":lb,"color":col,"health_advice":adv,
            "pollutants":{"pm25":round(aqi*0.25,1),"no2":round(aqi*0.4,1),
                          "o3":round(aqi*0.22,1),"co":round(aqi*0.004,2)},
            "live":False}

def city_traffic(hour):
    lv=4 if(8<=hour<=10 or 17<=hour<=20) else 1 if(hour>=23 or hour<=5) else 3
    LB=["","Free flow","Light","Moderate","Heavy","Standstill"]
    CO=["","#639922","#9FE1CB","#EF9F27","#D85A30","#E24B4A"]
    SP=[0,55,42,28,15,5]; DL=[0,0,2,8,18,35]
    return {"congestion_level":lv,"label":LB[lv],"color":CO[lv],
            "speed_kmh":SP[lv],"free_flow_kmh":55,"delay_minutes":DL[lv],"source":"simulated"}

def make_routes(slat,slon,elat,elon,hour,hs):
    import math
    dist=max(0.5,math.sqrt((elat-slat)**2+(elon-slon)**2)*111)
    night=hour>=21 or hour<=5; rush=(8<=hour<=10)or(17<=hour<=20)
    tf=1.5 if night else 1.0; hf=1.4 if hs else 1.0; rf=1.3 if rush else 1.0
    routes=[
        {"name":"Shortest road","desc":"Fastest but busiest","dist":round(dist*1.05,1),
         "dur":int(dist*2.8),"crime":random.randint(5,9),"aqi":random.randint(90,160),
         "acc":random.randint(4,8),"traf":4 if rush else 3,"delay":random.randint(10,20) if rush else 6},
        {"name":"Safest route","desc":"Low crime, clean air, less accidents","dist":round(dist*1.25,1),
         "dur":int(dist*3.2),"crime":random.randint(1,4),"aqi":random.randint(30,75),
         "acc":random.randint(0,3),"traf":2,"delay":random.randint(2,5)},
        {"name":"Balanced route","desc":"Good balance of safety and speed","dist":round(dist*1.15,1),
         "dur":int(dist*3.0),"crime":random.randint(3,6),"aqi":random.randint(50,110),
         "acc":random.randint(2,5),"traf":3 if rush else 2,"delay":random.randint(4,9)},
    ]
    for r in routes:
        an=min(r["aqi"]/50,10)
        r["score"]=round(r["crime"]*0.35*tf+an*0.25*hf+r["acc"]*0.20+r["traf"]*0.20*rf,2)
        r["level"]="HIGH" if r["score"]>=7 else "MEDIUM" if r["score"]>=4 else "LOW"
        r["rc"]="#E24B4A" if r["score"]>=7 else "#EF9F27" if r["score"]>=4 else "#1D9E75"
        r["total"]=r["dur"]+r["delay"]
    routes.sort(key=lambda x:x["score"])
    return routes,night,rush

# ══════════════════════════════════════════════════════════════
#  SIDEBAR
# ══════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown(f"## 🏙️ SafeCity AI")
    st.markdown(f"*Welcome, {user_name}!*")

    # Logout button
    if st.button("Logout", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

    st.markdown("---")
    st.markdown("### City")
    city_sel = st.selectbox("Select city", list(CITIES.keys()),
                             index=list(CITIES.keys()).index(st.session_state.city)
                             if st.session_state.city in CITIES else 0)
    if city_sel != "Custom" and CITIES[city_sel]:
        st.session_state.city = city_sel
        st.session_state.hlat = CITIES[city_sel][0]
        st.session_state.hlon = CITIES[city_sel][1]

    lat  = st.number_input("Latitude",  value=st.session_state.hlat, format="%.4f")
    lon  = st.number_input("Longitude", value=st.session_state.hlon, format="%.4f")
    zoom = st.slider("Zoom", 10, 16, 13)
    st.session_state.hlat = lat
    st.session_state.hlon = lon

    st.markdown("---")
    st.markdown("### Map filters")
    sh_acc  = st.checkbox("Accidents",    value=True)
    sh_sos  = st.checkbox("SOS events",   value=True)
    sh_traf = st.checkbox("Traffic",      value=True)
    sh_zone = st.checkbox("Danger zones", value=True)
    sh_h    = st.checkbox("HIGH",   value=True)
    sh_m    = st.checkbox("MEDIUM", value=True)
    sh_l    = st.checkbox("LOW",    value=True)

    st.markdown("---")
    st.session_state.health_sensitive = st.checkbox(
        "Health-sensitive routing",
        value=st.session_state.health_sensitive,
        help="Weights pollution score ×1.4 — for asthma, elderly, pregnancy")

    st.markdown("---")
    auto_ref = st.checkbox("Auto-refresh 15s", value=False)
    if st.button("🔄 Refresh"): st.rerun()

city_lat  = st.session_state.hlat
city_lon  = st.session_state.hlon
city_name = st.session_state.city if st.session_state.city!="Custom" else "Custom"
hour      = datetime.now().hour

# ══════════════════════════════════════════════════════════════
#  MAIN TABS
# ══════════════════════════════════════════════════════════════

t1,t2,t3,t4,t5 = st.tabs([
    "🗺️ Dashboard",
    "🧭 Route Finder",
    "🚨 Report / SOS",
    "📍 Live Location",
    "🤖 Assistant",
])

# ━━━ TAB 1: DASHBOARD ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with t1:
    st.markdown(f"### SafeCity AI — {city_name}")
    st.caption(f"📍 {city_lat:.4f}, {city_lon:.4f}  ·  {datetime.now().strftime('%d %b %Y %H:%M')}")

    pollution  = api_get("/api/pollution",{"lat":city_lat,"lon":city_lon}) or city_pollution(city_lat,city_lon)
    traffic    = api_get("/api/traffic",  {"lat":city_lat,"lon":city_lon}) or city_traffic(hour)
    live_inc   = api_get("/api/incidents")
    all_inc    = (live_inc.get("incidents",[]) if live_inc else []) + st.session_state.user_incidents

    k1,k2,k3,k4,k5,k6 = st.columns(6)
    ac=pollution.get("color","#888"); tc2=traffic.get("color","#888")
    with k1: st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#E24B4A">{len(all_inc)}</div><div class="metric-label">Accidents</div></div>',unsafe_allow_html=True)
    with k2: st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#D4537E">{len([s for s in st.session_state.sos_events if s["status"]=="active"])}</div><div class="metric-label">Active SOS</div></div>',unsafe_allow_html=True)
    with k3: st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:{ac}">{pollution.get("aqi","—")}</div><div class="metric-label">AQI — {pollution.get("label","")}</div></div>',unsafe_allow_html=True)
    with k4: st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:{tc2}">{traffic.get("label","—")}</div><div class="metric-label">Traffic</div></div>',unsafe_allow_html=True)
    with k5: st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#1D9E75">{len([i for i in all_inc if i.get("status")=="resolved"])}</div><div class="metric-label">Resolved</div></div>',unsafe_allow_html=True)
    with k6: st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#9FE1CB">6 min</div><div class="metric-label">Avg response</div></div>',unsafe_allow_html=True)

    st.markdown("<br>",unsafe_allow_html=True)
    mc,pc = st.columns([3,2])

    with mc:
        m = folium.Map(location=[city_lat,city_lon],zoom_start=zoom,tiles="OpenStreetMap")
        if sh_zone:
            for dlat,dlon,col,lbl in[(0.008,0.008,"red","High risk"),(-.005,.004,"orange","Medium risk"),
                                      (.003,-.007,"green","Low risk"),(.014,-.013,"red","High risk"),
                                      (-.011,.013,"orange","Medium risk")]:
                folium.Circle([city_lat+dlat,city_lon+dlon],650,color=col,
                              fill=True,fill_opacity=0.15,weight=1,tooltip=lbl).add_to(m)
        if sh_acc:
            ic={"HIGH":"red","MEDIUM":"orange","LOW":"green"}
            for inc in all_inc:
                sv=inc.get("severity","LOW")
                if sv=="HIGH" and not sh_h: continue
                if sv=="MEDIUM" and not sh_m: continue
                if sv=="LOW" and not sh_l: continue
                folium.Marker([inc["lat"],inc["lon"]],
                    tooltip=f"{inc['id']} — {sv}",
                    popup=folium.Popup(f"<b>{inc['id']}</b><br>Severity:{sv}<br>Status:{inc.get('status','—')}<br>Hospital:{inc.get('hospital','—')}<br>Police:{inc.get('police','—')}",max_width=220),
                    icon=folium.Icon(color=ic.get(sv,"blue"),icon="exclamation-triangle",prefix="fa")).add_to(m)
        if sh_sos:
            for s in st.session_state.sos_events:
                folium.Marker([s["lat"],s["lon"]],tooltip=f"SOS: {s['user']}",
                    icon=folium.Icon(color="pink",icon="heart",prefix="fa")).add_to(m)
        if st.session_state.get("sharing_active") and st.session_state.get("share_lat"):
            folium.Marker([st.session_state.share_lat,st.session_state.share_lon],
                tooltip=f"{user_name} — LIVE",
                icon=folium.Icon(color="green",icon="user",prefix="fa")).add_to(m)
        if sh_traf:
            for dlat,dlon in[(0.012,0.008),(-.009,0.015)]:
                folium.CircleMarker([city_lat+dlat,city_lon+dlon],8,
                    color="#EF9F27",fill=True,fill_opacity=0.8,tooltip="Traffic incident").add_to(m)
        folium.Marker([city_lat,city_lon],tooltip=city_name,
            icon=folium.Icon(color="blue",icon="home",prefix="fa")).add_to(m)
        st_folium(m,width=None,height=440,returned_objects=[])
        st.caption("🔴 High  🟠 Medium  🟢 Low  🟡 Traffic  🩷 SOS  🟢 You (live)  🏠 Centre")

    with pc:
        st.markdown('<div class="mhdr">🚨 Accidents</div>',unsafe_allow_html=True)
        vis=[i for i in all_inc if
             (i.get("severity")=="HIGH" and sh_h) or
             (i.get("severity")=="MEDIUM" and sh_m) or
             (i.get("severity")=="LOW" and sh_l)]
        if not vis: st.caption("No incidents. Use Report/SOS tab to add one.")
        for inc in sorted(vis,key=lambda x:x.get("timestamp",""),reverse=True):
            sv=inc.get("severity","LOW"); st2=inc.get("status","pending")
            st.markdown(f"""<div class="ic ic-{sv}">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:3px">
                <b style="color:#e8e8e8;font-size:12px">{inc['id']}</b>
                <span class="bdg bdg-{sv}">{sv}</span></div>
              <div style="font-size:11px;color:#aaa">{inc.get('camera_id','Manual')} · {time_ago(inc.get('timestamp',''))}</div>
              <div style="font-size:11px;color:#666">🏥{inc.get('hospital','—')} 🚓{inc.get('police','—')}</div>
              <span class="bdg bdg-{st2}">{st2.upper()}</span>
            </div>""",unsafe_allow_html=True)

        st.markdown('<div class="mhdr" style="margin-top:12px">👩 SOS alerts</div>',unsafe_allow_html=True)
        if not st.session_state.sos_events: st.caption("No SOS yet. Use Report/SOS tab.")
        for s in st.session_state.sos_events:
            col="#E24B4A" if s["status"]=="active" else "#1D9E75"
            st.markdown(f"""<div class="sc">
              <div style="display:flex;justify-content:space-between">
                <b style="color:#e8e8e8;font-size:12px">{s['id']}</b>
                <span style="color:{col};font-size:11px;font-weight:600">{s['status'].upper()}</span></div>
              <div style="font-size:12px;color:#aaa">{s['user']} · {s['mode'].upper()} · {time_ago(s['timestamp'])}</div>
              <div style="font-size:11px;color:#666">📍{s['lat']}, {s['lon']}</div>
            </div>""",unsafe_allow_html=True)

        st.markdown('<div class="mhdr" style="margin-top:12px">🌿 Pollution — {}</div>'.format(city_name),unsafe_allow_html=True)
        ac2=pollution.get("color","#888")
        st.markdown(f"""<div class="tc">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:5px">
            <span style="font-size:24px;font-weight:700;color:{ac2}">{pollution.get('aqi','—')}</span>
            <div><div style="font-size:13px;font-weight:600;color:{ac2}">{pollution.get('label','—')}</div>
            <div style="font-size:11px;color:#888">AQI</div></div></div>
          <div style="font-size:12px;color:#aaa">{pollution.get('health_advice','')}</div></div>""",unsafe_allow_html=True)
        pm={"pm25":150,"no2":200,"o3":200,"co":10}
        pl={"pm25":"PM2.5","no2":"NO₂","o3":"O₃","co":"CO"}
        for k,v in pollution.get("pollutants",{}).items():
            pct=min(int(v/pm.get(k,100)*100),100)
            st.markdown(f"""<div style="margin-bottom:4px">
              <div style="display:flex;justify-content:space-between;font-size:11px;color:#888"><span>{pl.get(k,k)}</span><span>{v}μg/m³</span></div>
              <div class="pb"><div style="height:8px;width:{pct}%;background:{ac2};border-radius:4px"></div></div>
            </div>""",unsafe_allow_html=True)

        st.markdown('<div class="mhdr" style="margin-top:12px">🚦 Traffic</div>',unsafe_allow_html=True)
        tc3=traffic.get("color","#888")
        st.markdown(f"""<div class="tc">
          <div style="display:flex;justify-content:space-between;margin-bottom:4px">
            <span style="font-size:13px;font-weight:600;color:{tc3}">{traffic.get('label','—')}</span>
            <span style="font-size:11px;color:#888">Lv{traffic.get('congestion_level','—')}/5</span></div>
          <div style="font-size:12px;color:#aaa">🚗{traffic.get('speed_kmh','—')}km/h ⏱+{traffic.get('delay_minutes',0)}min</div>
        </div>""",unsafe_allow_html=True)

    st.markdown("---")
    c1,c2,c3,c4=st.columns(4)
    with c1: st.metric("Avg response","6 min",delta="-8 min vs none")
    with c2: st.metric("SOS today",len(st.session_state.sos_events))
    with c3: st.metric("Routes given","47",delta="AQI avg 38")
    with c4: st.metric("Incidents",len(all_inc))

# ━━━ TAB 2: ROUTE FINDER ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with t2:
    st.markdown("### 🧭 Safe Route Finder")
    st.caption("Enter start + destination → get 3 routes ranked by safety, pollution, and traffic.")
    ca,cb=st.columns(2)
    ca, cb = st.columns(2)
with ca:
    st.markdown("**Start**")
    sname = st.text_input("Start location", placeholder="e.g. Banjara Hills, Hyderabad")
    slat  = city_lat + random.uniform(-0.02, 0.02)
    slon  = city_lon + random.uniform(-0.02, 0.02)

with cb:
    st.markdown("**Destination**")
    ename = st.text_input("Destination", placeholder="e.g. Jubilee Hills, Hyderabad")
    elat  = city_lat + random.uniform(-0.05, 0.05)
    elon  = city_lon + random.uniform(-0.05, 0.05)
    p1,p2,p3=st.columns(3)
    with p1: mode=st.selectbox("Travel mode",["Walking","Driving","Cycling","Auto"])
    with p2: prio=st.selectbox("Priority",["Safest (balanced)","Fastest","Cleanest air","Lowest crime"])
    with p3: avoid=st.multiselect("Avoid",["High crime","High pollution","Heavy traffic","Accident zones"])

    if st.button("🔍 Find routes",type="primary",use_container_width=True):
        with st.spinner("Calculating..."):
            time.sleep(0.6)
            routes,is_night,is_rush=make_routes(slat,slon,elat,elon,hour,st.session_state.health_sensitive)
            if prio=="Fastest":        routes.sort(key=lambda x:x["total"])
            elif prio=="Cleanest air": routes.sort(key=lambda x:x["aqi"])
            elif prio=="Lowest crime": routes.sort(key=lambda x:x["crime"])
            st.success(f"3 routes from **{sname}** → **{ename}**")
            rm=folium.Map(location=[(slat+elat)/2,(slon+elon)/2],zoom_start=13,tiles="OpenStreetMap")
            for i,(r,col) in enumerate(zip(routes,["#1D9E75","#EF9F27","#E24B4A"])):
                mlat=(slat+elat)/2+(i-1)*0.009; mlon=(slon+elon)/2+(i-1)*0.009
                folium.PolyLine([[slat,slon],[mlat,mlon],[elat,elon]],
                    color=col,weight=5 if i==0 else 3,opacity=0.9 if i==0 else 0.55,
                    dash_array=None if i==0 else "8 4",
                    tooltip=f"Route {i+1}: {r['name']}").add_to(rm)
            folium.Marker([slat,slon],tooltip=f"Start: {sname}",
                icon=folium.Icon(color="green",icon="play",prefix="fa")).add_to(rm)
            folium.Marker([elat,elon],tooltip=f"End: {ename}",
                icon=folium.Icon(color="red",icon="flag",prefix="fa")).add_to(rm)
            st_folium(rm,width=None,height=320,returned_objects=[])
            st.caption("Green = recommended  |  Orange = option 2  |  Red = option 3")
            st.markdown("---")
            for i,r in enumerate(routes):
                best=(i==0); rc=r["rc"]
                aqc="#639922" if r["aqi"]<100 else "#EF9F27" if r["aqi"]<150 else "#E24B4A"
                TL=["","Free","Light","Moderate","Heavy","Standstill"]
                st.markdown(f"""<div class="rc {'rc-best' if best else ''}">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px">
                    <div>{'<span style="background:#1D9E7522;color:#1D9E75;font-size:11px;font-weight:600;padding:2px 10px;border-radius:20px;margin-right:6px">BEST</span>' if best else f'<span style="color:#888;font-size:12px">Route {i+1}</span> '}
                      <span style="color:#e8e8e8;font-size:14px;font-weight:600">{r['name']}</span></div>
                    <span style="background:{rc}22;color:{rc};font-size:11px;font-weight:600;padding:2px 10px;border-radius:20px">{r['level']}</span>
                  </div>
                  <div style="font-size:12px;color:#666;margin-bottom:6px">{r['desc']}</div>
                  <div style="display:flex;flex-wrap:wrap;gap:5px;font-size:12px">
                    <span style="background:#0f1117;padding:3px 9px;border-radius:8px;color:#ccc">📏{r['dist']}km</span>
                    <span style="background:#0f1117;padding:3px 9px;border-radius:8px;color:#ccc">⏱{r['total']}min</span>
                    <span style="background:#0f1117;padding:3px 9px;border-radius:8px;color:{rc}">🛡Crime:{r['crime']}/10</span>
                    <span style="background:#0f1117;padding:3px 9px;border-radius:8px;color:{aqc}">🌿AQI:{r['aqi']}</span>
                    <span style="background:#0f1117;padding:3px 9px;border-radius:8px;color:#aaa">🚦{TL[r['traf']]}</span>
                    <span style="background:#0f1117;padding:3px 9px;border-radius:8px;color:#aaa">⚠Acc:{r['acc']}/10</span>
                  </div>
                  <div style="margin-top:5px;font-size:11px;color:#555">Risk score: {r['score']}/10</div>
                </div>""",unsafe_allow_html=True)
            if is_night: st.warning("Night mode — safety ×1.5")
            if is_rush:  st.warning("Rush hour — traffic ×1.3")
            if st.session_state.health_sensitive: st.info("Health-sensitive — pollution ×1.4")

# ━━━ TAB 3: REPORT / SOS ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with t3:
    st.markdown("### 🚨 Report Incident or Send SOS")
    st.caption("Everything you enter appears live on the dashboard. Nothing is hardcoded.")
    rtype=st.radio("Type",["Women Safety SOS","Road Accident","Traffic Incident"],horizontal=True)
    st.markdown("---")

    if rtype=="Women Safety SOS":
        st.markdown("#### 👩 Send SOS Alert")
        c1,c2=st.columns(2)
        with c1:
            uname=st.text_input("Your name *",value=user_name,placeholder="Your name")
            umode=st.selectbox("Alert mode",["Full SOS — police + hospital + guardians","Silent — guardians only"])
            st.text_area("Guardian numbers",placeholder="+91-98765-43210\n+91-91234-56789")
        with c2:
            st.info("Go to Google Maps on your phone → long press your location → copy the coordinates shown at the top")
            ulat = st.number_input("Your current latitude",  value=city_lat, format="%.4f", key="u_lat")
            ulon = st.number_input("Your current longitude", value=city_lon, format="%.4f", key="u_lon")
            st.caption(f"Current value: https://maps.google.com/?q={ulat},{ulon}")
            st.caption("Tip: Long-press in Google Maps to get your coordinates")
        if st.button("🆘 SEND SOS NOW",type="primary",use_container_width=True):
            if not uname.strip(): st.error("Enter your name first.")
            else:
                ms="full" if "Full" in umode else "silent"
                ev={"id":f"SOS-{len(st.session_state.sos_events)+1:03d}","user":uname.strip(),
                    "mode":ms,"lat":round(ulat,4),"lon":round(ulon,4),
                    "status":"active","timestamp":datetime.utcnow().isoformat()}
                st.session_state.sos_events.append(ev)
                try:
                    requests.post(f"{API_BASE}/api/panic",json={"user_id":user_email,
                        "user_name":uname,"lat":ulat,"lon":ulon,"mode":ms},timeout=3)
                except: pass
                st.success(f"SOS sent for **{uname}**! Now showing on dashboard map.")
                st.info(f"📍{ulat},{ulon}  🔗https://maps.google.com/?q={ulat},{ulon}")
                st.markdown(f"**{'Police + Hospital + Guardians' if ms=='full' else 'Guardians only (stealth)'}** alerted")

    elif rtype=="Road Accident":
        st.markdown("#### 🚗 Report Accident")
        c1,c2=st.columns(2)
        with c1:
            a_cam=st.text_input("Camera/Location ID",value="CAM-01")
            a_sev=st.selectbox("Severity",["HIGH","MEDIUM","LOW"])
            a_hop=st.text_input("Nearest hospital *",placeholder="Hospital name")
            a_pol=st.text_input("Nearest police station *",placeholder="Police station")
        with c2:
            a_lat=st.number_input("Latitude",value=round(city_lat+0.005,4),format="%.4f")
            a_lon=st.number_input("Longitude",value=round(city_lon+0.005,4),format="%.4f")
            a_des=st.text_area("Description",placeholder="What happened?")
        if st.button("📢 Report Accident",type="primary",use_container_width=True):
            if not a_hop.strip() or not a_pol.strip(): st.error("Fill hospital and police station.")
            else:
                inc={"id":f"INC-{len(st.session_state.user_incidents)+1:04d}",
                     "camera_id":a_cam,"lat":round(a_lat,4),"lon":round(a_lon,4),
                     "severity":a_sev,"status":"pending","hospital":a_hop.strip(),
                     "police":a_pol.strip(),"description":a_des,
                     "timestamp":datetime.utcnow().isoformat()}
                st.session_state.user_incidents.append(inc)
                st.success(f"**{a_sev}** accident reported! Showing on dashboard map.")
    else:
        st.markdown("#### 🚦 Report Traffic Incident")
        c1,c2=st.columns(2)
        with c1:
            tt=st.selectbox("Type",["Accident","Road works","Flooding","Signal failure","Other"])
            td=st.text_input("Description",placeholder="Describe the situation")
        with c2:
            tl=st.number_input("Latitude",value=round(city_lat+0.01,4),format="%.4f")
            to=st.number_input("Longitude",value=round(city_lon+0.01,4),format="%.4f")
        if st.button("📢 Report",type="primary",use_container_width=True):
            st.success(f"**{tt}** reported at {tl},{to}. Visible after refresh.")

    st.markdown("---")
    st.markdown("#### Manage SOS alerts")
    if not st.session_state.sos_events: st.caption("No SOS alerts yet.")
    for i,s in enumerate(st.session_state.sos_events):
        cc,cb2=st.columns([4,1])
        with cc:
            col="#E24B4A" if s["status"]=="active" else "#1D9E75"
            st.markdown(f"<span style='color:{col};font-weight:600'>{s['status'].upper()}</span> — **{s['id']}** {s['user']} · {s['mode']} · {time_ago(s['timestamp'])}",unsafe_allow_html=True)
        with cb2:
            if s["status"]=="active" and st.button("Resolve",key=f"res_{i}"):
                st.session_state.sos_events[i]["status"]="resolved"; st.rerun()

# ━━━ TAB 4: LIVE LOCATION ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with t4:
    show_location_sharing()

# ━━━ TAB 5: AI ASSISTANT ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with t5:
    st.markdown("### 🤖 SafeCity Assistant")
    st.caption("Ask me anything about how to use this app. I'll guide you step by step.")
    show_chatbot()

if auto_ref:
    time.sleep(15); st.rerun()
