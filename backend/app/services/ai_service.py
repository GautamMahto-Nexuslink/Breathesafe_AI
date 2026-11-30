"""Breathe AI - LLM integration.

Flow for every chat turn:
  1. Tool step (deterministic, backend-side): fetch live air quality + forecast + weather for the user's location,
     and for any other place the user mentions (geocoded). Extract ages mentioned. The LLM never fetches or invents data.
  2. Build a structured JSON context (conditions, rule-based risk, household profile, family, recommendations).
  3. Call the LLM (Gemini by default, OpenAI-compatible optional) requiring a JSON response with a fixed schema.
  4. Post-process: risk level is set by rules (not the LLM); AQI numbers in the answer are checked against the data;
     medical disclaimer appended for health topics.
  5. If no provider is configured or the call fails, a grounded rule-based responder answers from the same data,
     clearly labelled as fallback mode.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime

import httpx

from app.config import settings
from app.services import air_quality_service as aqs
from app.services import location_service
from app.services.http import client
from app.services.recommendation_engine import has_sensitive
from app.utils.aqi import AQI_STANDARD, category_for

log = logging.getLogger(__name__)

MEDICAL_DISCLAIMER = ("General information only - not medical advice. For symptoms or health conditions, "
                      "consult a qualified healthcare professional. No measure fully eliminates pollution exposure.")

RISK_LEVELS = ["low", "moderate", "high", "very_high", "severe", "hazardous", "unknown"]

CHAT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING", "description": "Clear, friendly answer in plain language (markdown allowed, <= 220 words)."},
        "risk_level": {"type": "STRING", "enum": RISK_LEVELS},
        "recommendations": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "title": {"type": "STRING"}, "detail": {"type": "STRING"}}, "required": ["title", "detail"]}},
        "reasoning_summary": {"type": "STRING", "description": "Which data points led to the answer."},
        "environmental_impact": {"type": "STRING", "description": "Impact of the suggested actions; keep CO2 vs AQI distinct."},
        "warnings": {"type": "ARRAY", "items": {"type": "STRING"}},
        "follow_up_questions": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["answer", "risk_level", "recommendations", "reasoning_summary", "environmental_impact", "warnings"],
}

SYSTEM_PROMPT = f"""You are Breathe AI, the assistant inside BreatheSafe AI, helping families cope with winter smog and urban air pollution.

GROUND RULES (must follow):
- Use ONLY the environmental data in CONTEXT (fetched live by the backend). Never invent or estimate AQI, PM2.5, PM10, weather or forecast values. If a value is missing, say it is unavailable.
- AQI values are on the {AQI_STANDARD} scale. Do not convert to or mix with other national scales.
- If CONTEXT.data_is_demo is true, say clearly that the figures are simulated demo data, not live readings.
- The risk level and any critical warning are decided by the backend rules (CONTEXT.rule_based_risk). Do not contradict them.
- Personalise using the household profile, family members, equipment, commute and the conversation history.
- Never diagnose, never infer medical conditions, never claim any measure eliminates exposure or guarantees protection.
- Masks: well-fitted N95/FFP2/KN95 respirators reduce inhaled particles; cloth/surgical masks offer little protection against PM2.5; masks often fit young children poorly.
- Indoor plants do NOT meaningfully remove PM2.5 from household air. Air purifiers must be HEPA and sized by CADR for the room.
- Never present estimated CO2 savings as a reduction in local AQI. Keep three things distinct: personal exposure reduction, household emission reduction, community emission reduction.
- Use times from the forecast in local time. Only recommend an outdoor window if CONTEXT.forecast.best_window exists.
- Be concise, warm and practical. Mention why each recommendation helps.

