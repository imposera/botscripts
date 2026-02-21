#!/usr/bin/env python3

from datetime import datetime
from astral import LocationInfo
from astral.sun import sun
import subprocess
import json
import os
import requests

# =========================
# CONFIG
# =========================

HOME_LAT = -36.30
HOME_LON = 145.90
TIMEZONE = "Australia/Melbourne"

ROOM_ID = "!VJAiaFLaigqALBDpwh:matrix.org"
MATRIX_TOKEN = os.environ.get("MATRIX_TOKEN")

COLLECTOR_FILE = os.path.expanduser(
    "~/collector/dawn_weather_log.jsonl"
)

FLAG_FILE = os.path.expanduser(
    "~/.dawn_probe_last_run"
)

# =========================
# CIVIL DAWN CALC
# =========================

def get_civil_dawn():
    city = LocationInfo(
        latitude=HOME_LAT,
        longitude=HOME_LON,
        timezone=TIMEZONE
    )

    s = sun(city.observer, date=datetime.now(), tzinfo=city.timezone)
    return s["dawn"]

# =========================
# RUN PROBE
# =========================

def get_probe_data():
    result = subprocess.check_output(
        ["probe", "--json"],
        stderr=subprocess.DEVNULL,
        timeout=10
    ).decode("utf-8")

    return json.loads(result)

# =========================
# MATRIX POST
# =========================

def post_matrix(message):
    url = f"https://matrix.org/_matrix/client/r0/rooms/{ROOM_ID}/send/m.room.message"

    headers = {
        "Authorization": f"Bearer {MATRIX_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "msgtype": "m.text",
        "body": message
    }

    requests.post(url, headers=headers, json=payload)

# =========================
# MAIN
# =========================

def main():
    now = datetime.now()
    dawn = get_civil_dawn()

    # within 5 minutes window
    if abs((now - dawn).total_seconds()) > 300:
        return

    today = now.strftime("%Y-%m-%d")

    # prevent double-run
    if os.path.exists(FLAG_FILE):
        with open(FLAG_FILE) as f:
            if f.read().strip() == today:
                return

    data = get_probe_data()

    # Store JSON line for collector
    os.makedirs(os.path.dirname(COLLECTOR_FILE), exist_ok=True)

    with open(COLLECTOR_FILE, "a") as f:
        f.write(json.dumps(data) + "\n")

    # Format Matrix message
    message = (
        "🌅 Civil Dawn Baseline\n"
        f"{data['band']}\n"
        f"🌡 {data['temp_local']}°C "
        f"(Δ {data['delta']}°C)\n"
        f"🌬 {data['wind_kmh']} km/h "
        f"{data['wind_dir_compass']}\n"
        f"📏 {data['distance_km']} km from Boxwood"
    )

    post_matrix(message)

    # mark run
    with open(FLAG_FILE, "w") as f:
        f.write(today)

if __name__ == "__main__":
    main()
