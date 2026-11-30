"""US EPA AQI scale helpers.

All AQI values in BreatheSafe AI are on the **US EPA AQI** scale. Live values come from
Open-Meteo's `us_aqi` field (computed from CAMS model data). We never mix in other national
scales (e.g. India NAQI) without conversion.
"""
from dataclasses import dataclass

AQI_STANDARD = "US EPA AQI"


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    low: int
    high: int
    color: str
    risk_level: str


CATEGORIES = [
    Category("good", "Good", 0, 50, "#16a34a", "low"),
    Category("moderate", "Moderate", 51, 100, "#ca8a04", "moderate"),
    Category("usg", "Unhealthy for Sensitive Groups", 101, 150, "#ea580c", "high"),
    Category("unhealthy", "Unhealthy", 151, 200, "#dc2626", "very_high"),
    Category("very_unhealthy", "Very Unhealthy", 201, 300, "#9333ea", "severe"),
    Category("hazardous", "Hazardous", 301, 500, "#7f1d1d", "hazardous"),
]

# General-public and sensitive-group guidance, paraphrased from US EPA AirNow activity guidance.
ADVISORIES = {
    "good": ("Air quality is satisfactory. It's a good day to be active outside.",
             "No special precautions needed."),
    "moderate": ("Air quality is acceptable for most people.",
                 "Unusually sensitive people should consider reducing prolonged or heavy outdoor exertion."),
    "usg": ("Most people are unlikely to be affected, but reduce long or intense outdoor activity if you notice symptoms.",
            "Children, older adults, and people with heart or lung conditions should reduce prolonged or heavy outdoor exertion."),
    "unhealthy": ("Everyone should reduce prolonged or heavy outdoor exertion and take more breaks.",
                  "Children, older adults, and people with heart or lung conditions should avoid prolonged or heavy outdoor exertion."),
    "very_unhealthy": ("Everyone should avoid prolonged or heavy outdoor exertion. Move activities indoors or reschedule.",
                       "Children, older adults, and people with heart or lung conditions should avoid all physical activity outdoors."),
    "hazardous": ("Health warning of emergency conditions: everyone should avoid all physical activity outdoors.",
                  "Sensitive groups should remain indoors with windows closed and keep activity levels low."),
}

# EPA breakpoints (2024 revision for PM2.5). (C_low, C_high, I_low, I_high)
PM25_BREAKPOINTS = [
    (0.0, 9.0, 0, 50), (9.1, 35.4, 51, 100), (35.5, 55.4, 101, 150),
    (55.5, 125.4, 151, 200), (125.5, 225.4, 201, 300), (225.5, 325.4, 301, 500),
]
PM10_BREAKPOINTS = [
    (0, 54, 0, 50), (55, 154, 51, 100), (155, 254, 101, 150),
    (255, 354, 151, 200), (355, 424, 201, 300), (425, 604, 301, 500),
]


def _linear(c: float, table) -> int:
    for c_lo, c_hi, i_lo, i_hi in table:
        if c <= c_hi:
            c = max(c, c_lo)
            return round((i_hi - i_lo) / (c_hi - c_lo) * (c - c_lo) + i_lo)
    return 500


def aqi_from_pm25(pm25: float) -> int:
    return _linear(round(max(pm25, 0.0), 1), PM25_BREAKPOINTS)


def aqi_from_pm10(pm10: float) -> int:
    return _linear(round(max(pm10, 0.0)), PM10_BREAKPOINTS)


def category_for(aqi: float | None) -> Category | None:
    if aqi is None:
        return None
    for cat in CATEGORIES:
        if aqi <= cat.high:
            return cat
    return CATEGORIES[-1]


def category_dict(aqi: float | None) -> dict | None:
    cat = category_for(aqi)
    if cat is None:
        return None
    return {"key": cat.key, "label": cat.label, "range": f"{cat.low}-{cat.high}" if cat.key != "hazardous" else "301+",
            "color": cat.color, "risk_level": cat.risk_level}


def advisory_for(aqi: float | None) -> dict:
    cat = category_for(aqi)
    if cat is None:
        return {"general": "Air quality data unavailable.", "sensitive": "Check again later."}
    general, sensitive = ADVISORIES[cat.key]
    return {"general": general, "sensitive": sensitive}


def scale_definition() -> list[dict]:
    return [{"key": c.key, "label": c.label, "low": c.low, "high": c.high, "color": c.color} for c in CATEGORIES]


WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Dense drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 80: "Rain showers", 81: "Rain showers", 82: "Violent rain showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}


def weather_description(code: int | None) -> str:
    if code is None:
        return "Unknown"
    return WEATHER_CODES.get(int(code), "Mixed conditions")
