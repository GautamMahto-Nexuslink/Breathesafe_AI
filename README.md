# BreatheSafe AI

**Breathe Better. Live Smarter.** A GenAI-powered assistant that helps families get through winter smog and urban air pollution. It turns live air-quality data into personalised daily routines, indoor-air improvements and greener choices, and explains the impact of every recommendation.

- **Live data**: Open-Meteo Air Quality (CAMS model) + Weather APIs. Free, no key needed.
- **Breathe AI chatbot**: Gemini by default, or any OpenAI-compatible provider. The backend fetches the data first, the model returns structured JSON, and rules decide the risk level.
- **Hybrid recommendation engine**: rules decide safety thresholds, the LLM only personalises explanations, and impact maths is deterministic.
- **Honest by design**: data is clearly labelled Live or Demo, AQI numbers are never invented, there are no medical diagnoses, and CO₂ estimates are never presented as AQI changes.

---

## Quick start (Docker)

```bash
cp .env.example .env          # optional: add GEMINI_API_KEY for the full AI experience
docker compose up --build
```

| What | URL |
|---|---|
| Web app | http://localhost:8080 |
| API (Swagger) | http://localhost:8000/docs (also proxied at http://localhost:8080/docs) |
| ReDoc | http://localhost:8000/redoc |

If ports 8080/8000 are taken, set `FRONTEND_PORT` / `BACKEND_PORT` in `.env`. If you change `FRONTEND_PORT`, also update `FRONTEND_URL`.

On startup the backend container runs `alembic upgrade head`, seeds the demo data (idempotent), then starts Uvicorn. Postgres data lives in the `pgdata` volume.

### Demo credentials

| Email | Password |
|---|---|
| `demo@breathesafe.ai` | `Demo@1234` |

The login page also has a **"Try the demo account"** button. The demo household is in New Delhi: 4 people, an 8-year-old child, an older adult with self-reported respiratory sensitivity, a motorcycle commute, an LPG kitchen and a HEPA purifier.

---

## Local development (without Docker)

**Backend** (Python 3.12, uses SQLite by default):
```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp ../.env.example .env            # optional
.venv/bin/uvicorn app.main:app --reload --port 8000
```
Tables are auto-created on SQLite (`AUTO_CREATE_TABLES=true`). To use migrations instead: `.venv/bin/alembic upgrade head`.

**Frontend** (Node 20):
```bash
cd frontend
npm install
npm run dev                        # http://localhost:5173, proxies /api and /ws to :8000
# VITE_PROXY_TARGET=http://localhost:8001 npm run dev   # if the backend runs elsewhere
```

**Tests**:
```bash
cd backend && .venv/bin/pytest -q          # 39 tests, run offline (DEMO_MODE) with a temp SQLite DB
cd frontend && npm run build               # strict TypeScript check + production build
```

---

## Deploying (Netlify + Render)

Netlify serves static sites and short functions only, so it can't run the FastAPI server, PostgreSQL, the WebSocket or
the background alert loop. Deploy the **frontend to Netlify** and the **backend + database to Render** (both have free tiers
and deploy from this GitHub repo). Config files: [netlify.toml](netlify.toml), [render.yaml](render.yaml).

1. **Backend on Render:** Dashboard → **New → Blueprint** → select this repo. That creates `breathesafe-api` (Docker) and
   `breathesafe-db` (Postgres) from `render.yaml`. When asked, enter `GEMINI_API_KEY`. For now, enter the placeholder
   `https://example.netlify.app` for `FRONTEND_URL` and `CORS_ORIGINS`. Wait for the deploy, then open
   `https://<your-api>.onrender.com/api/health`.
2. **Frontend on Netlify:** **Add new site → Import an existing project → GitHub** → this repo. Build settings are read
   from `netlify.toml`. Under *Environment variables*, add `VITE_API_URL = https://<your-api>.onrender.com` (no trailing
   slash), then deploy.
3. **Connect them:** in Render → `breathesafe-api` → *Environment*, set `FRONTEND_URL` and `CORS_ORIGINS` to your Netlify URL
   (e.g. `https://breathesafe-ai.netlify.app`) and save; Render redeploys.

