#!/usr/bin/env python3
"""
Zimyo Auto Clock-In / Clock-Out Script
---------------------------------------
Usage:
    python main.py clock-in
    python main.py clock-out
    python main.py status

Environment variables (set in .env or GitHub Secrets):
    ZIMYO_USERNAME      Login email
    ZIMYO_PASSWORD      Login password
    ZIMYO_EMP_ID        Employee ID (integer)
    MAIL_USERNAME       Gmail address  e.g. you@gmail.com
    MAIL_PASSWORD       Gmail App Password (16-char, NOT your real password)
    MAIL_TO             Recipient email (defaults to MAIL_USERNAME if not set)
    SKIP_DATES          Comma-separated dates to skip  e.g. 2026-05-12,2026-05-20

Reads punch times from schedule.json (generated every Monday by generate_schedule.py).
Falls back to random time within window if schedule.json is missing.
"""

import os
import sys
import json
import random
import logging
import smtplib
import time
from datetime import datetime, date, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import requests
from dotenv import load_dotenv

# ── Load .env if present ──────────────────────────────────────────────────────
load_dotenv()

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("daily_digest.log"),
    ],
)
log = logging.getLogger(__name__)

# ── Config from environment ───────────────────────────────────────────────────
USERNAME      = os.environ.get("ZIMYO_USERNAME", "")
PASSWORD      = os.environ.get("ZIMYO_PASSWORD", "")
EMP_ID        = int(os.environ.get("ZIMYO_EMP_ID", "0"))
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
MAIL_TO       = os.environ.get("MAIL_TO", MAIL_USERNAME)
SKIP_DATES    = [
    d.strip()
    for d in os.environ.get("SKIP_DATES", "").split(",")
    if d.strip()
]

PLACE = (
    "Noida Electronic city, J9HF+4J5 metro station, "
    "Block A, Industrial Area, Sector 62, Noida, Uttar Pradesh 201309, India"
)

# ── Fallback randomisation windows (IST) — used if schedule.json missing ─────
CLOCK_IN_EARLIEST  = (11, 30)
CLOCK_IN_LATEST    = (13,  0)
CLOCK_OUT_EARLIEST = (17, 30)
CLOCK_OUT_LATEST   = (18, 30)

# ── IST timezone offset ───────────────────────────────────────────────────────
IST_OFFSET = timedelta(hours=5, minutes=30)

# ── Gmail SMTP ────────────────────────────────────────────────────────────────
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465

# ── API endpoints ─────────────────────────────────────────────────────────────
LOGIN_URL  = "https://loginapi.zimyo.work/user/login"
CLOCK_URL  = "https://www.zimyo.work/apiv2/auth/hrms/clock-in-out"
STATUS_URL = "https://www.zimyo.work/apiv2/auth/hrms/check-clock-in-out-status"

BASE_HEADERS = {
    "accept":                      "application/json",
    "accept-language":             "en-GB,en-US;q=0.9,en;q=0.8",
    "content-type":                "application/json",
    "origin":                      "https://zimyo.work",
    "referer":                     "https://zimyo.work/",
    "access-control-allow-origin": "https://www.zimyo.work",
    "dnt":                         "1",
    "user-agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/147.0.0.0 Safari/537.36"
    ),
}


# ─────────────────────────────────────────────────────────────────────────────
# Schedule reader
# ─────────────────────────────────────────────────────────────────────────────

def get_scheduled_time(command: str) -> tuple[int, int] | None:
    """
    Read today's punch time from schedule.json.
    Returns (hour, minute) in IST, or None if not found.
    """
    schedule_file = "schedule.json"
    if not os.path.exists(schedule_file):
        log.warning("⚠️  schedule.json not found — will use fallback random window.")
        return None

    with open(schedule_file) as f:
        data = json.load(f)

    today_str = date.today().isoformat()
    day_entry = data.get("schedule", {}).get(today_str)

    if not day_entry:
        log.warning("⚠️  No schedule entry for %s — will use fallback.", today_str)
        return None

    if day_entry.get("skip"):
        log.info("📅  %s is marked skip in schedule.json — exiting.", today_str)
        sys.exit(0)

    key      = "clock_in" if command == "clock-in" else "clock_out"
    time_str = day_entry.get(key)

    if not time_str:
        log.warning("⚠️  No %s time in schedule for %s — using fallback.", key, today_str)
        return None

    h, m = map(int, time_str.split(":"))
    log.info("📅  Scheduled %s time for %s: %02d:%02d IST", command, today_str, h, m)
    return (h, m)


