import json

import httpx
import pytest

from app.services import ai_service, impact_calculator as ic
from app.services.indoor_air_service import assess
from app.services.recommendation_engine import critical_warning, daily_recommendations, family_guidance
from app.utils.aqi import aqi_from_pm25, category_for


@pytest.mark.parametrize("pm,expected_cat", [(5, "good"), (20, "moderate"), (40, "usg"), (80, "unhealthy"),
                                             (150, "very_unhealthy"), (300, "hazardous")])
def test_pm25_to_aqi_category(pm, expected_cat):
    assert category_for(aqi_from_pm25(pm)).key == expected_cat


@pytest.mark.parametrize("aqi,key", [(0, "good"), (50, "good"), (51, "moderate"), (100, "moderate"), (101, "usg"),
                                     (150, "usg"), (151, "unhealthy"), (200, "unhealthy"), (201, "very_unhealthy"),
                                     (300, "very_unhealthy"), (301, "hazardous"), (480, "hazardous")])
def test_category_boundaries(aqi, key):
    assert category_for(aqi).key == key


def test_commute_switch_math_is_transparent():
    r = ic.commute_switch(10, 5, "car_petrol", "metro", km_per_l=15)
    monthly_km = 10 * 2 * 5 * 4.33
    expected = (2.31 / 15 - 0.03) * monthly_km
    assert r["monthly_co2_kg"] == pytest.approx(expected, abs=0.1)
    assert r["impact_type"] == "household_emissions"
    assert r["not_ambient_aqi"] is True
    assert r["assumptions"] and r["methodology"]
    assert r["monthly_vehicle_km_avoided"] == pytest.approx(monthly_km, abs=0.1)


def test_induction_can_increase_co2_and_says_so():
    r = ic.cooking_switch("lpg", "induction", 4)
    assert r["monthly_co2_kg"] < 0
    assert any("coal-heavy grid" in n for n in r["notes"])


def test_exposure_estimate_has_disclaimer_and_bounds():
    r = ic.exposure_estimate(120, {"outdoor_minutes": 60, "commute_minutes": 60, "commute_mode": "motorcycle"}, False)
    assert 0 <= r["score"] <= 100
    assert "not a medical diagnosis" in r["disclaimer"]
    masked = ic.exposure_estimate(120, {"outdoor_minutes": 60, "commute_minutes": 60, "commute_mode": "motorcycle",
                                        "wore_respirator": True, "purifier_hours": 10}, True)
    assert masked["exposure_weighted_pm2_5"] < r["exposure_weighted_pm2_5"]


def _current(aqi, pm=100):
    return {"aqi": aqi, "pollutants": {"pm2_5": pm}, "category": None}


def test_critical_warning_is_rule_based():
    assert critical_warning(_current(40)) is None
    assert critical_warning(_current(120)) is None
    assert critical_warning(_current(180))["level"] == "warning"
    assert critical_warning(_current(250))["level"] == "critical"


def test_recommendations_have_required_fields():
    fc = {"peak_hours": [{"time": "2026-11-27T21:00", "aqi": 260}], "best_window": None}
    profile = {"commute_mode": "car_petrol", "commute_distance_km": 12, "cooking_fuel": "biomass", "has_air_purifier": False}
    members = [{"id": 1, "name": "Kid", "age_group": "child", "age": 7, "respiratory_sensitive": False}]
    recs = daily_recommendations(_current(230), fc, profile, members)
    keys = {r["key"] for r in recs}
    assert {"avoid_outdoor_exercise", "windows_closed", "consider_purifier", "public_transport", "cleaner_cooking",
            "kids_indoor_play"} <= keys
    for r in recs:
        for f in ("why", "expected_benefit", "impact", "priority", "action"):
            assert r[f], (r["key"], f)
        assert r["impact"]["type"] in ("personal_exposure", "household_emissions", "community_emissions")
    assert recs[0]["priority"] == "critical"


def test_good_air_recommends_ventilation():
    recs = daily_recommendations(_current(30, 5), {"peak_hours": [], "best_window": None}, {}, [])
    assert any(r["key"] == "ventilate_now" for r in recs)
    assert not any(r["key"] == "avoid_outdoor_exercise" for r in recs)


