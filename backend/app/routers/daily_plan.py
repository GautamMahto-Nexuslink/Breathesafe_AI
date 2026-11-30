import asyncio
from datetime import date as date_cls, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import DailyPlan, PlanItem, User
from app.schemas.recommendation import PlanItemCreate, PlanItemUpdate
from app.services import ai_service
from app.services.context import conditions_for, local_date
from app.services.recommendation_engine import (daily_recommendations, generate_plan_items, members_list,
                                                profile_dict)
from app.utils.locks import lock_for
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/daily-plan", tags=["Daily air-safe plan"])


def _plan_out(p: DailyPlan | None) -> dict | None:
    if p is None:
        return None
    items = sorted(p.items, key=lambda i: (i.time, i.id))
    done = sum(1 for i in items if i.completed)
    return {"id": p.id, "date": p.date, "summary": p.summary, "conditions": p.conditions, "is_demo_data": p.is_demo_data,
            "ai_enhanced": p.ai_enhanced, "generated_at": p.generated_at.isoformat(),
            "progress": {"completed": done, "total": len(items), "pct": round(100 * done / len(items)) if items else 0},
            "items": [{"id": i.id, "time": i.time, "title": i.title, "description": i.description, "category": i.category,
                       "reason": i.reason, "completed": i.completed, "user_edited": i.user_edited} for i in items]}


async def _get_plan(db: AsyncSession, user_id: int, date: str) -> DailyPlan | None:
    return (await db.execute(select(DailyPlan).where(DailyPlan.user_id == user_id, DailyPlan.date == date)
                             .order_by(DailyPlan.id).execution_options(populate_existing=True))).scalars().first()


async def _generate(db: AsyncSession, user: User, keep_user_items: bool = True) -> DailyPlan:
    async with lock_for(f"plan:{user.id}"):
        return await _generate_locked(db, user, keep_user_items)


async def _generate_locked(db: AsyncSession, user: User, keep_user_items: bool) -> DailyPlan:
    _, bundle, current, forecast = await conditions_for(user)
    date = local_date(bundle)
    profile, members = profile_dict(user.household), members_list(user.household)
    template = user.household.routine_template if user.household else None
    items, summary = generate_plan_items(current, forecast, profile, members, template)
    plan = await _get_plan(db, user.id, date)
    kept: list[PlanItem] = []
    completed_titles: set[str] = set()
    if plan is None:
        plan = DailyPlan(user_id=user.id, date=date)
        db.add(plan)
        await db.flush()
    else:
        for i in list(plan.items):
            if keep_user_items and i.user_edited:
                kept.append(i)
                continue
            if i.completed:
                completed_titles.add(i.title)
            await db.delete(i)
        await db.flush()
    ai_summary = None
    if ai_service.get_provider() is not None:
        recs = daily_recommendations(current, forecast, profile, members)
        tools = {"current": current, "forecast": forecast, "other_location": None, "mentioned_ages": [],
                 "mentioned_distance_km": None}
        ctx = ai_service.build_context(tools, profile, members, recs, user.name)
        try:
            ai_summary = await asyncio.wait_for(ai_service.plan_summary(items, ctx), timeout=15)
        except asyncio.TimeoutError:
            ai_summary = None
    plan.summary = ai_summary or summary
    plan.ai_enhanced = bool(ai_summary)
    plan.is_demo_data = current["source"]["is_demo"]
    plan.conditions = {"aqi": current["aqi"], "category": current["category"], "pm2_5": current["pollutants"]["pm2_5"],
                       "best_window": forecast["best_window"], "observed_at": current["observed_at"],
                       "source": current["source"]["provider"], "is_demo": current["source"]["is_demo"]}
    kept_keys = {(k.time, k.title) for k in kept}
    for it in items:
        if (it["time"], it["title"]) in kept_keys:
            continue
        db.add(PlanItem(plan_id=plan.id, time=it["time"], title=it["title"], description=it["description"],
                        category=it["category"], reason=it["reason"], completed=it["title"] in completed_titles))
    await db.commit()
    return await _get_plan(db, user.id, date)


@router.get("")
async def get_plan(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, bundle, _, _ = await conditions_for(user)
    plan = await _get_plan(db, user.id, local_date(bundle))
    if plan is None:
        async with lock_for(f"plan:{user.id}"):
            plan = await _get_plan(db, user.id, local_date(bundle))
            if plan is None:
                plan = await _generate_locked(db, user, True)
    return {"plan": _plan_out(plan), "has_template": bool(user.household and user.household.routine_template)}


@router.post("/generate")
async def regenerate(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return {"plan": _plan_out(await _generate(db, user))}


async def _owned_item(db: AsyncSession, user: User, item_id: int) -> PlanItem:
    item = (await db.execute(select(PlanItem).join(DailyPlan).where(PlanItem.id == item_id,
                                                                    DailyPlan.user_id == user.id))).scalar_one_or_none()
    if item is None:
        raise HTTPException(404, "Plan item not found")
    return item


@router.put("/{item_id}")
async def update_item(item_id: int, body: PlanItemUpdate, user: User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_db)):
    item = await _owned_item(db, user, item_id)
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(item, k, v)
    if set(data) - {"completed"}:
        item.user_edited = True
    await db.commit()
    return {"plan": _plan_out(await _get_plan(db, user.id, (await db.get(DailyPlan, item.plan_id)).date))}


@router.post("/items")
async def add_item(body: PlanItemCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, bundle, _, _ = await conditions_for(user)
    plan = await _get_plan(db, user.id, local_date(bundle)) or await _generate(db, user)
    db.add(PlanItem(plan_id=plan.id, time=body.time, title=body.title, description=body.description,
                    category=body.category, reason="Added by you", user_edited=True))
    await db.commit()
    return {"plan": _plan_out(await _get_plan(db, user.id, plan.date))}


@router.delete("/items/{item_id}")
async def delete_item(item_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    item = await _owned_item(db, user, item_id)
    plan_id = item.plan_id
    await db.delete(item)
    await db.commit()
    plan = await db.get(DailyPlan, plan_id)
    return {"plan": _plan_out(await _get_plan(db, user.id, plan.date))}


@router.post("/save-template")
async def save_template(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Save today's custom/edited items as the user's routine; merged into future generated plans."""
    _, bundle, _, _ = await conditions_for(user)
    plan = await _get_plan(db, user.id, local_date(bundle))
    if plan is None:
        raise HTTPException(404, "No plan for today")
    tmpl = [{"time": i.time, "title": i.title, "description": i.description, "category": i.category}
            for i in plan.items if i.user_edited]
    user.household.routine_template = tmpl
    await db.commit()
    return {"saved_items": len(tmpl), "template": tmpl}


@router.delete("/template")
async def clear_template(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user.household.routine_template = None
    await db.commit()
    return {"detail": "Routine template cleared"}


@router.get("/progress")
async def progress(days: int = 7, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    days = max(1, min(days, 30))
    _, bundle, _, _ = await conditions_for(user)
    today = date_cls.fromisoformat(local_date(bundle))
    dates = [(today - timedelta(days=d)).isoformat() for d in range(days - 1, -1, -1)]
    plans = {p.date: p for p in (await db.execute(select(DailyPlan).where(DailyPlan.user_id == user.id,
                                                                         DailyPlan.date.in_(dates)))).scalars()}
    out = []
    for d in dates:
        p = plans.get(d)
        total = len(p.items) if p else 0
        done = sum(1 for i in p.items if i.completed) if p else 0
        out.append({"date": d, "completed": done, "total": total, "pct": round(100 * done / total) if total else 0})
    return {"days": out}
