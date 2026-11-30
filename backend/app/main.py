"""BreatheSafe AI - FastAPI application entrypoint."""
import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal, create_all
from app.routers import (air_quality, alerts, auth, chatbot, community, daily_plan, family, indoor_air, live,
                         recommendations, sustainability, users)
from app.services import alert_service, ai_service
from app.services.http import close as close_http

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("breathesafe")

REQUEST_TIMEOUT_SECONDS = 60


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await create_all()
    if settings.seed_demo_data:
        from app.seed import seed
        try:
            await seed()
        except Exception as exc:
            log.warning("Seeding skipped: %s", exc)
    stop = asyncio.Event()
    task = asyncio.create_task(alert_service.background_loop(stop))
    log.info("BreatheSafe AI started (env=%s, ai=%s, demo_mode=%s)", settings.environment,
             ai_service.ai_status()["mode"], settings.demo_mode)
    yield
    stop.set()
    await task
    await close_http()


app = FastAPI(
    title="BreatheSafe AI API",
    version="1.0.0",
    description="GenAI-powered winter smog & urban air pollution assistant. All AQI values use the US EPA AQI scale.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def timing_and_timeout(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await asyncio.wait_for(call_next(request), timeout=REQUEST_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        log.error("Request timed out: %s %s", request.method, request.url.path)
        return JSONResponse({"detail": "The request took too long. Please try again."}, status_code=504)
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Response-Time-ms"] = f"{ms:.0f}"
    if request.url.path.startswith("/api"):
        log.info("%s %s -> %s (%.0f ms)", request.method, request.url.path, response.status_code, ms)
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"].removeprefix("Value error, ")}
              for e in exc.errors()]
    msg = "; ".join(f"{e['field']}: {e['message']}" if e["field"] else e["message"] for e in errors)
    return JSONResponse({"detail": msg or "Invalid input", "errors": errors}, status_code=422)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)


for r in (auth.router, users.router, air_quality.router, chatbot.router, recommendations.router, daily_plan.router,
          indoor_air.router, sustainability.router, family.router, community.router, alerts.router, live.router):
    app.include_router(r)


@app.get("/api/health", tags=["System"])
async def health():
    db_ok = True
    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok, "ai": ai_service.ai_status(),
            "demo_mode": settings.demo_mode, "air_quality_provider": settings.air_quality_provider,
            "aqi_standard": "US EPA AQI"}
