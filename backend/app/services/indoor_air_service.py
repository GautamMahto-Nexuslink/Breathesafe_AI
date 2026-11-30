"""Indoor air quality assessment: room-wise risk, purifier sizing, evidence-rated measures."""
from __future__ import annotations

from datetime import date, timedelta

TARGET_ACH = 5  # clean-air changes per hour recommended for smoke/PM2.5

EVIDENCE_MEASURES = [
    {"key": "hepa", "title": "Portable HEPA air purifier, correctly sized", "evidence": "strong",
     "description": "True HEPA filters capture ≥99.97% of 0.3 μm particles. Size by CADR: aim for ~4-5 room volumes "
                    "per hour. Ionisers/ozone generators are not recommended (ozone is a lung irritant)."},
    {"key": "source_control", "title": "Remove indoor sources (smoke, incense, coils, solid fuels)", "evidence": "strong",
     "description": "Stopping smoking indoors, burning incense, candles or mosquito coils is the single most effective step."},
    {"key": "exhaust", "title": "Kitchen exhaust vented outdoors", "evidence": "strong",
     "description": "Use while cooking and for 10 minutes after; front burners are captured less well than back burners."},
    {"key": "closed_windows", "title": "Keep windows closed during peak outdoor pollution", "evidence": "moderate",
     "description": "Reduces infiltration. Ventilate briefly when outdoor air is cleaner to control CO2 and humidity."},
    {"key": "diy_filter", "title": "DIY box-fan filter (MERV-13 filters)", "evidence": "moderate",
     "description": "Low-cost option with meaningful particle removal in lab and field tests; ensure fan safety."},
    {"key": "ac_filter", "title": "Higher-grade AC / ventilation filters", "evidence": "moderate",
     "description": "A MERV-13 or better filter in central/ducted systems helps when the fan runs; split ACs mostly recirculate."},
    {"key": "wet_cleaning", "title": "Wet mopping and HEPA vacuuming", "evidence": "moderate",
     "description": "Reduces resuspended dust. Dry sweeping stirs particles back into the air."},
    {"key": "humidity", "title": "Control dampness and mold (humidity 30-50%)", "evidence": "strong",
     "description": "Fix leaks, ventilate bathrooms, dry wet areas within 24-48 h. Mold worsens respiratory symptoms."},
    {"key": "plants", "title": "Indoor plants", "evidence": "limited",
     "description": "Plants do NOT meaningfully remove PM2.5 from ordinary household air. Lab chamber results do not "
                    "translate to real homes - you'd need hundreds of plants per room. Keep them for wellbeing, not filtration."},
]


def _purifier_sizing(area_m2: float | None, height_m: float | None, cadr: float | None) -> dict | None:
    if not area_m2:
        return None
    volume = area_m2 * (height_m or 2.8)
    rec = round(volume * TARGET_ACH)
    out = {"room_volume_m3": round(volume, 1), "recommended_cadr_m3h": rec, "target_air_changes_per_hour": TARGET_ACH,
           "rule": f"Recommended CADR = room volume ({volume:.0f} m³) × {TARGET_ACH} air changes/hour",
           "cadr_cfm_equivalent": round(rec / 1.699)}
    if cadr:
        ach = cadr / volume
        out.update({"current_cadr_m3h": cadr, "current_air_changes_per_hour": round(ach, 1), "adequate": ach >= 4})
    return out


