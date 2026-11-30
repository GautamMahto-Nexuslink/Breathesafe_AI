from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import ActivityLog, User
from app.schemas.user import ActivityLogIn
from app.services import air_quality_service as aqs
from app.services.context import conditions_for, local_date, user_location
from app.services.impact_calculator import exposure_estimate
from app.utils.aqi import AQI_STANDARD, scale_definition
from app.utils.security import get_current_user, get_optional_user

router = APIRouter(prefix="/api/air-quality", tags=["Air quality"])

LatQ = Query(default=None, ge=-90, le=90)
LonQ = Query(default=None, ge=-180, le=180)


async def _bundle(user, lat, lon, name):
    if (lat is None) != (lon is None):
        raise HTTPException(422, "Provide both lat and lon, or neither")
    if lat is not None:
        loc = {"name": name or f"{lat:.3f}, {lon:.3f}", "latitude": lat, "longitude": lon, "is_default": False}
        tz = None
    else:
        loc, tz = user_location(user)
    try:
        return loc, await aqs.get_bundle(loc["latitude"], loc["longitude"], tz)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/current")
async def current(lat: float | None = LatQ, lon: float | None = LonQ, name: str | None = Query(None, max_length=120),
                  user: User | None = Depends(get_optional_user)):
    loc, bundle = await _bundle(user, lat, lon, name)
    return aqs.build_current(bundle, loc)


@router.get("/forecast")
async def forecast(lat: float | None = LatQ, lon: float | None = LonQ, hours: int = Query(48, ge=1, le=72),
                   user: User | None = Depends(get_optional_user)):
    loc, bundle = await _bundle(user, lat, lon, None)
    return {"location": loc, **aqs.build_forecast(bundle, hours)}


@router.get("/history")
async def history(lat: float | None = LatQ, lon: float | None = LonQ, days: int = Query(7, ge=1, le=7),
                  user: User | None = Depends(get_optional_user)):
    loc, bundle = await _bundle(user, lat, lon, None)
    return {"location": loc, **aqs.build_history(bundle, days)}


@router.get("/nearby")
async def nearby(lat: float | None = LatQ, lon: float | None = LonQ, radius_km: float = Query(12, ge=2, le=50),
                 user: User | None = Depends(get_optional_user)):
    if lat is None or lon is None:
        loc, _ = user_location(user)
        lat, lon = loc["latitude"], loc["longitude"]
    return await aqs.build_nearby(lat, lon, radius_km)


@router.get("/scale")
async def scale():
    return {"standard": AQI_STANDARD, "categories": scale_definition(),
            "note": "All AQI values use the US EPA AQI scale; other national scales are not mixed in."}


async def _today_log(db: AsyncSession, user_id: int, date: str) -> ActivityLog | None:
    return (await db.execute(select(ActivityLog).where(ActivityLog.user_id == user_id, ActivityLog.date == date))).scalar_one_or_none()


@router.get("/exposure")
async def exposure(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, bundle, current, _ = await conditions_for(user)
    today = local_date(bundle)
    vals = [h["pm2_5"] for h in bundle["hourly"] if h["time"].startswith(today) and h["pm2_5"] is not None]
    ambient = sum(vals) / len(vals) if vals else (current["pollutants"]["pm2_5"])
    log = await _today_log(db, user.id, today)
    h = user.household
    if log:
        data = {c: getattr(log, c) for c in ("outdoor_minutes", "outdoor_exercise_minutes", "commute_minutes",
                                             "commute_mode", "wore_respirator", "purifier_hours")}
        reported = True
    else:  # estimate from profile defaults until the user logs today's activities
        data = {"outdoor_minutes": (h.outdoor_minutes_per_day if h else None) or 60, "outdoor_exercise_minutes": 0,
                "commute_minutes": 60 if h and h.commute_mode and h.commute_mode != "work_from_home" else 0,
                "commute_mode": (h.commute_mode if h else None) or "bus", "wore_respirator": False,
                "purifier_hours": 8 if h and h.has_air_purifier else 0}
        reported = False
    est = exposure_estimate(ambient, data, h.has_air_purifier if h else None)
    return {**est, "date": today, "based_on_reported_activities": reported, "is_demo_data": current["source"]["is_demo"]}


@router.post("/exposure/log")
async def log_activity(body: ActivityLogIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, bundle, _, _ = await conditions_for(user)
    today = local_date(bundle)
    log = await _today_log(db, user.id, today)
    if log is None:
        log = ActivityLog(user_id=user.id, date=today)
        db.add(log)
    for k, v in body.model_dump().items():
        setattr(log, k, v)
    await db.commit()
    return await exposure(user, db)
