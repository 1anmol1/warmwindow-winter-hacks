"""Optional live weather context via Open-Meteo using coarse venue coordinates.

Never tracks exact visitor addresses, never blocks core booking functionality,
and always labels data source, freshness, and limitations honestly.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Tuple

import httpx

from .config import settings

logger = logging.getLogger(__name__)

_CACHE_TTL_SECONDS = 900  # 15 minutes
_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_lock = threading.Lock()

# WMO weather interpretation codes (subset for clear plain-language display)
_WMO_CODES: Dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Light snow",
    73: "Moderate snow",
    80: "Rain showers",
    95: "Thunderstorm",
}


def _unavailable_payload(city: str, reason: str) -> Dict[str, Any]:
    return {
        "available": False,
        "source": "Open-Meteo (unavailable)",
        "is_live": False,
        "city": city,
        "temperature_c": None,
        "apparent_temperature_c": None,
        "condition": "Weather context unavailable",
        "humidity_pct": None,
        "wind_kmh": None,
        "updated_at": None,
        "reason": reason,
        "guidance": "Indoor waiting recommendations continue using venue capacity and arrival buffer only.",
        "disclaimer": "General weather context only — not medical advice or a safety guarantee.",
    }


def fetch_venue_weather(venue_id: str, city: str, lat: float, lon: float) -> Dict[str, Any]:
    """Fetch current coarse city weather with strict timeout and TTL cache."""
    if not settings.weather_enabled:
        return _unavailable_payload(city, "Weather lookups disabled by configuration.")

    now = time.time()
    with _lock:
        cached = _cache.get(venue_id)
        if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
            return cached[1]

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat:.2f}&longitude={lon:.2f}"
        "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m"
        "&timezone=Asia%2FKolkata"
    )
    try:
        with httpx.Client(timeout=settings.weather_timeout_seconds) as client:
            resp = client.get(url, headers={"User-Agent": "WarmWindow-WinterHacks-Prototype/2.0"})
            resp.raise_for_status()
            data = resp.json()
        current = data.get("current") or {}
        temp = current.get("temperature_2m")
        feels = current.get("apparent_temperature")
        code = int(current.get("weather_code", -1))
        condition = _WMO_CODES.get(code, "Variable winter weather")
        humidity = current.get("relative_humidity_2m")
        wind = current.get("wind_speed_10m")

        guidance = "Standard indoor waiting coordination active."
        chilly = False
        if isinstance(feels, (int, float)):
            if feels <= 12:
                chilly = True
                guidance = "Cool/cold conditions reported nearby. Prefer arriving close to your confirmed window to limit outdoor waiting."
            elif feels <= 18:
                chilly = True
                guidance = "Crisp winter air reported nearby. Lower-occupancy indoor windows can reduce waiting outside."
        if code in (45, 48):
            chilly = True
            guidance = "Fog reported in the area. Allow a small extra travel buffer so your indoor seat stays held."

        payload: Dict[str, Any] = {
            "available": True,
            "source": "Open-Meteo",
            "source_url": "https://open-meteo.com/",
            "is_live": True,
            "city": city,
            "temperature_c": temp,
            "apparent_temperature_c": feels,
            "condition": condition,
            "weather_code": code,
            "humidity_pct": humidity,
            "wind_kmh": wind,
            "is_chilly": chilly,
            "forecast_period": "Current observation (coarse venue city area)",
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "guidance": guidance,
            "disclaimer": "General weather context only — not medical advice or a safety guarantee. Source: Open-Meteo (CC BY 4.0).",
        }
    except Exception as exc:
        logger.warning("Weather lookup failed for %s: %s", venue_id, exc.__class__.__name__)
        payload = _unavailable_payload(city, "Could not reach Open-Meteo right now.")

    with _lock:
        _cache[venue_id] = (now, payload)
    return payload