def assess(answers: dict, outdoor_aqi: float | None) -> dict:
    rooms = answers.get("rooms") or [
        {"name": "Bedroom", "type": "bedroom", "area_m2": 12},
        {"name": "Living room", "type": "living", "area_m2": 18},
        {"name": "Kitchen", "type": "kitchen", "area_m2": 8},
    ]
    fuel = answers.get("cooking_fuel") or "lpg"
    purifier = bool(answers.get("has_air_purifier"))
    cadr = answers.get("purifier_cadr_m3h")
    purifier_room = (answers.get("purifier_room") or "").lower()
    incense = answers.get("incense_candles_frequency") or "never"
    smoking = bool(answers.get("smoking_indoors"))
    coils = bool(answers.get("mosquito_coils"))
    damp = bool(answers.get("dampness_or_mold"))
    dust = answers.get("visible_dust_level") or "medium"
    exhaust = bool(answers.get("has_exhaust_fan"))
    outdoor_high = (outdoor_aqi or 0) > 100

    room_results = []
    for r in rooms:
        rtype = r.get("type") or "other"
        score, factors, actions = 10, [], []
        if outdoor_high:
            score += 20 if not r.get("windows_face_road") else 30
            factors.append(f"Outdoor AQI {round(outdoor_aqi)} infiltrates through windows and gaps")
            actions.append("Keep windows closed during peak hours; seal obvious gaps with weather-stripping.")
        elif r.get("windows_face_road"):
            score += 10
            factors.append("Windows face a road (traffic exhaust and dust)")
        has_p = bool(r.get("has_purifier")) or (purifier and purifier_room and purifier_room in (r.get("name") or "").lower())
        sizing = _purifier_sizing(r.get("area_m2"), r.get("ceiling_height_m"), cadr if has_p else None)
        if rtype == "kitchen":
            if fuel in ("biomass", "coal", "kerosene"):
                score += 45
                factors.append(f"{fuel.capitalize()} cooking produces heavy indoor smoke")
                actions.append("Switch to LPG or electric cooking; until then cook with maximum ventilation.")
            elif fuel in ("lpg", "piped_gas"):
                score += 15
                factors.append("Gas cooking emits NO2 and fine particles")
            if not exhaust:
                score += 15
                factors.append("No exhaust fan/chimney")
                actions.append("Install an exhaust fan or chimney ducted outdoors; meanwhile open a kitchen window while cooking.")
            else:
                actions.append("Run the exhaust fan while cooking and 10 minutes after.")
        if rtype in ("living", "bedroom", "study"):
            if smoking:
                score += 35
                factors.append("Smoking indoors - the largest avoidable indoor PM2.5 source")
                actions.append("Keep the home smoke-free; smoke outdoors away from doors and windows.")
            if incense in ("daily", "weekly") or coils:
                score += 20 if incense == "daily" or coils else 10
                factors.append("Incense, candles or mosquito coils release fine particles")
                actions.append("Use mosquito nets or electric repellents instead of coils; reduce incense, especially on smoggy days.")
            if dust == "high":
                score += 10
                factors.append("Visible dust build-up")
                actions.append("Wet-mop floors and wipe surfaces instead of dry sweeping.")
            if has_p:
                score -= 20
                factors.append("HEPA purifier present")
                if sizing and sizing.get("adequate") is False:
                    actions.append(f"Your purifier (CADR {cadr:g} m³/h) is undersized for this room; aim for ≥ "
                                   f"{sizing['recommended_cadr_m3h']} m³/h or run it in a smaller room.")
            elif outdoor_high and rtype == "bedroom":
                actions.append(f"Consider a HEPA purifier with CADR ≥ {sizing['recommended_cadr_m3h'] if sizing else 200} "
                               "m³/h for this bedroom.")
        if rtype == "bathroom" or damp:
            if damp:
                score += 15 if rtype in ("bathroom", "bedroom") else 5
                factors.append("Dampness or mold reported")
                actions.append("Fix leaks, run the bathroom exhaust after showers and dry damp areas within 24-48 hours.")
        score = max(0, min(100, score))
        risk = "low" if score < 30 else "moderate" if score < 55 else "high"
        room_results.append({"name": r.get("name") or rtype.title(), "type": rtype, "score": score, "risk": risk,
                             "factors": factors or ["No major risk factors reported"],
                             "actions": list(dict.fromkeys(actions)) or ["Keep up current practices."],
                             "purifier_sizing": sizing, "has_purifier": has_p})

    overall = round(sum(r["score"] for r in room_results) / max(len(room_results), 1))
    filt = None
    last = answers.get("filter_last_changed")
    if purifier and last:
        try:
            last_d = date.fromisoformat(last)
            months = int(answers.get("filter_interval_months") or 6)
            due = last_d + timedelta(days=30 * months)
            days_left = (due - date.today()).days
            filt = {"last_changed": last, "interval_months": months, "next_due": due.isoformat(),
                    "days_until_due": days_left, "overdue": days_left < 0,
                    "note": "Heavy smog seasons clog filters faster; check the pre-filter monthly and follow the "
                            "manufacturer's replacement schedule."}
        except ValueError:
            filt = None

    equipment = {
        "air_purifier": purifier, "exhaust_fan": exhaust, "air_conditioner": bool(answers.get("has_ac")),
        "mechanical_ventilation": bool(answers.get("has_mech_ventilation")),
        "indoor_plants": bool(answers.get("has_indoor_plants")),
    }
    measures = []
    for m in EVIDENCE_MEASURES:
        status = None
        if m["key"] == "hepa":
            status = "in_place" if purifier else "recommended"
        elif m["key"] == "exhaust":
            status = "in_place" if exhaust else "recommended"
        elif m["key"] == "plants":
            status = "in_place" if equipment["indoor_plants"] else "optional"
        elif m["key"] == "ac_filter":
            status = "check" if equipment["air_conditioner"] or equipment["mechanical_ventilation"] else "not_applicable"
        elif m["key"] == "humidity":
            status = "recommended" if damp else "maintain"
        elif m["key"] == "source_control":
            status = "recommended" if (smoking or coils or incense != "never" or fuel in ("biomass", "coal", "kerosene")) else "in_place"
        else:
            status = "recommended" if outdoor_high or m["key"] == "wet_cleaning" else "optional"
        measures.append({**m, "status": status})

    top = sorted(room_results, key=lambda r: -r["score"])[0]
    return {
        "overall_score": overall,
        "overall_level": "low" if overall < 30 else "moderate" if overall < 55 else "high",
        "summary": f"Highest indoor risk: {top['name']} ({top['risk']}). "
                   + ("Outdoor smog is high, so limiting infiltration and filtering one clean room matters most."
                      if outdoor_high else "Focus on indoor sources and ventilation habits."),
        "rooms": room_results,
        "equipment": equipment,
        "measures": measures,
        "filter_maintenance": filt,
        "plants_note": EVIDENCE_MEASURES[-1]["description"],
        "outdoor_aqi_used": round(outdoor_aqi) if outdoor_aqi is not None else None,
        "disclaimer": "Risk scores are relative estimates from your answers, not indoor air measurements. A low-cost "
                      "PM2.5 monitor can confirm how well your measures work.",
    }
