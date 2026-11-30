"""Helpers that resolve a user's location and current environmental conditions."""
from __future__ import annotations

from app.config import settings
from app.services import air_quality_service as aqs


def user_location(user) -> tuple[dict, str | None]:
    h = getattr(user, "household", None) if user else None
    if h and h.latitude is not None and h.longitude is not None:
        return {"name": h.city or f"{h.latitude:.2f}, {h.longitude:.2f}", "latitude": h.latitude,
                "longitude": h.longitude, "is_default": False}, h.timezone
    return {"name": settings.default_city, "latitude": settings.default_lat, "longitude": settings.default_lon,
            "is_default": True}, None


async def conditions_for(user, lat: float | None = None, lon: float | None = None, name: str | None = None):
    if lat is not None and lon is not None:
        location, tz = {"name": name or f"{lat:.3f}, {lon:.3f}", "latitude": lat, "longitude": lon, "is_default": False}, None
    else:
        location, tz = user_location(user)
    bundle = await aqs.get_bundle(location["latitude"], location["longitude"], tz)
    current = aqs.build_current(bundle, location)
    forecast = aqs.build_forecast(bundle, 48)
    return location, bundle, current, forecast


def local_date(bundle: dict) -> str:
    return aqs.local_now(bundle).strftime("%Y-%m-%d")
