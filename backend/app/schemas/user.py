from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.utils.validators import (COMMUTE_MODES, COOKING_FUELS, OUTDOOR_ACTIVITIES, ROUTINE_TYPES, clean_text,
                                  validate_choice, validate_password, validate_time)


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str

    _pw = field_validator("password")(validate_password)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name is required")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str

    _pw = field_validator("password")(validate_password)


class HouseholdOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    city: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    timezone: str | None = None
    household_size: int | None = None
    commute_mode: str | None = None
    commute_distance_km: float | None = None
    commute_days_per_week: int | None = None
    vehicle_efficiency_km_per_l: float | None = None
    routine_type: str | None = None
    work_start: str | None = None
    work_end: str | None = None
    wake_time: str | None = None
    outdoor_activities: list[str] | None = None
    outdoor_minutes_per_day: int | None = None
    cooking_fuel: str | None = None
    has_air_purifier: bool | None = None
    purifier_cadr_m3h: float | None = None
    has_exhaust_fan: bool | None = None
    has_ac: bool | None = None
    has_mech_ventilation: bool | None = None
    has_indoor_plants: bool | None = None
    preferences: dict | None = None
    notes: str | None = None
    onboarding_completed: bool = False


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    is_demo: bool
    public_alias: str | None = None
    created_at: datetime
    household: HouseholdOut | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdate(BaseModel):
    """All fields optional so onboarding questions can be skipped."""
    name: str | None = Field(default=None, max_length=120)
    public_alias: str | None = Field(default=None, max_length=60)
    city: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    timezone: str | None = Field(default=None, max_length=64)
    household_size: int | None = Field(default=None, ge=1, le=30)
    commute_mode: str | None = None
    commute_distance_km: float | None = Field(default=None, ge=0, le=500)
    commute_days_per_week: int | None = Field(default=None, ge=0, le=7)
    vehicle_efficiency_km_per_l: float | None = Field(default=None, gt=0, le=150)
    routine_type: str | None = None
    work_start: str | None = None
    work_end: str | None = None
    wake_time: str | None = None
    outdoor_activities: list[str] | None = None
    outdoor_minutes_per_day: int | None = Field(default=None, ge=0, le=1440)
    cooking_fuel: str | None = None
    has_air_purifier: bool | None = None
    purifier_cadr_m3h: float | None = Field(default=None, ge=0, le=3000)
    has_exhaust_fan: bool | None = None
    has_ac: bool | None = None
    has_mech_ventilation: bool | None = None
    has_indoor_plants: bool | None = None
    preferences: dict | None = None
    notes: str | None = Field(default=None, max_length=2000)
    onboarding_completed: bool | None = None

    @field_validator("commute_mode")
    @classmethod
    def _mode(cls, v):
        return validate_choice(v, COMMUTE_MODES, "commute_mode")

    @field_validator("cooking_fuel")
    @classmethod
    def _fuel(cls, v):
        return validate_choice(v, COOKING_FUELS, "cooking_fuel")

    @field_validator("routine_type")
    @classmethod
    def _routine(cls, v):
        return validate_choice(v, ROUTINE_TYPES, "routine_type")

    @field_validator("work_start", "work_end", "wake_time")
    @classmethod
    def _time(cls, v):
        return validate_time(v)

    @field_validator("outdoor_activities")
    @classmethod
    def _acts(cls, v):
        if v is None:
            return v
        bad = [a for a in v if a not in OUTDOOR_ACTIVITIES]
        if bad:
            raise ValueError(f"Unknown outdoor activities: {bad}")
        return v

    @field_validator("notes", "city", "public_alias", "name")
    @classmethod
    def _clean(cls, v):
        return clean_text(v)


class ActivityLogIn(BaseModel):
    outdoor_minutes: int = Field(default=0, ge=0, le=1440)
    outdoor_exercise_minutes: int = Field(default=0, ge=0, le=1440)
    commute_minutes: int = Field(default=0, ge=0, le=1440)
    commute_mode: str | None = None
    wore_respirator: bool = False
    purifier_hours: int = Field(default=0, ge=0, le=24)

    @field_validator("commute_mode")
    @classmethod
    def _mode(cls, v):
        return validate_choice(v, COMMUTE_MODES, "commute_mode")
