"""Shared validation helpers and allowed enumerations."""
import re

COMMUTE_MODES = ["car_petrol", "car_diesel", "car_cng", "car_ev", "motorcycle", "scooter_ev",
                 "auto_rickshaw", "bus", "metro", "train", "carpool", "bicycle", "walk", "work_from_home"]
COOKING_FUELS = ["lpg", "piped_gas", "induction", "electric", "biomass", "kerosene", "coal", "other"]
AGE_GROUPS = ["child", "adult", "older_adult"]
ROUTINE_TYPES = ["office", "school", "home", "shift", "mixed"]
OUTDOOR_ACTIVITIES = ["walking", "jogging", "cycling", "yoga", "sports", "kids_play", "gardening", "none"]

PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,128}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def validate_password(value: str) -> str:
    if not PASSWORD_RE.match(value):
        raise ValueError("Password must be 8-128 characters and include at least one letter and one number")
    return value


def validate_time(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if not TIME_RE.match(value):
        raise ValueError("Time must be in HH:MM 24-hour format")
    return value


def validate_choice(value: str | None, allowed: list[str], field: str) -> str | None:
    if value is None or value == "":
        return None
    if value not in allowed:
        raise ValueError(f"{field} must be one of: {', '.join(allowed)}")
    return value


def clean_text(value: str | None, max_len: int = 2000) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value[:max_len]
