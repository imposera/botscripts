#!/data/data/com.termux/files/usr/bin/bash

# =========================
# CONFIG
# =========================
HOME_LAT=-36.30
HOME_LON=145.90

ROOM_ID="!VJAiaFLaigqALBDpwh:matrix.org"
MATRIX_TOKEN="$MATRIX_TOKEN"
source ~/.config/probe_env
# =========================
# MODE HANDLING
# =========================
MODE="both"

if [ "$1" == "-q" ]; then
    MODE="local"
elif [ "$1" == "-m" ]; then
    MODE="matrix"
fi

if [ "$1" == "--json" ]; then
    MODE="json"
fi

# =========================
# GET LOCATION
# =========================
LOC=$(termux-location)
LAT=$(echo "$LOC" | jq '.latitude')
LON=$(echo "$LOC" | jq '.longitude')

if [ -z "$LAT" ] || [ "$LAT" == "null" ]; then
    echo "Location unavailable."
    exit 1
fi

# =========================
# DISTANCE CALC (Python safe)
# =========================
DIST=$(python3 - <<EOF
import math
lat1=float($HOME_LAT)
lon1=float($HOME_LON)
lat2=float($LAT)
lon2=float($LON)

R=6371
phi1=math.radians(lat1)
phi2=math.radians(lat2)
dphi=math.radians(lat2-lat1)
dlambda=math.radians(lon2-lon1)

a=math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
dist=2*R*math.atan2(math.sqrt(a), math.sqrt(1-a))
print(round(dist,1))
EOF
)

# =========================
# BAND CLASSIFICATION
# =========================
if (( $(echo "$DIST <= 20" | bc -l) )); then
    BAND="🏠 HOME"
elif (( $(echo "$DIST <= 50" | bc -l) )); then
    BAND="🟡 NEAR_FIELD"
elif (( $(echo "$DIST <= 150" | bc -l) )); then
    BAND="🟠 REGIONAL"
else
    BAND="🔴 DISTANT"
fi

# =========================
# FETCH LOCAL WEATHER
# =========================
WEATHER_JSON=$(curl -s \
"https://api.open-meteo.com/v1/forecast?latitude=${LAT}&longitude=${LON}&current_weather=true")

TEMP=$(echo "$WEATHER_JSON" | jq '.current_weather.temperature')
WIND=$(echo "$WEATHER_JSON" | jq '.current_weather.windspeed')
DIR=$(echo "$WEATHER_JSON" | jq '.current_weather.winddirection')

TEMP=$(printf "%.1f" "$TEMP")
WIND=$(printf "%.0f" "$WIND")

# =========================
# FETCH HOME WEATHER
# =========================
HOME_JSON=$(curl -s \
"https://api.open-meteo.com/v1/forecast?latitude=${HOME_LAT}&longitude=${HOME_LON}&current_weather=true")

HOME_TEMP=$(echo "$HOME_JSON" | jq '.current_weather.temperature')

# =========================
# DELTA CALCULATION (Python safe)
# =========================
DELTA=$(python3 - <<EOF
local=float($TEMP)
home=float($HOME_TEMP)
diff=round(local-home,1)
if diff > 0:
    print(f"+{diff}")
else:
    print(diff)
EOF
)

# =========================
# DEGREE → COMPASS (Python safe)
# =========================
COMPASS=$(python3 - <<EOF
deg=float($DIR)
dirs=["N","NNE","NE","ENE","E","ESE","SE","SSE",
      "S","SSW","SW","WSW","W","WNW","NW","NNW"]
idx=int((deg/22.5)+0.5) % 16
print(dirs[idx])
EOF
)

# =========================
# FORMAT MESSAGE
# =========================
TIME=$(date +"%H:%M")

MESSAGE="🛫 Field Probe
${BAND}
📏 ${DIST} km from Boxwood

🌡 ${TEMP}°C
Δ ${DELTA}°C vs Boxwood
🌬 ${WIND} km/h ${COMPASS} (${DIR}°)
🕒 ${TIME}"

if [ "$MODE" == "json" ]; then
    jq -n \
      --arg band "$BAND" \
      --arg dist "$DIST" \
      --arg temp "$TEMP" \
      --arg home "$HOME_TEMP" \
      --arg delta "$DELTA" \
      --arg wind "$WIND" \
      --arg dir "$DIR" \
      --arg compass "$COMPASS" \
      --arg time "$TIME" \
      '{
        band: $band,
        distance_km: ($dist|tonumber),
        temp_local: ($temp|tonumber),
        temp_home: ($home|tonumber),
        delta: ($delta|tonumber),
        wind_kmh: ($wind|tonumber),
        wind_dir_deg: ($dir|tonumber),
        wind_dir_compass: $compass,
        time: $time
      }'
    exit 0
fi

# =========================
# LOCAL PRINT
# =========================
if [ "$MODE" == "both" ] || [ "$MODE" == "local" ]; then
    echo ""
    echo "$MESSAGE"
    echo ""
fi

# =========================
# MATRIX POST
# =========================
if [ "$MODE" == "both" ] || [ "$MODE" == "matrix" ]; then
    JSON=$(jq -n --arg body "$MESSAGE" \
      '{msgtype:"m.text", body:$body}')

    curl -s -X POST \
    "https://matrix.org/_matrix/client/r0/rooms/${ROOM_ID}/send/m.room.message" \
    -H "Authorization: Bearer ${MATRIX_TOKEN}" \
    -H "Content-Type: application/json" \
    -d "$JSON" >/dev/null
fi
