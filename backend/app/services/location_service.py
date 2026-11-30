"""Geocoding via Open-Meteo Geocoding API and reverse geocoding via OpenStreetMap Nominatim."""
import logging

from app.services import cache
from app.services.http import client

log = logging.getLogger(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"


async def search(query: str, count: int = 6) -> list[dict]:
    query = query.strip()
    if len(query) < 2:
        return []
    key = f"geo:{query.lower()}:{count}"
    if (hit := cache.get(key)) is not None:
        return hit
    try:
        resp = await client().get(GEOCODE_URL, params={"name": query, "count": count, "language": "en", "format": "json"})
        resp.raise_for_status()
        results = [
            {
                "name": r.get("name"),
                "admin1": r.get("admin1"),
                "country": r.get("country"),
                "latitude": r.get("latitude"),
                "longitude": r.get("longitude"),
                "timezone": r.get("timezone"),
                "label": ", ".join([p for p in [r.get("name"), r.get("admin1"), r.get("country")] if p]),
            }
            for r in resp.json().get("results", []) or []
        ]
    except Exception as exc:  # network / parse
        log.warning("Geocoding failed for %r: %s", query, exc)
        return []
    cache.set(key, results, 86400)
    return results


async def reverse(lat: float, lon: float) -> dict:
    key = f"rev:{lat:.3f}:{lon:.3f}"
    if (hit := cache.get(key)) is not None:
        return hit
    result = {"name": f"{lat:.3f}, {lon:.3f}", "latitude": lat, "longitude": lon}
    try:
        resp = await client().get(REVERSE_URL, params={"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 10})
        resp.raise_for_status()
        addr = resp.json().get("address", {})
        name = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("county") or addr.get("state_district")
        if name:
            result["name"] = name
            result["country"] = addr.get("country")
            result["admin1"] = addr.get("state")
    except Exception as exc:
        log.warning("Reverse geocoding failed: %s", exc)
    cache.set(key, result, 86400)
    return result
