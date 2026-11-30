"""Rule-based layer of the hybrid recommendation engine.

Safety-relevant decisions (thresholds crossed, critical warnings, risk level) are made HERE, deterministically,
from official AQI categories. The LLM is only used afterwards to personalise wording/explanations.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from app.services import impact_calculator as ic
from app.utils.aqi import category_for

PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def profile_dict(household) -> dict:
    if household is None:
        return {}
    cols = ["city", "latitude", "longitude", "timezone", "household_size", "commute_mode", "commute_distance_km",
            "commute_days_per_week", "vehicle_efficiency_km_per_l", "routine_type", "work_start", "work_end",
            "wake_time", "outdoor_activities", "outdoor_minutes_per_day", "cooking_fuel", "has_air_purifier",
            "purifier_cadr_m3h", "has_exhaust_fan", "has_ac", "has_mech_ventilation", "has_indoor_plants",
            "preferences", "notes"]
    return {c: getattr(household, c) for c in cols}


def members_list(household) -> list[dict]:
    if household is None:
        return []
    return [{"id": m.id, "name": m.name, "age_group": m.age_group, "age": m.age,
             "respiratory_sensitive": m.respiratory_sensitive, "outdoor_activities": m.outdoor_activities or [],
             "notes": m.notes} for m in household.members]


def has_sensitive(members: list[dict]) -> bool:
    return any(m["age_group"] in ("child", "older_adult") or m["respiratory_sensitive"] for m in members)


def _metric(label, value, unit):
    return {"label": label, "value": value, "unit": unit}


def _impact_from_calc(calc: dict, summary: str) -> dict:
    metrics = [_metric("CO2 avoided", calc["monthly_co2_kg"], "kg/month")]
    if calc.get("monthly_money_saved"):
        metrics.append(_metric("Money saved", calc["monthly_money_saved"], f"{calc['currency']}/month"))
    if calc.get("monthly_vehicle_km_avoided"):
        metrics.append(_metric("Vehicle-km avoided", calc["monthly_vehicle_km_avoided"], "km/month"))
    pm = (calc.get("emissions_avoided") or {}).get("pm2_5_g")
    if pm:
        metrics.append(_metric("PM2.5 emissions avoided", pm, "g/month"))
    return {"type": "household_emissions", "summary": summary, "metrics": metrics,
            "assumptions": calc["assumptions"], "methodology": calc["methodology"],
            "note": "Estimated emissions avoided - this is not a measured change in your local AQI."}


def _fmt_hour(t: str) -> str:
    return datetime.fromisoformat(t).strftime("%-I %p")


def critical_warning(current: dict) -> dict | None:
    """Deterministic safety banner - never depends on the LLM."""
    aqi = current.get("aqi")
    cat = category_for(aqi)
    if cat is None or cat.key not in ("unhealthy", "very_unhealthy", "hazardous"):
        return None
    level = "critical" if cat.key in ("very_unhealthy", "hazardous") else "warning"
    msg = {
        "unhealthy": "Air quality is Unhealthy. Everyone should reduce prolonged or heavy outdoor exertion; "
                     "children, older adults and people with heart or lung conditions should avoid it.",
        "very_unhealthy": "Air quality is Very Unhealthy. Avoid prolonged or heavy outdoor exertion. Keep windows "
                          "closed and run air purification if available.",
        "hazardous": "Health warning of emergency conditions. Everyone should avoid all physical activity outdoors.",
    }[cat.key]
    return {"level": level, "category": cat.label, "aqi": round(aqi), "message": msg,
            "source": "Rule-based (US EPA AQI categories) - independent of AI"}


def daily_recommendations(current: dict, forecast: dict, profile: dict, members: list[dict]) -> list[dict]:
    aqi = current.get("aqi") or 0
    pm25 = (current.get("pollutants") or {}).get("pm2_5")
    cat = category_for(aqi)
    key = cat.key if cat else "unknown"
    sensitive = has_sensitive(members)
    children = [m for m in members if m["age_group"] == "child"]
    mode = profile.get("commute_mode")
    dist = profile.get("commute_distance_km") or 10
    days = profile.get("commute_days_per_week") or 5
    eff = profile.get("vehicle_efficiency_km_per_l")
    peaks = forecast.get("peak_hours") or []
    window = forecast.get("best_window")
    recs: list[dict] = []

    # --- Health / exposure (personal_exposure) ------------------------------------------
    if aqi > 150:
        recs.append({
            "key": "avoid_outdoor_exercise", "category": "health", "priority": "critical" if aqi > 200 else "high",
            "title": "Move exercise indoors today",
            "why": f"AQI is {round(aqi)} ({cat.label}). During exercise you breathe 2-3× more air, so you inhale "
                   f"far more fine particles (PM2.5 now {pm25} μg/m³).",
            "expected_benefit": "Lower personal intake of PM2.5 while keeping your activity routine.",
            "impact": {"type": "personal_exposure",
                       "summary": "Indoor exercise in a closed room typically means breathing ~30-50% less PM2.5 than "
                                  "outdoors, and less again with a purifier - at a lower breathing rate.",
                       "metrics": [_metric("Typical indoor/outdoor PM2.5 ratio", "0.5-0.9", "ratio"),
                                   _metric("Breathing rate during exercise", "2-3×", "vs rest")],
                       "assumptions": ["Windows mostly closed", "Indoor ratio varies with building leakiness"],
                       "methodology": "Relative estimate from typical indoor/outdoor infiltration ratios. Not a measurement."},
            "action": {"label": "Add indoor workout to my plan", "kind": "complete"}, "evidence": "strong",
        })
    elif aqi > 100:
        recs.append({
            "key": "limit_outdoor_exertion", "category": "health", "priority": "high" if sensitive else "medium",
            "title": "Keep outdoor activity light and short",
            "why": f"AQI is {round(aqi)} ({cat.label}). Sensitive groups (children, older adults, people with heart "
                   "or lung conditions) are more likely to be affected.",
            "expected_benefit": "Reduces inhaled particle dose, especially for sensitive family members.",
            "impact": {"type": "personal_exposure",
                       "summary": "Shorter, lighter activity lowers inhaled dose roughly in proportion to time × breathing rate.",
                       "metrics": [_metric("Breathing rate during heavy exertion", "2-3×", "vs rest")],
                       "assumptions": ["Dose ≈ concentration × breathing rate × time"],
                       "methodology": "Relative estimate; not a measurement."},
            "action": {"label": "Mark done", "kind": "complete"}, "evidence": "strong",
        })

    if window and aqi > 50:
        sw, ew = _fmt_hour(window["start"]), _fmt_hour(window["end"])
        cur_pm = pm25 or 0
        recs.append({
            "key": "best_window", "category": "health", "priority": "medium",
            "title": f"Best outdoor window: {sw}-{ew}" if window["suitable_for_exercise"]
            else f"Least-polluted period: {sw}-{ew} (still not ideal)",
            "why": f"The forecast shows an average AQI of about {window['avg_aqi']} then, compared with {round(aqi)} now.",
            "expected_benefit": "Timing outdoor errands or walks for cleaner hours reduces your exposure without skipping them.",
            "impact": {"type": "personal_exposure",
                       "summary": f"Moving outdoor time from now (AQI {round(aqi)}) to the forecast window (≈{window['avg_aqi']}) "
                                  "lowers the concentration you breathe during that activity.",
                       "metrics": [_metric("AQI now", round(aqi), "US AQI"), _metric("Forecast window AQI", window["avg_aqi"], "US AQI"),
                                   _metric("PM2.5 now", cur_pm, "μg/m³")],
                       "assumptions": ["Model forecasts carry uncertainty", "Local sources (traffic, burning) can differ"],
                       "methodology": "Lowest 2-hour average AQI between 6 AM and 9 PM in the next 24 h of forecast."},
            "action": {"label": "Add to my plan", "kind": "complete"}, "evidence": "moderate",
        })

    # --- Indoor --------------------------------------------------------------------------
    if aqi > 100:
        peak_txt = ", ".join(_fmt_hour(p["time"]) for p in peaks) if peaks else "peak hours"
        recs.append({
            "key": "windows_closed", "category": "indoor", "priority": "high" if aqi > 150 else "medium",
            "title": "Keep windows closed during peak pollution",
            "why": f"Outdoor air is {cat.label.lower()}. The forecast's highest values are around {peak_txt}.",
            "expected_benefit": "Limits how much outdoor smog enters your home.",
            "impact": {"type": "personal_exposure", "summary": "Closed windows typically keep indoor PM2.5 at ~50-90% of outdoor "
                       "levels instead of ~100%. Ventilate briefly when outdoor air improves to manage CO2 and humidity.",
                       "metrics": [_metric("Indoor/outdoor ratio (closed)", "0.5-0.9", "ratio")],
                       "assumptions": ["Typical urban homes; leaky buildings are at the higher end"],
                       "methodology": "Relative estimate from published infiltration ranges."},
            "action": {"label": "Done", "kind": "complete"}, "evidence": "moderate",
        })
    elif aqi <= 50:
        recs.append({
            "key": "ventilate_now", "category": "indoor", "priority": "medium",
            "title": "Good time to air out your home",
            "why": f"Outdoor air is Good (AQI {round(aqi)}). Ventilating now flushes indoor pollutants from cooking and cleaning.",
            "expected_benefit": "Lower indoor CO2, humidity and cooking pollutants.",
            "impact": {"type": "personal_exposure", "summary": "Cross-ventilation for 10-15 minutes can exchange much of a room's air.",
                       "metrics": [], "assumptions": [], "methodology": "Qualitative guidance."},
            "action": {"label": "Done", "kind": "complete"}, "evidence": "moderate",
        })

    if aqi > 100:
        if profile.get("has_air_purifier"):
            recs.append({
                "key": "run_purifier", "category": "indoor", "priority": "high",
                "title": "Run your HEPA purifier with doors closed",
                "why": "A purifier cleans a room fastest when doors and windows are closed and it runs continuously on a "
                       "medium-high setting. Put it in the bedroom overnight.",
                "expected_benefit": "Meaningfully lower PM2.5 in the room where you spend the most time.",
                "impact": {"type": "personal_exposure", "summary": "Studies of portable HEPA purifiers commonly report ~30-70% "
                           "lower indoor PM2.5 in the treated room, depending on room size and CADR.",
                           "metrics": [_metric("Typical reduction (treated room)", "30-70", "%")],
                           "assumptions": ["Purifier CADR suited to room size (≈4-5 air changes/hour)", "Doors/windows closed"],
                           "methodology": "Range from published intervention studies; your result depends on setup."},
                "action": {"label": "Check purifier sizing", "kind": "navigate", "target": "/indoor-air"}, "evidence": "strong",
            })
        else:
            recs.append({
                "key": "consider_purifier", "category": "indoor", "priority": "medium",
                "title": "Create one clean-air room",
                "why": "Without a purifier, indoor PM2.5 tracks outdoor smog. A correctly sized HEPA purifier (or a well-built "
                       "DIY box-fan filter with MERV-13 filters) in one bedroom gives your family a cleaner place to sleep.",
                "expected_benefit": "Lower night-time exposure, when you spend 7-9 hours in one room.",
                "impact": {"type": "personal_exposure", "summary": "A correctly sized purifier can reduce PM2.5 in that room by ~30-70%.",
                           "metrics": [_metric("Recommended clean-air delivery", "≈ 4-5", "room volumes/hour")],
                           "assumptions": ["Choose CADR (m³/h) ≥ room volume × 4"], "methodology": "Sizing rule of thumb."},
                "action": {"label": "Size a purifier for my room", "kind": "navigate", "target": "/indoor-air"}, "evidence": "strong",
            })

    # --- Transport (household + community emissions) ----------------------------------------
    if mode in ("car_petrol", "car_diesel", "car_cng", "motorcycle"):
        to_mode = "metro" if dist >= 8 else "bus"
        calc = ic.commute_switch(dist, days, mode, to_mode, eff, share_of_days=0.4)
        recs.append({
            "key": "public_transport", "category": "transport", "priority": "medium",
            "title": f"Take the {to_mode} for 2 of your commute days",
            "why": f"Your {ic.MODE_LABELS[mode]} commute of {dist:g} km each way is a direct source of traffic emissions. "
                   "Fewer individual vehicle trips can reduce traffic-related emissions in your city.",
            "expected_benefit": "Lower fuel spend and household emissions; contributes to fewer vehicles on the road.",
            "impact": _impact_from_calc(calc, f"Switching 40% of commute days avoids ≈ {calc['monthly_co2_kg']} kg CO2/month."),
            "action": {"label": "Compare in Greener Choices", "kind": "navigate", "target": "/greener-choices"},
            "evidence": "strong",
            "exposure_note": ("On a motorcycle you breathe roadside air directly. A metro/closed bus usually means lower "
                              "in-transit exposure." if mode == "motorcycle" else None),
        })
    if mode in ("car_petrol", "car_diesel", "car_cng", "motorcycle"):
        calc = ic.idling_reduction(8, 22, "motorcycle" if mode == "motorcycle" else mode)
        recs.append({
            "key": "avoid_idling", "category": "transport", "priority": "low",
            "title": "Switch off the engine at long signals",
            "why": "Idling burns fuel for zero distance and releases exhaust at street level where people breathe.",
            "expected_benefit": "Saves fuel and reduces street-level exhaust.",
            "impact": _impact_from_calc(calc, f"Avoiding ~8 min/day of idling saves ≈ {calc['monthly_fuel_saved_l']} L fuel/month."),
            "action": {"label": "I'll do this", "kind": "complete"}, "evidence": "moderate",
        })
    if mode in ("motorcycle", "bicycle", "walk", "auto_rickshaw", "scooter_ev") and aqi > 150:
        recs.append({
            "key": "respirator_commute", "category": "health", "priority": "high",
            "title": "Wear a well-fitted N95/FFP2 respirator on your commute",
            "why": f"You commute by {ic.MODE_LABELS.get(mode, mode)}, breathing traffic air directly while AQI is {round(aqi)}.",
            "expected_benefit": "Reduces inhaled fine particles when it seals well around the face.",
            "impact": {"type": "personal_exposure", "summary": "Certified N95/FFP2 filters capture ≥95% of test particles; real-world "
                       "protection depends heavily on fit. Cloth and surgical masks offer much less protection against PM2.5.",
                       "metrics": [_metric("Filter efficiency (certified)", "≥95", "%")],
                       "assumptions": ["Gaps around the face greatly reduce protection", "Not suitable for young children"],
                       "methodology": "Certification standard; real-world effect is lower."},
            "action": {"label": "Done", "kind": "complete"}, "evidence": "strong",
        })

    # --- Household -----------------------------------------------------------------------
    fuel = profile.get("cooking_fuel")
    if fuel in ("biomass", "kerosene", "coal"):
        calc = ic.cooking_switch(fuel, "lpg", profile.get("household_size") or 4)
        recs.append({
            "key": "cleaner_cooking", "category": "household", "priority": "high",
            "title": "Switch to a cleaner cooking fuel (LPG/induction)",
            "why": f"Cooking with {fuel} produces large amounts of smoke and PM2.5 inside the home - often more than outdoor smog.",
            "expected_benefit": "Much lower indoor smoke exposure for whoever cooks and for young children nearby.",
            "impact": _impact_from_calc(calc, f"Avoids ≈ {calc['emissions_avoided'].get('pm2_5_g', 0):.0f} g PM2.5 emitted in your kitchen per month."),
            "action": {"label": "See options", "kind": "navigate", "target": "/greener-choices"}, "evidence": "strong",
        })
    elif fuel in ("lpg", "piped_gas"):
        recs.append({
            "key": "kitchen_ventilation", "category": "household", "priority": "medium" if aqi > 100 else "low",
            "title": "Use the exhaust fan or chimney every time you cook",
            "why": "Gas stoves emit NO2 and fine particles. With windows closed for smog, these build up indoors"
                   + ("" if profile.get("has_exhaust_fan") else " - and you reported no exhaust fan") + ".",
            "expected_benefit": "Removes cooking pollutants at the source before they spread through the home.",
            "impact": {"type": "personal_exposure", "summary": "Range hoods vented outdoors substantially reduce kitchen NO2 and "
                       "PM2.5 when switched on before cooking and run 10 min after.",
                       "metrics": [], "assumptions": ["Ducted to outdoors; recirculating hoods remove less"],
                       "methodology": "Qualitative guidance from indoor-air studies."},
            "action": {"label": "Done", "kind": "complete"}, "evidence": "strong",
        })

    if aqi > 100:
        calc = ic.waste_burning_avoided(10)
        recs.append({
            "key": "no_burning", "category": "community", "priority": "medium",
            "title": "Don't burn leaves, waste or incense today",
            "why": "Open burning releases smoke at ground level, worsening air in your street when the atmosphere is "
                   "already trapping pollution.",
            "expected_benefit": "Less smoke for your family and neighbours.",
            "impact": {**_impact_from_calc(calc, f"Not burning 10 kg of waste avoids ≈ {calc['emissions_avoided']['pm2_5_g']:.0f} g PM2.5."),
                       "type": "community_emissions"},
            "action": {"label": "Join the No-Burn pledge", "kind": "navigate", "target": "/community"}, "evidence": "strong",
        })

    if children and aqi > 100:
        names = ", ".join(c["name"] for c in children)
        recs.append({
            "key": "kids_indoor_play", "category": "family", "priority": "high",
            "title": f"Plan indoor play for {names}",
            "why": "Children breathe more air per kg of body weight and are more active, so they inhale more pollution.",
            "expected_benefit": "Keeps kids active while lowering their exposure.",
            "impact": {"type": "personal_exposure", "summary": "Indoor play in a closed room typically means breathing less PM2.5 than outdoors.",
                       "metrics": [], "assumptions": [], "methodology": "Relative guidance."},
            "action": {"label": "See family guidance", "kind": "navigate", "target": "/family"}, "evidence": "strong",
        })

    recs.sort(key=lambda r: PRIORITY_ORDER[r["priority"]])
    return recs


# --------------------------------------------------------------------------- family guidance
def family_guidance(current: dict, forecast: dict, members: list[dict]) -> dict:
    aqi = current.get("aqi") or 0
    cat = category_for(aqi)
    window = forecast.get("best_window")
    out = []
    for m in members:
        sensitive = m["age_group"] in ("child", "older_adult") or m["respiratory_sensitive"]
        if aqi <= 50:
            outdoor, status = "Outdoor activity is fine.", "ok"
        elif aqi <= 100:
            outdoor, status = ("Fine for most activities; take it easier if any symptoms appear." if sensitive
                               else "Outdoor activity is fine."), "ok"
        elif aqi <= 150:
            outdoor, status = ("Reduce long or intense outdoor activity; take more breaks." if sensitive
                               else "Outdoor activity is OK; reduce intense exertion if you notice symptoms."), \
                ("caution" if sensitive else "ok")
        elif aqi <= 200:
            outdoor, status = ("Avoid long or intense outdoor activity; prefer indoor play/exercise." if sensitive
                               else "Reduce long or intense outdoor exertion; take more breaks."), \
                ("avoid" if sensitive else "caution")
        else:
            outdoor, status = ("Avoid all physical activity outdoors; stay in the cleanest room." if sensitive
                               else "Avoid long or intense outdoor exertion; move activities indoors."), "avoid"
        indoor = {
            "child": ["Indoor obstacle course or dance session", "Board games, puzzles or crafts", "Indoor yoga for kids"],
            "older_adult": ["Gentle indoor stretching or chair yoga", "Walking laps in a large indoor space (mall/corridor)"],
            "adult": ["Home workout or yoga", "Gym with good ventilation/filtration", "Indoor stair climbing"],
        }[m["age_group"]]
        tips = []
        if m["age_group"] == "child" and aqi > 100:
            tips.append("Masks often don't seal well on young children; reducing time outdoors is more reliable.")
        if m["respiratory_sensitive"] and aqi > 100:
            tips.append("Keep any prescribed medication handy and follow your doctor's action plan. Seek medical help "
                        "if breathing symptoms worsen.")
        if window and status != "ok" and window["suitable_for_exercise"]:
            tips.append(f"If going out, the forecast's cleanest window is {_fmt_hour(window['start'])}-{_fmt_hour(window['end'])}.")
        out.append({"member_id": m["id"], "name": m["name"], "age_group": m["age_group"], "sensitive_group": sensitive,
                    "status": status, "outdoor_guidance": outdoor, "indoor_alternatives": indoor, "tips": tips})
    checklist = [
        {"key": "check_aqi", "label": "Checked today's AQI and forecast"},
        {"key": "windows", "label": "Windows closed during peak pollution hours" if aqi > 100 else "Home ventilated while air is clean"},
        {"key": "purifier", "label": "Purifier running in the main bedroom/living room"},
        {"key": "masks", "label": "Well-fitted N95/FFP2 respirators ready for adults who must go out"},
        {"key": "kids_plan", "label": "Indoor activity planned for children"},
        {"key": "no_burning", "label": "No incense, candles, mosquito coils or burning at home today"},
        {"key": "cooking", "label": "Exhaust fan used while cooking"},
        {"key": "medication", "label": "Prescribed medicines stocked for anyone who needs them"},
    ]
    return {
        "aqi": round(aqi) if aqi else None, "category": cat.label if cat else None,
        "family_alert": (aqi > 100 and has_sensitive(members)),
        "members": out, "checklist": checklist,
        "basis": "General precautionary guidance adapted from US EPA AirNow activity guidance for AQI categories.",
        "disclaimer": "This is general information, not medical advice. It does not diagnose or assess any health "
                      "condition. Follow advice from your doctor, especially for anyone with heart or lung disease.",
    }


# --------------------------------------------------------------------------- greener choices
def greener_choices(profile: dict) -> list[dict]:
    mode = profile.get("commute_mode") or "car_petrol"
    dist = profile.get("commute_distance_km") or 10
    days = profile.get("commute_days_per_week") or 5
    eff = profile.get("vehicle_efficiency_km_per_l")
    size = profile.get("household_size") or 4
    fuel = profile.get("cooking_fuel") or "lpg"
    items = []

    def add(key, category, title, description, calc, applies=True, caveat=None):
        items.append({"key": key, "category": category, "title": title, "description": description,
                      "applies_to_you": applies, "calculation": calc, "caveat": caveat})

    personal = mode in ic.PERSONAL_VEHICLES and mode not in ("car_ev", "scooter_ev")
    base_mode = mode if personal else "car_petrol"
    add("transit_switch", "transport", "Public transport instead of your own vehicle",
        f"Use metro/bus for your {dist:g} km commute on 3 of {days} days.",
        ic.commute_switch(dist, days, base_mode, "metro", eff, share_of_days=0.6), personal,
        None if personal else "Shown for a typical petrol-car commute - you already use a low-emission mode.")
    add("carpool", "transport", "Carpool with 2 colleagues",
        "Share rides with neighbours or colleagues heading the same way.",
        ic.commute_switch(dist, days, base_mode, "carpool", eff), mode in ("car_petrol", "car_diesel", "car_cng"))
    add("active_travel", "transport", "Walk or cycle short trips (when air is safe)",
        "Replace 2 short (3 km) trips a week with walking or cycling on days when AQI is Moderate or better.",
        ic.trip_consolidation(2, 3, base_mode, eff), True,
        "Only on cleaner-air days: active travel during heavy smog increases your own exposure.")
    add("trip_chaining", "transport", "Combine errands into fewer trips",
        "Plan errands so one trip covers several stops.", ic.trip_consolidation(2, 5, base_mode, eff), personal)
    add("ev_switch", "transport", "Electric two-wheeler for daily commute",
        "If replacing a vehicle anyway, an e-scooter removes tailpipe emissions on your street.",
        ic.commute_switch(dist, days, "motorcycle" if mode == "motorcycle" else base_mode, "scooter_ev", eff),
        mode in ("motorcycle", "car_petrol"), "Upfront cost is significant; power-plant emissions still count.")
    add("no_idling", "transport", "No idling at signals and pickups", "Switch off when waiting more than ~10 seconds.",
        ic.idling_reduction(10, 22, "motorcycle" if mode == "motorcycle" else "car_petrol"), personal)
    if fuel in ("biomass", "kerosene", "coal"):
        add("clean_cooking", "household", "Switch to LPG for cooking",
            "Replacing solid fuels or kerosene with LPG drastically cuts indoor smoke.", ic.cooking_switch(fuel, "lpg", size))
    add("induction", "household", "Induction cooktop for some meals",
        "Electric cooking removes combustion pollutants from your kitchen.",
        ic.cooking_switch(fuel if fuel in ("lpg", "piped_gas", "biomass", "kerosene", "coal") else "lpg", "induction", size),
        fuel != "induction")
    add("led", "household", "Switch remaining bulbs to LED", "Replace six 15 W CFLs with 9 W LEDs.", ic.led_upgrade())
    add("ac_setpoint", "household", "Efficient appliance use", "Raise AC to 24-26 °C in summer, use 5-star appliances, "
        "switch off standby loads (≈ 30 kWh/month).", ic.electricity_reduction(30, "Efficiency & standby reduction"))
    add("no_burning", "household", "Never burn waste or leaves", "Hand dry waste to collectors; compost leaves.",
        ic.waste_burning_avoided(10))
    add("composting", "lifestyle", "Segregate and compost wet waste", "Separate wet/dry waste; compost kitchen scraps.",
        ic.composting(15))
    add("reusable_bags", "lifestyle", "Carry reusable bags", "Avoid ~5 single-use plastic bags a week.", ic.reusable_bags(5),
        True, "Small CO2 effect; main benefit is less plastic waste that may otherwise be burned.")
    items.sort(key=lambda i: (not i["applies_to_you"], -i["calculation"]["monthly_co2_kg"]))
    return items


# --------------------------------------------------------------------------- daily plan generator
def _hhmm(t: str | None, default: str) -> str:
    return t if t else default


def _shift(t: str, minutes: int) -> str:
    dt = datetime.strptime(t, "%H:%M") + timedelta(minutes=minutes)
    return dt.strftime("%H:%M")


def generate_plan_items(current: dict, forecast: dict, profile: dict, members: list[dict],
                        template: list[dict] | None = None) -> tuple[list[dict], str]:
    """Return (items, summary) adapted to real conditions and preferences."""
    aqi = current.get("aqi") or 0
    cat = category_for(aqi)
    wake = _hhmm(profile.get("wake_time"), "06:30")
    work_start = _hhmm(profile.get("work_start"), "09:00")
    work_end = _hhmm(profile.get("work_end"), "18:00")
    mode = profile.get("commute_mode")
    routine = profile.get("routine_type") or "office"
    acts = profile.get("outdoor_activities") or []
    window = forecast.get("best_window")
    high = aqi > 150
    elevated = aqi > 100
    hourly = forecast.get("hourly") or []
    clean_hours = [h for h in hourly[:24] if h["aqi"] is not None and h["aqi"] <= 100 and 7 <= int(h["time"][11:13]) <= 20]
    items: list[dict] = []

    def add(time, title, description, category, reason):
        items.append({"time": time, "title": title, "description": description, "category": category, "reason": reason})

    add(wake, "Check today's AQI and forecast", f"Current AQI {round(aqi)} ({cat.label if cat else 'n/a'}). Look at the "
        "hourly forecast before deciding on outdoor plans.", "check", "Conditions change hour to hour in winter smog.")

    exercise_pref = any(a in acts for a in ("jogging", "walking", "cycling", "yoga", "sports"))
    if exercise_pref or not acts:
        if high:
            add(_shift(wake, 30), "Indoor workout or stretching instead of outdoor exercise",
                "20-30 minutes of yoga, bodyweight exercises or stretching in a room with windows closed.",
                "exercise", f"AQI {round(aqi)} - breathing hard outdoors increases your PM2.5 intake.")
        elif elevated:
            add(_shift(wake, 30), "Light activity only, or exercise indoors",
                "Keep any outdoor exercise short and gentle; prefer an indoor session.", "exercise",
                f"AQI {round(aqi)} is unhealthy for sensitive groups.")
        else:
            add(_shift(wake, 30), "Morning walk or jog", "Air quality is acceptable for outdoor exercise right now.",
                "exercise", f"AQI {round(aqi)} is within the Good/Moderate range.")

    if routine in ("office", "school", "mixed", "shift") and mode and mode != "work_from_home":
        leave = _shift(work_start, -45)
        if mode in ("car_petrol", "car_diesel", "car_cng", "motorcycle"):
            add(leave, "Commute: choose shared or public transport if possible",
                "Metro/bus or a carpool cuts emissions; if driving, keep windows up with air on recirculate and avoid idling.",
                "transport", "Fewer vehicle trips reduce traffic emissions; closed cabins lower in-transit exposure.")
        elif mode in ("walk", "bicycle", "auto_rickshaw", "scooter_ev"):
            add(leave, "Commute with a well-fitted N95/FFP2" if elevated else "Commute",
                "Choose quieter streets away from heavy traffic where possible." if elevated else "Enjoy your low-emission commute.",
                "transport", "Open-air commuting exposes you directly to roadside air.")
        else:
            add(leave, "Commute by public transport", "Your low-emission commute already helps. Wait inside stations "
                "rather than at roadside stops when smog is heavy.", "transport", "Public transport lowers per-person emissions.")

    if any(m["age_group"] == "child" for m in members) and elevated:
        add("16:00", "Indoor play time for children", "Board games, crafts, dance or an indoor obstacle course instead of "
            "outdoor play.", "family", "Children inhale more pollution relative to body size.")

    if clean_hours:
        h = clean_hours[0]
        add(h["time"][11:16], "Ventilate the home for 10-15 minutes",
            f"Forecast AQI ≈ {round(h['aqi'])} at this time - a good moment to air out rooms.", "indoor",
            "Ventilating when outdoor air is cleaner refreshes indoor air without bringing in heavy smog.")
    else:
        add("12:00", "Keep windows closed; brief ventilation only if needed",
            "No hour in the forecast reaches Moderate or better. If air feels stuffy, ventilate briefly (5 min) at "
            "the least-polluted time and run a purifier afterwards.", "indoor",
            "Outdoor air is forecast to stay unhealthy all day.")

    if window:
        start = window["start"][11:16]
        if window["suitable_for_exercise"]:
            add(start, "Best outdoor activity window", f"Forecast average AQI ≈ {window['avg_aqi']} until "
                f"{window['end'][11:16]}. Good time for a walk, errands or outdoor play.", "outdoor", window["note"])
        else:
            add(start, "Least-polluted period for essential errands", f"Forecast average AQI ≈ {window['avg_aqi']} - still "
                "unhealthy. Do only essential outdoor tasks then.", "outdoor", window["note"])

    add(_shift(work_end, 60) if routine != "home" else "18:30", "Cook with the exhaust fan/chimney on",
        "Switch it on before you start and keep it running 10 minutes after.", "indoor",
        "Cooking adds particles and NO2 indoors when windows are closed.")
    if profile.get("has_air_purifier"):
        add("21:00", "Run the purifier in the bedroom before sleep", "Close the door and run on medium-high for 30 min "
            "before bed, then keep it on quietly overnight.", "indoor", "You spend 7-9 hours in the bedroom at night.")
    add("20:00", "Review today's air quality report", "Mark completed actions and check tomorrow's forecast.",
        "check", "Reviewing helps you plan around tomorrow's conditions.")

    # Merge saved routine template (user's own items) - kept unless they clash in time and title
    if template:
        existing = {(i["time"], i["title"]) for i in items}
        for t in template:
            if (t.get("time"), t.get("title")) not in existing and t.get("time") and t.get("title"):
                items.append({"time": t["time"], "title": t["title"], "description": t.get("description"),
                              "category": t.get("category") or "custom", "reason": "From your saved routine"})
    items.sort(key=lambda i: i["time"])
    summary = (f"Today's AQI is {round(aqi)} ({cat.label if cat else 'unknown'}). "
               + ("Plan keeps exercise indoors and limits outdoor time." if high else
                  "Plan reduces exertion outdoors for sensitive members." if elevated else
                  "Air is acceptable - enjoy outdoor time while keeping an eye on the forecast."))
    return items, summary
