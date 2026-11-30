"""WebSocket live updates: pushes current conditions and unread alert count every minute."""
import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Alert, User
from app.services.context import conditions_for
from app.utils.security import decode_token

router = APIRouter(tags=["Live updates"])
log = logging.getLogger(__name__)


@router.websocket("/ws/live")
async def live(ws: WebSocket, token: str | None = None):
    user_id = decode_token(token) if token else None
    if user_id is None:
        await ws.close(code=4401)
        return
    await ws.accept()
    try:
        while True:
            async with SessionLocal() as db:
                user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
                if user is None:
                    await ws.close(code=4401)
                    return
                try:
                    _, _, current, _ = await conditions_for(user)
                    await ws.send_json({"type": "conditions", "data": {
                        "aqi": current["aqi"], "category": current["category"], "pm2_5": current["pollutants"]["pm2_5"],
                        "observed_at": current["observed_at"], "is_demo": current["source"]["is_demo"]}})
                except Exception as exc:
                    log.debug("live conditions failed: %s", exc)
                unread = (await db.execute(select(func.count()).where(Alert.user_id == user_id,
                                                                      Alert.read.is_(False)))).scalar_one()
                await ws.send_json({"type": "alerts", "unread_count": int(unread)})
            try:
                msg = await asyncio.wait_for(ws.receive_text(), timeout=60)
                if msg == "ping":
                    await ws.send_json({"type": "pong"})
            except asyncio.TimeoutError:
                pass
    except (WebSocketDisconnect, RuntimeError):
        return
    except Exception as exc:  # never let a live-update socket crash the worker
        log.debug("live socket closed: %s", exc)
        if ws.client_state == WebSocketState.CONNECTED:
            await ws.close()
