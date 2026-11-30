from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models._common import utcnow


class Household(Base):
    """User's household + lifestyle profile collected during onboarding."""
    __tablename__ = "households"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)

    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)

    household_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    commute_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    commute_distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)  # one way
    commute_days_per_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vehicle_efficiency_km_per_l: Mapped[float | None] = mapped_column(Float, nullable=True)
    routine_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    work_start: Mapped[str | None] = mapped_column(String(5), nullable=True)
    work_end: Mapped[str | None] = mapped_column(String(5), nullable=True)
    wake_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    outdoor_activities: Mapped[list | None] = mapped_column(JSON, nullable=True)
    outdoor_minutes_per_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cooking_fuel: Mapped[str | None] = mapped_column(String(32), nullable=True)

    has_air_purifier: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    purifier_cadr_m3h: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_exhaust_fan: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    has_ac: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    has_mech_ventilation: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    has_indoor_plants: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    preferences: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # free-form household prefs
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    routine_template: Mapped[list | None] = mapped_column(JSON, nullable=True)  # saved daily routine
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="household")
    members = relationship("FamilyMember", back_populates="household", cascade="all, delete-orphan",
                           lazy="selectin", order_by="FamilyMember.id")


class FamilyMember(Base):
    __tablename__ = "family_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("households.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    age_group: Mapped[str] = mapped_column(String(20))  # child | adult | older_adult
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    respiratory_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)  # self-reported, optional
    outdoor_activities: Mapped[list | None] = mapped_column(JSON, nullable=True)
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    household = relationship("Household", back_populates="members")


class FamilyChecklist(Base):
    __tablename__ = "family_checklists"
    __table_args__ = (UniqueConstraint("user_id", "date", name="uq_checklist_user_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    date: Mapped[str] = mapped_column(String(10), index=True)  # local YYYY-MM-DD
    checked: Mapped[list] = mapped_column(JSON, default=list)