def test_family_guidance_never_diagnoses():
    g = family_guidance(_current(170), {"best_window": None},
                        [{"id": 1, "name": "Gran", "age_group": "older_adult", "age": 70, "respiratory_sensitive": True}])
    assert g["members"][0]["status"] == "avoid"
    assert "not medical advice" in g["disclaimer"]


def test_indoor_assessment_plants_and_sizing():
    r = assess({"has_indoor_plants": True, "rooms": [{"name": "Bed", "type": "bedroom", "area_m2": 12}]}, 220)
    plants = next(m for m in r["measures"] if m["key"] == "plants")
    assert plants["evidence"] == "limited" and "do NOT" in plants["description"]
    sizing = r["rooms"][0]["purifier_sizing"]
    assert sizing["recommended_cadr_m3h"] == round(12 * 2.8 * 5)


def _ctx(aqi=210):
    return {"current": {"aqi": aqi, "category": "Very Unhealthy", "pollutants_ug_m3": {"pm2_5": 120},
                        "health_advisory": {"general": "x"}, "weather": {}},
            "forecast": {"hourly_next_24h": [{"aqi": 205, "time": "10:00"}], "best_window": None, "peak_hours": [],
                         "max_aqi_next_24h": 230},
            "rule_based_risk": {"risk_level": "severe", "category": "Very Unhealthy"}, "location": {"name": "Delhi"},
            "local_time": "2026-11-27T10:00", "data_is_demo": False, "data_source": "test",
            "other_location_requested": None, "household_profile": {}, "family_members": [],
            "household_has_sensitive_groups": False, "todays_rule_based_recommendations": [], "mentioned_ages": [],
            "mentioned_distance_km": None}


def test_finalize_overrides_llm_risk_and_flags_invented_numbers():
    raw = {"answer": "The AQI is 42 today, lovely!", "risk_level": "low", "recommendations": [],
           "reasoning_summary": "", "environmental_impact": "", "warnings": []}
    out = ai_service.finalize(raw, _ctx(), "Is it safe to go jogging?", "llm", "test", [])
    assert out["risk_level"] == "severe"  # rules, not the LLM, decide risk
    assert any("could not be matched" in w for w in out["warnings"])
    assert out["disclaimer"]


async def test_gemini_provider_request_and_parsing(monkeypatch):
    """Exercise the real Gemini HTTP integration against a mocked transport."""
    captured = {}

    def handler(request: httpx.Request):
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        captured["key"] = request.headers.get("x-goog-api-key")
        payload = {"answer": "AQI 210 is Very Unhealthy - keep your child indoors.", "risk_level": "severe",
                   "recommendations": [{"title": "Indoor play", "detail": "Board games"}], "reasoning_summary": "AQI 210",
                   "environmental_impact": "n/a", "warnings": [], "follow_up_questions": []}
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]})

    mock = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(ai_service, "client", lambda: mock)
    monkeypatch.setattr(ai_service.settings, "ai_provider", "gemini")
    monkeypatch.setattr(ai_service.settings, "gemini_api_key", "test-key")
    out = await ai_service.chat("Can my child play outside?", [], _ctx(210), ["get_current_air_quality(Delhi)"])
    assert out["mode"] == "llm" and "Gemini" in out["provider"]
    assert captured["key"] == "test-key"
    assert captured["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert "CONTEXT" in captured["body"]["contents"][-1]["parts"][0]["text"]
    assert not any("could not be matched" in w for w in out["warnings"])
    await mock.aclose()


async def test_llm_failure_falls_back(monkeypatch):
    mock = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503, text="overloaded")))
    monkeypatch.setattr(ai_service, "client", lambda: mock)
    monkeypatch.setattr(ai_service.settings, "ai_provider", "gemini")
    monkeypatch.setattr(ai_service.settings, "gemini_api_key", "test-key")
    out = await ai_service.chat("Which mask should I use?", [], _ctx(), [])
    assert out["mode"] == "fallback"
    assert "N95" in out["answer"]
    assert any("temporarily unavailable" in w for w in out["warnings"])
    await mock.aclose()
