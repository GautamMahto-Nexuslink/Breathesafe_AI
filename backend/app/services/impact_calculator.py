"""Deterministic, transparent impact calculations.

Three *separate* metric families are produced - they are never mixed:
  1. personal_exposure    - estimated change in the pollution a person breathes (relative / indicative).
  2. household_emissions  - estimated CO2 (and local pollutants) a household avoids emitting (kg/month).
  3. community_emissions  - aggregation of many households' estimated emission reductions.

Important: avoiding CO2 emissions is NOT a measured reduction of the ambient AQI. A single household's
choices have a negligible, unmeasurable effect on local AQI; their value is cumulative and long-term.

All factors are approximate, sourced from widely-cited public figures (IPCC fuel factors, India CEA grid
baseline, BS-VI type-approval limits, peer-reviewed open-burning factors) and listed in each result.
"""
from __future__ import annotations

from app.config import settings

WEEKS_PER_MONTH = 4.33

# kg CO2 per litre of fuel combusted (IPCC default-derived)
CO2_PER_LITRE = {"petrol": 2.31, "diesel": 2.68}

# Default fuel efficiency (km per litre) when the user hasn't provided one
DEFAULT_KM_PER_L = {"car_petrol": 15.0, "car_diesel": 18.0, "motorcycle": 45.0}

# kg CO2 per passenger-km for modes not computed from fuel efficiency (approximate, Indian context)
CO2_PER_PKM = {
    "car_cng": 0.13, "car_ev": 0.15 * 0.71, "scooter_ev": 0.03 * 0.71, "auto_rickshaw": 0.07,
    "bus": 0.035, "metro": 0.03, "train": 0.02, "bicycle": 0.0, "walk": 0.0, "work_from_home": 0.0,
}

# Local pollutant factors, g/km per vehicle - BS-VI type-approval limits (a LOWER bound; real-world is often higher)
LOCAL_FACTORS_G_PER_KM = {
    "car_petrol": {"nox": 0.06, "pm2_5": 0.0045},
    "car_diesel": {"nox": 0.08, "pm2_5": 0.0045},
    "car_cng": {"nox": 0.06, "pm2_5": 0.0045},
    "motorcycle": {"nox": 0.06, "pm2_5": 0.0045},
    "auto_rickshaw": {"nox": 0.06, "pm2_5": 0.0045},
}

PERSONAL_VEHICLES = {"car_petrol", "car_diesel", "car_cng", "car_ev", "motorcycle", "scooter_ev"}

MODE_LABELS = {
    "car_petrol": "petrol car", "car_diesel": "diesel car", "car_cng": "CNG car", "car_ev": "electric car",
    "motorcycle": "motorcycle", "scooter_ev": "electric scooter", "auto_rickshaw": "auto-rickshaw", "bus": "bus",
    "metro": "metro", "train": "train", "carpool": "carpool", "bicycle": "bicycle", "walk": "walking",
    "work_from_home": "working from home",
}


def _round(v: float, n: int = 1) -> float:
    return round(v + 0.0, n)


def co2_per_km(mode: str, km_per_l: float | None = None, occupancy: float = 1.0) -> tuple[float, str]:
    """Return (kg CO2 per person-km, explanation)."""
    if mode in ("car_petrol", "motorcycle", "car_diesel"):
        fuel = "diesel" if mode == "car_diesel" else "petrol"
        eff = km_per_l or DEFAULT_KM_PER_L[mode]
        f = CO2_PER_LITRE[fuel] / eff / max(occupancy, 1)
        return f, f"{CO2_PER_LITRE[fuel]} kg CO2/L ÷ {eff:g} km/L" + (f" ÷ {occupancy:g} occupants" if occupancy > 1 else "")
    if mode == "carpool":
        f, why = co2_per_km("car_petrol", km_per_l, occupancy=max(occupancy, 3))
        return f, why
    f = CO2_PER_PKM.get(mode, 0.0)
    return f, f"{f:.3f} kg CO2 per passenger-km (approximate average for {MODE_LABELS.get(mode, mode)})"


