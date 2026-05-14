#!/usr/bin/env python3
"""
test_send_email.py
-------------------
Quick script to verify your Gmail SMTP credentials work
and that the HTML email template renders correctly.

Usage:
    python test_send_email.py

Set these in a .env file or export them before running:
    MAIL_USERNAME   your Gmail address        e.g. you@gmail.com
    MAIL_PASSWORD   Gmail App Password        (16-char, NOT your real password)
    MAIL_TO         recipient email           (optional, defaults to MAIL_USERNAME)

How to get a Gmail App Password:
    1. Enable 2-Step Verification → https://myaccount.google.com/security
    2. Go to → https://myaccount.google.com/apppasswords
    3. Create an app password, copy the 16-character code
    4. Paste it as MAIL_PASSWORD (spaces don't matter)
"""

import os
import smtplib
import sys
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
MAIL_TO       = os.environ.get("MAIL_TO", MAIL_USERNAME)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465   # SSL — do NOT use 587 (STARTTLS) with SMTP_SSL


# ── HTML email body ───────────────────────────────────────────────────────────
def build_test_html(sent_at: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>
<body style="margin:0;padding:0;background:#f4f4f4;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:40px 15px;">

      <table width="500" cellpadding="0" cellspacing="0"
             style="background:#fff;border-radius:10px;overflow:hidden;
                    box-shadow:0 2px 8px rgba(0,0,0,0.12);max-width:500px;width:100%;">

        <!-- Header -->
        <tr>
          <td style="background:#1a1a2e;padding:28px 30px;">
            <p style="margin:0;font-size:22px;color:#fff;font-weight:bold;">
              ✅ Email Test Successful
            </p>
            <p style="margin:6px 0 0;font-size:13px;color:#aaa;">
              Zimyo Attendance Bot · Gmail SMTP check
            </p>
          </td>
        </tr>

        <!-- Body -->
        <tr>
          <td style="padding:30px;">
            <p style="margin:0 0 20px;font-size:15px;color:#333;line-height:1.6;">
              Your Gmail SMTP configuration is working correctly.
              The Zimyo attendance bot will use this setup to send
              clock-in and clock-out notifications.
            </p>

            <table width="100%" cellpadding="0" cellspacing="0"
                   style="font-size:14px;border-collapse:collapse;">
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:11px 0;color:#888;width:38%;">Sent at</td>
                <td style="padding:11px 0;color:#1a1a2e;font-weight:bold;">{sent_at}</td>
              </tr>
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:11px 0;color:#888;">From</td>
                <td style="padding:11px 0;color:#333;">{MAIL_USERNAME}</td>
              </tr>
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:11px 0;color:#888;">To</td>
                <td style="padding:11px 0;color:#333;">{MAIL_TO}</td>
              </tr>
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:11px 0;color:#888;">SMTP host</td>
                <td style="padding:11px 0;color:#333;">{SMTP_HOST}:{SMTP_PORT}</td>
              </tr>
              <tr>
                <td style="padding:11px 0;color:#888;">Status</td>
                <td style="padding:11px 0;color:#27ae60;font-weight:bold;">
                  🟢 Connected &amp; authenticated
                </td>
              </tr>
            </table>

            <div style="margin-top:24px;padding:16px;background:#f0faf4;
                        border-left:4px solid #27ae60;border-radius:4px;">
              <p style="margin:0;font-size:13px;color:#2d6a4f;line-height:1.5;">
                <strong>Next step:</strong> Add <code>MAIL_USERNAME</code>,
                <code>MAIL_PASSWORD</code>, and <code>MAIL_TO</code> as
                GitHub Actions secrets and your notifications will work automatically.
              </p>
            </div>
          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="background:#f9f9f9;padding:16px 30px;
                     text-align:center;border-top:1px solid #eee;">
            <p style="margin:0;color:#bbb;font-size:12px;">
              Sent by test_send_email.py · Zimyo Attendance Bot
            </p>
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""


# ── Send ──────────────────────────────────────────────────────────────────────
def send_test_email() -> None:
    # ── Validate env vars are set ─────────────────────────────────────────────
    missing = []
    if not MAIL_USERNAME: missing.append("MAIL_USERNAME")
    if not MAIL_PASSWORD: missing.append("MAIL_PASSWORD")
    if missing:
        print(f"\n❌  Missing environment variable(s): {', '.join(missing)}")
        print("    Set them in a .env file or export them before running.\n")
        sys.exit(1)

    sent_at  = datetime.now().strftime("%A, %B %d, %Y  %I:%M:%S %p")
    subject  = f"[TEST] Zimyo Attendance Bot — Email Check · {datetime.now().strftime('%H:%M')}"
    html     = build_test_html(sent_at)
    plain    = f"Email test successful.\nSent at: {sent_at}\nFrom: {MAIL_USERNAME}\nTo: {MAIL_TO}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"Zimyo Attendance Bot <{MAIL_USERNAME}>"
    msg["To"]      = MAIL_TO
    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html,  "html"))

    print(f"\n📧  Connecting to {SMTP_HOST}:{SMTP_PORT} (SSL) …")
    print(f"    From : {MAIL_USERNAME}")
    print(f"    To   : {MAIL_TO}")

    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            print("🔐  Logging in …")
            server.login(MAIL_USERNAME, MAIL_PASSWORD)
            print("📤  Sending …")
            server.sendmail(MAIL_USERNAME, MAIL_TO, msg.as_string())

        print(f"\n✅  Email sent successfully!")
        print(f"    Subject : {subject}")
        print(f"    Check inbox: {MAIL_TO}\n")

    except smtplib.SMTPAuthenticationError:
        print("\n❌  Authentication failed.")
        print("    Make sure you are using a Gmail App Password (not your real password).")
        print("    Generate one at: https://myaccount.google.com/apppasswords\n")
        sys.exit(1)

    except smtplib.SMTPException as e:
        print(f"\n❌  SMTP error: {e}\n")
        sys.exit(1)

    except OSError as e:
        print(f"\n❌  Network error: {e}")
        print("    Check your internet connection.\n")
        sys.exit(1)


if __name__ == "__main__":
    send_test_email()