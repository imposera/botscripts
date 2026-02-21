#!/usr/bin/env python3

import json
import os
import subprocess
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from astral import LocationInfo
from astral.sun import sun
from pathlib import Path

# ==========================
# CONFIG
# ==========================

HOME_LAT = -36.52
HOME_LON = 145.80
TIMEZONE = "Australia/Melbourne"

WINDOW_SECONDS = 900  # 15 min window
STATE_FILE = Path.home() / "twilight_state.json"
EVENT_FILE = Path.home() / "botlab/minical/events.json"

# ==========================
# TIME UTIL
# ==========================

def get_twilight(lat, lon, date_obj):
    tz = ZoneInfo(TIMEZONE)
    loc = LocationInfo(latitude=lat, longitude=lon)
    s = sun(loc.observer, date=date_obj, tzinfo=tz)
    return s["dawn"], s["dusk"]

# ==========================
# PROBE
# ==========================

def get_probe_data():
    out = subprocess.check_output(
        ["probe", "--json"],
        stderr=subprocess.DEVNULL,
        timeout=15
    ).decode("utf-8")
    return json.loads(out)

# ==========================
# EVENTS
# ==========================

def load_events():
    if not EVENT_FILE.exists():
        return []
    with open(EVENT_FILE) as f:
        return json.load(f).get("events", [])

def resolve_event_time(event):
    if not event.get("time_anchor"):
        return None

    event_date = datetime.fromisoformat(event["date"]).date()
    dawn, dusk = get_twilight(event["lat"], event["lon"], event_date)

    if event["time_anchor"] == "CIVIL_DAWN":
        base = dawn
    elif event["time_anchor"] == "CIVIL_DUSK":
        base = dusk
    else:
        return None

    offset = timedelta(minutes=event.get("offset_minutes", 0))
    return base + offset

# ==========================
# WEATHER FORECAST (Simple)
# ==========================

def get_forecast(lat, lon):
    try:
        out = subprocess.check_output(
            ["probe", "--forecast", str(lat), str(lon)],
            stderr=subprocess.DEVNULL,
            timeout=15
        ).decode("utf-8")
        return out.strip()
    except:
        return None

# ==========================
# MATRIX
# ==========================

def matrix_post(message):
    room_id = os.environ.get("ROOM_ID")
    token = os.environ.get("MATRIX_TOKEN")
    if not room_id or not token:
        return

    payload = json.dumps({
        "msgtype": "m.text",
        "body": message
    })

    subprocess.run([
        "curl",
        "-s",
        "-X", "POST",
        f"https://matrix.org/_matrix/client/r0/rooms/{room_id}/send/m.room.message",
        "-H", f"Authorization: Bearer {token}",
        "-H", "Content-Type: application/json",
        "-d", payload
    ], stdout=subprocess.DEVNULL)

# ==========================
# STATE MEMORY
# ==========================

def load_state():
    if not STATE_FILE.exists():
        return {}
    with open(STATE_FILE) as f:
        return json.load(f)

def save_state(data):
    with open(STATE_FILE, "w") as f:
        json.dump(data, f)

# ==========================
# FORMATTERS
# ==========================

def format_dawn(data):
    return (
        "🌅 Civil Dawn – Boxwood\n\n"
        f"📍 {data['distance_km']} km from Boxwood\n"
        f"🌡 {data['temp_local']}°C\n"
        f"Δ {data['delta']}°C vs Boxwood\n"
        f"🌬 {data['wind_kmh']} km/h {data['wind_dir_compass']}\n"
    )

def format_dusk_preview(events):
    msg = "🌇 Dusk Preview — Tomorrow\n\n"
    for e in events:
        msg += f"📆 {e['title']}\n"
        msg += f"📍 {e['location_name']}\n"

        resolved = resolve_event_time(e)
        if resolved:
            msg += f"🕒 {resolved.strftime('%H:%M')} ({e['time_anchor']} +{e.get('offset_minutes',0)}m)\n"

        forecast = get_forecast(e["lat"], e["lon"])
        if forecast:
            msg += f"🌤 {forecast}\n"

        if e.get("objective"):
            msg += f"🎯 {e['objective']}\n"

        msg += "\n"
    return msg.strip()

# ==========================
# MAIN
# ==========================

def main():
    tz = ZoneInfo(TIMEZONE)
    now = datetime.now(tz)
    today = now.date()

    dawn, dusk = get_twilight(HOME_LAT, HOME_LON, today)
    state = load_state()

    # Dawn
    if abs((now - dawn).total_seconds()) <= WINDOW_SECONDS:
        if state.get("last") != "dawn":
            try:
                data = get_probe_data()
                matrix_post(format_dawn(data))
                save_state({"last": "dawn"})
            except:
                pass
        return

    # Dusk
    if abs((now - dusk).total_seconds()) <= WINDOW_SECONDS:
        if state.get("last") != "dusk":
            tomorrow = today + timedelta(days=1)
            events = [e for e in load_events() if e["date"] == tomorrow.isoformat()]
            if events:
                matrix_post(format_dusk_preview(events))
            save_state({"last": "dusk"})
        return

    # Reset state outside windows
    if state.get("last"):
        save_state({})

if __name__ == "__main__":
    main()
