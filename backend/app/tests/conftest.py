import os
import tempfile

# Configure an isolated, offline test environment BEFORE the app is imported.
_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.update({"DATABASE_URL": f"sqlite+aiosqlite:///{_db}", "DEMO_MODE": "true", "AI_PROVIDER": "none",
                   "GEMINI_API_KEY": "", "SEED_DEMO_DATA": "true", "ENVIRONMENT": "development",
                   "CHAT_RATE_LIMIT_PER_MINUTE": "100"})

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.database import create_all  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import DEMO_EMAIL, DEMO_PASSWORD, seed  # noqa: E402


@pytest.fixture(scope="session")
async def client():
    await create_all()
    await seed()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30) as c:
        yield c


@pytest.fixture(scope="session")
async def demo_headers(client):
    r = await client.post("/api/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
