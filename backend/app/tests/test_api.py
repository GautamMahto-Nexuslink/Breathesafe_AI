"""API flow tests (offline: DEMO_MODE=true so environmental data is simulated and labelled)."""


async def test_health(client):
    r = await client.get("/api/health")
    assert r.status_code == 200 and r.json()["database"] is True


async def test_private_endpoints_require_auth(client):
    for path in ["/api/recommendations/daily", "/api/daily-plan", "/api/family", "/api/alerts", "/api/chat/history",
                 "/api/community", "/api/indoor-air/assessment", "/api/sustainability/impact", "/api/auth/me"]:
        assert (await client.get(path)).status_code == 401, path


async def test_register_validation_and_onboarding(client):
    bad = await client.post("/api/auth/register", json={"name": "A", "email": "not-an-email", "password": "x"})
    assert bad.status_code == 422
    r = await client.post("/api/auth/register", json={"name": "Test Parent", "email": "parent@test.dev", "password": "Secure123"})
    assert r.status_code == 201
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    dup = await client.post("/api/auth/register", json={"name": "X", "email": "parent@test.dev", "password": "Secure123"})
    assert dup.status_code == 409
    # skip-friendly onboarding: partial profile
    p = await client.put("/api/users/me/profile", headers=h, json={"latitude": 28.5, "longitude": 77.1, "city": "Delhi",
                                                                    "commute_mode": "bus", "onboarding_completed": True})
    assert p.status_code == 200 and p.json()["household"]["onboarding_completed"] is True
    bad_mode = await client.put("/api/users/me/profile", headers=h, json={"commute_mode": "teleport"})
    assert bad_mode.status_code == 422


async def test_air_quality_is_labelled_demo(client, demo_headers):
    r = await client.get("/api/air-quality/current", headers=demo_headers)
    body = r.json()
    assert r.status_code == 200
    assert body["source"]["is_demo"] is True and "SIMULATED" in body["source"]["kind"]
    assert body["aqi_standard"] == "US EPA AQI"
    f = await client.get("/api/air-quality/forecast?hours=24", headers=demo_headers)
    assert len(f.json()["hourly"]) == 24
    h = await client.get("/api/air-quality/history", headers=demo_headers)
    assert len(h.json()["daily"]) >= 7
    n = await client.get("/api/air-quality/nearby", headers=demo_headers)
    assert len(n.json()["points"]) == 9
    bad = await client.get("/api/air-quality/current?lat=200&lon=10")
    assert bad.status_code == 422


async def test_recommendations_flow(client, demo_headers):
    r = await client.get("/api/recommendations/daily", headers=demo_headers)
    recs = r.json()["recommendations"]
    assert recs
    rid = recs[0]["id"]
    c = await client.post("/api/recommendations/complete", headers=demo_headers, json={"id": rid})
    assert c.json()["completed"] is True
    regen = await client.post("/api/recommendations/regenerate", headers=demo_headers)
    assert regen.json()["completed_count"] >= 1
    assert (await client.post("/api/recommendations/complete", headers=demo_headers, json={"id": 99999})).status_code == 404


async def test_daily_plan_edit_and_template(client, demo_headers):
    plan = (await client.get("/api/daily-plan", headers=demo_headers)).json()["plan"]
    assert plan["items"]
    item = plan["items"][0]
    u = await client.put(f"/api/daily-plan/{item['id']}", headers=demo_headers, json={"completed": True, "time": "06:45"})
    assert u.status_code == 200 and u.json()["plan"]["progress"]["completed"] >= 1
    a = await client.post("/api/daily-plan/items", headers=demo_headers, json={"time": "19:30", "title": "Family board games"})
    assert any(i["title"] == "Family board games" for i in a.json()["plan"]["items"])
    t = await client.post("/api/daily-plan/save-template", headers=demo_headers)
    assert t.json()["saved_items"] >= 1
    g = await client.post("/api/daily-plan/generate", headers=demo_headers)
    assert any(i["title"] == "Family board games" for i in g.json()["plan"]["items"])
    bad = await client.put(f"/api/daily-plan/{item['id']}", headers=demo_headers, json={"time": "25:99"})
    assert bad.status_code == 422


async def test_chat_grounded_and_persisted(client, demo_headers):
    await client.delete("/api/chat/history", headers=demo_headers)
    r = await client.post("/api/chat", headers=demo_headers, json={"message": "Can my 8-year-old child play outside today?"})
    assert r.status_code == 200
    s = r.json()["message"]["structured"]
    for k in ("answer", "risk_level", "recommendations", "reasoning_summary", "environmental_impact", "warnings"):
        assert k in s
    assert s["data"]["is_demo"] is True
    assert any("SIMULATED" in w for w in s["warnings"])
    assert s["disclaimer"]
    assert s["tools_used"]
    hist = await client.get("/api/chat/history", headers=demo_headers)
    assert len(hist.json()["messages"]) == 2
    empty = await client.post("/api/chat", headers=demo_headers, json={"message": "   "})
    assert empty.status_code == 422