def fuel_cost_per_km(mode: str, km_per_l: float | None, occupancy: float = 1.0) -> float:
    if mode in ("car_petrol", "car_diesel", "motorcycle"):
        eff = km_per_l or DEFAULT_KM_PER_L[mode]
        return settings.fuel_price_per_litre / eff / max(occupancy, 1)
    if mode == "carpool":
        return settings.fuel_price_per_litre / (km_per_l or DEFAULT_KM_PER_L["car_petrol"]) / 3
    if mode in ("bus", "metro", "train"):
        return settings.public_transport_fare_per_km
    if mode == "auto_rickshaw":
        return 12.0
    if mode == "car_ev":
        return 0.15 * settings.electricity_price_per_kwh
    if mode == "scooter_ev":
        return 0.03 * settings.electricity_price_per_kwh
    return 0.0


def commute_switch(distance_km_one_way: float, days_per_week: float, from_mode: str, to_mode: str,
                   km_per_l: float | None = None, share_of_days: float = 1.0) -> dict:
    """Estimate monthly impact of switching a commute mode (household_emissions)."""
    monthly_km = distance_km_one_way * 2 * days_per_week * WEEKS_PER_MONTH * share_of_days
    f_from, why_from = co2_per_km(from_mode, km_per_l)
    f_to, why_to = co2_per_km(to_mode, km_per_l, occupancy=3 if to_mode == "carpool" else 1)
    co2 = (f_from - f_to) * monthly_km
    money = (fuel_cost_per_km(from_mode, km_per_l) - fuel_cost_per_km(to_mode, km_per_l)) * monthly_km
    vkt_avoided = monthly_km if from_mode in PERSONAL_VEHICLES and to_mode not in PERSONAL_VEHICLES else 0.0
    if to_mode == "carpool" and from_mode in PERSONAL_VEHICLES:
        vkt_avoided = monthly_km * (2 / 3)  # 3 people share one car instead of 3 vehicles
    local = LOCAL_FACTORS_G_PER_KM.get(from_mode)
    avoided = {"nox_g": _round(local["nox"] * vkt_avoided), "pm2_5_g": _round(local["pm2_5"] * vkt_avoided, 2)} \
        if local and vkt_avoided else {"nox_g": 0.0, "pm2_5_g": 0.0}
    return {
        "impact_type": "household_emissions",
        "monthly_distance_km": _round(monthly_km),
        "monthly_co2_kg": _round(co2),
        "annual_co2_kg": _round(co2 * 12),
        "monthly_money_saved": _round(money, 0),
        "currency": settings.currency,
        "monthly_vehicle_km_avoided": _round(vkt_avoided),
        "emissions_avoided": avoided,
        "assumptions": [
            f"Distance {distance_km_one_way:g} km each way, {days_per_week:g} days/week"
            + (f", applied on {share_of_days * 100:.0f}% of days" if share_of_days < 1 else "")
            + f" ≈ {monthly_km:.0f} km/month ({WEEKS_PER_MONTH} weeks/month)",
            f"From {MODE_LABELS.get(from_mode, from_mode)}: {why_from} = {f_from:.3f} kg CO2/km",
            f"To {MODE_LABELS.get(to_mode, to_mode)}: {why_to} = {f_to:.3f} kg CO2/km",
            f"Fuel price {settings.fuel_price_per_litre:g} {settings.currency}/L; public transport fare "
            f"≈ {settings.public_transport_fare_per_km:g} {settings.currency}/km",
            "Local pollutant factors use BS-VI type-approval limits (real-world emissions are usually higher)",
        ],
        "methodology": "CO2 saved = (factor_from − factor_to) × monthly km. Money saved = (cost/km_from − cost/km_to) "
                       "× monthly km. Vehicle-km avoided counts only kilometres no longer driven in a personal vehicle.",
        "confidence": "medium",
        "not_ambient_aqi": True,
    }


