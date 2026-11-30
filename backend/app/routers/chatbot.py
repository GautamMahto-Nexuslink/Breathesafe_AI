from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import ChatMessage, User
from app.schemas.chatbot import ChatRequest
from app.services import ai_service
from app.services.context import user_location
from app.services.recommendation_engine import daily_recommendations, members_list, profile_dict
from app.utils.rate_limit import check as rate_check
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/chat", tags=["Breathe AI chatbot"])

SUGGESTED = [
    "Is it safe to go outside today?",
    "Can my children play outside?",
    "How can I improve indoor air quality?",
    "What is the best time to walk today?",
    "How can I reduce my daily pollution exposure?",
    "Which mask should I use during severe smog?",
    "How can my family reduce its carbon footprint?",
    "Why is the AQI so high in my location?",
]


def _out(m: ChatMessage) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "structured": m.structured,
            "created_at": m.created_at.isoformat()}


@router.post("")
async def send_message(body: ChatRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rate_check(f"chat:{user.id}", settings.chat_rate_limit_per_minute, 60)
    history_rows = (await db.execute(select(ChatMessage).where(ChatMessage.user_id == user.id)
                                     .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(10))).scalars().all()
    history = [{"role": m.role, "content": m.content} for m in reversed(history_rows)]

    location, tz = user_location(user)
    try:
        tools = await ai_service.run_tools(body.message, location, tz)
    except RuntimeError as exc:
        raise HTTPException(503, f"Environmental data unavailable: {exc}") from exc
    profile = profile_dict(user.household)
    members = members_list(user.household)
    recs = daily_recommendations(tools["current"], tools["forecast"], profile, members)
    context = ai_service.build_context(tools, profile, members, recs, user.name)
    result = await ai_service.chat(body.message, history, context, tools["tools_used"])

    user_msg = ChatMessage(user_id=user.id, role="user", content=body.message)
    db.add(user_msg)
    await db.flush()
    ai_msg = ChatMessage(user_id=user.id, role="assistant", content=result["answer"], structured=result)
    db.add(ai_msg)
    await db.commit()
    return {"user_message": _out(user_msg), "message": _out(ai_msg)}


@router.get("/history")
async def get_history(limit: int = 50, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    limit = max(1, min(limit, 200))
    rows = (await db.execute(select(ChatMessage).where(ChatMessage.user_id == user.id)
                             .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(limit))).scalars().all()
    return {"messages": [_out(m) for m in reversed(rows)], "ai_status": ai_service.ai_status()}


@router.delete("/history")
async def clear_history(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await db.execute(delete(ChatMessage).where(ChatMessage.user_id == user.id))
    await db.commit()
    return {"detail": "Conversation cleared"}


@router.get("/suggestions")
async def suggestions():
    return {"suggestions": SUGGESTED}


@router.get("/status")
async def status():
    return ai_service.ai_status()
