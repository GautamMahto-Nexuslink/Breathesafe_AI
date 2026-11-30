import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Recommendation, User
from app.schemas.recommendation import CompleteRecommendation
from app.services import ai_service
from app.services.context import conditions_for, local_date, user_location
from app.services.recommendation_engine import critical_warning, daily_recommendations, members_list, profile_dict
from app.utils.locks import lock_for
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/recommendations", tags=["Recommendations"])


async def _generate(db: AsyncSession, user: User, bundle, current, forecast, date: str) -> None:
    profile, members = profile_dict(user.household), members_list(user.household)
    recs = daily_recommendations(current, forecast, profile, members)
    notes: dict[str, str] = {}
    if ai_service.get_provider() is not None:
        location, _ = user_location(user)
        tools = {"current": current, "forecast": forecast, "other_location": None, "mentioned_ages": [],
                 "mentioned_distance_km": None}
        ctx = ai_service.build_context(tools, profile, members, recs, user.name)
        try:
            notes = await asyncio.wait_for(ai_service.personalize_recommendations(recs, ctx), timeout=15)
        except asyncio.TimeoutError:
            notes = {}
    for r in recs:
        r["ai_note"] = notes.get(r["key"])
        r["generated_with"] = {"rules": True, "ai_personalised": r["key"] in notes,
                               "data_is_demo": current["source"]["is_demo"], "aqi_at_generation": current["aqi"]}
        db.add(Recommendation(user_id=user.id, date=date, key=r["key"], data=r))
    await db.commit()


async def _payload(db: AsyncSession, user: User, current, date: str) -> dict:
    rows = (await db.execute(select(Recommendation).where(Recommendation.user_id == user.id, Recommendation.date == date)
                             .order_by(Recommendation.id))).scalars().all()
    recs = [{**r.data, "id": r.id, "completed": r.completed} for r in rows]
    return {
        "date": date,
        "critical_warning": critical_warning(current),  # always computed fresh, rule-based
        "recommendations": recs,
        "completed_count": sum(1 for r in rows if r.completed),
        "ai_personalised": any((r.data.get("generated_with") or {}).get("ai_personalised") for r in rows),
        "ai_status": ai_service.ai_status(),
        "conditions": {"aqi": current["aqi"], "category": current["category"], "observed_at": current["observed_at"],
                       "is_demo": current["source"]["is_demo"]},
    }


@router.get("/daily")
async def get_daily(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, bundle, current, forecast = await conditions_for(user)
    date = local_date(bundle)
    async with lock_for(f"recs:{user.id}"):
        exists = (await db.execute(select(Recommendation.id).where(Recommendation.user_id == user.id,
                                                                   Recommendation.date == date))).first()
        if not exists:
            await _generate(db, user, bundle, current, forecast, date)
    return await _payload(db, user, current, date)


@router.post("/regenerate")
async def regenerate(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, bundle, current, forecast = await conditions_for(user)
    date = local_date(bundle)
    async with lock_for(f"recs:{user.id}"):
        return await _regenerate_locked(db, user, bundle, current, forecast, date)


async def _regenerate_locked(db, user, bundle, current, forecast, date):
    done = {r.key for r in (await db.execute(select(Recommendation).where(
        Recommendation.user_id == user.id, Recommendation.date == date, Recommendation.completed.is_(True)))).scalars()}
    await db.execute(delete(Recommendation).where(Recommendation.user_id == user.id, Recommendation.date == date))
    await db.commit()
    await _generate(db, user, bundle, current, forecast, date)
    if done:  # keep completion state for recommendations that still apply
        for r in (await db.execute(select(Recommendation).where(Recommendation.user_id == user.id,
                                                                Recommendation.date == date))).scalars():
            if r.key in done:
                r.completed, r.completed_at = True, datetime.now(timezone.utc)
        await db.commit()
    return await _payload(db, user, current, date)


@router.post("/complete")
async def complete(body: CompleteRecommendation, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    r = (await db.execute(select(Recommendation).where(Recommendation.id == body.id,
                                                       Recommendation.user_id == user.id))).scalar_one_or_none()
    if r is None:
        raise HTTPException(404, "Recommendation not found")
    r.completed = body.completed
    r.completed_at = datetime.now(timezone.utc) if body.completed else None
    await db.commit()
    return {"id": r.id, "completed": r.completed}