Respond ONLY with JSON matching this schema:
{{"answer": str, "risk_level": one of {RISK_LEVELS}, "recommendations": [{{"title": str, "detail": str}}],
  "reasoning_summary": str, "environmental_impact": str, "warnings": [str], "follow_up_questions": [str]}}"""


class LLMError(Exception):
    pass


# --------------------------------------------------------------------------- providers
class GeminiProvider:
    name = "gemini"

    def __init__(self):
        self.model = settings.gemini_model

    @property
    def label(self) -> str:
        return f"Google Gemini ({self.model})"

    async def generate_json(self, system: str, messages: list[dict], schema: dict | None) -> dict:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                    for m in messages]
        gen_cfg: dict = {"temperature": 0.4, "responseMimeType": "application/json"}
        if schema:
            gen_cfg["responseSchema"] = schema
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen_cfg}
        try:
            resp = await client().post(url, json=body, headers={"x-goog-api-key": settings.gemini_api_key},
                                       timeout=settings.ai_timeout_seconds)
        except httpx.HTTPError as exc:
            raise LLMError(f"Gemini request failed: {exc}") from exc
        if resp.status_code != 200:
            raise LLMError(f"Gemini HTTP {resp.status_code}: {resp.text[:300]}")
        try:
            parts = resp.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
            return _parse_json(text)
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"Gemini returned an unexpected payload: {exc}") from exc


class OpenAICompatibleProvider:
    name = "openai"

    def __init__(self):
        self.model = settings.openai_model

    @property
    def label(self) -> str:
        return f"OpenAI-compatible ({self.model})"

    async def generate_json(self, system: str, messages: list[dict], schema: dict | None) -> dict:
        url = settings.openai_base_url.rstrip("/") + "/chat/completions"
        body = {"model": self.model, "temperature": 0.4, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}] + messages}
        try:
            resp = await client().post(url, json=body, headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                                       timeout=settings.ai_timeout_seconds)
        except httpx.HTTPError as exc:
            raise LLMError(f"OpenAI-compatible request failed: {exc}") from exc
        if resp.status_code != 200:
            raise LLMError(f"OpenAI-compatible HTTP {resp.status_code}: {resp.text[:300]}")
        try:
            return _parse_json(resp.json()["choices"][0]["message"]["content"])
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"Unexpected payload: {exc}") from exc


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("JSON root is not an object")
    return data


def get_provider():
    if settings.ai_provider == "gemini" and settings.gemini_api_key:
        return GeminiProvider()
    if settings.ai_provider == "openai" and settings.openai_api_key:
        return OpenAICompatibleProvider()
    return None


def ai_status() -> dict:
    p = get_provider()
    return {"available": p is not None, "provider": p.label if p else None,
            "mode": "llm" if p else "fallback",
            "message": None if p else "No AI provider key configured - Breathe AI uses its offline rule-based mode."}


# --------------------------------------------------------------------------- tool step
PLACE_RE = re.compile(r"\b(?:in|at|for|near|around)\s+([A-Z][a-zA-Z]+(?:[\s-][A-Z][a-zA-Z]+){0,2})")
AGE_RE = re.compile(r"\b(\d{1,2})[\s-]*(?:year|yr)s?[\s-]*old\b|\bage[d]?\s*(\d{1,2})\b", re.I)
DIST_RE = re.compile(r"\b(\d{1,3}(?:\.\d+)?)\s*(?:km|kilomet)", re.I)
STOP_PLACES = {"The", "My", "Our", "This", "Today", "Tomorrow", "Morning", "Evening", "Night", "Winter", "Delhi NCR"}


async def run_tools(message: str, location: dict, tz_hint: str | None) -> dict:
    """Fetch the data the assistant needs BEFORE the LLM is called."""
    tools_used = []
    bundle = await aqs.get_bundle(location["latitude"], location["longitude"], tz_hint)
    current = aqs.build_current(bundle, location)
    forecast = aqs.build_forecast(bundle, 24)
    tools_used += [f"get_current_air_quality({location['name']})", f"get_forecast_24h({location['name']})"]

    other = None
    m = PLACE_RE.search(message)
    if m and m.group(1) not in STOP_PLACES and m.group(1).lower() not in (location.get("name") or "").lower():
        results = await location_service.search(m.group(1), count=1)
        if results:
            r = results[0]
            loc2 = {"name": r["label"], "latitude": r["latitude"], "longitude": r["longitude"]}
            b2 = await aqs.get_bundle(r["latitude"], r["longitude"], r.get("timezone"))
            c2 = aqs.build_current(b2, loc2)
            f2 = aqs.build_forecast(b2, 24)
            other = {"location": loc2["name"], "aqi": c2["aqi"], "category": (c2["category"] or {}).get("label"),
                     "pm2_5": c2["pollutants"]["pm2_5"], "pm10": c2["pollutants"]["pm10"], "weather": c2["weather"],
                     "trend": c2["trend"], "best_window": f2["best_window"], "is_demo": c2["source"]["is_demo"]}
            tools_used.append(f"geocode({m.group(1)}) + get_current_air_quality({r['label']})")
    ages = [int(a or b) for a, b in AGE_RE.findall(message)]
    dist = DIST_RE.search(message)
    return {"bundle": bundle, "current": current, "forecast": forecast, "other_location": other,
            "mentioned_ages": ages, "mentioned_distance_km": float(dist.group(1)) if dist else None,
            "tools_used": tools_used}


def _rule_risk(cat, other: dict | None) -> dict:
    if other and other.get("aqi") is not None:
        ocat = category_for(other["aqi"])
        return {"risk_level": ocat.risk_level, "category": ocat.label, "applies_to": other["location"]}
    return {"risk_level": cat.risk_level if cat else "unknown", "category": cat.label if cat else None,
            "applies_to": "user location"}


def build_context(tools: dict, profile: dict, members: list[dict], recs: list[dict], user_name: str) -> dict:
    cur, fc = tools["current"], tools["forecast"]
    cat = category_for(cur.get("aqi"))
    hourly = [{"time": h["time"][11:16], "date": h["time"][:10], "aqi": h["aqi"], "pm2_5": h["pm2_5"]}
              for h in fc["hourly"][:24]]
    return {
        "user_first_name": (user_name or "").split(" ")[0],
        "local_time": cur.get("observed_at"),
        "location": cur["location"],
        "aqi_standard": AQI_STANDARD,
        "data_is_demo": cur["source"]["is_demo"],
        "data_source": cur["source"]["provider"] + " - " + cur["source"]["kind"],
        "current": {"aqi": cur["aqi"], "category": cat.label if cat else None, "pollutants_ug_m3": cur["pollutants"],
                    "pm2_5_change_last_3h": cur["pm2_5_change_3h"], "trend_next_6h": cur["trend"],
                    "weather": cur["weather"], "health_advisory": cur["health_advisory"]},
        "rule_based_risk": _rule_risk(cat, tools["other_location"]),
        "forecast": {"hourly_next_24h": hourly, "best_window": fc["best_window"], "peak_hours": fc["peak_hours"],
                     "max_aqi_next_24h": fc["max_aqi_next_24h"]},
        "other_location_requested": tools["other_location"],
        "mentioned_ages": tools["mentioned_ages"],
        "mentioned_distance_km": tools["mentioned_distance_km"],
        "household_profile": {k: v for k, v in profile.items() if v not in (None, "", []) and k not in ("latitude", "longitude")},
        "family_members": [{"name": m["name"], "age_group": m["age_group"], "age": m["age"],
                            "respiratory_sensitive_self_reported": m["respiratory_sensitive"]} for m in members],
        "household_has_sensitive_groups": has_sensitive(members),
        "todays_rule_based_recommendations": [{"title": r["title"], "priority": r["priority"], "why": r["why"]} for r in recs[:6]],
    }


# --------------------------------------------------------------------------- post-processing
HEALTH_WORDS = re.compile(r"child|kid|baby|pregnan|asthma|lung|heart|breath|cough|health|safe|mask|elder|old|sick|symptom|exercise|run|jog|walk|play", re.I)


def verify_numbers(answer: str, context: dict) -> list[str]:
    """Flag AQI figures in the answer that don't match any value in the supplied data."""
    known = set()
    cur = context["current"].get("aqi")
    if cur is not None:
        known.add(round(cur))
    for h in context["forecast"]["hourly_next_24h"]:
        if h["aqi"] is not None:
            known.add(round(h["aqi"]))
    bw = context["forecast"].get("best_window")
    if bw:
        known.add(bw["avg_aqi"])
    if context["forecast"].get("max_aqi_next_24h") is not None:
        known.add(round(context["forecast"]["max_aqi_next_24h"]))
    other = context.get("other_location_requested")
    if other and other.get("aqi") is not None:
        known.add(round(other["aqi"]))
    # thresholds and category boundaries are legitimate numbers too
    known |= {50, 51, 100, 101, 150, 151, 200, 201, 300, 301, 500}
    found = [int(n) for n in re.findall(r"AQI[^0-9]{0,15}(\d{1,3})", answer)]
    bad = [n for n in found if all(abs(n - k) > 3 for k in known)]
    if bad:
        return [f"Some AQI figures ({', '.join(map(str, bad))}) could not be matched to the live data; rely on the dashboard values."]
    return []


