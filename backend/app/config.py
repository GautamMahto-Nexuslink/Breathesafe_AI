"""Application configuration loaded from environment variables (.env supported)."""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "BreatheSafe AI"
    environment: str = "development"  # development | production
    log_level: str = "INFO"

    # Database: PostgreSQL in Docker, SQLite fallback for local development
    database_url: str = "sqlite+aiosqlite:///./breathesafe.db"
    auto_create_tables: bool = True  # create tables on startup (SQLite dev). Docker uses Alembic.
    seed_demo_data: bool = True

    # Security
    jwt_secret: str = "dev-only-change-me-please-32-bytes-min"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://localhost:8080"
    frontend_url: str = "http://localhost:5173"
    password_reset_expire_minutes: int = 30

    # AI providers
    ai_provider: str = "gemini"  # gemini | openai | none
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 30.0
    chat_rate_limit_per_minute: int = 10

    # Environmental data
    air_quality_provider: str = "open-meteo"  # open-meteo | demo
    demo_mode: bool = False  # force clearly-labelled demo data everywhere
    allow_demo_fallback: bool = True  # use labelled demo data if live provider fails
    http_timeout_seconds: float = 10.0
    cache_ttl_seconds: int = 600
    default_city: str = "New Delhi"
    default_lat: float = 28.6139
    default_lon: float = 77.2090
    geocoder_user_agent: str = "BreatheSafeAI/1.0 (hackathon demo)"

    # Impact calculator defaults (override per region)
    currency: str = "INR"
    fuel_price_per_litre: float = 105.0
    electricity_price_per_kwh: float = 8.0
    grid_emission_factor_kg_per_kwh: float = 0.71
    lpg_price_per_kg: float = 61.0
    public_transport_fare_per_km: float = 2.0

    # Alerts
    alert_check_interval_minutes: int = 15

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, v: str) -> str:
        """Hosting providers hand out postgres:// URLs; the app needs the asyncpg driver."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+asyncpg://" + v[len(prefix):]
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
