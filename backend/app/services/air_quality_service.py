"""Air quality data with a provider abstraction.

Providers return a normalised *bundle*:
    {
      "timezone": str, "utc_offset_seconds": int,
      "current": {"time", "aqi", "pm2_5", "pm10", "no2", "o3", "co", "so2"},
      "hourly": [{"time", "aqi", "pm2_5", "pm10"}],   # past 7 days + ~3 days forecast, local time
      "source": {"provider", "is_demo", "kind", "fetched_at", "note"}
    }

`OpenMeteoProvider` is live (CAMS atmospheric model via Open-Meteo, no API key).
`DemoProvider` produces clearly-labelled *simulated* data used only when demo mode is on or the
live provider fails (and ALLOW_DEMO_FALLBACK=true). Simulated data is always flagged is_demo=True.
Another authoritative source (e.g. a national monitoring-station API) can be added by
implementing `AirQualityProvider.fetch_bundle` and registering it in `_providers`.
"""
from __future__ import annotations

import asyncio
import logging
import math
import random
from datetime import datetime, timedelta, timezone
from typing import Protocol
from zoneinfo import ZoneInfo

from app.config import settings
from app.services import cache
from app.services.http import client
from app.services.weather_service import fetch_weather
from app.utils.aqi import (AQI_STANDARD, advisory_for, aqi_from_pm10, aqi_from_pm25, category_dict,
                           scale_definition, weather_description)

log = logging.getLogger(__name__)

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AirQualityProvider(Protocol):
    name: str

    async def fetch_bundle(self, lat: float, lon: float, tz_hint: str | None) -> dict: ...

    async def fetch_points(self, points: list[tuple[float, float]]) -> list[dict]: ...


# --------------------------------------------------------------------------- live provider
class OpenMeteoProvider:
    name = "Open-Meteo Air Quality API (CAMS model)"

    async def fetch_bundle(self, lat: float, lon: float, tz_hint: str | None) -> dict:
        params = {
            "latitude": lat, "longitude": lon, "timezone": "auto",
            "current": "us_aqi,pm2_5,pm10,nitrogen_dioxide,ozone,carbon_monoxide,sulphur_dioxide",
            "hourly": "us_aqi,pm2_5,pm10",
            "past_days": 7, "forecast_days": 3,
        }
        resp = await client().get(AQ_URL, params=params)
        resp.raise_for_status()
        raw = resp.json()
        cur = raw.get("current") or {}
        h = raw.get("hourly") or {}
        hourly = []
        for i, t in enumerate(h.get("time", [])):
            aqi = _safe(h.get("us_aqi"), i)
            pm25 = _safe(h.get("pm2_5"), i)
            pm10 = _safe(h.get("pm10"), i)
            if aqi is None and pm25 is None:
                continue
            hourly.append({"time": t, "aqi": aqi, "pm2_5": pm25, "pm10": pm10})
        if cur.get("us_aqi") is None and cur.get("pm2_5") is None:
            raise ValueError("Open-Meteo returned no current air quality values")
        current = {
            "time": cur.get("time"),
            "aqi": cur.get("us_aqi"),
            "pm2_5": cur.get("pm2_5"), "pm10": cur.get("pm10"),
            "no2": cur.get("nitrogen_dioxide"), "o3": cur.get("ozone"),
            "co": cur.get("carbon_monoxide"), "so2": cur.get("sulphur_dioxide"),
        }
        if current["aqi"] is None:
            current["aqi"] = max(aqi_from_pm25(current["pm2_5"] or 0), aqi_from_pm10(current["pm10"] or 0))
        return {
            "timezone": raw.get("timezone") or "UTC",
            "timezone_abbreviation": raw.get("timezone_abbreviation"),
            "utc_offset_seconds": raw.get("utc_offset_seconds", 0),
            "current": current,
            "hourly": hourly,
            "source": {
                "provider": self.name, "is_demo": False,
                "kind": "Modelled estimate (CAMS atmospheric model), not a ground-station reading",
                "fetched_at": _now_iso(), "note": None,
            },
        }

    async def fetch_points(self, points: list[tuple[float, float]]) -> list[dict]:
        params = {
            "latitude": ",".join(f"{p[0]:.4f}" for p in points),
            "longitude": ",".join(f"{p[1]:.4f}" for p in points),
            "current": "us_aqi,pm2_5,pm10", "timezone": "auto",
        }
        resp = await client().get(AQ_URL, params=params)
        resp.raise_for_status()
        data = resp.json()
        items = data if isinstance(data, list) else [data]
        out = []
        for item in items:
            c = item.get("current") or {}
            out.append({"aqi": c.get("us_aqi"), "pm2_5": c.get("pm2_5"), "pm10": c.get("pm10"), "time": c.get("time")})
        return out