def _data_block(context: dict) -> dict:
    other = context.get("other_location_requested")
    if other:
        return {"location": other["location"], "aqi": other["aqi"], "pm2_5": other["pm2_5"],
                "observed_at": context["local_time"], "is_demo": other["is_demo"], "source": context["data_source"],
                "aqi_standard": AQI_STANDARD, "home_location": context["location"]["name"],
                "home_aqi": context["current"]["aqi"]}
    return {"location": context["location"]["name"], "aqi": context["current"]["aqi"],
            "pm2_5": context["current"]["pollutants_ug_m3"]["pm2_5"], "observed_at": context["local_time"],
            "is_demo": context["data_is_demo"], "source": context["data_source"], "aqi_standard": AQI_STANDARD}


def finalize(raw: dict, context: dict, user_message: str, mode: str, provider: str | None, tools_used: list[str]) -> dict:
    rule_risk = context["rule_based_risk"]["risk_level"]
    recs = raw.get("recommendations") or []
    recs = [{"title": str(r.get("title", ""))[:160], "detail": str(r.get("detail", ""))[:600]}
            for r in recs if isinstance(r, dict)][:6]
    warnings = [str(w)[:400] for w in (raw.get("warnings") or []) if w][:5]
    answer = str(raw.get("answer") or "").strip() or "I couldn't generate an answer right now."
    warnings += verify_numbers(answer, context)
    if context["data_is_demo"]:
        warnings.insert(0, "Figures are SIMULATED demo data, not live measurements.")
    health = bool(HEALTH_WORDS.search(user_message + " " + answer))
    return {
        "answer": answer,
        "risk_level": rule_risk,
        "risk_category": context["rule_based_risk"]["category"],
        "recommendations": recs,
        "reasoning_summary": str(raw.get("reasoning_summary") or "")[:800],
        "environmental_impact": str(raw.get("environmental_impact") or "")[:800],
        "warnings": list(dict.fromkeys(warnings)),
        "follow_up_questions": [str(q)[:140] for q in (raw.get("follow_up_questions") or [])][:3],
        "disclaimer": MEDICAL_DISCLAIMER if health else None,
        "data": _data_block(context),
        "mode": mode, "provider": provider, "tools_used": tools_used,
    }


