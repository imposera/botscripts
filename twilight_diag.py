#!/usr/bin/env python3

from datetime import datetime
from zoneinfo import ZoneInfo
from astral import LocationInfo
from astral.sun import sun

# ========= CONFIG =========
LAT = -36.52
LON = 145.80
TIMEZONE = "Australia/Melbourne"
WINDOW_SECONDS = 900  # must match twilight_probe
# ==========================

tz = ZoneInfo(TIMEZONE)
now = datetime.now(tz)

loc = LocationInfo(latitude=LAT, longitude=LON)
s = sun(loc.observer, date=now.date(), tzinfo=tz)

dawn = s["dawn"]
dusk = s["dusk"]

sec_to_dawn = (now - dawn).total_seconds()
sec_to_dusk = (now - dusk).total_seconds()

def window_status(seconds):
    if abs(seconds) <= WINDOW_SECONDS:
        return "🟢 INSIDE WINDOW"
    elif seconds < 0:
        return "🔵 BEFORE"
    else:
        return "🟡 AFTER"

print("\n🌅 Twilight Diagnostic\n")
print("Now:           ", now)
print("Dawn:          ", dawn)
print("Dusk:          ", dusk)
print()
print(f"Seconds from dawn: {int(sec_to_dawn)}  → {window_status(sec_to_dawn)}")
print(f"Seconds from dusk: {int(sec_to_dusk)}  → {window_status(sec_to_dusk)}")
print()
print("Window size:", WINDOW_SECONDS, "seconds")
print()
