from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Alert, User
from app.schemas.recommendation import AlertSettingsIn
from app.services import alert_service
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


def _settings_out(s) -> dict:
    return {k: getattr(s, k) for k in AlertSettingsIn.model_fields}


@router.get("")
async def list_alerts(evaluate: bool = True, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    new_count = 0
    if evaluate:
        try:
            new_count = len(await alert_service.evaluate_user(db, user))
        except Exception:  # data provider down - still return stored alerts
            await db.rollback()
    rows = (await db.execute(select(Alert).where(Alert.user_id == user.id).order_by(Alert.created_at.desc()).limit(50))).scalars().all()
    unread = (await db.execute(select(func.count()).where(Alert.user_id == user.id, Alert.read.is_(False)))).scalar_one()
    s = await alert_service.get_settings(db, user.id)
    await db.commit()
    return {"alerts": [{"id": a.id, "type": a.type, "severity": a.severity, "title": a.title, "message": a.message,
                        "read": a.read, "is_demo_data": a.is_demo_data, "created_at": a.created_at.isoformat()} for a in rows],
            "unread_count": int(unread), "new_count": new_count, "settings": _settings_out(s)}


@router.get("/settings")
async def get_settings(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    s = await alert_service.get_settings(db, user.id)
    await db.commit()
    return _settings_out(s)


@router.put("/settings")
async def put_settings(body: AlertSettingsIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    s = await alert_service.get_settings(db, user.id)
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    await db.commit()
    return _settings_out(s)


@router.post("/{alert_id}/read")
async def mark_read(alert_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    a = (await db.execute(select(Alert).where(Alert.id == alert_id, Alert.user_id == user.id))).scalar_one_or_none()
    if a is None:
        raise HTTPException(404, "Alert not found")
    a.read = True
    await db.commit()
    return {"id": a.id, "read": True}


@router.post("/read-all")
async def read_all(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await db.execute(update(Alert).where(Alert.user_id == user.id).values(read=True))
    await db.commit()
    return {"detail": "All alerts marked as read"}
