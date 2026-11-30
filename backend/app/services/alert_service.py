"""In-app alert evaluation. Rule-based; runs on demand and periodically in the background."""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Alert, AlertSettings, DailyPlan, IndoorAssessment, User
from app.services import air_quality_service as aqs
from app.services.context import conditions_for, local_date
from app.services.recommendation_engine import has_sensitive, members_list
from app.utils.aqi import category_for
from app.utils.locks import lock_for

log = logging.getLogger(__name__)


async def get_settings(db: AsyncSession, user_id: int) -> AlertSettings:
    s = (await db.execute(select(AlertSettings).where(AlertSettings.user_id == user_id))).scalar_one_or_none()
    if s is None:
        s = AlertSettings(user_id=user_id)
        db.add(s)
        await db.flush()
    return s


async def _recent(db: AsyncSession, user_id: int, type_: str, hours: float) -> bool:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    q = select(Alert.id).where(Alert.user_id == user_id, Alert.type == type_, Alert.created_at >= since)
    return (await db.execute(q)).first() is not None


async def evaluate_user(db: AsyncSession, user: User) -> list[Alert]:
    async with lock_for(f"alerts:{user.id}"):
        return await _evaluate(db, user)


async def _evaluate(db: AsyncSession, user: User) -> list[Alert]:
    s = await get_settings(db, user.id)
    location, bundle, current, forecast = await conditions_for(user)
    demo = current["source"]["is_demo"]
    tag = " (demo data)" if demo else ""
    aqi = current.get("aqi")
    new: list[Alert] = []

    async def add(type_, severity, title, message, dedupe_hours=4):
        if not await _recent(db, user.id, type_, dedupe_hours):
            a = Alert(user_id=user.id, type=type_, severity=severity, title=title + tag, message=message, is_demo_data=demo)
            db.add(a)
            new.append(a)

    members = members_list(user.household)
    threshold = s.aqi_threshold
    if s.family_alerts and has_sensitive(members):
        threshold = min(threshold, 101)  # sensitive groups are affected from "USG"
    if aqi is not None and aqi >= threshold:
        cat = category_for(aqi)
        await add("aqi_threshold", "critical" if aqi > 200 else "warning",
                  f"AQI has entered the {cat.label} range in {location['name']}",
                  f"Current AQI is {round(aqi)} ({cat.label}), above your alert threshold of {threshold}. "
                  + ("Sensitive family members should avoid prolonged outdoor exertion." if has_sensitive(members) else
                     "Reduce prolonged or heavy outdoor exertion."))
    pm = current["pollutants"].get("pm2_5")
    if pm is not None and pm >= s.pm25_threshold:
        await add("pm25_threshold", "warning", f"PM2.5 is {pm} μg/m³",
                  f"PM2.5 is above your threshold of {s.pm25_threshold} μg/m³. Keep windows closed and use a purifier if available.")
    change = current.get("pm2_5_change_3h")
    if s.pm25_rise_alerts and change is not None and pm and change >= max(15, 0.25 * (pm - change)):
        await add("pm25_rise", "warning", "PM2.5 levels have increased",
                  f"PM2.5 rose by {change} μg/m³ over the last 3 hours (now {pm} μg/m³).", dedupe_hours=6)
    mx = forecast.get("max_aqi_next_24h")
    if s.forecast_alerts and mx is not None and aqi is not None and mx >= max(threshold, aqi + 30):
        peak = max(forecast["hourly"][:24], key=lambda h: h["aqi"] or 0)
        await add("forecast_worsening", "warning", "Forecast suggests worsening air quality",
                  f"AQI is forecast to reach about {round(mx)} around {datetime.fromisoformat(peak['time']).strftime('%-I %p')}. "
                  "Plan outdoor tasks earlier and keep windows closed later.", dedupe_hours=12)
    if s.filter_reminders:
        ia = (await db.execute(select(IndoorAssessment).where(IndoorAssessment.user_id == user.id)
                               .order_by(IndoorAssessment.created_at.desc()).limit(1))).scalar_one_or_none()
        filt = (ia.result or {}).get("filter_maintenance") if ia else None
        if filt and filt.get("next_due"):
            days_left = (date.fromisoformat(filt["next_due"]) - date.today()).days
            if days_left <= 7:
                await add("filter_due", "info", "Your air purifier filter needs attention",
                          f"Filter replacement {'was due' if days_left < 0 else 'is due'} on {filt['next_due']}. "
                          "A clogged filter cleans far less air.", dedupe_hours=72)
    if s.routine_reminders:
        now_local = aqs.local_now(bundle)
        if now_local.hour >= 19:
            plan = (await db.execute(select(DailyPlan).where(DailyPlan.user_id == user.id,
                                                             DailyPlan.date == local_date(bundle)))).scalar_one_or_none()
            if plan and plan.items:
                done = sum(1 for i in plan.items if i.completed)
                if done < len(plan.items):
                    await add("routine_incomplete", "info", "Your daily air-safe routine is incomplete",
                              f"{done} of {len(plan.items)} actions completed today.", dedupe_hours=20)
    await db.commit()
    return new


async def background_loop(stop: asyncio.Event) -> None:
    from app.database import SessionLocal
    interval = max(settings.alert_check_interval_minutes, 1) * 60
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
            break
        except asyncio.TimeoutError:
            pass
        try:
            async with SessionLocal() as db:
                users = (await db.execute(select(User).where(User.is_active.is_(True)).limit(500))).scalars().all()
                for u in users:
                    try:
                        await evaluate_user(db, u)
                    except Exception as exc:  # keep loop alive
                        log.warning("Alert evaluation failed for user %s: %s", u.id, exc)
        except Exception as exc:
            log.warning("Alert loop error: %s", exc)
