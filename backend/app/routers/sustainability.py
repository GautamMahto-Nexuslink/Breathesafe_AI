import inspect

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import SustainabilityCommitment, User
from app.schemas.recommendation import CalculateRequest, CommitRequest
from app.services import impact_calculator as ic
from app.services.recommendation_engine import greener_choices, profile_dict
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/sustainability", tags=["Greener choices & impact"])


async def _commitments(db: AsyncSession, user_id: int) -> list[SustainabilityCommitment]:
    return (await db.execute(select(SustainabilityCommitment).where(SustainabilityCommitment.user_id == user_id,
                                                                    SustainabilityCommitment.active.is_(True))
                             .order_by(SustainabilityCommitment.created_at))).scalars().all()


@router.get("/impact")
async def impact(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    profile = profile_dict(user.household)
    choices = greener_choices(profile)
    commits = await _commitments(db, user.id)
    keys = {c.key for c in commits}
    for c in choices:
        c["committed"] = c["key"] in keys
    co2 = sum(c.monthly_co2_kg for c in commits)
    money = sum(c.monthly_savings for c in commits)
    vkt = sum(c.monthly_vehicle_km_avoided for c in commits)
    return {
        "choices": choices,
        "commitments": [{"id": c.id, "key": c.key, "title": c.title, "monthly_co2_kg": c.monthly_co2_kg,
                         "monthly_savings": c.monthly_savings, "monthly_vehicle_km_avoided": c.monthly_vehicle_km_avoided,
                         "since": c.created_at.isoformat()} for c in commits],
        "household_totals": {"impact_type": "household_emissions", "monthly_co2_kg": round(co2, 1),
                             "annual_co2_kg": round(co2 * 12, 1), "monthly_money_saved": round(money),
                             "monthly_vehicle_km_avoided": round(vkt, 1), "currency": ic.settings.currency},
        "profile_used": {k: profile.get(k) for k in ("commute_mode", "commute_distance_km", "commute_days_per_week",
                                                     "vehicle_efficiency_km_per_l", "household_size", "cooking_fuel")},
        "explainer": {
            "personal_exposure": "How much pollution YOU breathe. Changed by timing, filtration, masks, staying indoors.",
            "household_emissions": "Pollution and CO2 YOUR HOUSEHOLD releases. Changed by transport, cooking, energy, waste.",
            "community_emissions": "The sum of many households' reductions. Only at this scale do changes begin to matter "
                                   "for city air - and even then they're estimates, not measured AQI changes.",
            "important": "Estimated CO2 savings are not a measured reduction in your local AQI.",
        },
    }


@router.post("/calculate")
async def calculate(body: CalculateRequest, user: User = Depends(get_current_user)):
    fn = ic.CALCULATORS[body.calculator]
    sig = inspect.signature(fn)
    kwargs = {}
    for name, param in sig.parameters.items():
        if name not in body.params or body.params[name] in (None, ""):
            continue
        val = body.params[name]
        is_text = "str" in str(param.annotation)
        try:
            if is_text:
                val = str(val)[:40]
            else:
                val = float(val)
                if val < 0 or val > 100000:
                    raise ValueError
        except (TypeError, ValueError) as exc:
            raise HTTPException(422, f"Invalid value for {name}") from exc
        kwargs[name] = val
    missing = [n for n, p in sig.parameters.items() if p.default is inspect.Parameter.empty and n not in kwargs]
    if missing:
        raise HTTPException(422, f"Missing parameters: {', '.join(missing)}")
    if "from_mode" in kwargs and kwargs["from_mode"] not in ic.MODE_LABELS:
        raise HTTPException(422, "Unknown from_mode")
    if "to_mode" in kwargs and kwargs["to_mode"] not in ic.MODE_LABELS:
        raise HTTPException(422, "Unknown to_mode")
    try:
        result = fn(**kwargs)
    except (TypeError, KeyError, ValueError) as exc:
        raise HTTPException(422, f"Could not calculate: {exc}") from exc
    return {"calculator": body.calculator, "inputs": kwargs, "result": result}


@router.post("/commit")
async def commit(body: CommitRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    choice = next((c for c in greener_choices(profile_dict(user.household)) if c["key"] == body.key), None)
    if choice is None:
        raise HTTPException(404, "Unknown greener choice")
    existing = (await db.execute(select(SustainabilityCommitment).where(
        SustainabilityCommitment.user_id == user.id, SustainabilityCommitment.key == body.key,
        SustainabilityCommitment.active.is_(True)))).scalar_one_or_none()
    if existing:
        return {"id": existing.id, "detail": "Already committed"}
    calc = choice["calculation"]
    c = SustainabilityCommitment(user_id=user.id, key=body.key, title=choice["title"],
                                 monthly_co2_kg=max(calc["monthly_co2_kg"], 0.0),
                                 monthly_savings=max(calc.get("monthly_money_saved") or 0.0, 0.0),
                                 monthly_vehicle_km_avoided=calc.get("monthly_vehicle_km_avoided") or 0.0)
    db.add(c)
    await db.commit()
    return {"id": c.id, "detail": "Commitment saved"}


@router.delete("/commit/{commit_id}")
async def uncommit(commit_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    c = (await db.execute(select(SustainabilityCommitment).where(SustainabilityCommitment.id == commit_id,
                                                                 SustainabilityCommitment.user_id == user.id))).scalar_one_or_none()
    if c is None:
        raise HTTPException(404, "Commitment not found")
    c.active = False
    await db.commit()
    return {"detail": "Commitment removed"}


async def community_totals(db: AsyncSession) -> dict:
    row = (await db.execute(select(func.coalesce(func.sum(SustainabilityCommitment.monthly_co2_kg), 0),
                                   func.coalesce(func.sum(SustainabilityCommitment.monthly_vehicle_km_avoided), 0),
                                   func.count(func.distinct(SustainabilityCommitment.user_id)))
                            .where(SustainabilityCommitment.active.is_(True)))).one()
    return {"monthly_co2_kg": round(float(row[0]), 1), "monthly_vehicle_km_avoided": round(float(row[1]), 1),
            "households": int(row[2])}
