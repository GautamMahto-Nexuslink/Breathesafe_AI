from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.utils.validators import AGE_GROUPS, COMMUTE_MODES, COOKING_FUELS, clean_text, validate_choice, validate_time


class CompleteRecommendation(BaseModel):
    id: int
    completed: bool = True


class PlanItemUpdate(BaseModel):
    time: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    completed: bool | None = None

    _t = field_validator("time")(validate_time)


class PlanItemCreate(BaseModel):
    time: str
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    category: str = Field(default="custom", max_length=32)

    _t = field_validator("time")(validate_time)


class Room(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    type: Literal["bedroom", "living", "kitchen", "bathroom", "study", "other"] = "other"
    area_m2: float | None = Field(default=None, gt=0, le=500)
    ceiling_height_m: float | None = Field(default=None, gt=1.5, le=8)
    windows_face_road: bool = False
    has_purifier: bool = False


class IndoorAnswers(BaseModel):
    has_air_purifier: bool = False
    purifier_cadr_m3h: float | None = Field(default=None, ge=0, le=3000)
    purifier_room: str | None = Field(default=None, max_length=60)
    has_exhaust_fan: bool = False
    has_ac: bool = False
    has_mech_ventilation: bool = False
    has_indoor_plants: bool = False
    cooking_fuel: str | None = None
    smoking_indoors: bool = False
    incense_candles_frequency: Literal["never", "monthly", "weekly", "daily"] = "never"
    mosquito_coils: bool = False
    dampness_or_mold: bool = False
    visible_dust_level: Literal["low", "medium", "high"] = "medium"
    filter_last_changed: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    filter_interval_months: int = Field(default=6, ge=1, le=24)
    rooms: list[Room] = Field(default_factory=list, max_length=12)

    @field_validator("cooking_fuel")
    @classmethod
    def _fuel(cls, v):
        return validate_choice(v, COOKING_FUELS, "cooking_fuel")


class CalculateRequest(BaseModel):
    calculator: Literal["commute_switch", "idling_reduction", "trip_consolidation", "cooking_switch",
                        "electricity_reduction", "led_upgrade", "waste_burning_avoided", "composting", "reusable_bags"]
    params: dict = Field(default_factory=dict)


class CommitRequest(BaseModel):
    key: str = Field(min_length=1, max_length=64)


class FamilyMemberIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    age_group: str
    age: int | None = Field(default=None, ge=0, le=120)
    respiratory_sensitive: bool = False
    outdoor_activities: list[str] | None = None
    notes: str | None = Field(default=None, max_length=300)

    @field_validator("age_group")
    @classmethod
    def _ag(cls, v):
        return validate_choice(v, AGE_GROUPS, "age_group")

    @field_validator("name", "notes")
    @classmethod
    def _clean(cls, v):
        return clean_text(v, 300)


class ChecklistUpdate(BaseModel):
    checked: list[str] = Field(default_factory=list, max_length=30)


class AlertSettingsIn(BaseModel):
    aqi_threshold: int = Field(default=150, ge=0, le=500)
    pm25_threshold: float = Field(default=55.5, ge=0, le=1000)
    pm25_rise_alerts: bool = True
    forecast_alerts: bool = True
    filter_reminders: bool = True
    routine_reminders: bool = True
    family_alerts: bool = True
    email_enabled: bool = False


class JoinChallenge(BaseModel):
    challenge_id: int


class ChallengeProgress(BaseModel):
    actions: int = Field(default=1, ge=1, le=10)


class PostIn(BaseModel):
    content: str = Field(min_length=3, max_length=600)
    category: Literal["tip", "transport", "indoor", "waste", "energy", "question"] = "tip"

    @field_validator("content")
    @classmethod
    def _c(cls, v):
        return clean_text(v, 600)


class CarpoolIn(BaseModel):
    from_area: str = Field(min_length=2, max_length=120, description="Neighbourhood only - no exact address")
    to_area: str = Field(min_length=2, max_length=120)
    departure_time: str
    seats: int = Field(default=3, ge=1, le=8)

    _t = field_validator("departure_time")(validate_time)


class EventIn(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    type: Literal["tree_planting", "cleanup", "awareness", "carpool_day"] = "tree_planting"
    description: str = Field(min_length=3, max_length=1000)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str
    area: str = Field(min_length=2, max_length=160)

    _t = field_validator("time")(validate_time)


__all__ = ["CompleteRecommendation", "PlanItemUpdate", "PlanItemCreate", "IndoorAnswers", "CalculateRequest",
           "CommitRequest", "FamilyMemberIn", "ChecklistUpdate", "AlertSettingsIn", "JoinChallenge", "ChallengeProgress",
           "PostIn", "CarpoolIn", "EventIn", "COMMUTE_MODES"]
