from sqlalchemy import text

from app.db.session import SessionFactory
from app.services.auth_service import AuthService
from tests.conftest import PASSWORD, slot

AUTH = "/api/v1/auth"
EMAIL = "a@example.com"


async def _login(client):
    await client.post(f"{AUTH}/register", json={"email": EMAIL, "password": PASSWORD})
    response = await client.post(f"{AUTH}/login", data={"username": EMAIL, "password": PASSWORD})
    return response.json()


async def _refresh(client, token):
    return await client.post(f"{AUTH}/refresh", json={"refresh_token": token})


async def test_refresh_rotates_and_reuse_revokes_the_login(client):
    first = (await _login(client))["refresh_token"]
    second = (await _refresh(client, first)).json()["refresh_token"]
    assert (await _refresh(client, first)).status_code == 401  # replayed
    assert (await _refresh(client, second)).status_code == 401  # whole family is gone


async def test_logout_revokes_refresh_token(client):
    token = (await _login(client))["refresh_token"]
    await client.post(f"{AUTH}/logout", json={"refresh_token": token})
    assert (await _refresh(client, token)).status_code == 401


async def test_disabled_user_loses_access_immediately(client, room):
    tokens = await _login(client)
    async with SessionFactory() as session:
        await AuthService(session).set_active(EMAIL, False)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    booking = await client.post("/api/v1/bookings", json=slot(room, 0), headers=headers)
    assert booking.status_code == 401
    assert (await _refresh(client, tokens["refresh_token"])).status_code == 401
    login = await client.post(f"{AUTH}/login", data={"username": EMAIL, "password": PASSWORD})
    assert login.status_code == 401


async def test_password_guessing_is_throttled(client):
    attempt = {"username": EMAIL, "password": "wrong-password"}
    responses = [await client.post(f"{AUTH}/login", data=attempt) for _ in range(6)]
    assert [r.status_code for r in responses] == [401] * 5 + [429]
    assert int(responses[-1].headers["Retry-After"]) > 0


async def test_lock_wait_times_out_as_503(client, user, room):
    async with SessionFactory() as blocker:
        await blocker.execute(text("SELECT 1 FROM resources FOR UPDATE"))
        response = await client.post("/api/v1/bookings", json=slot(room, 0), headers=user)
    assert response.status_code == 503


async def test_request_id_metrics_and_hidden_docs(client):
    response = await client.get("/health/ready", headers={"X-Request-ID": "trace-12345678"})
    assert response.headers["x-request-id"] == "trace-12345678"
    assert "http_requests_total" in (await client.get("/metrics")).text
    assert (await client.get("/docs")).status_code == 404