# --------------------------------------------------------------------------- chat entrypoint
async def chat(user_message: str, history: list[dict], context: dict, tools_used: list[str]) -> dict:
    provider = get_provider()
    if provider is not None:
        prompt = (f"CONTEXT (live data fetched by backend tools, JSON):\n{json.dumps(context, default=str)}\n\n"
                  f"USER QUESTION:\n{user_message}")
        msgs = [{"role": h["role"], "content": h["content"]} for h in history[-10:]] + [{"role": "user", "content": prompt}]
        try:
            raw = await provider.generate_json(SYSTEM_PROMPT, msgs, CHAT_SCHEMA)
            return finalize(raw, context, user_message, "llm", provider.label, tools_used)
        except LLMError as exc:
            log.warning("LLM failed, using fallback responder: %s", exc)
            result = finalize(fallback_answer(user_message, context, history), context, user_message, "fallback", None, tools_used)
            result["warnings"].append("The AI provider is temporarily unavailable - this answer was composed by the "
                                      "offline rule-based assistant from the same live data.")
            return result
    return finalize(fallback_answer(user_message, context, history), context, user_message, "fallback", None, tools_used)


async def personalize_recommendations(recs: list[dict], context: dict) -> dict[str, str]:
    """Ask the LLM for one personalised sentence per recommendation. Returns {key: note}; {} on failure."""
    provider = get_provider()
    if provider is None or not recs:
        return {}
    schema = {"type": "OBJECT", "properties": {"notes": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "key": {"type": "STRING"}, "note": {"type": "STRING"}}, "required": ["key", "note"]}}}, "required": ["notes"]}
    prompt = ("For each recommendation, write ONE short personalised sentence (max 30 words) explaining why it matters "
              "for this specific household. Do not add numbers that are not in the context. Do not change priorities.\n"
              f"CONTEXT: {json.dumps(context, default=str)}\n"
              f"RECOMMENDATIONS: {json.dumps([{'key': r['key'], 'title': r['title'], 'why': r['why']} for r in recs])}\n"
              'Return JSON: {"notes": [{"key": str, "note": str}]}')
    try:
        raw = await provider.generate_json(SYSTEM_PROMPT, [{"role": "user", "content": prompt}], schema)
        valid = {r["key"] for r in recs}
        return {n["key"]: str(n["note"])[:300] for n in raw.get("notes", []) if isinstance(n, dict) and n.get("key") in valid}
    except (LLMError, KeyError, TypeError) as exc:
        log.warning("Recommendation personalisation failed: %s", exc)
        return {}


