from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import IndoorAssessment, User
from app.schemas.recommendation import IndoorAnswers
from app.services.context import conditions_for
from app.services.indoor_air_service import EVIDENCE_MEASURES, assess
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/indoor-air", tags=["Indoor air optimizer"])


def _prefill(user: User) -> dict:
    h = user.household
    if not h:
        return IndoorAnswers().model_dump()
    return {**IndoorAnswers().model_dump(), "has_air_purifier": bool(h.has_air_purifier),
            "purifier_cadr_m3h": h.purifier_cadr_m3h, "has_exhaust_fan": bool(h.has_exhaust_fan), "has_ac": bool(h.has_ac),
            "has_mech_ventilation": bool(h.has_mech_ventilation), "has_indoor_plants": bool(h.has_indoor_plants),
            "cooking_fuel": h.cooking_fuel}


@router.get("/assessment")
async def get_assessment(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    latest = (await db.execute(select(IndoorAssessment).where(IndoorAssessment.user_id == user.id)
                               .order_by(IndoorAssessment.created_at.desc()).limit(1))).scalar_one_or_none()
    return {"assessment": ({"id": latest.id, "answers": latest.answers, "result": latest.result,
                            "created_at": latest.created_at.isoformat()} if latest else None),
            "prefill": latest.answers if latest else _prefill(user), "measures": EVIDENCE_MEASURES}


@router.post("/assessment")
async def create_assessment(body: IndoorAnswers, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, _, current, _ = await conditions_for(user)
    answers = body.model_dump()
    result = assess(answers, current.get("aqi"))
    result["outdoor_data_is_demo"] = current["source"]["is_demo"]
    row = IndoorAssessment(user_id=user.id, answers=answers, result=result)
    db.add(row)
    h = user.household
    if h:  # keep household equipment profile in sync for recommendations/chat
        h.has_air_purifier, h.purifier_cadr_m3h = body.has_air_purifier, body.purifier_cadr_m3h
        h.has_exhaust_fan, h.has_ac = body.has_exhaust_fan, body.has_ac
        h.has_mech_ventilation, h.has_indoor_plants = body.has_mech_ventilation, body.has_indoor_plants
        if body.cooking_fuel:
            h.cooking_fuel = body.cooking_fuel
    await db.commit()
    return {"assessment": {"id": row.id, "answers": answers, "result": result, "created_at": row.created_at.isoformat()}}
