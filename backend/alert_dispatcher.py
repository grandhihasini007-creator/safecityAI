"""
alert_dispatcher.py
────────────────────
Sends real alerts via:
  1. Email  (Gmail SMTP  — free, works immediately)
  2. SMS    (Twilio      — free trial, needs setup)
  3. Console (always works — good for testing)

HOW TO MAKE ALERTS ACTUALLY REACH PHONES/EMAIL:
─────────────────────────────────────────────────
Open your .env file in Notepad and fill these in:

For EMAIL (easiest):
  EMAIL_USER=yourgmail@gmail.com
  EMAIL_PASS=your_16_char_app_password   ← from Google App Passwords
  ALERT_EMAIL_TO=guardian@gmail.com

For SMS (Twilio):
  TWILIO_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
  TWILIO_TOKEN=your_auth_token
  TWILIO_FROM=+1xxxxxxxxxx               ← your Twilio trial number

Get Gmail App Password:
  myaccount.google.com → Security → 2-Step Verification → App passwords

Get Twilio free trial:
  twilio.com → Sign up → Get trial number
  NOTE: Free trial can only SMS verified numbers.
  Add guardian numbers at twilio.com/console/phone-numbers/verified
"""

import os
import smtplib
import asyncio
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


# ──────────────────────────────────────────
#  Main dispatcher — called by all modules
# ──────────────────────────────────────────

async def send_alert(entity: dict, payload: dict, alert_type: str) -> dict:
    """
    Sends alert via all available channels.
    entity     : hospital / police / guardian dict with name, phone, email
    payload    : incident data
    alert_type : "MEDICAL" | "POLICE" | "GUARDIAN"
    """
    message = _build_message(entity, payload, alert_type)
    results = {}

    # 1. Always print to console (instant feedback for demo)
    _console_alert(message, alert_type)
    results["console"] = "sent"

    # 2. Try email
    results["email"] = await _send_email(entity, payload, alert_type, message)

    # 3. Try SMS
    results["sms"] = await _send_sms(entity.get("phone", ""), message)

    # Print delivery summary so you can see what worked
    print(f"\n  Delivery: email={results['email']} | sms={results['sms']}\n")

    return {
        "alert_type": alert_type,
        "recipient":  entity.get("name", "Unknown"),
        "timestamp":  datetime.utcnow().isoformat(),
        "channels":   results,
    }


async def send_sos_to_guardians(guardians: list, user_name: str,
                                 lat: float, lon: float, mode: str) -> list:
    """
    Sends SOS alert directly to a list of guardian contacts.
    Called from the dashboard when user clicks SOS.
    """
    results = []
    payload = {
        "id":        f"SOS-{int(datetime.utcnow().timestamp())}",
        "user_name": user_name,
        "lat":       lat,
        "lon":       lon,
        "severity":  "SOS",
        "timestamp": datetime.utcnow().isoformat(),
        "mode":      mode,
    }

    for guardian in guardians:
        result = await send_alert(guardian, payload, "GUARDIAN")
        results.append(result)

    return results


async def send_location_update(guardians: list, user_name: str,
                                lat: float, lon: float, status: str) -> list:
    """
    Sends live location update to all guardians.
    Called every time user clicks 'Update my location'.
    """
    results = []
    maps_link = f"https://maps.google.com/?q={lat},{lon}"
    now = datetime.now().strftime("%H:%M, %d %b")

    for guardian in guardians:
        g_name = guardian.get("name", "Guardian")
        phone  = guardian.get("phone", "")
        email  = guardian.get("email", "")

        message = (
            f"SafeCity AI — Live Location Update\n"
            f"{'─'*40}\n"
            f"{user_name} is sharing their live location with you.\n\n"
            f"Status   : {status}\n"
            f"Location : {maps_link}\n"
            f"Time     : {now}\n"
            f"{'─'*40}\n"
            f"Open the link above to see their location on Google Maps.\n"
            f"This location was shared by {user_name} via SafeCity AI."
        )

        # Console log
        print(f"\n{'='*50}")
        print(f"  LOCATION UPDATE → {g_name} ({phone})")
        print(f"  {user_name} | {status} | {maps_link}")
        print(f"{'='*50}\n")

        # Send email if guardian has email
        if email:
            email_result = await _send_location_email(
                to_addr=email,
                guardian_name=g_name,
                user_name=user_name,
                lat=lat, lon=lon,
                maps_link=maps_link,
                status=status,
                time_str=now,
            )
            results.append({"guardian": g_name, "email": email_result})

        # Send SMS if guardian has phone
        if phone:
            short_msg = (f"SafeCity: {user_name} is sharing location.\n"
                         f"Status: {status}\n"
                         f"Track here: {maps_link}")
            sms_result = await _send_sms(phone, short_msg)
            results.append({"guardian": g_name, "sms": sms_result})

    return results


# ──────────────────────────────────────────
#  Message builders
# ──────────────────────────────────────────