# --------------------------------------------------------------------------- demo provider
class DemoProvider:
    """Deterministic, clearly-labelled SIMULATED winter-smog data for demos/offline use."""
    name = "BreatheSafe demo dataset (simulated)"

    def __init__(self, reason: str | None = None):
        self.reason = reason

    @staticmethod
    def _pm25_at(dt: datetime, lat: float, lon: float) -> float:
        # Winter smog pattern: morning (8-10h) and late-evening (21-01h) peaks, afternoon dip.
        h = dt.hour + dt.minute / 60
        diurnal = 0.75 + 0.35 * math.exp(-((h - 9) ** 2) / 6) + 0.45 * math.exp(-(((h - 22) % 24) ** 2) / 8) \
            - 0.25 * math.exp(-((h - 15) ** 2) / 5)
        day_seed = int(dt.strftime("%Y%m%d")) + int(abs(lat) * 100) + int(abs(lon) * 100)
        rnd = random.Random(day_seed)
        base = 85 + rnd.uniform(-25, 45)  # varies day-to-day
        hour_noise = random.Random(day_seed * 31 + dt.hour).uniform(-8, 8)
        return round(max(5.0, base * diurnal + hour_noise), 1)

    async def fetch_bundle(self, lat: float, lon: float, tz_hint: str | None) -> dict:
        tz_name = tz_hint or "Asia/Kolkata"
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz_name, tz = "UTC", ZoneInfo("UTC")
        now = datetime.now(tz).replace(minute=0, second=0, microsecond=0)
        hourly = []
        for i in range(-7 * 24, 3 * 24):
            dt = now + timedelta(hours=i)
            pm25 = self._pm25_at(dt, lat, lon)
            pm10 = round(pm25 * 1.65, 1)
            hourly.append({"time": dt.strftime("%Y-%m-%dT%H:%M"), "pm2_5": pm25, "pm10": pm10,
                           "aqi": max(aqi_from_pm25(pm25), aqi_from_pm10(pm10))})
        cur = next(h for h in hourly if h["time"] == now.strftime("%Y-%m-%dT%H:%M"))
        offset = int(now.utcoffset().total_seconds()) if now.utcoffset() else 0
        return {
            "timezone": tz_name, "timezone_abbreviation": now.tzname(), "utc_offset_seconds": offset,
            "current": {**cur, "no2": 48.0, "o3": 22.0, "co": 1150.0, "so2": 14.0},
            "hourly": hourly,
            "source": {"provider": self.name, "is_demo": True, "kind": "SIMULATED demo data - not real measurements",
                       "fetched_at": _now_iso(), "note": self.reason},
        }

    async def fetch_points(self, points: list[tuple[float, float]]) -> list[dict]:
        now = datetime.now(timezone.utc)
        out = []
        for lat, lon in points:
            pm25 = self._pm25_at(now + timedelta(hours=5.5), lat, lon)
            pm10 = round(pm25 * 1.65, 1)
            out.append({"aqi": max(aqi_from_pm25(pm25), aqi_from_pm10(pm10)), "pm2_5": pm25, "pm10": pm10,
                        "time": None})
        return out


def demo_weather(tz_name: str | None) -> dict:
    now = datetime.now(ZoneInfo(tz_name or "Asia/Kolkata"))
    return {"temperature_c": 14.0, "apparent_temperature_c": 12.5, "humidity_pct": 78, "wind_speed_kmh": 4.2,
            "wind_direction_deg": 300, "weather_code": 45, "description": "Fog (simulated)",
            "time": now.strftime("%Y-%m-%dT%H:%M"), "hourly": [], "is_demo": True}


