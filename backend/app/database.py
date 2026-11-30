"""Async SQLAlchemy engine/session setup (PostgreSQL via asyncpg, SQLite via aiosqlite)."""
from collections.abc import AsyncGenerator

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

LIBPQ_ONLY_PARAMS = ("sslmode", "channel_binding")


def engine_config(url: str) -> tuple[str, dict]:
    """Return (url, engine kwargs). Converts libpq-style ?sslmode=require (Render external URLs, Neon,
    Supabase) into asyncpg's ssl argument, which is what asyncpg actually understands."""
    kwargs: dict = {"echo": False, "pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        return url, kwargs
    u = make_url(url)
    sslmode = u.query.get("sslmode")
    if any(k in u.query for k in LIBPQ_ONLY_PARAMS):
        u = u.difference_update_query(LIBPQ_ONLY_PARAMS)
    if sslmode and sslmode != "disable":
        kwargs["connect_args"] = {"ssl": "require" if sslmode in ("require", "prefer", "allow") else sslmode}
    return u.render_as_string(hide_password=False), kwargs


_url, engine_kwargs = engine_config(settings.database_url)
engine = create_async_engine(_url, **engine_kwargs)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


async def create_all() -> None:
    import app.models  # noqa: F401  (register models)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
