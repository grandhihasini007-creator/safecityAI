"""
test_alerts.py
──────────────
Run this BEFORE using the app to check if your email and SMS work.

Usage:
    python test_alerts.py

This sends a real test email and SMS so you can confirm
everything is set up correctly.
"""

import asyncio
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

from dotenv import load_dotenv
load_dotenv()

async def test_email():
    print("\n" + "="*50)
    print("  Testing EMAIL alert...")
    print("="*50)

    user     = os.getenv("EMAIL_USER","").strip()
    password = os.getenv("EMAIL_PASS","").strip()
    to_addr  = os.getenv("ALERT_EMAIL_TO","").strip()

    if not user:
        print("  SKIP — EMAIL_USER not set in .env file")
        print("  → Open .env and add: EMAIL_USER=yourgmail@gmail.com")
        return

    if not password:
        print("  SKIP — EMAIL_PASS not set in .env file")
        print("  → Get app password: myaccount.google.com → Security → App passwords")
        return

    if not to_addr:
        print("  SKIP — ALERT_EMAIL_TO not set in .env file")
        print("  → Open .env and add: ALERT_EMAIL_TO=guardian@gmail.com")
        return

    print(f"  Sending from : {user}")
    print(f"  Sending to   : {to_addr}")

    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    msg = MIMEMultipart("alternative")
    msg["Subject"] = "SafeCity AI — Test Alert (Email is working!)"
    msg["From"]    = f"SafeCity AI <{user}>"
    msg["To"]      = to_addr

    plain = ("This is a test alert from SafeCity AI.\n\n"
             "If you received this email, your alert system is working correctly!\n\n"
             "You will now receive:\n"
             "  - SOS alerts when a user sends emergency help\n"
             "  - Live location updates when someone shares their location\n"
             "  - Accident alerts from CCTV detection\n\n"
             "SafeCity AI Team")

    html = """
    <html><body style="font-family:Arial,sans-serif;max-width:500px;margin:auto;padding:20px">
      <div style="background:#1D9E75;color:white;padding:20px;border-radius:10px;margin-bottom:16px">
        <h2 style="margin:0">SafeCity AI — Test Successful!</h2>
        <p style="margin:6px 0 0;opacity:0.9">Your email alerts are working</p>
      </div>
      <div style="background:#f9f9f9;border-radius:10px;padding:20px;border:1px solid #eee">
        <p>You will now receive:</p>
        <ul>
          <li>SOS alerts when a user sends emergency help</li>
          <li>Live location updates when someone shares location</li>
          <li>Accident alerts from CCTV detection</li>
        </ul>
      </div>
      <p style="color:#aaa;font-size:12px;text-align:center;margin-top:16px">
        SafeCity AI — Smart City Safety Platform
      </p>
    </body></html>
    """

    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html,  "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(user, password)
            server.sendmail(user, to_addr, msg.as_string())
        print(f"\n  ✓ SUCCESS! Test email sent to {to_addr}")
        print(f"  Check your inbox (and spam folder) now.")
    except smtplib.SMTPAuthenticationError:
        print("\n  ✗ FAILED — Authentication error")
        print("  Your EMAIL_PASS is wrong. It must be a Gmail App Password,")
        print("  NOT your regular Gmail password.")
        print("  Get it here: myaccount.google.com → Security → App passwords")
    except Exception as e:
        print(f"\n  ✗ FAILED — {e}")


async def test_sms():
    print("\n" + "="*50)
    print("  Testing SMS alert...")
    print("="*50)

    sid   = os.getenv("TWILIO_SID",   "").strip()
    token = os.getenv("TWILIO_TOKEN", "").strip()
    from_ = os.getenv("TWILIO_FROM",  "").strip()
    to    = os.getenv("ALERT_EMAIL_TO","").strip()  # reuse for test phone

    test_phone = input("\n  Enter the phone number to test SMS (e.g. +919876543210): ").strip()
    if not test_phone:
        print("  SKIP — no phone number entered")
        return

    if not sid or sid.startswith("AC") is False or len(sid) < 10:
        print("  SKIP — TWILIO_SID not set correctly in .env file")
        print("  → Get it from twilio.com/console")
        return

    if not token or len(token) < 10:
        print("  SKIP — TWILIO_TOKEN not set correctly in .env file")
        return

    if not from_:
        print("  SKIP — TWILIO_FROM not set in .env file")
        print("  → Add your Twilio phone number e.g. TWILIO_FROM=+1xxxxxxxxxx")
        return

    print(f"  Sending from : {from_}")
    print(f"  Sending to   : {test_phone}")

    try:
        from twilio.rest import Client
        client = Client(sid, token)
        msg = client.messages.create(
            body=("SafeCity AI Test — SMS alerts are working! "
                  "You will receive SOS alerts and location updates here."),
            from_=from_,
            to=test_phone,
        )
        print(f"\n  ✓ SUCCESS! SMS sent (SID: {msg.sid})")
        print(f"  Check your phone now.")
    except Exception as e:
        err = str(e)
        if "21608" in err:
            print(f"\n  ✗ FAILED — Phone {test_phone} is not verified")
            print(f"  Twilio free trial can only SMS verified numbers.")
            print(f"  Add it here: twilio.com/console/phone-numbers/verified")
        elif "20003" in err:
            print(f"\n  ✗ FAILED — Wrong credentials")
            print(f"  Check TWILIO_SID and TWILIO_TOKEN in your .env file")
        else:
            print(f"\n  ✗ FAILED — {err}")


async def main():
    print("\n" + "█"*50)
    print("  SafeCity AI — Alert System Test")
    print("█"*50)
    print("\n  This script sends real test messages to confirm")
    print("  your email and SMS setup is working.\n")

    await test_email()
    await test_sms()

    print("\n" + "="*50)
    print("  Test complete.")
    print("  If both passed — your alerts will reach phones and emails!")
    print("  If any failed — follow the instructions above to fix them.")
    print("="*50 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