def idling_reduction(minutes_per_day: float = 10, days_per_month: float = 22, vehicle: str = "car_petrol") -> dict:
    lph = 0.15 if vehicle == "motorcycle" else 0.7  # litres per hour at idle (approx, small vehicle)
    fuel = "diesel" if vehicle == "car_diesel" else "petrol"
    litres = minutes_per_day / 60 * lph * days_per_month
    co2 = litres * CO2_PER_LITRE[fuel]
    return {
        "impact_type": "household_emissions",
        "monthly_co2_kg": _round(co2), "annual_co2_kg": _round(co2 * 12),
        "monthly_money_saved": _round(litres * settings.fuel_price_per_litre, 0), "currency": settings.currency,
        "monthly_fuel_saved_l": _round(litres, 2), "monthly_vehicle_km_avoided": 0.0,
        "emissions_avoided": {"note": "Idling also emits NOx and particles directly at street level near pedestrians."},
        "assumptions": [f"{minutes_per_day:g} minutes of avoidable idling per day, {days_per_month:g} days/month",
                        f"Idle fuel use ≈ {lph} L/hour ({MODE_LABELS.get(vehicle, vehicle)})",
                        f"{CO2_PER_LITRE[fuel]} kg CO2 per litre of {fuel}"],
        "methodology": "Fuel saved = idle minutes ÷ 60 × idle fuel rate × days. CO2 = fuel × CO2 per litre.",
        "confidence": "medium", "not_ambient_aqi": True,
    }


def trip_consolidation(trips_avoided_per_week: float = 2, avg_trip_km: float = 6, mode: str = "car_petrol",
                       km_per_l: float | None = None) -> dict:
    monthly_km = trips_avoided_per_week * avg_trip_km * 2 * WEEKS_PER_MONTH
    f, why = co2_per_km(mode, km_per_l)
    local = LOCAL_FACTORS_G_PER_KM.get(mode, {"nox": 0, "pm2_5": 0})
    return {
        "impact_type": "household_emissions",
        "monthly_co2_kg": _round(f * monthly_km), "annual_co2_kg": _round(f * monthly_km * 12),
        "monthly_money_saved": _round(fuel_cost_per_km(mode, km_per_l) * monthly_km, 0), "currency": settings.currency,
        "monthly_vehicle_km_avoided": _round(monthly_km),
        "emissions_avoided": {"nox_g": _round(local["nox"] * monthly_km), "pm2_5_g": _round(local["pm2_5"] * monthly_km, 2)},
        "assumptions": [f"{trips_avoided_per_week:g} round trips/week combined into others, {avg_trip_km:g} km each way",
                        f"{why} = {f:.3f} kg CO2/km"],
        "methodology": "Avoided km = trips × 2 × distance × 4.33. CO2 = avoided km × factor.",
        "confidence": "medium", "not_ambient_aqi": True,
    }


# Cooking: monthly useful-energy demand scaled from ~1 LPG cylinder (14.2 kg) per 4-person household.
LPG_KG_PER_PERSON_MONTH = 14.2 / 4
LPG_MJ_PER_KG, LPG_STOVE_EFF, INDUCTION_EFF = 46.0, 0.60, 0.85