Notes: Render's free web service sleeps after ~15 min idle (first request takes up to a minute), and its free Postgres
expires after 30 days. Any Postgres works, e.g. Neon or Supabase: set `DATABASE_URL` to their `postgres://…?sslmode=require`
URL, which the app converts for asyncpg. `VITE_API_URL` is baked in at build time, so redeploy Netlify if it changes.

## Architecture

```
┌──────────────────────────── Browser (React + Vite + TS) ─────────────────────────────┐
│ Landing · Auth · Onboarding · Dashboard · Daily Plan · Indoor Air · Greener Choices   │
│ Family · Community · Alerts · Settings · floating Breathe AI chat (everywhere)        │
│ Tailwind + shadcn-style UI · Recharts · Framer Motion · React-Leaflet (OSM tiles)     │
└───────────────┬───────────────────── /api (REST, JWT) · /ws/live (WebSocket) ─────────┘
                │  nginx (Docker) / Vite proxy (dev): same origin, no keys in frontend
┌───────────────▼──────────────────────── FastAPI (async) ──────────────────────────────┐
│ routers/  auth · users · air_quality · chatbot · recommendations · daily_plan         │
│           indoor_air · sustainability · family · community · alerts · live (WS)       │
│ services/ air_quality_service ── provider abstraction: OpenMeteoProvider | DemoProvider│
│           weather_service · location_service (Open-Meteo geocoding, OSM Nominatim)    │
│           recommendation_engine (RULES: thresholds, warnings, plan, family, choices)  │
│           impact_calculator (deterministic CO₂/money/exposure maths + assumptions)    │
│           ai_service (tool step → structured context → Gemini/OpenAI JSON → guards)   │
│           indoor_air_service · alert_service (on-demand + background loop)            │
│ utils/    security (bcrypt, JWT) · validators · rate_limit · locks · email (dev)      │
└───────────────┬───────────────────────────────────────────────────────────────────────┘
                │ SQLAlchemy 2 async · Alembic
        PostgreSQL 16 (Docker)  /  SQLite (local fallback)
```

### How a Breathe AI answer is produced
1. **Tool step (backend, deterministic):** `get_current_air_quality` and `get_forecast_24h` run for the user's location. If the message names another place ("…in Mumbai"), the backend geocodes it and fetches that place's data too. Ages and distances mentioned in the message are extracted.
2. **Context:** a JSON block containing conditions, a rule-based risk level, the household profile, family members (age groups only), equipment, today's rule-based recommendations, and the last 10 messages.
3. **LLM call:** Gemini `generateContent` with `responseMimeType: application/json` and a `responseSchema` (`answer`, `risk_level`, `recommendations`, `reasoning_summary`, `environmental_impact`, `warnings`, `follow_up_questions`).
4. **Guards:**
   - `risk_level` is overwritten by the rule engine.
   - Any AQI number in the answer that doesn't match the supplied data is flagged.
   - Answers built on demo data carry a SIMULATED warning.
   - A medical disclaimer is added for health topics.
   - The tools called are listed in the response.
5. **Fallback:** if no key is configured or the provider fails, a grounded rule-based responder answers from the same data and is labelled as offline mode. It is a fallback, not the primary implementation.

### Data honesty
- **AQI scale:** everything uses the **US EPA AQI** (Open-Meteo `us_aqi`). Other national scales are never mixed in. The demo generator uses EPA's 2024 PM2.5 breakpoints.
- **Source labels:** live values are labelled *"Modelled estimate (CAMS), not a ground-station reading"*, with provider, fetch time and timezone.
- **Demo data:** shown only when `DEMO_MODE=true` or when the live provider fails (`ALLOW_DEMO_FALLBACK`). It always carries a **Demo Data** badge on the dashboard, chat, plan, alerts and map.
- **Three impact families, never mixed:** *personal exposure* (what you breathe), *household emissions* (kg CO₂/month and local pollutants), and *community emissions* (summed estimates). Every calculation returns its `assumptions`, `methodology` and `confidence`.

---

## Features