async def test_indoor_sustainability_family_community_alerts(client, demo_headers):
    ia = await client.post("/api/indoor-air/assessment", headers=demo_headers, json={
        "has_air_purifier": True, "purifier_cadr_m3h": 120, "filter_last_changed": "2025-01-01",
        "rooms": [{"name": "Bedroom", "type": "bedroom", "area_m2": 15, "has_purifier": True}]})
    res = ia.json()["assessment"]["result"]
    assert res["filter_maintenance"]["overdue"] is True
    assert res["rooms"][0]["purifier_sizing"]["adequate"] is False

    imp = (await client.get("/api/sustainability/impact", headers=demo_headers)).json()
    assert imp["choices"] and "not a measured reduction" in imp["explainer"]["important"]
    calc = await client.post("/api/sustainability/calculate", headers=demo_headers, json={
        "calculator": "commute_switch", "params": {"distance_km_one_way": 15, "days_per_week": 5,
                                                   "from_mode": "motorcycle", "to_mode": "metro"}})
    assert calc.status_code == 200 and calc.json()["result"]["monthly_co2_kg"] > 0
    bad = await client.post("/api/sustainability/calculate", headers=demo_headers, json={
        "calculator": "commute_switch", "params": {"distance_km_one_way": "abc"}})
    assert bad.status_code == 422
    cm = await client.post("/api/sustainability/commit", headers=demo_headers, json={"key": "transit_switch"})
    assert cm.status_code == 200

    fam = await client.post("/api/family/members", headers=demo_headers, json={"name": "Baby", "age_group": "child", "age": 2})
    mid = fam.json()["id"]
    g = (await client.get("/api/family", headers=demo_headers)).json()
    assert any(m["name"] == "Baby" for m in g["guidance"]["members"])
    assert (await client.delete(f"/api/family/members/{mid}", headers=demo_headers)).status_code == 200

    com = (await client.get("/api/community", headers=demo_headers)).json()
    assert com["leaderboard"] and "never health outcomes" in com["leaderboard_note"]
    assert all("@" not in row["name"] for row in com["leaderboard"])
    j = await client.post("/api/community/challenges/join", headers=demo_headers, json={"challenge_id": com["challenges"][0]["id"]})
    assert j.status_code == 200

    al = await client.get("/api/alerts", headers=demo_headers)
    assert al.status_code == 200
    assert any(a["type"] == "filter_due" for a in al.json()["alerts"])
    st = await client.put("/api/alerts/settings", headers=demo_headers, json={"aqi_threshold": 90})
    assert st.json()["aqi_threshold"] == 90


async def test_password_reset_flow(client):
    await client.post("/api/auth/register", json={"name": "Reset Me", "email": "reset@test.dev", "password": "Original123"})
    r = await client.post("/api/auth/forgot-password", json={"email": "reset@test.dev"})
    token = r.json()["dev_reset_link"].split("token=")[1]
    assert (await client.post("/api/auth/reset-password", json={"token": token, "password": "Changed123"})).status_code == 200
    assert (await client.post("/api/auth/login", json={"email": "reset@test.dev", "password": "Changed123"})).status_code == 200
    assert (await client.post("/api/auth/reset-password", json={"token": token, "password": "Again1234"})).status_code == 400
    unknown = await client.post("/api/auth/forgot-password", json={"email": "nobody@test.dev"})
    assert unknown.status_code == 200 and "dev_reset_link" not in unknown.json()


async def test_concurrent_first_load_creates_single_plan_and_rec_set(client):
    """React StrictMode / double clicks fire parallel first loads; generation must happen once."""
    import asyncio
    r = await client.post("/api/auth/register", json={"name": "Race Cond", "email": "race@test.dev", "password": "Secure123"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    plans = await asyncio.gather(*[client.get("/api/daily-plan", headers=h) for _ in range(4)])
    assert all(p.status_code == 200 for p in plans)
    assert len({p.json()["plan"]["id"] for p in plans}) == 1
    recs = await asyncio.gather(*[client.get("/api/recommendations/daily", headers=h) for _ in range(4)])
    counts = {len(x.json()["recommendations"]) for x in recs}
    assert len(counts) == 1
    keys = [x["key"] for x in recs[0].json()["recommendations"]]
    assert len(keys) == len(set(keys))