async def plan_summary(items: list[dict], context: dict) -> str | None:
    provider = get_provider()
    if provider is None:
        return None
    schema = {"type": "OBJECT", "properties": {"summary": {"type": "STRING"}}, "required": ["summary"]}
    prompt = ("Write a warm 2-sentence summary of today's air-safe plan for this household, referencing the actual "
              "conditions. No new numbers.\n"
              f"CONTEXT: {json.dumps(context, default=str)}\nPLAN: {json.dumps(items)}\nReturn JSON: {{\"summary\": str}}")
    try:
        raw = await provider.generate_json(SYSTEM_PROMPT, [{"role": "user", "content": prompt}], schema)
        return str(raw.get("summary"))[:500] or None
    except LLMError as exc:
        log.warning("Plan summary failed: %s", exc)
        return None


# --------------------------------------------------------------------------- grounded fallback responder
def _h(t: str) -> str:
    return datetime.fromisoformat(t).strftime("%-I %p")


def fallback_answer(message: str, ctx: dict, history: list[dict] | None = None) -> dict:
    """Rule-based answer composed from the same live context. Used when no LLM is available."""
    q = message.lower()
    cur = ctx["current"]
    aqi = cur["aqi"]
    cat = cur["category"] or "Unknown"
    pm = cur["pollutants_ug_m3"]
    wx = cur.get("weather") or {}
    loc = ctx["location"]["name"]
    bw = ctx["forecast"].get("best_window")
    peaks = ctx["forecast"].get("peak_hours") or []
    prof = ctx["household_profile"]
    kids = [m for m in ctx["family_members"] if m["age_group"] == "child"]
    demo = " (simulated demo data)" if ctx["data_is_demo"] else ""
    head = f"Right now in **{loc}** the AQI is **{aqi} ({cat})**{demo}, with PM2.5 at {pm.get('pm2_5')} μg/m³."
    recs: list[dict] = []
    warnings: list[str] = []
    impact = "These actions reduce your personal exposure; they don't change the outdoor AQI itself."
    reasoning = f"Based on current {AQI_STANDARD} {aqi}, PM2.5 {pm.get('pm2_5')} μg/m³ and the 24-hour forecast for {loc}."
    if bw and bw["suitable_for_exercise"]:
        window_txt = f"The cleanest daytime window in the forecast is **{_h(bw['start'])}-{_h(bw['end'])}** (avg AQI ≈ {bw['avg_aqi']})."
    elif bw:
        window_txt = (f"No daytime hour is forecast to reach a healthy level - even the least-polluted period "
                      f"({_h(bw['start'])}-{_h(bw['end'])}, avg AQI ≈ {bw['avg_aqi']}, {bw['category']['label']}) isn't a safe "
                      "window for exercise or play.")
    else:
        window_txt = "There isn't enough forecast data to suggest a cleaner window."
    other = ctx.get("other_location_requested")

    def outdoor_verdict(sensitive: bool) -> str:
        if aqi is None:
            return "I don't have current data to judge that."
        if aqi <= 50:
            return "Yes - air quality is good for outdoor activity."
        if aqi <= 100:
            return ("Generally yes. Unusually sensitive people may want to keep heavy exertion shorter."
                    if not sensitive else "Mostly yes, but keep strenuous activity moderate and watch for symptoms.")
        if aqi <= 150:
            return ("Short, light activity is OK for most adults." if not sensitive else
                    "It's better to limit long or intense outdoor activity - this level affects sensitive groups.")
        if aqi <= 200:
            return ("Keep outdoor time short and avoid heavy exertion." if not sensitive else
                    "I'd advise against prolonged or energetic outdoor play/exercise right now.")
        return "Not advisable - everyone should avoid prolonged outdoor exertion at this level."

    if other:
        answer = (f"In **{other['location']}** the AQI is **{other['aqi']} ({other['category']})** with PM2.5 "
                  f"{other['pm2_5']} μg/m³{' (simulated demo data)' if other['is_demo'] else ''}. For comparison, {loc} is at {aqi}.")
        recs.append({"title": "Check before you travel", "detail": "Conditions change through the day - re-check the forecast before leaving."})
    elif "plant" in q:
        answer = (head + "\n\nIndoor plants are lovely for wellbeing, but they **do not meaningfully remove PM2.5** from "
                  "ordinary household air - lab results don't translate to real homes. For smog, what works is keeping "
                  "windows closed at peak times and running a correctly sized HEPA purifier.")
        recs += [{"title": "Use a HEPA purifier", "detail": "Size it so its CADR is about 4-5× the room volume per hour."}]
    elif re.search(r"mask|n95|respirator|ffp2|kn95", q):
        answer = (head + "\n\nFor smog, use a **certified N95, KN95 or FFP2 respirator** that seals well around your nose "
                  "and chin. Cloth and surgical masks let most fine particles through gaps. Replace it when it's dirty, "
                  "damaged or harder to breathe through.")
        recs += [{"title": "Check the fit", "detail": "No air should leak around the edges when you breathe in sharply."},
                 {"title": "Children", "detail": "Masks rarely fit young children well - limiting their time outdoors is more reliable."}]
        warnings.append("A respirator reduces but does not eliminate exposure. People with heart or lung conditions should ask a doctor before wearing one for long periods.")
    elif re.search(r"child|kid|son|daughter|play", q) or ctx["mentioned_ages"]:
        ages = ctx["mentioned_ages"] or [k["age"] for k in kids if k.get("age")]
        who = f"your {ages[0]}-year-old" if ages else "children"
        answer = (head + f"\n\n**Can {who} play outside?** {outdoor_verdict(True)} Children breathe more air relative to "
                  f"their body size, so they're more affected by smog. {window_txt if aqi and aqi > 50 else ''}")
        if aqi and aqi > 100:
            recs += [{"title": "Indoor play ideas", "detail": "Dance party, indoor obstacle course, crafts, board games or kids' yoga."},
                     {"title": "Clean-air room", "detail": "Play in the room with a purifier and closed windows."}]
        else:
            recs += [{"title": "Enjoy outdoor play", "detail": "Keep an eye on the forecast if smog builds later."}]
    elif re.search(r"best time|when.*(walk|go|run|jog|exercise)|what time", q):
        answer = head + "\n\n" + window_txt
        if bw and not bw["suitable_for_exercise"]:
            answer += " Even then the air is forecast to stay unhealthy, so an indoor workout is the safer choice."
        if peaks:
            answer += f" Highest pollution is expected around {', '.join(_h(p['time']) for p in peaks)}."
        recs.append({"title": "Re-check before heading out", "detail": "Model forecasts can change; glance at the dashboard first."})
    elif re.search(r"motorcycle|bike|commute|travel|km|scooter|reduce.*exposure|exposure", q):
        mode = prof.get("commute_mode", "your current mode")
        dist = ctx["mentioned_distance_km"] or prof.get("commute_distance_km")
        answer = (head + f"\n\nTo cut exposure on a {dist or ''}{' km ' if dist else ''}commute ({str(mode).replace('_', ' ')}): "
                  "closed modes like the metro or a car with windows up on recirculate usually mean breathing less "
                  "roadside smog than a motorcycle or walking. " + window_txt)
        recs += [{"title": "Shift timing", "detail": "If your schedule allows, travel outside the forecast peak hours."},
                 {"title": "Wear an N95/FFP2 on open-air commutes", "detail": "Well-fitted respirators reduce inhaled particles."},
                 {"title": "Choose quieter routes", "detail": "Streets away from heavy traffic and idling queues usually have lower exhaust levels."},
                 {"title": "Try metro/bus on some days", "detail": "See Greener Choices for your estimated fuel and CO2 savings."}]
        impact = ("Switching some trips to public transport also lowers your household's emissions (see Greener Choices for "
                  "estimated kg CO2/month). That's an emissions estimate - not a measured change in local AQI.")
    elif re.search(r"indoor|purifier|home|house|room|window", q):
        purifier = prof.get("has_air_purifier")
        answer = (head + "\n\nTo improve indoor air: keep windows closed during peak hours"
                  + (f" (around {', '.join(_h(p['time']) for p in peaks)})" if peaks else "")
                  + ", " + ("run your HEPA purifier with the door closed, " if purifier else "consider a correctly sized HEPA purifier for the bedroom, ")
                  + "use the kitchen exhaust while cooking, avoid incense/coils, and wet-mop instead of dry sweeping.")
        recs += [{"title": "Run the Indoor Air check", "detail": "The Indoor Air Optimizer gives room-by-room advice and purifier sizing."}]
    elif re.search(r"carbon|footprint|co2|emission|green|sustainab", q):
        answer = ("Your family's biggest levers are usually **transport** (fewer solo car/motorcycle trips), **cooking fuel**, "
                  "**electricity use** and **never burning waste**. The Greener Choices page estimates monthly CO2 and money "
                  "saved for each option, with assumptions shown.")
        recs += [{"title": "Public transport or carpool 2-3 days a week", "detail": "Often the largest CO2 saving for commuters."},
                 {"title": "Efficient appliances & LEDs", "detail": "Lower electricity bills and power-plant emissions."},
                 {"title": "Segregate and compost waste", "detail": "Prevents burning and methane from dumps."}]
        impact = "These cut household CO2 emissions over time. They are not the same as lowering today's local AQI."
    elif re.search(r"why|cause|reason|so high|so bad", q):
        wind = wx.get("wind_speed_kmh")
        month = datetime.now().month
        causes = []
        if wind is not None and wind < 8:
            causes.append(f"very low wind ({wind} km/h) lets pollution accumulate instead of dispersing")
        if wx.get("humidity_pct") and wx["humidity_pct"] > 70:
            causes.append(f"high humidity ({wx['humidity_pct']}%) and fog can trap particles near the ground")
        if month in (11, 12, 1, 2):
            causes.append("winter temperature inversions keep a lid of cold air over the city")
        causes += ["vehicle exhaust and traffic congestion", "construction and road dust",
                   "burning of biomass, waste and (seasonally) crop residue", "industrial and power-plant emissions"]
        answer = head + "\n\nLikely contributors right now: " + "; ".join(causes) + "."
        reasoning += " Contributing factors are general for the season plus current weather; exact source shares need a source-apportionment study."
    elif re.search(r"safe|outside|go out|outdoor", q):
        sensitive = ctx["household_has_sensitive_groups"]
        answer = head + f"\n\n{outdoor_verdict(False)} " + (f"For sensitive members of your household: {outdoor_verdict(True)} " if sensitive else "") + \
            (window_txt if aqi and aqi > 50 else "")
        if aqi and aqi > 150:
            recs.append({"title": "Wear a well-fitted N95/FFP2 if you must go out", "detail": "And keep the trip short."})
    else:
        answer = head + f"\n\n{cur['health_advisory']['general']} " + window_txt
        recs += [{"title": r["title"], "detail": r["why"]} for r in ctx["todays_rule_based_recommendations"][:3]]

    if not recs:
        recs = [{"title": r["title"], "detail": r["why"]} for r in ctx["todays_rule_based_recommendations"][:2]]
    return {"answer": answer, "risk_level": ctx["rule_based_risk"]["risk_level"], "recommendations": recs,
            "reasoning_summary": reasoning, "environmental_impact": impact, "warnings": warnings,
            "follow_up_questions": ["What is the best time to walk today?", "How can I improve indoor air quality?"]}