def cooking_switch(from_fuel: str, to_fuel: str, household_size: int = 4) -> dict:
    size = max(household_size or 4, 1)
    useful_mj = LPG_KG_PER_PERSON_MONTH * size * LPG_MJ_PER_KG * LPG_STOVE_EFF

    def profile(fuel: str) -> dict:
        if fuel in ("lpg", "piped_gas"):
            kg = useful_mj / (LPG_MJ_PER_KG * LPG_STOVE_EFF)
            return {"co2": kg * 2.98, "pm_g": kg * 0.05, "cost": kg * settings.lpg_price_per_kg,
                    "desc": f"{kg:.1f} kg LPG × 2.98 kg CO2/kg"}
        if fuel in ("induction", "electric"):
            kwh = useful_mj / 3.6 / INDUCTION_EFF
            return {"co2": kwh * settings.grid_emission_factor_kg_per_kwh, "pm_g": 0.0,
                    "cost": kwh * settings.electricity_price_per_kwh,
                    "desc": f"{kwh:.0f} kWh × {settings.grid_emission_factor_kg_per_kwh} kg CO2/kWh grid factor"}
        if fuel == "kerosene":
            litres = useful_mj / (35.0 * 0.45)
            return {"co2": litres * 2.52, "pm_g": litres * 1.5, "cost": litres * 60,
                    "desc": f"{litres:.1f} L kerosene × 2.52 kg CO2/L"}
        if fuel in ("biomass", "coal"):
            kg = useful_mj / (16.0 * 0.15)
            fossil = 0.3 if fuel == "biomass" else 1.0  # non-renewable biomass fraction
            factor = 1.75 * fossil if fuel == "biomass" else 2.4
            return {"co2": kg * factor, "pm_g": kg * 8.0, "cost": 0.0,
                    "desc": f"{kg:.0f} kg {fuel} (≈15% stove efficiency); "
                            + ("30% treated as non-renewable" if fuel == "biomass" else "2.4 kg CO2/kg coal")}
        return {"co2": 0.0, "pm_g": 0.0, "cost": 0.0, "desc": "unknown fuel"}

    a, b = profile(from_fuel), profile(to_fuel)
    co2 = a["co2"] - b["co2"]
    notes = []
    if to_fuel in ("induction", "electric") and co2 < 0:
        notes.append("On a coal-heavy grid, induction can emit MORE CO2 than LPG. Its main benefit is removing "
                     "combustion pollutants from your kitchen air.")
    return {
        "impact_type": "household_emissions",
        "monthly_co2_kg": _round(co2), "annual_co2_kg": _round(co2 * 12),
        "monthly_money_saved": _round(a["cost"] - b["cost"], 0), "currency": settings.currency,
        "monthly_vehicle_km_avoided": 0.0,
        "emissions_avoided": {"pm2_5_g": _round(a["pm_g"] - b["pm_g"])},
        "indoor_air_benefit": "high" if from_fuel in ("biomass", "coal", "kerosene") else
                              ("moderate" if to_fuel in ("induction", "electric") else "low"),
        "notes": notes,
        "assumptions": [f"Household of {size}; cooking energy scaled from ~1 LPG cylinder (14.2 kg)/month per 4 people",
                        f"Current: {a['desc']}", f"Alternative: {b['desc']}",
                        "Solid-fuel stove PM2.5 ≈ 8 g/kg fuel; LPG ≈ 0.05 g/kg (approximate literature values)"],
        "methodology": "Same useful cooking energy is assumed for both fuels; fuel quantity = energy ÷ (energy content × "
                       "stove efficiency). CO2 and PM2.5 = quantity × emission factor.",
        "confidence": "low-medium", "not_ambient_aqi": True,
    }


def electricity_reduction(kwh_saved_per_month: float, label: str = "Energy savings") -> dict:
    co2 = kwh_saved_per_month * settings.grid_emission_factor_kg_per_kwh
    return {
        "impact_type": "household_emissions",
        "monthly_co2_kg": _round(co2), "annual_co2_kg": _round(co2 * 12),
        "monthly_money_saved": _round(kwh_saved_per_month * settings.electricity_price_per_kwh, 0),
        "currency": settings.currency, "monthly_kwh_saved": _round(kwh_saved_per_month),
        "monthly_vehicle_km_avoided": 0.0,
        "emissions_avoided": {"note": "Reduced demand lowers power-plant emissions (often far from your home)."},
        "assumptions": [f"{label}: {kwh_saved_per_month:g} kWh/month",
                        f"Grid factor {settings.grid_emission_factor_kg_per_kwh} kg CO2/kWh (India CEA baseline, approx.)",
                        f"Tariff {settings.electricity_price_per_kwh:g} {settings.currency}/kWh"],
        "methodology": "CO2 = kWh saved × grid emission factor; money = kWh × tariff.",
        "confidence": "medium", "not_ambient_aqi": True,
    }


def led_upgrade(bulbs: int = 6, hours_per_day: float = 5, old_watts: float = 15, new_watts: float = 9) -> dict:
    kwh = bulbs * (old_watts - new_watts) * hours_per_day * 30 / 1000
    r = electricity_reduction(kwh, f"{bulbs} bulbs {old_watts:g}W→{new_watts:g}W, {hours_per_day:g} h/day")
    return r


