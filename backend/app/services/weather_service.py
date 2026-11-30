"""Weather data via Open-Meteo Forecast API (free, no key)."""
import logging

from app.config import settings
from app.services import cache
from app.services.http import client

log = logging.getLogger(__name__)
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


async def fetch_weather(lat: float, lon: float) -> dict:
    """Return raw Open-Meteo weather payload (current + hourly). Raises on failure."""
    key = f"wx:{lat:.2f}:{lon:.2f}"
    if (hit := cache.get(key)) is not None:
        return hit
    params = {
        "latitude": lat, "longitude": lon, "timezone": "auto", "wind_speed_unit": "kmh",
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,wind_direction_10m,weather_code",
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation_probability",
        "past_days": 1, "forecast_days": 2,
    }
    resp = await client().get(FORECAST_URL, params=params)
    resp.raise_for_status()
    data = resp.json()
    cache.set(key, data, settings.cache_ttl_seconds)
    return data