| Area | What's implemented |
|---|---|
| Landing | Hero, live AQI gauge for the default location or your geolocation, how it works, features, family benefits, sustainability section, footer, custom SVG illustration |
| Auth | Register, login, logout, JWT, bcrypt, forgot/reset password with single-use hashed tokens (30 min) via a development email adapter (link written to `backend/dev_outbox/` and shown in the UI when `ENVIRONMENT=development`), delete account |
| Onboarding | 5 skippable steps: name, city search or geolocation, household size, cooking fuel, purifier (+CADR), exhaust fan, AC, mechanical ventilation, plants, commute mode/distance/days/mileage, routine and times, outdoor activities, notes, family members |
| Dashboard | Welcome; location; AQI gauge with category colours; standard label; PM2.5 (+3h change); PM10; temperature; humidity; wind; conditions; NO₂/O₃; general and sensitive-group advisory; rule-based critical banner; past 24h + next 48h hourly charts; best outdoor window (only from forecast, flagged when not safe); peak hours; personalised recommendations (why, benefit, estimated impact, priority, action, Impact Explainer); exposure score with activity logging; 7-day trend; nearby map (OSM) |
| Breathe AI | Floating chat on every app page; history; bubbles; typing indicator; 8 suggested questions; follow-ups; clear conversation; full-screen on mobile; risk badge; recommendations; warnings; "why & impact" panel with data used and tools called; disclaimer; rate-limited (10/min/user) |
| Daily Air-Safe Plan | Generated from forecast and routine; complete, edit, add and remove items; regenerate (keeps your items and completions); save as routine template; daily progress; 7-day completion chart; optional AI summary |
| Indoor Air Optimizer | Questionnaire (equipment, sources, damp, dust, rooms); room-by-room risk with factors and actions; CADR sizing (volume × 5 ACH); filter due/overdue reminders (also triggers alerts); evidence-rated measures (plants rated *limited*); sizing calculator; syncs the equipment profile |
| Greener Choices | 13 alternatives across transport, household and lifestyle, personalised to your profile; CO₂ and money per month; vehicle-km, PM2.5 and NOx avoided; assumptions and methodology; caveats (e.g. induction on a coal-heavy grid can raise CO₂); commit/undo; household totals; comparison chart; custom commute calculator |
| Family Protection | Members (child/adult/older adult, optional self-reported sensitivity); per-member outdoor guidance, indoor alternatives and tips; family alert; persisted daily checklist; no diagnoses |
| Community | City 7-day trend; community estimated savings; challenges (join/log/leave, methodology); participation leaderboard (aliases only); carpools (neighbourhood level); tree-planting and other events with RSVP; share practices with likes |
| Alerts | AQI threshold (auto-lowered to 101 for sensitive households), PM2.5 threshold, PM2.5 rise, forecast worsening, filter due, routine incomplete; deduplicated; 15-minute background checks + on demand; configurable settings; WebSocket push of unread count and live AQI |
| Security & reliability | bcrypt; JWT; CORS allow-list; Pydantic validation with friendly 422s; chat and login rate limits; HTTP and LLM timeouts; 60 s request timeout; global error handler; per-user generation locks + unique constraints (no duplicate plans under concurrent loads); Alembic; structured logging; keys only on the server; security headers in nginx |

---

## API reference

Full interactive docs are at `/docs`. 🔒 = requires `Authorization: Bearer <token>`.

**Auth**: `POST /api/auth/register` · `POST /api/auth/login` · 🔒`GET /api/auth/me` · 🔒`POST /api/auth/logout` · `POST /api/auth/forgot-password` · `POST /api/auth/reset-password`

**Users**: 🔒`GET /api/users/me` · 🔒`PUT /api/users/me/profile` · 🔒`DELETE /api/users/me` · `GET /api/users/locations/search?q=` · `GET /api/users/locations/reverse?lat&lon`