def _build_message(entity: dict, payload: dict, alert_type: str) -> str:
    lat       = payload.get("lat", 0)
    lon       = payload.get("lon", 0)
    timestamp = payload.get("timestamp", datetime.utcnow().isoformat())[:16].replace("T", " ")
    maps_link = f"https://maps.google.com/?q={lat},{lon}"

    if alert_type == "MEDICAL":
        return (
            f"SAFECITY MEDICAL ALERT\n"
            f"{'─'*40}\n"
            f"Accident ID : {payload.get('id','N/A')}\n"
            f"Camera      : {payload.get('camera_id','—')}\n"
            f"Severity    : {payload.get('severity','UNKNOWN')}\n"
            f"Location    : {maps_link}\n"
            f"Distance    : {entity.get('distance_km','?')} km from your facility\n"
            f"ETA needed  : {entity.get('eta_minutes','?')} min\n"
            f"Time        : {timestamp}\n"
            f"{'─'*40}\n"
            f"Please dispatch ambulance immediately."
        )
    elif alert_type == "POLICE":
        return (
            f"SAFECITY POLICE ALERT\n"
            f"{'─'*40}\n"
            f"Incident ID : {payload.get('id','N/A')}\n"
            f"Camera      : {payload.get('camera_id','—')}\n"
            f"Severity    : {payload.get('severity','UNKNOWN')}\n"
            f"Location    : {maps_link}\n"
            f"Distance    : {entity.get('distance_km','?')} km from your station\n"
            f"Time        : {timestamp}\n"
            f"{'─'*40}\n"
            f"Please dispatch units and secure the area."
        )
    else:  # GUARDIAN / SOS
        user_name = payload.get("user_name", "Your contact")
        mode      = payload.get("mode", "full")
        return (
            f"SAFECITY SOS ALERT\n"
            f"{'─'*40}\n"
            f"{user_name} needs help!\n\n"
            f"Mode     : {'FULL EMERGENCY' if mode=='full' else 'SILENT (stealth)'}\n"
            f"Location : {maps_link}\n"
            f"Time     : {timestamp}\n"
            f"{'─'*40}\n"
            f"Please check on {user_name} immediately\n"
            f"or call emergency services: 112"
        )


# ──────────────────────────────────────────
#  Console log (always works)
# ──────────────────────────────────────────

def _console_alert(message: str, alert_type: str):
    icons = {"MEDICAL": "🏥", "POLICE": "🚓", "GUARDIAN": "👥"}
    icon  = icons.get(alert_type, "🚨")
    print(f"\n{'='*55}")
    print(f"  {icon}  ALERT DISPATCHED [{alert_type}]")
    print(f"{'='*55}")
    print(message)
    print(f"{'='*55}\n")


# ──────────────────────────────────────────
#  Email via Gmail SMTP
# ──────────────────────────────────────────

