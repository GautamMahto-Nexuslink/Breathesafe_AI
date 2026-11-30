from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Household, User
from app.schemas.user import ProfileUpdate, UserOut
from app.services import location_service
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/users", tags=["Users & onboarding"])


@router.get("/me", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.put("/me/profile", response_model=UserOut)
async def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        user.name = data.pop("name")
    else:
        data.pop("name", None)
    if "public_alias" in data:
        user.public_alias = data.pop("public_alias") or None
    h = user.household
    if h is None:
        h = Household(user_id=user.id)
        db.add(h)
    # Resolve coordinates <-> city name when only one is given
    if data.get("city") and data.get("latitude") is None and h.latitude is None:
        res = await location_service.search(data["city"], count=1)
        if res:
            data.update(latitude=res[0]["latitude"], longitude=res[0]["longitude"], timezone=res[0].get("timezone"))
    if data.get("latitude") is not None and not data.get("city"):
        rev = await location_service.reverse(data["latitude"], data["longitude"])
        data["city"] = rev.get("name")
    for k, v in data.items():
        setattr(h, k, v)
    await db.commit()
    user = (await db.execute(select(User).where(User.id == user.id).execution_options(populate_existing=True))).scalar_one()
    return UserOut.model_validate(user)


@router.delete("/me", status_code=204)
async def delete_account(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Permanently delete the account and all associated personal data."""
    await db.delete(user)
    await db.commit()


@router.get("/locations/search")
async def search_locations(q: str = Query(min_length=2, max_length=80)):
    return {"results": await location_service.search(q)}


@router.get("/locations/reverse")
async def reverse_location(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
    return await location_service.reverse(lat, lon)