**Air quality** (the token is optional for the first four; when given, the user's location is used): `GET /api/air-quality/current[?lat&lon&name]` · `GET /api/air-quality/forecast?hours=1..72` · `GET /api/air-quality/history?days=1..7` · `GET /api/air-quality/nearby` · `GET /api/air-quality/scale` · 🔒`GET /api/air-quality/exposure` · 🔒`POST /api/air-quality/exposure/log`

**Chat**: 🔒`POST /api/chat` · 🔒`GET /api/chat/history` · 🔒`DELETE /api/chat/history` · `GET /api/chat/suggestions` · `GET /api/chat/status`

**Recommendations**: 🔒`GET /api/recommendations/daily` · 🔒`POST /api/recommendations/regenerate` · 🔒`POST /api/recommendations/complete`

**Daily plan**: 🔒`GET /api/daily-plan` · 🔒`POST /api/daily-plan/generate` · 🔒`PUT /api/daily-plan/{item_id}` · 🔒`POST /api/daily-plan/items` · 🔒`DELETE /api/daily-plan/items/{item_id}` · 🔒`POST /api/daily-plan/save-template` · 🔒`DELETE /api/daily-plan/template` · 🔒`GET /api/daily-plan/progress`

**Indoor air**: 🔒`GET /api/indoor-air/assessment` · 🔒`POST /api/indoor-air/assessment`

**Sustainability**: 🔒`GET /api/sustainability/impact` · 🔒`POST /api/sustainability/calculate` · 🔒`POST /api/sustainability/commit` · 🔒`DELETE /api/sustainability/commit/{id}`

**Family**: 🔒`GET /api/family` · 🔒`POST /api/family/members` · 🔒`PUT /api/family/members/{id}` · 🔒`DELETE /api/family/members/{id}` · 🔒`PUT /api/family/checklist`

**Community**: 🔒`GET /api/community` · 🔒`GET /api/community/challenges` · 🔒`POST /api/community/challenges/join` · 🔒`POST /api/community/challenges/{id}/progress` · 🔒`POST /api/community/challenges/{id}/leave` · 🔒`POST /api/community/posts` · 🔒`DELETE /api/community/posts/{id}` · 🔒`POST /api/community/posts/{id}/like` · 🔒`POST /api/community/carpools` · 🔒`POST /api/community/carpools/{id}/join` · 🔒`POST /api/community/events` · 🔒`POST /api/community/events/{id}/rsvp`

**Alerts**: 🔒`GET /api/alerts[?evaluate=true]` · 🔒`GET /api/alerts/settings` · 🔒`PUT /api/alerts/settings` · 🔒`POST /api/alerts/{id}/read` · 🔒`POST /api/alerts/read-all`

**System**: `GET /api/health` · WebSocket `/ws/live?token=<jwt>`

Example:
```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login -H 'content-type: application/json' \
  -d '{"email":"demo@breathesafe.ai","password":"Demo@1234"}' | jq -r .access_token)
curl -s -X POST localhost:8000/api/chat -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"message":"Can my 8-year-old child play outside today?"}' | jq .message.structured
```

---

## Environment variables

See [.env.example](.env.example) for the full annotated list.

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | `development` | `development` exposes dev reset links in the UI |
| `JWT_SECRET` | dev value | **Change in production** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | JWT lifetime |
| `DATABASE_URL` | SQLite file | Compose sets the Postgres URL automatically |
| `AUTO_CREATE_TABLES` / `SEED_DEMO_DATA` | `true` / `true` | Dev conveniences (Compose uses Alembic) |
| `AI_PROVIDER` | `gemini` | `gemini` \| `openai` \| `none` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | — / `gemini-2.5-flash` | Primary LLM |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` | — | Any OpenAI-compatible endpoint |
| `AI_TIMEOUT_SECONDS`, `CHAT_RATE_LIMIT_PER_MINUTE` | `30`, `10` | LLM timeout, per-user chat limit |
| `AIR_QUALITY_PROVIDER` | `open-meteo` | or `demo` |
| `DEMO_MODE` / `ALLOW_DEMO_FALLBACK` | `false` / `true` | Force labelled demo data / fall back to it if live fails |
| `HTTP_TIMEOUT_SECONDS`, `CACHE_TTL_SECONDS` | `10`, `600` | External API timeout and cache |
| `DEFAULT_CITY`, `DEFAULT_LAT`, `DEFAULT_LON` | New Delhi | Location when a user hasn't set one |
| `CURRENCY`, `FUEL_PRICE_PER_LITRE`, `ELECTRICITY_PRICE_PER_KWH`, `GRID_EMISSION_FACTOR_KG_PER_KWH`, `LPG_PRICE_PER_KG`, `PUBLIC_TRANSPORT_FARE_PER_KM` | INR values | Regional impact-calculator inputs |
| `ALERT_CHECK_INTERVAL_MINUTES` | `15` | Background alert evaluation |
| `FRONTEND_URL`, `CORS_ORIGINS` | localhost | Reset-link base URL, CORS allow-list |
| `POSTGRES_USER/PASSWORD/DB`, `FRONTEND_PORT`, `BACKEND_PORT` | `breathesafe`, `8080`, `8000` | Docker Compose |

---

## Test results

- **Backend unit and API tests**: `pytest`, **39 passed**. Covers:
  - AQI breakpoints and category boundaries
  - the commute and cooking impact maths
  - the exposure indicator
  - rule-based critical warnings
  - recommendation fields
  - family guidance disclaimers
  - indoor sizing and the plants rating
  - LLM guardrails: the risk level is set by rules, and invented AQI numbers are flagged
  - the Gemini HTTP request/response, using a mocked transport
  - LLM-failure fallback
  - auth on private routes, registration validation, onboarding, labelled demo data, recommendations, plan edits and templates, chat persistence, indoor, sustainability, family, community and alerts flows
  - password-reset flow
  - a regression test for concurrent first loads
- **End-to-end browser test** (headless Chrome via Playwright, 17 steps, **all passing** against both the dev servers and the Docker Compose stack):
  - landing page with live AQI
  - registration and full onboarding
  - dashboard: completing a recommendation, Impact Explainer, logging exposure
  - two Breathe AI chats
  - daily plan: complete, add, regenerate
  - indoor assessment, Greener Choices commit and calculator, family member and checklist
  - community: join a challenge, share a post
  - alert settings, Settings page
  - mobile (390 px) dashboard, menu and chat, with no horizontal overflow on any page
  - logout, demo login, forgot/reset password

  There were zero console errors and zero backend tracebacks.
- **Docker**: `docker compose up --build`. Alembic migrated PostgreSQL (22 tables), demo data was seeded, the health check is OK, Swagger is reachable, nginx SPA deep links and WebSocket upgrades work.

---

## Known limitations

- **No AI key was configured during development.** The Gemini integration is implemented and covered by a mocked-transport test, but it was not exercised against the live Gemini API. Without a key, Breathe AI runs in its clearly labelled offline rule-based mode. Set `GEMINI_API_KEY` to enable it.
- **Modelled data:** Open-Meteo values come from the CAMS atmospheric model (~11 km grid) and can differ from local monitoring stations. Nearby points can look similar. The provider abstraction allows adding a station-based source later.
- **Estimates:** emission factors, prices and the exposure model are approximate, documented regional defaults. The exposure score is an indicator, not a measurement.
- **Notifications:** in-app alerts and WebSocket only. Email and push are not implemented (the email toggle is shown as unavailable). Password-reset emails use a development adapter (console + `dev_outbox/`).
- **Single-process state:** the rate limiter, generation locks and API cache are in-memory. Scaling to multiple workers would need Redis.
- **Community** is global with city labels. There is no moderation tooling, and the leaderboard is participation-only by design.
- **JWT in the WebSocket query string:** browsers can't set headers on WebSockets. Uvicorn access logs are disabled in Docker so the token isn't logged.
- No i18n. The UI is English only and currency defaults to INR.

## Project structure

```
backend/   FastAPI app (app/main.py, config, database, models/, schemas/, routers/, services/, utils/, tests/),
           alembic/ migrations, requirements.txt, Dockerfile
frontend/  React + Vite + TS (src/components, pages, layouts, hooks, services, context, types, utils),
           nginx.conf, Dockerfile
docker-compose.yml · .env.example · README.md
```
