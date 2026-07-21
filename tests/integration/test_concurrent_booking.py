"""
Proves that when two requests try to book the same resource for an
overlapping time slot at the same moment, only one succeeds.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.services.booking_service import BookingService, SlotAlreadyBookedError


@pytest.mark.asyncio
async def test_concurrent_bookings_only_one_succeeds(session_factory, test_resource, test_user):
    """Fire two overlapping booking requests concurrently; exactly one must win.

    Each request gets its own session/connection, like two real concurrent
    HTTP requests would — sharing one AsyncSession across coroutines isn't
    supported by SQLAlchemy anyway.
    """
    start = datetime.now(timezone.utc) + timedelta(hours=1)
    end = start + timedelta(hours=1)

    async def _book():
        async with session_factory() as session:
            service = BookingService(session)
            return await service.create_booking(test_resource.id, test_user.id, start, end)

    results = await asyncio.gather(_book(), _book(), return_exceptions=True)

    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, SlotAlreadyBookedError)]

    for r in results:
        if isinstance(r, Exception) and not isinstance(r, SlotAlreadyBookedError):
            raise r

    assert len(successes) == 1, "exactly one booking should succeed"
    assert len(failures) == 1, "exactly one booking should be rejected as a conflict"


@pytest.mark.asyncio
async def test_non_overlapping_bookings_both_succeed(db_session, test_resource, test_user):
    """Sanity check: two non-overlapping slots for the same resource should both work."""
    start_a = datetime.now(timezone.utc) + timedelta(hours=1)
    end_a = start_a + timedelta(hours=1)
    start_b = end_a  # starts exactly when the first ends -> no overlap
    end_b = start_b + timedelta(hours=1)

    service = BookingService(db_session)

    booking_a = await service.create_booking(test_resource.id, test_user.id, start_a, end_a)
    booking_b = await service.create_booking(test_resource.id, test_user.id, start_b, end_b)

    assert booking_a.id != booking_b.id