async def _send_email(entity: dict, payload: dict,
                      alert_type: str, plain_text: str) -> str:
    user     = os.getenv("EMAIL_USER", "").strip()
    password = os.getenv("EMAIL_PASS", "").strip()
    # Try guardian's email first, then fallback to ALERT_EMAIL_TO
    to_addr  = entity.get("email", "").strip() or os.getenv("ALERT_EMAIL_TO", "").strip()

    if not user or not password:
        return "skipped — set EMAIL_USER and EMAIL_PASS in .env file"
    if not to_addr:
        return "skipped — no recipient email (add guardian email or set ALERT_EMAIL_TO in .env)"

    icons = {"MEDICAL":"🏥","POLICE":"🚓","GUARDIAN":"👥 SOS"}
    sev_colors = {"HIGH":"#E24B4A","MEDIUM":"#EF9F27","LOW":"#639922","SOS":"#E24B4A"}
    color   = sev_colors.get(payload.get("severity",""), "#378ADD")
    subject = f"[SafeCity AI] {icons.get(alert_type,'🚨')} {alert_type} ALERT — {payload.get('user_name', payload.get('id',''))}"

    lat = payload.get("lat", 0)
    lon = payload.get("lon", 0)
    maps_link = f"https://maps.google.com/?q={lat},{lon}"

    html = f"""
    <html>
    <body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:20px;background:#f9f9f9">
      <div style="background:{color};color:white;padding:20px;border-radius:10px;margin-bottom:16px">
        <h2 style="margin:0;font-size:22px">SafeCity AI — {alert_type} Alert</h2>
        <p style="margin:6px 0 0;opacity:0.9">{payload.get('user_name','') or payload.get('id','')}</p>
      </div>
      <div style="background:white;border-radius:10px;padding:20px;border:1px solid #eee">
        <pre style="white-space:pre-wrap;font-family:monospace;font-size:14px;color:#333;margin:0">{plain_text}</pre>
      </div>
      <div style="margin-top:16px;text-align:center">
        <a href="{maps_link}"
           style="background:#4285F4;color:white;padding:12px 24px;border-radius:8px;
                  text-decoration:none;font-weight:bold;display:inline-block">
          Open location in Google Maps
        </a>
      </div>
      <p style="color:#aaa;font-size:12px;text-align:center;margin-top:20px">
        Sent automatically by SafeCity AI · Do not reply
      </p>
    </body>
    </html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"SafeCity AI <{user}>"
    msg["To"]      = to_addr
    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(html,       "html"))

    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, lambda: _smtp_send(user, password, to_addr, msg))
        print(f"  ✓ Email sent to {to_addr}")
        return f"sent to {to_addr}"
    except smtplib.SMTPAuthenticationError:
        return ("failed — Gmail authentication error. "
                "Make sure EMAIL_PASS is your App Password, not your regular Gmail password. "
                "Get it at: myaccount.google.com → Security → App passwords")
    except smtplib.SMTPException as e:
        return f"failed — SMTP error: {e}"
    except Exception as e:
        return f"failed — {e}"


async def _send_location_email(to_addr: str, guardian_name: str,
                                user_name: str, lat: float, lon: float,
                                maps_link: str, status: str, time_str: str) -> str:
    user     = os.getenv("EMAIL_USER", "").strip()
    password = os.getenv("EMAIL_PASS", "").strip()
    if not user or not password or not to_addr:
        return "skipped — no email credentials"

    subject = f"SafeCity AI — {user_name} is sharing their live location"
    html = f"""
    <html>
    <body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:20px;background:#f9f9f9">
      <div style="background:#1D9E75;color:white;padding:20px;border-radius:10px;margin-bottom:16px">
        <h2 style="margin:0">📍 Live Location Shared</h2>
        <p style="margin:6px 0 0;opacity:0.9">{user_name} is sharing their location with you</p>
      </div>
      <div style="background:white;border-radius:10px;padding:20px;border:1px solid #eee">
        <p style="margin:0 0 8px"><b>Hi {guardian_name},</b></p>
        <p style="color:#555">{user_name} has shared their live location with you via SafeCity AI.</p>
        <table style="width:100%;border-collapse:collapse;margin:12px 0">
          <tr><td style="padding:8px;color:#888;width:100px">Status</td>
              <td style="padding:8px;font-weight:bold;color:#333">{status}</td></tr>
          <tr style="background:#f9f9f9">
              <td style="padding:8px;color:#888">Time</td>
              <td style="padding:8px;color:#333">{time_str}</td></tr>
          <tr><td style="padding:8px;color:#888">Coordinates</td>
              <td style="padding:8px;color:#333">{lat}, {lon}</td></tr>
        </table>
      </div>
      <div style="margin-top:16px;text-align:center">
        <a href="{maps_link}"
           style="background:#1D9E75;color:white;padding:14px 28px;border-radius:8px;
                  text-decoration:none;font-weight:bold;display:inline-block;font-size:16px">
          📍 Track {user_name} on Google Maps
        </a>
      </div>
      <p style="color:#aaa;font-size:12px;text-align:center;margin-top:20px">
        Sent by SafeCity AI · {user_name} shared this with you
      </p>
    </body>
    </html>
    """
    plain = (f"Hi {guardian_name},\n\n"
             f"{user_name} is sharing their live location with you.\n"
             f"Status   : {status}\n"
             f"Location : {maps_link}\n"
             f"Time     : {time_str}\n\n"
             f"Open the link to track them on Google Maps.")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"SafeCity AI <{user}>"
    msg["To"]      = to_addr
    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html,  "html"))

    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, lambda: _smtp_send(user, password, to_addr, msg))
        print(f"  ✓ Location email sent to {to_addr}")
        return f"sent to {to_addr}"
    except Exception as e:
        return f"failed — {e}"


def _smtp_send(user: str, password: str, to_addr: str, msg):
    """Sends via Gmail SMTP SSL — port 465."""
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(user, password)
        server.sendmail(user, to_addr, msg.as_string())


# ──────────────────────────────────────────
#  SMS via Twilio
# ──────────────────────────────────────────

async def _send_sms(phone: str, message: str) -> str:
    sid   = os.getenv("TWILIO_SID",   "").strip()
    token = os.getenv("TWILIO_TOKEN", "").strip()
    from_ = os.getenv("TWILIO_FROM",  "").strip()

    if not sid or not token or not from_:
        return "skipped — set TWILIO_SID, TWILIO_TOKEN, TWILIO_FROM in .env file"
    if not phone or not phone.strip():
        return "skipped — no phone number for this guardian"

    # Clean up phone number
    phone = phone.strip().replace(" ", "").replace("-", "")
    if not phone.startswith("+"):
        phone = "+91" + phone   # default to India if no country code

    try:
        from twilio.rest import Client
        loop   = asyncio.get_event_loop()
        client = Client(sid, token)
        result = await loop.run_in_executor(
            None,
            lambda: client.messages.create(
                body=message[:1600],  # SMS limit
                from_=from_,
                to=phone,
            )
        )
        print(f"  ✓ SMS sent to {phone} (SID: {result.sid})")
        return f"sent to {phone}"
    except Exception as e:
        err = str(e)
        if "21608" in err:
            return (f"failed — phone {phone} is not verified in Twilio free trial. "
                    f"Add it at twilio.com/console/phone-numbers/verified")
        if "21211" in err:
            return f"failed — invalid phone number format: {phone}"
        if "20003" in err:
            return "failed — wrong Twilio credentials. Check TWILIO_SID and TWILIO_TOKEN in .env"
        return f"failed — {err}"
