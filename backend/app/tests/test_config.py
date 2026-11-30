from app.config import Settings
from app.database import engine_config


def test_postgres_urls_get_async_driver():
    assert Settings(database_url="postgres://u:p@h:5432/db").database_url == "postgresql+asyncpg://u:p@h:5432/db"
    assert Settings(database_url="postgresql://u:p@h/db").database_url == "postgresql+asyncpg://u:p@h/db"
    assert Settings(database_url="sqlite+aiosqlite:///x.db").database_url == "sqlite+aiosqlite:///x.db"


def test_sslmode_translated_for_asyncpg():
    url, kw = engine_config("postgresql+asyncpg://u:p@host/db?sslmode=require&channel_binding=require")
    assert "sslmode" not in url and "channel_binding" not in url and ":p@" in url
    assert kw["connect_args"] == {"ssl": "require"}
    url, kw = engine_config("postgresql+asyncpg://u:p@host/db")
    assert "connect_args" not in kw