def get_punch_time(command: str) -> tuple[int, int]:
    """
    Return (hour, minute) IST for the punch.
    Tries schedule.json first, falls back to random window.
    """
    scheduled = get_scheduled_time(command)
    if scheduled:
        return scheduled

    # Fallback: random within window
    if command == "clock-in":
        window_start, window_end = CLOCK_IN_EARLIEST, CLOCK_IN_LATEST
    else:
        window_start, window_end = CLOCK_OUT_EARLIEST, CLOCK_OUT_LATEST

    start_total = window_start[0] * 60 + window_start[1]
    end_total   = window_end[0]   * 60 + window_end[1]
    chosen      = random.randint(start_total, end_total)
    h, m        = chosen // 60, chosen % 60

    log.info("🎲  Fallback random %s time: %02d:%02d IST  (window %02d:%02d – %02d:%02d)",
             command, h, m,
             window_start[0], window_start[1],
             window_end[0],   window_end[1])
    return (h, m)


# ─────────────────────────────────────────────────────────────────────────────
# Email helpers
# ─────────────────────────────────────────────────────────────────────────────

def build_email_html(action: str, time_str: str, day_full: str,
                     emp_id: int, status: str, location: str,
                     success: bool = True) -> str:
    status_color = "#27ae60" if success else "#e74c3c"
    header_bg    = "#1a1a2e"

    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:0;background:#f4f4f4;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:30px 15px;">
      <table width="500" cellpadding="0" cellspacing="0"
             style="background:#fff;border-radius:10px;overflow:hidden;
                    box-shadow:0 2px 8px rgba(0,0,0,0.12);max-width:500px;width:100%;">
        <tr>
          <td style="background:{header_bg};padding:24px 30px;">
            <p style="margin:0;font-size:20px;color:#fff;font-weight:bold;">Zimyo Attendance</p>
            <p style="margin:4px 0 0;font-size:13px;color:#aaa;">Automated punch notification</p>
          </td>
        </tr>
        <tr>
          <td style="padding:28px 30px;">
            <table width="100%" cellpadding="0" cellspacing="0" style="font-size:15px;">
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:12px 0;color:#888;width:40%;">Action</td>
                <td style="padding:12px 0;font-weight:bold;color:{header_bg};">{action}</td>
              </tr>
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:12px 0;color:#888;">Time</td>
                <td style="padding:12px 0;font-weight:bold;color:{header_bg};">{time_str}</td>
              </tr>
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:12px 0;color:#888;">Date</td>
                <td style="padding:12px 0;color:#333;">{day_full}</td>
              </tr>
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:12px 0;color:#888;">Employee ID</td>
                <td style="padding:12px 0;color:#333;">{emp_id}</td>
              </tr>
              <tr style="border-bottom:1px solid #eee;">
                <td style="padding:12px 0;color:#888;">Status</td>
                <td style="padding:12px 0;color:{status_color};font-weight:bold;">{status}</td>
              </tr>
              <tr>
                <td style="padding:12px 0;color:#888;vertical-align:top;">Location</td>
                <td style="padding:12px 0;color:#333;font-size:13px;">{location}</td>
              </tr>
            </table>
          </td>
        </tr>
        <tr>
          <td style="background:#f9f9f9;padding:16px 30px;text-align:center;border-top:1px solid #eee;">
            <p style="margin:0;color:#bbb;font-size:12px;">
              Sent automatically by GitHub Actions · Zimyo Attendance Bot
            </p>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def send_email(subject: str, html_body: str) -> bool:
    if not MAIL_USERNAME or not MAIL_PASSWORD:
        log.warning("⚠️  MAIL_USERNAME / MAIL_PASSWORD not set — skipping email.")
        return False

    msg            = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"Zimyo Attendance Bot <{MAIL_USERNAME}>"
    msg["To"]      = MAIL_TO
    msg.attach(MIMEText("This email requires an HTML-capable mail client.", "plain"))
    msg.attach(MIMEText(html_body, "html"))

    try:
        log.info("📧  Sending email to %s …", MAIL_TO)
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            server.login(MAIL_USERNAME, MAIL_PASSWORD)
            server.sendmail(MAIL_USERNAME, MAIL_TO, msg.as_string())
        log.info("✅  Email sent.")
        return True
    except smtplib.SMTPAuthenticationError:
        log.error("❌  Gmail auth failed — use a 16-char App Password.")
    except smtplib.SMTPException as exc:
        log.error("❌  SMTP error: %s", exc)
    except OSError as exc:
        log.error("❌  Network error: %s", exc)
    return False