_providers: dict[str, AirQualityProvider] = {"open-meteo": OpenMeteoProvider()}


def _safe(arr, i):
    try:
        v = arr[i]
        return None if v is None else float(v)
    except (TypeError, IndexError):
        return None


def _demo_forced() -> bool:
    return settings.demo_mode or settings.air_quality_provider == "demo"


# --------------------------------------------------------------------------- bundle access
async def get_bundle(lat: float, lon: float, tz_hint: str | None = None) -> dict:
    """Air quality + weather for a location. Live where possible; labelled demo data otherwise."""
    key = f"bundle:{lat:.2f}:{lon:.2f}:{_demo_forced()}"
    if (hit := cache.get(key)) is not None:
        return hit

    if _demo_forced():
        bundle = await DemoProvider("Demo mode is enabled (DEMO_MODE=true)").fetch_bundle(lat, lon, tz_hint)
        bundle["weather"] = demo_weather(bundle["timezone"])
        cache.set(key, bundle, 120)
        return bundle

    provider = _providers.get(settings.air_quality_provider, _providers["open-meteo"])
    aq_res, wx_res = await asyncio.gather(provider.fetch_bundle(lat, lon, tz_hint), fetch_weather(lat, lon),
                                          return_exceptions=True)
    if isinstance(aq_res, Exception):
        log.warning("Live air quality provider failed (%s): %s", provider.name, aq_res)
        if not settings.allow_demo_fallback:
            raise RuntimeError("Live air quality data is temporarily unavailable") from aq_res
        bundle = await DemoProvider("Live air quality provider unavailable - showing simulated demo data") \
            .fetch_bundle(lat, lon, tz_hint)
        bundle["weather"] = demo_weather(bundle["timezone"])
        cache.set(key, bundle, 60)  # retry live soon
        return bundle

    bundle = aq_res
    if isinstance(wx_res, Exception):
        log.warning("Weather provider failed: %s", wx_res)
        bundle["weather"] = None
    else:
        c = wx_res.get("current") or {}
        h = wx_res.get("hourly") or {}
        bundle["weather"] = {
            "temperature_c": c.get("temperature_2m"), "apparent_temperature_c": c.get("apparent_temperature"),
            "humidity_pct": c.get("relative_humidity_2m"), "wind_speed_kmh": c.get("wind_speed_10m"),
            "wind_direction_deg": c.get("wind_direction_10m"), "weather_code": c.get("weather_code"),
            "description": weather_description(c.get("weather_code")), "time": c.get("time"),
            "hourly": [
                {"time": t, "temperature_c": _safe(h.get("temperature_2m"), i),
                 "humidity_pct": _safe(h.get("relative_humidity_2m"), i),
                 "wind_speed_kmh": _safe(h.get("wind_speed_10m"), i),
                 "precipitation_probability": _safe(h.get("precipitation_probability"), i)}
                for i, t in enumerate(h.get("time", []))
            ],
            "is_demo": False,
        }
    cache.set(key, bundle, settings.cache_ttl_seconds)
    return bundle


def _current_index(bundle: dict) -> int:
    """Index of the hourly entry matching the current local hour."""
    cur_time = (bundle["current"].get("time") or "")[:13]
    hourly = bundle["hourly"]
    for i, h in enumerate(hourly):
        if h["time"][:13] == cur_time:
            return i
    # fallback: compute local now from offset
    local_now = datetime.now(timezone.utc) + timedelta(seconds=bundle.get("utc_offset_seconds", 0))
    stamp = local_now.strftime("%Y-%m-%dT%H")
    for i, h in enumerate(hourly):
        if h["time"][:13] >= stamp:
            return i
    return len(hourly) - 1


def local_now(bundle: dict) -> datetime:
    """Naive datetime in the location's local time."""
    return (datetime.now(timezone.utc) + timedelta(seconds=bundle.get("utc_offset_seconds", 0))).replace(tzinfo=None)


def future_hours(bundle: dict, hours: int = 24) -> list[dict]:
    i = _current_index(bundle)
    return bundle["hourly"][i:i + hours]


