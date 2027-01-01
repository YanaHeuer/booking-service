import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionFactory
from app.models.models import Booking
from tests.conftest import slot

URL = "/api/v1/bookings"


async def test_concurrent_overlapping_requests_have_one_winner(client, user, room):
    # Different start times: a unique(start_time) check would not be enough.
    responses = await asyncio.gather(
        *(client.post(URL, json=slot(room, i * 0.01), headers=user) for i in range(20))
    )
    assert sorted(r.status_code for r in responses) == [201] + [409] * 19


async def test_database_rejects_overlap_even_without_the_service(client, user, room):
    first = (await client.post(URL, json=slot(room, 0), headers=user)).json()
    async with SessionFactory() as session:
        session.add(
            Booking(
                resource_id=uuid.UUID(room),
                user_id=uuid.UUID(first["user_id"]),
                start_time=datetime.fromisoformat(first["start_time"]),
                end_time=datetime.fromisoformat(first["end_time"]),
            )
        )
        with pytest.raises(IntegrityError, match="ex_booking_no_overlap"):
            await session.commit()


async def test_adjacent_slots_do_not_conflict(client, user, room):
    first, second = slot(room, 0), slot(room, 1)
    second["start_time"] = first["end_time"]
    assert (await client.post(URL, json=first, headers=user)).status_code == 201
    assert (await client.post(URL, json=second, headers=user)).status_code == 201


async def test_unknown_and_deactivated_resources_are_404(client, admin, user, room):
    unknown = await client.post(URL, json=slot(str(uuid.uuid4()), 0), headers=user)
    await client.delete(f"/api/v1/resources/{room}", headers=admin)
    inactive = await client.post(URL, json=slot(room, 0), headers=user)
    assert (unknown.status_code, inactive.status_code) == (404, 404)


@pytest.mark.parametrize(
    "override",
    [
        {"start_time": (datetime.now(UTC) - timedelta(hours=1)).isoformat()},
        {"start_time": "2099-01-01T10:00:00"},  # no timezone
        {"end_time": "2000-01-01T00:00:00Z"},  # ends before it starts
        {"end_time": "2099-01-01T00:00:00Z"},  # too long
    ],
)
async def test_invalid_times_are_422(client, user, room, override):
    response = await client.post(URL, json=slot(room, 0) | override, headers=user)
    assert response.status_code == 422


async def test_cancel_is_owner_or_admin_and_frees_the_slot(client, user, other_user, admin, room):
    first = (await client.post(URL, json=slot(room, 0), headers=user)).json()
    url = f"{URL}/{first['id']}"
    assert (await client.delete(url, headers=other_user)).status_code == 404
    assert (await client.delete(url, headers=user)).status_code == 204
    assert (await client.delete(url, headers=user)).status_code == 204  # idempotent
    second = (await client.post(URL, json=slot(room, 0), headers=other_user)).json()
    assert (await client.delete(f"{URL}/{second['id']}", headers=admin)).status_code == 204


async def test_listing_requires_auth_and_hides_other_owners(client, user, other_user, admin, room):
    await client.post(URL, json=slot(room, 0), headers=user)
    url = f"{URL}/resource/{room}"
    assert (await client.get(url)).status_code == 401
    assert (await client.get(url, headers=other_user)).json()[0]["user_id"] is None
    assert (await client.get(url, headers=user)).json()[0]["user_id"] is not None
    assert (await client.get(url, headers=admin)).json()[0]["user_id"] is not None
