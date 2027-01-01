import asyncio
import os
import subprocess
import sys
import uuid
from datetime import UTC, datetime, timedelta

# Must be set before the app is imported: settings are read at import time.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://booking:booking@localhost:5432/booking_test"
)
os.environ["SECRET_KEY"] = "test-only-secret-key-at-least-32-chars"
os.environ["DEBUG"] = "false"

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import make_url, text

from app.db.session import SessionFactory, engine
from app.main import app
from app.models.models import UserRole
from app.services.auth_service import AuthService

PASSWORD = "correct-horse-battery"


async def _ensure_database() -> None:
    url = make_url(os.environ["DATABASE_URL"])
    assert url.database.endswith("_test"), "tests truncate tables: use a *_test database"
    dsn = url.set(drivername="postgresql", database="postgres")
    conn = await asyncpg.connect(dsn.render_as_string(hide_password=False))
    try:
        if not await conn.fetchval("SELECT 1 FROM pg_database WHERE datname=$1", url.database):
            await conn.execute(f'CREATE DATABASE "{url.database}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def schema():
    asyncio.run(_ensure_database())
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)


@pytest.fixture(autouse=True)
async def clean_db():
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE bookings, resources, users, refresh_tokens, rate_limits"))


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _headers(client: AsyncClient, role: UserRole) -> dict[str, str]:
    email = f"{uuid.uuid4().hex}@example.com"
    async with SessionFactory() as session:
        await AuthService(session).register(email, PASSWORD, role)
    response = await client.post(
        "/api/v1/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def admin(client):
    return await _headers(client, UserRole.ADMIN)


@pytest.fixture
async def user(client):
    return await _headers(client, UserRole.USER)


@pytest.fixture
async def other_user(client):
    return await _headers(client, UserRole.USER)


@pytest.fixture
async def room(client, admin) -> str:
    response = await client.post("/api/v1/resources", json={"name": "Room A"}, headers=admin)
    return response.json()["id"]


def slot(resource_id: str, start_hours: float, duration_hours: float = 1) -> dict[str, str]:
    base = datetime.now(UTC).replace(microsecond=0) + timedelta(days=1)
    start = base + timedelta(hours=start_hours)
    return {
        "resource_id": resource_id,
        "start_time": start.isoformat(),
        "end_time": (start + timedelta(hours=duration_hours)).isoformat(),
    }
