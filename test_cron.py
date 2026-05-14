#!/usr/bin/env python3
"""
test_cron.py
-------------
Lightweight script to verify GitHub Actions cron is firing correctly.
Prints a timestamped message — check the Actions tab to confirm it ran.
"""

from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))

now_utc = datetime.now(timezone.utc)
now_ist = now_utc.astimezone(IST)

print("=" * 50)
print("✅  Cron trigger is working!")
print(f"    UTC : {now_utc.strftime('%Y-%m-%d %H:%M:%S')} UTC")
print(f"    IST : {now_ist.strftime('%Y-%m-%d %H:%M:%S')} IST")
print(f"    Day : {now_ist.strftime('%A')}")
print("=" * 50)
print("Once you see this running every 5 min in the")
print("Actions tab, delete test_cron.yml and test_cron.py")