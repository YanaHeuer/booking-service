import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.security import verify_password

REGISTER = "/api/v1/auth/register"


async def test_concurrent_registration_ignores_case_and_has_one_winner(client):
    emails = ["a@example.com", "A@example.com"] * 3
    responses = await asyncio.gather(
        *(client.post(REGISTER, json={"email": e, "password": "long-enough"}) for e in emails)
    )
    assert sorted(r.status_code for r in responses) == [201] + [409] * 5


@pytest.mark.parametrize("password", ["short", "п" * 40])  # 40 Cyrillic letters = 80 bytes
async def test_password_limits(client, password):
    body = {"email": "a@example.com", "password": password}
    assert (await client.post(REGISTER, json=body)).status_code == 422


async def test_hashes_created_by_passlib_still_verify():
    # passlib 1.7.4 + bcrypt output for "testpass123"
    legacy = "$2b$12$JkQ33q6yINpnES0lQRuv1.kFbO3kNuWbmsYIEooEls.SyxZ8YQgjy"
    assert await verify_password("testpass123", legacy)
    assert not await verify_password("wrong", legacy)


@pytest.mark.parametrize("sub", ["abc", str(uuid.uuid4())])
async def test_bad_subject_is_401(client, sub):
    token = jwt.encode(
        {"sub": sub, "exp": datetime.now(UTC) + timedelta(hours=1)},
        "test-only-secret-key-at-least-32-chars",
    )
    response = await client.post(
        "/api/v1/resources", json={"name": "x"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


def test_weak_secret_refuses_to_start():
    with pytest.raises(ValueError):
        Settings(SECRET_KEY="change-me-in-production", _env_file=None)


async def test_only_admin_manages_resources(client, user):
    response = await client.post("/api/v1/resources", json={"name": "x"}, headers=user)
    assert response.status_code == 403


async def test_patch_clears_description_but_rejects_null_name(client, admin, room):
    url = f"/api/v1/resources/{room}"
    await client.patch(url, json={"description": "sunny"}, headers=admin)
    cleared = await client.patch(url, json={"description": None}, headers=admin)
    assert cleared.json()["description"] is None
    assert cleared.json()["name"] == "Room A"
    assert (await client.patch(url, json={"name": None}, headers=admin)).status_code == 422


async def test_pagination_and_soft_delete(client, admin):
    ids = []
    for i in range(3):
        r = await client.post("/api/v1/resources", json={"name": f"R{i}"}, headers=admin)
        ids.append(r.json()["id"])
    await client.delete(f"/api/v1/resources/{ids[0]}", headers=admin)
    page = (await client.get("/api/v1/resources?page_size=1")).json()
    assert (page["total"], len(page["items"])) == (2, 1)
