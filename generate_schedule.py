#!/usr/bin/env python3
"""
generate_schedule.py
---------------------
Generates a random weekly attendance schedule for Mon–Fri
and commits it to the repo as schedule.json.

Run every Monday by generate_schedule.yml workflow.

Clock-in  window : 11:30 AM – 01:00 PM IST
Clock-out window : clock-in + 5h30m  to  clock-in + 6h30m  (natural variation)
"""

import json
import os
import random
import subprocess
from datetime import date, timedelta


MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")

# ── Week calculation ──────────────────────────────────────────────────────────
today      = date.today()
# Find this week's Monday (or next Monday if run on weekend)
days_since_monday = today.weekday()
monday     = today - timedelta(days=days_since_monday)

# ── Time windows (minutes since midnight, IST) ────────────────────────────────
CLOCK_IN_START  = 11 * 60 + 30   # 11:30 AM
CLOCK_IN_END    = 13 * 60 +  0   # 01:00 PM

CLOCK_OUT_MIN_GAP = 5 * 60 + 0   # 5h00m
CLOCK_OUT_MAX_GAP = 5 * 60 + 30  # 5h30m

SKIP_DATES = [
    d.strip()
    for d in os.environ.get("SKIP_DATES", "").split(",")
    if d.strip()
]


def minutes_to_hhmm(total_minutes: int) -> str:
    return f"{total_minutes // 60:02d}:{total_minutes % 60:02d}"


def generate_week_schedule() -> dict:
    schedule = {}
    week_label = monday.strftime("W%W-%Y")

    for i in range(5):  # Mon=0 to Fri=4
        day = monday + timedelta(days=i)
        day_str = day.isoformat()

        if day_str in SKIP_DATES:
            schedule[day_str] = {"skip": True, "reason": "SKIP_DATES"}
            continue

        # Random clock-in within window
        clock_in_min  = random.randint(CLOCK_IN_START, CLOCK_IN_END)

        # Random clock-out: clock-in + random gap between min and max
        gap           = random.randint(CLOCK_OUT_MIN_GAP, CLOCK_OUT_MAX_GAP)
        clock_out_min = clock_in_min + gap

        schedule[day_str] = {
            "skip":      False,
            "clock_in":  minutes_to_hhmm(clock_in_min),
            "clock_out": minutes_to_hhmm(clock_out_min),
        }

        print(f"  {day.strftime('%A'):9s}  {day_str}  "
              f"in={minutes_to_hhmm(clock_in_min)}  "
              f"out={minutes_to_hhmm(clock_out_min)}  "
              f"(gap={gap//60}h{gap%60:02d}m)")

    return {"week": week_label, "generated_on": today.isoformat(), "schedule": schedule}


def commit_schedule(data: dict) -> None:
    with open("schedule.json", "w") as f:
        json.dump(data, f, indent=2)
    print("\n📝  schedule.json written.")

    subprocess.run(["git", "config", "user.email", MAIL_USERNAME], check=True)
    subprocess.run(["git", "config", "user.name",  "Neeraj"],   check=True)
    subprocess.run(["git", "add", "schedule.json"],                          check=True)

    result = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        capture_output=True
    )
    if result.returncode == 0:
        print("ℹ️   No changes to commit — schedule unchanged.")
        return

    subprocess.run(
        ["git", "commit", "-m", f"chore: generate schedule for {data['week']}"],
        check=True
    )
    subprocess.run(["git", "push"], check=True)
    print("✅  schedule.json committed and pushed.")


if __name__ == "__main__":
    print(f"📅  Generating schedule for week of {monday.isoformat()} …\n")
    data = generate_week_schedule()
    commit_schedule(data)
    print(f"\n🗓️   Week: {data['week']}")
    print(json.dumps(data["schedule"], indent=2))