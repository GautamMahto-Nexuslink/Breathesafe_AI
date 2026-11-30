from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import FamilyChecklist, FamilyMember, Household, User
from app.schemas.recommendation import ChecklistUpdate, FamilyMemberIn
from app.services.context import conditions_for, local_date
from app.services.recommendation_engine import family_guidance, members_list
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/family", tags=["Family protection"])


async def _household(db: AsyncSession, user: User) -> Household:
    h = (await db.execute(select(Household).where(Household.user_id == user.id)
                          .execution_options(populate_existing=True))).scalar_one_or_none()
    if h is None:
        h = Household(user_id=user.id)
        db.add(h)
        await db.commit()
        h = (await db.execute(select(Household).where(Household.user_id == user.id))).scalar_one()
    return h


@router.get("")
async def get_family(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    h = await _household(db, user)
    _, bundle, current, forecast = await conditions_for(user)
    members = members_list(h)
    date = local_date(bundle)
    cl = (await db.execute(select(FamilyChecklist).where(FamilyChecklist.user_id == user.id,
                                                         FamilyChecklist.date == date))).scalars().first()
    return {"members": members, "guidance": family_guidance(current, forecast, members),
            "checklist_checked": cl.checked if cl else [], "date": date,
            "conditions": {"aqi": current["aqi"], "category": current["category"], "is_demo": current["source"]["is_demo"],
                           "observed_at": current["observed_at"], "location": current["location"]["name"]}}


@router.post("/members", status_code=201)
async def add_member(body: FamilyMemberIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    h = await _household(db, user)
    if len(h.members) >= 20:
        raise HTTPException(400, "Maximum of 20 household members")
    m = FamilyMember(household_id=h.id, **body.model_dump())
    db.add(m)
    await db.commit()
    return {"id": m.id, "detail": "Member added"}


@router.put("/members/{member_id}")
async def update_member(member_id: int, body: FamilyMemberIn, user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    h = await _household(db, user)
    m = (await db.execute(select(FamilyMember).where(FamilyMember.id == member_id,
                                                     FamilyMember.household_id == h.id))).scalar_one_or_none()
    if m is None:
        raise HTTPException(404, "Member not found")
    for k, v in body.model_dump().items():
        setattr(m, k, v)
    await db.commit()
    return {"id": m.id, "detail": "Member updated"}


@router.delete("/members/{member_id}")
async def delete_member(member_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    h = await _household(db, user)
    m = (await db.execute(select(FamilyMember).where(FamilyMember.id == member_id,
                                                     FamilyMember.household_id == h.id))).scalar_one_or_none()
    if m is None:
        raise HTTPException(404, "Member not found")
    await db.delete(m)
    await db.commit()
    return {"detail": "Member removed"}


@router.put("/checklist")
async def update_checklist(body: ChecklistUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _, bundle, _, _ = await conditions_for(user)
    date = local_date(bundle)
    cl = (await db.execute(select(FamilyChecklist).where(FamilyChecklist.user_id == user.id,
                                                         FamilyChecklist.date == date))).scalar_one_or_none()
    if cl is None:
        cl = FamilyChecklist(user_id=user.id, date=date, checked=[])
        db.add(cl)
    cl.checked = list(dict.fromkeys(body.checked))
    await db.commit()
    return {"date": date, "checked": cl.checked}
