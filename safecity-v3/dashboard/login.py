"""
login.py — SafeCity AI Login & Registration
Handles user login, signup, and session.
Users stored in data/users.json (local, no real DB needed for demo)
"""

import streamlit as st
import json
import os
import hashlib
from datetime import datetime

USERS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "users.json")


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def load_users() -> dict:
    if not os.path.exists(USERS_FILE):
        return {}
    try:
        with open(USERS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_users(users: dict):
    os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)


def register_user(name: str, email: str, phone: str,
                  password: str, city: str) -> tuple[bool, str]:
    users = load_users()
    if email in users:
        return False, "An account with this email already exists. Please log in."
    users[email] = {
        "name":       name,
        "email":      email,
        "phone":      phone,
        "password":   hash_password(password),
        "city":       city,
        "created_at": datetime.utcnow().isoformat(),
        "guardians":  [],
    }
    save_users(users)
    return True, "Account created successfully!"


def login_user(email: str, password: str) -> tuple[bool, str, dict]:
    users = load_users()
    if email not in users:
        return False, "No account found with this email.", {}
    if users[email]["password"] != hash_password(password):
        return False, "Incorrect password. Please try again.", {}
    return True, "Login successful!", users[email]


def add_guardian(email: str, guardian: dict):
    users = load_users()
    if email in users:
        users[email]["guardians"] = users[email].get("guardians", [])
        users[email]["guardians"].append(guardian)
        save_users(users)


def show_login_page():
    """
    Renders the full login/signup page.
    Returns True if user is logged in (so main app can proceed).
    """
    # Already logged in
    if st.session_state.get("logged_in"):
        return True

    # Page setup
    st.markdown("""
    <style>
    .login-wrap{max-width:480px;margin:0 auto;padding:2rem 0}
    .brand{text-align:center;margin-bottom:2rem}
    .brand-title{font-size:32px;font-weight:700;color:#e8e8e8;margin:0}
    .brand-sub{font-size:14px;color:#888;margin:4px 0 0}
    .tab-row{display:flex;gap:0;margin-bottom:1.5rem;border-radius:10px;overflow:hidden;border:0.5px solid #2d3147}
    .tab-btn{flex:1;padding:10px;text-align:center;cursor:pointer;font-size:14px;font-weight:500}
    .tab-active{background:#378ADD;color:#fff}
    .tab-inactive{background:#1e2130;color:#888}
    .divider{display:flex;align-items:center;gap:10px;margin:1rem 0;color:#555;font-size:12px}
    .divider hr{flex:1;border:none;border-top:0.5px solid #2d3147}
    .feature-row{display:flex;gap:10px;margin-top:1.5rem;flex-wrap:wrap}
    .feature-chip{background:#1e2130;border:0.5px solid #2d3147;border-radius:20px;
                  padding:5px 12px;font-size:12px;color:#888;white-space:nowrap}
    </style>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="login-wrap">
      <div class="brand">
        <div class="brand-title">🏙️ SafeCity AI</div>
        <div class="brand-sub">Smart city safety — accident detection · women safety · pollution · traffic</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    col_left, col_center, col_right = st.columns([1, 2, 1])

    with col_center:
        mode = st.radio("", ["Login", "Create account"], horizontal=True,
                        label_visibility="collapsed")

        st.markdown("<br>", unsafe_allow_html=True)

        if mode == "Login":
            with st.form("login_form"):
                email    = st.text_input("Email address", placeholder="you@example.com")
                password = st.text_input("Password", type="password", placeholder="Your password")
                submitted= st.form_submit_button("Login to SafeCity AI",
                                                  use_container_width=True, type="primary")

            if submitted:
                if not email.strip() or not password.strip():
                    st.error("Please enter both email and password.")
                else:
                    ok, msg, user = login_user(email.strip().lower(), password)
                    if ok:
                        st.session_state.logged_in   = True
                        st.session_state.user        = user
                        st.session_state.user_email  = email.strip().lower()
                        st.session_state.city        = user.get("city", "Hyderabad")
                        st.success(f"Welcome back, {user['name']}!")
                        st.rerun()
                    else:
                        st.error(msg)

            st.markdown('<div class="divider"><hr>or try demo<hr></div>', unsafe_allow_html=True)
            if st.button("Continue as guest (demo mode)", use_container_width=True):
                st.session_state.logged_in  = True
                st.session_state.user       = {
                    "name": "Demo User", "email": "demo@safecity.ai",
                    "phone": "", "city": "Hyderabad", "guardians": [],
                }
                st.session_state.user_email = "demo@safecity.ai"
                st.session_state.city       = "Hyderabad"
                st.rerun()

        else:  # Create account
            with st.form("signup_form"):
                name     = st.text_input("Full name *",     placeholder="Your full name")
                email    = st.text_input("Email address *", placeholder="you@example.com")
                phone    = st.text_input("Phone number *",  placeholder="+91-98765-43210")
                city_opt = st.selectbox("Your city *",
                                        ["Hyderabad","Delhi","Mumbai","Bengaluru",
                                         "Chennai","Kolkata","Pune","Ahmedabad","Other"])
                password = st.text_input("Password *",      type="password",
                                         placeholder="Min 6 characters")
                confirm  = st.text_input("Confirm password *", type="password",
                                         placeholder="Repeat password")
                agree    = st.checkbox("I agree to use this app responsibly")
                submitted= st.form_submit_button("Create my account",
                                                  use_container_width=True, type="primary")

            if submitted:
                if not all([name.strip(), email.strip(), phone.strip(), password]):
                    st.error("Please fill all required fields.")
                elif password != confirm:
                    st.error("Passwords do not match.")
                elif len(password) < 6:
                    st.error("Password must be at least 6 characters.")
                elif not agree:
                    st.error("Please agree to the terms.")
                else:
                    ok, msg = register_user(name.strip(), email.strip().lower(),
                                            phone.strip(), password, city_opt)
                    if ok:
                        st.success(msg + " Please log in.")
                    else:
                        st.error(msg)

        st.markdown("""
        <div class="feature-row">
          <span class="feature-chip">🚨 Accident detection</span>
          <span class="feature-chip">👩 Women safety SOS</span>
          <span class="feature-chip">🌿 Pollution routing</span>
          <span class="feature-chip">🚦 Live traffic</span>
          <span class="feature-chip">📍 Live location sharing</span>
        </div>
        """, unsafe_allow_html=True)

    return False  # not logged in yet
