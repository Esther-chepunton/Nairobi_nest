import math
from datetime import datetime, timedelta, timezone

import requests
from flask import Blueprint, current_app, jsonify, request

weather_bp = Blueprint("weather", __name__)

NAIROBI_TZ = timezone(timedelta(hours=3))
# Nairobi's two rainy seasons: the long rains (Mar-May) and the short rains (Oct-Dec).
RAINY_MONTHS = {3, 4, 5, 10, 11, 12}


def simulated_weather(now=None):
    """Plausible Nairobi weather for demo mode: daily temperature curve, afternoon
    showers in the rainy seasons. Deterministic for a given hour, so it doesn't flicker."""
    now = now or datetime.now(NAIROBI_TZ)
    hour = now.hour
    # Coolest around 02:00 (~13 C), warmest around 14:00 (~25 C).
    temp = 19 + 6 * math.sin((hour - 8) / 24 * 2 * math.pi)
    if now.month in (6, 7, 8):
        temp -= 2.5  # cool, overcast June-August
    rainy_day = now.month in RAINY_MONTHS and (now.day * 7 + now.month) % 3 != 0
    if rainy_day and 14 <= hour <= 19:
        condition, description, temp = "rain", "Afternoon showers", temp - 3
    elif now.month in (6, 7, 8) or (rainy_day and hour < 14):
        condition, description = "clouds", "Mostly cloudy"
    else:
        condition, description = "clear", "Clear skies" if hour < 18 else "Clear evening"
    return {
        "condition": condition,
        "description": description,
        "temp_c": round(temp),
        "is_rainy": condition == "rain",
        "source": "simulated",
    }


@weather_bp.route("/weather", methods=["GET"])
def get_weather():
    lat = request.args.get("lat", -1.286389)
    lon = request.args.get("lon", 36.817223)
    api_key = current_app.config.get("OPENWEATHER_API_KEY")

    if current_app.config.get("DEMO_MODE"):
        return jsonify(simulated_weather()), 200

    if not api_key:
        return jsonify({
            "condition": "clear",
            "description": "Clear skies",
            "temp_c": 22,
            "is_rainy": False,
            "source": "default",
        }), 200

    try:
        url = "https://api.openweathermap.org/data/2.5/weather"
        resp = requests.get(
            url,
            params={"lat": lat, "lon": lon, "appid": api_key, "units": "metric"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        main = data.get("weather", [{}])[0]
        condition = main.get("main", "Clear").lower()
        is_rainy = condition in ("rain", "drizzle", "thunderstorm")
        return jsonify({
            "condition": condition,
            "description": main.get("description", ""),
            "temp_c": round(data.get("main", {}).get("temp", 22)),
            "is_rainy": is_rainy,
            "source": "openweather",
        }), 200
    except Exception:
        return jsonify({
            "condition": "clear",
            "description": "Weather unavailable",
            "temp_c": 22,
            "is_rainy": False,
            "source": "fallback",
        }), 200