def send_failure_email(command: str, error_msg: str) -> None:
    now      = datetime.now()
    day_full = now.strftime("%A, %B %d, %Y")
    time_str = now.strftime("%I:%M %p")
    subject  = f"❌ Zimyo {command.upper()} FAILED — {time_str} | {day_full}"
    html = f"""<!DOCTYPE html>
<html lang="en">
<body style="font-family:Arial,sans-serif;background:#f4f4f4;padding:30px;">
  <div style="max-width:500px;margin:auto;background:#fff;border-radius:10px;
              box-shadow:0 2px 8px rgba(0,0,0,0.12);overflow:hidden;">
    <div style="background:#c0392b;padding:24px 30px;">
      <p style="margin:0;font-size:20px;color:#fff;font-weight:bold;">Attendance Failed</p>
      <p style="margin:4px 0 0;font-size:13px;color:#f5b7b1;">Action: {command.upper()}</p>
    </div>
    <div style="padding:28px 30px;">
      <p style="color:#333;font-size:15px;"><strong>Date/Time:</strong> {time_str}, {day_full}</p>
      <p style="color:#333;font-size:15px;"><strong>Employee ID:</strong> {EMP_ID}</p>
      <p style="color:#333;font-size:15px;"><strong>Error:</strong></p>
      <pre style="background:#fdf2f2;border:1px solid #f5c6cb;border-radius:6px;
                  padding:12px;color:#c0392b;font-size:13px;white-space:pre-wrap;">{error_msg}</pre>
    </div>
    <div style="background:#f9f9f9;padding:16px 30px;text-align:center;border-top:1px solid #eee;">
      <p style="margin:0;color:#bbb;font-size:12px;">Sent automatically · Zimyo Attendance Bot</p>
    </div>
  </div>
</body>
</html>"""
    send_email(subject, html)


# ─────────────────────────────────────────────────────────────────────────────
# Guards
# ─────────────────────────────────────────────────────────────────────────────

def is_weekend() -> bool:
    weekday = date.today().weekday()
    if weekday >= 5:
        day_names = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
        log.info("🏖️  Today is %s — no attendance needed.", day_names[weekday])
        return True
    return False


def is_skip_day() -> bool:
    today_str = date.today().isoformat()
    if today_str in SKIP_DATES:
        log.info("📅  Today (%s) is in SKIP_DATES — skipping.", today_str)
        return True
    return False


# ─────────────────────────────────────────────────────────────────────────────
# Zimyo API
# ─────────────────────────────────────────────────────────────────────────────