def past_hours(bundle: dict, hours: int = 24) -> list[dict]:
    i = _current_index(bundle)
    return bundle["hourly"][max(0, i - hours):i + 1]


def find_best_window(bundle: dict, duration: int = 2, start_hour: int = 6, end_hour: int = 21) -> dict | None:
    """Lowest-AQI contiguous daytime window in the next 24h. None if forecast data is insufficient."""
    upcoming = future_hours(bundle, 24)
    if len(upcoming) < 6:
        return None
    best = None
    for i in range(len(upcoming) - duration + 1):
        window = upcoming[i:i + duration]
        hrs = [int(w["time"][11:13]) for w in window]
        if any(h < start_hour or h >= end_hour for h in hrs) or any(w["aqi"] is None for w in window):
            continue
        # must be consecutive hours
        if any(hrs[j + 1] != (hrs[j] + 1) % 24 for j in range(len(hrs) - 1)):
            continue
        avg = sum(w["aqi"] for w in window) / duration
        if best is None or avg < best["avg_aqi"]:
            end_dt = datetime.fromisoformat(window[-1]["time"]) + timedelta(hours=1)
            best = {"start": window[0]["time"], "end": end_dt.strftime("%Y-%m-%dT%H:%M"), "avg_aqi": round(avg)}
    if best is None:
        return None
    cat = category_dict(best["avg_aqi"])
    suitable = best["avg_aqi"] <= 100
    best.update({
        "category": cat,
        "suitable_for_exercise": suitable,
        "is_demo": bundle["source"]["is_demo"],
        "note": ("Forecast suggests this is the cleanest daytime window. Forecasts can change - re-check before heading out."
                 if suitable else
                 "No daytime window is forecast to reach Moderate or better. This is only the least-polluted period; "
                 "prefer indoor activity, especially for sensitive groups."),
    })
    return best


def _trend(bundle: dict) -> str:
    cur = bundle["current"].get("aqi")
    nxt = [h["aqi"] for h in future_hours(bundle, 7)[1:] if h["aqi"] is not None]
    if cur is None or not nxt:
        return "unknown"
    avg = sum(nxt) / len(nxt)
    if avg > cur * 1.15:
        return "worsening"
    if avg < cur * 0.85:
        return "improving"
    return "stable"


def _source(bundle: dict) -> dict:
    return {**bundle["source"], "aqi_standard": AQI_STANDARD, "timezone": bundle["timezone"],
            "timezone_abbreviation": bundle.get("timezone_abbreviation"),
            "utc_offset_seconds": bundle.get("utc_offset_seconds", 0)}


# --------------------------------------------------------------------------- public views
def build_current(bundle: dict, location: dict) -> dict:
    cur = bundle["current"]
    last24 = past_hours(bundle, 24)
    three_ago = last24[-4]["pm2_5"] if len(last24) >= 4 else None
    return {
        "location": location,
        "observed_at": cur.get("time"),
        "aqi": round(cur["aqi"]) if cur.get("aqi") is not None else None,
        "aqi_standard": AQI_STANDARD,
        "category": category_dict(cur.get("aqi")),
        "pollutants": {"pm2_5": cur.get("pm2_5"), "pm10": cur.get("pm10"), "no2": cur.get("no2"),
                       "o3": cur.get("o3"), "co": cur.get("co"), "so2": cur.get("so2"), "unit": "μg/m³"},
        "pm2_5_change_3h": (round(cur["pm2_5"] - three_ago, 1)
                            if cur.get("pm2_5") is not None and three_ago is not None else None),
        "weather": {k: v for k, v in (bundle.get("weather") or {}).items() if k != "hourly"} or None,
        "health_advisory": advisory_for(cur.get("aqi")),
        "trend": _trend(bundle),
        "last_24h": [{"time": h["time"], "aqi": h["aqi"], "pm2_5": h["pm2_5"]} for h in last24],
        "scale": scale_definition(),
        "source": _source(bundle),
    }