def waste_burning_avoided(kg_per_month: float = 10) -> dict:
    pm = kg_per_month * 9.8  # g PM2.5 per kg open-burned mixed waste (Wiedinmyer et al., 2014, approx.)
    co2 = kg_per_month * 0.8  # fossil-carbon fraction of mixed waste, approx.
    return {
        "impact_type": "household_emissions",
        "monthly_co2_kg": _round(co2), "annual_co2_kg": _round(co2 * 12), "monthly_money_saved": 0.0,
        "currency": settings.currency, "monthly_vehicle_km_avoided": 0.0,
        "emissions_avoided": {"pm2_5_g": _round(pm)},
        "assumptions": [f"{kg_per_month:g} kg/month of waste or leaves that would otherwise be burned openly",
                        "≈ 9.8 g PM2.5 per kg burned (Wiedinmyer et al., 2014)", "≈ 0.8 kg fossil CO2 per kg mixed waste"],
        "methodology": "Avoided emissions = mass not burned × emission factor. Open burning releases smoke at ground "
                       "level, directly affecting nearby households.",
        "confidence": "low-medium", "not_ambient_aqi": True,
    }


def composting(kg_organic_per_month: float = 15) -> dict:
    co2e = kg_organic_per_month * 0.5
    return {
        "impact_type": "household_emissions",
        "monthly_co2_kg": _round(co2e), "annual_co2_kg": _round(co2e * 12), "monthly_money_saved": 0.0,
        "currency": settings.currency, "monthly_vehicle_km_avoided": 0.0, "emissions_avoided": {},
        "assumptions": [f"{kg_organic_per_month:g} kg/month of segregated wet waste composted",
                        "≈ 0.5 kg CO2-equivalent (mostly methane) avoided per kg kept out of open dumps (approx.)"],
        "methodology": "CO2e avoided = organic mass × landfill methane factor (CO2-equivalent).",
        "confidence": "low", "not_ambient_aqi": True,
    }


def reusable_bags(bags_per_week: float = 5) -> dict:
    co2 = bags_per_week * WEEKS_PER_MONTH * 0.033
    return {
        "impact_type": "household_emissions",
        "monthly_co2_kg": _round(co2, 2), "annual_co2_kg": _round(co2 * 12), "monthly_money_saved": 0.0,
        "currency": settings.currency, "monthly_vehicle_km_avoided": 0.0, "emissions_avoided": {},
        "assumptions": [f"{bags_per_week:g} single-use plastic bags avoided per week",
                        "≈ 33 g CO2e per bag (life cycle, approx.); a reusable bag must be reused many times to break even"],
        "methodology": "CO2e = bags avoided × life-cycle factor. Main benefit is less plastic waste (and less burning).",
        "confidence": "low", "not_ambient_aqi": True,
    }


CALCULATORS = {
    "commute_switch": commute_switch, "idling_reduction": idling_reduction, "trip_consolidation": trip_consolidation,
    "cooking_switch": cooking_switch, "electricity_reduction": electricity_reduction, "led_upgrade": led_upgrade,
    "waste_burning_avoided": waste_burning_avoided, "composting": composting, "reusable_bags": reusable_bags,
}


# --------------------------------------------------------------------------- personal exposure
# Ratio of microenvironment PM2.5 to ambient (outdoor) PM2.5 - indicative literature ranges, simplified.
MICROENV = {
    "indoor_closed": 0.7, "indoor_purifier": 0.35, "outdoor": 1.0,
    "commute": {"walk": 1.2, "bicycle": 1.2, "motorcycle": 1.3, "scooter_ev": 1.3, "auto_rickshaw": 1.3,
                "bus": 1.1, "car_petrol": 0.8, "car_diesel": 0.8, "car_cng": 0.8, "car_ev": 0.8, "carpool": 0.8,
                "metro": 0.7, "train": 0.9, "work_from_home": 0.7},
}
EXERCISE_VENTILATION = 2.5  # breathing rate multiplier during moderate exercise
RESPIRATOR_FACTOR = 0.5     # well-fitted N95/FFP2 in real-world use (conservative; lab filtration ≥95%)