def login() -> str:
    payload = {
        "otp_type":    "email",
        "login_type":  "email_address",
        "customer_id": "",
        "username":    USERNAME,
        "password":    PASSWORD,
    }
    headers = {**BASE_HEADERS, "app_lang": "en", "app_name": "Account"}
    headers.pop("access-control-allow-origin", None)

    log.info("🔐  Logging in as %s …", USERNAME)
    resp = requests.post(LOGIN_URL, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()

    data  = resp.json()
    token = data.get("token") or (data.get("data") or {}).get("token")
    if not token:
        raise RuntimeError(f"Token not found in login response: {data}")

    log.info("✅  Login successful.")
    return token


def get_status(token: str) -> dict:
    headers = {**BASE_HEADERS, "token": token}
    resp = requests.post(STATUS_URL, headers=headers, json={"EMP_ID": EMP_ID}, timeout=30)
    resp.raise_for_status()
    return resp.json()


def do_clock(token: str, action: str) -> dict:
    today   = date.today().strftime("%Y-%m-%d")
    headers = {**BASE_HEADERS, "token": token}
    payload = {"EMP_ID": EMP_ID, "SOURCE": "Mobile", "DATE": today, "PLACE": PLACE}

    log.info("🕐  Sending %s for EMP_ID=%s on %s …", action.upper(), EMP_ID, today)
    resp = requests.post(CLOCK_URL, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()

    data = resp.json()
    log.info("Response: %s", json.dumps(data, indent=2))
    return data


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    valid_commands = ("clock-in", "clock-out", "status")
    if len(sys.argv) < 2 or sys.argv[1] not in valid_commands:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1]

    # ── STATUS ────────────────────────────────────────────────────────────────
    if command == "status":
        token  = login()
        status = get_status(token)
        print(json.dumps(status, indent=2))
        return

    # ── Guards ────────────────────────────────────────────────────────────────
    if is_weekend():
        sys.exit(0)
    if is_skip_day():
        sys.exit(0)

    if not USERNAME or not PASSWORD or EMP_ID == 0:
        log.error("Missing credentials — set ZIMYO_USERNAME, ZIMYO_PASSWORD, ZIMYO_EMP_ID")
        sys.exit(1)

    # ── Get scheduled punch time ──────────────────────────────────────────────
    target_h, target_m = get_punch_time(command)

    # ── Wait until scheduled time (IST) ──────────────────────────────────────
    # Convert current UTC time to IST for comparison
    now_utc = datetime.utcnow()
    now_ist = now_utc + IST_OFFSET

    target_ist = now_ist.replace(hour=target_h, minute=target_m, second=0, microsecond=0)
    wait_sec   = (target_ist - now_ist).total_seconds()

    if wait_sec > 0:
        log.info("⏳  Waiting %.0f s (%.1f min) until %02d:%02d IST …",
                 wait_sec, wait_sec / 60, target_h, target_m)
        time.sleep(wait_sec)
    else:
        log.info("⚡  Scheduled time already passed — running immediately.")

    # ── Execute ───────────────────────────────────────────────────────────────
    now_ist      = datetime.utcnow() + IST_OFFSET
    action_label = "CLOCK-IN ✅" if command == "clock-in" else "CLOCK-OUT 🏁"
    day_full     = now_ist.strftime("%A, %B %d, %Y")
    time_str     = now_ist.strftime("%I:%M %p")
    subject      = f"{action_label} — {time_str} | {day_full}"

    try:
        token  = login()
        result = do_clock(token, command)
        msg    = result.get("message") or result.get("msg") or "Done"

        log.info("\n✅  %s — %s", command.upper(), msg)

        html = build_email_html(
            action   = action_label,
            time_str = time_str,
            day_full = day_full,
            emp_id   = EMP_ID,
            status   = msg,
            location = "Noida Electronic City, Sector 62, UP",
            success  = True,
        )
        send_email(subject, html)

    except requests.HTTPError as exc:
        err = f"HTTP {exc.response.status_code}: {exc.response.text}"
        log.error("❌  API call failed — %s", err)
        send_failure_email(command, err)
        sys.exit(1)

    except requests.RequestException as exc:
        err = str(exc)
        log.error("❌  Network error — %s", err)
        send_failure_email(command, err)
        sys.exit(1)

    except Exception as exc:
        err = str(exc)
        log.error("❌  Unexpected error — %s", err)
        send_failure_email(command, err)
        sys.exit(1)


if __name__ == "__main__":
    main()