def build_forecast(bundle: dict, hours: int = 48) -> dict:
    upcoming = future_hours(bundle, hours)
    wx = {w["time"]: w for w in (bundle.get("weather") or {}).get("hourly", [])}
    rows = []
    for h in upcoming:
        w = wx.get(h["time"], {})
        rows.append({**h, "category": category_dict(h["aqi"]), "temperature_c": w.get("temperature_c"),
                     "wind_speed_kmh": w.get("wind_speed_kmh")})
    peaks = sorted([r for r in rows[:24] if r["aqi"] is not None], key=lambda r: r["aqi"], reverse=True)[:3]
    reliable = len(upcoming) >= 12
    return {
        "hourly": rows,
        "trend": _trend(bundle),
        "best_window": find_best_window(bundle) if reliable else None,
        "best_window_unavailable_reason": None if reliable else "Not enough forecast data to suggest a window.",
        "peak_hours": [{"time": p["time"], "aqi": p["aqi"]} for p in sorted(peaks, key=lambda p: p["time"])],
        "max_aqi_next_24h": max((r["aqi"] for r in rows[:24] if r["aqi"] is not None), default=None),
        "source": _source(bundle),
    }


def build_history(bundle: dict, days: int = 7) -> dict:
    hist = past_hours(bundle, days * 24)
    daily: dict[str, list[dict]] = {}
    for h in hist:
        daily.setdefault(h["time"][:10], []).append(h)
    daily_rows = []
    for date, rows in sorted(daily.items()):
        aqis = [r["aqi"] for r in rows if r["aqi"] is not None]
        pms = [r["pm2_5"] for r in rows if r["pm2_5"] is not None]
        pm10s = [r["pm10"] for r in rows if r["pm10"] is not None]
        if not aqis:
            continue
        avg = round(sum(aqis) / len(aqis))
        daily_rows.append({"date": date, "avg_aqi": avg, "max_aqi": round(max(aqis)), "min_aqi": round(min(aqis)),
                           "avg_pm2_5": round(sum(pms) / len(pms), 1) if pms else None,
                           "avg_pm10": round(sum(pm10s) / len(pm10s), 1) if pm10s else None,
                           "category": category_dict(avg), "hours": len(rows)})
    return {"hourly": hist, "daily": daily_rows, "source": _source(bundle)}


async def build_nearby(lat: float, lon: float, radius_km: float = 12.0) -> dict:
    """Sample a ring of points around the user to visualise spatial variation."""
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.2))
    labels = [("Centre", 0, 0), ("North", 1, 0), ("North-east", 0.7, 0.7), ("East", 0, 1), ("South-east", -0.7, 0.7),
              ("South", -1, 0), ("South-west", -0.7, -0.7), ("West", 0, -1), ("North-west", 0.7, -0.7)]
    pts = [(lat + a * dlat, lon + b * dlon) for _, a, b in labels]
    is_demo = _demo_forced()
    key = f"nearby:{lat:.2f}:{lon:.2f}:{is_demo}"
    if (hit := cache.get(key)) is not None:
        return hit
    provider: AirQualityProvider = DemoProvider() if is_demo else _providers.get(
        settings.air_quality_provider, _providers["open-meteo"])
    try:
        values = await provider.fetch_points(pts)
    except Exception as exc:
        log.warning("Nearby fetch failed: %s", exc)
        if not settings.allow_demo_fallback:
            raise
        provider, is_demo = DemoProvider(), True
        values = await provider.fetch_points(pts)
    points = []
    for (label, _, _), (plat, plon), v in zip(labels, pts, values):
        points.append({"label": label, "latitude": round(plat, 4), "longitude": round(plon, 4),
                       "distance_km": 0 if label == "Centre" else radius_km, **v, "category": category_dict(v.get("aqi"))})
    result = {"points": points, "radius_km": radius_km,
              "source": {"provider": provider.name, "is_demo": is_demo, "aqi_standard": AQI_STANDARD,
                         "kind": "SIMULATED demo data" if is_demo else "Modelled estimate (CAMS, ~11 km grid)",
                         "fetched_at": _now_iso(),
                         "note": "Model grid resolution is coarse; nearby points may show similar values."}}
    cache.set(key, result, 60 if is_demo else settings.cache_ttl_seconds)
    return result