def exposure_estimate(ambient_pm25_avg: float | None, log: dict, has_purifier: bool | None) -> dict:
    """Estimated daily exposure indicator (0-100). NOT a medical measurement."""
    disclaimer = ("This is an estimated exposure indicator based on modelled outdoor PM2.5 and the activities you "
                  "reported. It is not a medical diagnosis and not a precise measurement of the pollution you inhaled.")
    if ambient_pm25_avg is None:
        return {"available": False, "reason": "Outdoor PM2.5 data unavailable", "disclaimer": disclaimer}
    outdoor = max(int(log.get("outdoor_minutes") or 0), 0)
    exercise = min(max(int(log.get("outdoor_exercise_minutes") or 0), 0), outdoor) if outdoor else \
        max(int(log.get("outdoor_exercise_minutes") or 0), 0)
    outdoor = max(outdoor, exercise)
    commute = max(int(log.get("commute_minutes") or 0), 0)
    mode = log.get("commute_mode") or "bus"
    purifier_h = min(max(int(log.get("purifier_hours") or (10 if has_purifier else 0)), 0), 24)
    respirator = RESPIRATOR_FACTOR if log.get("wore_respirator") else 1.0
    indoor = max(1440 - outdoor - commute, 0)
    indoor_purifier = min(purifier_h * 60, indoor)
    indoor_closed = indoor - indoor_purifier

    parts = [
        ("Indoors", indoor_closed, MICROENV["indoor_closed"], 1.0),
        ("Indoors with purifier", indoor_purifier, MICROENV["indoor_purifier"], 1.0),
        ("Commute", commute, MICROENV["commute"].get(mode, 1.0) * respirator, 1.2),
        ("Outdoors (light activity)", outdoor - exercise, MICROENV["outdoor"] * respirator, 1.0),
        ("Outdoor exercise", exercise, MICROENV["outdoor"] * respirator, EXERCISE_VENTILATION),
    ]
    total_weight = sum(m * v for _, m, _, v in parts) or 1
    weighted = sum(m * f * v * ambient_pm25_avg for _, m, f, v in parts) / total_weight
    breakdown = [{"label": label, "minutes": m, "share_pct": round(100 * m * f * v / sum(mm * ff * vv for _, mm, ff, vv in parts), 1)}
                 for label, m, f, v in parts if m > 0]
    score = min(100, round(weighted / 1.5))
    level = "low" if weighted < 15 else "moderate" if weighted < 35 else "high" if weighted < 75 else "very_high"
    top = max(breakdown, key=lambda b: b["share_pct"]) if breakdown else None
    return {
        "available": True,
        "score": score,
        "level": level,
        "exposure_weighted_pm2_5": round(weighted, 1),
        "ambient_pm2_5_avg": round(ambient_pm25_avg, 1),
        "breakdown": breakdown,
        "largest_contributor": top["label"] if top else None,
        "inputs": {"outdoor_minutes": outdoor, "outdoor_exercise_minutes": exercise, "commute_minutes": commute,
                   "commute_mode": mode, "purifier_hours": purifier_h, "wore_respirator": bool(log.get("wore_respirator"))},
        "methodology": "Time-weighted average of outdoor PM2.5 adjusted by typical indoor/outdoor and in-vehicle ratios, "
                       "with extra weight for faster breathing during commuting and exercise. Score = weighted PM2.5 ÷ 1.5 "
                       "(capped at 100). Reference: WHO 24-hour PM2.5 guideline is 15 μg/m³.",
        "assumptions": ["Indoor/outdoor ratio 0.7 with windows mostly closed; 0.35 in a room with a correctly sized "
                        "HEPA purifier running", "In-traffic exposure 1.1-1.3× ambient for open modes; 0.8× in a closed car",
                        "Breathing rate ×2.5 during exercise", "Well-fitted N95/FFP2 assumed to halve inhaled particles "
                        "in real-world use"],
        "disclaimer": disclaimer,
    }
