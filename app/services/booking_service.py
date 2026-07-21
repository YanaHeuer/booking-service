import uuid
from datetime import datetime

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.lock import LockAcquisitionError, resource_lock
from app.models.models import Booking
from app.repositories.booking_repository import BookingRepository

logger = structlog.get_logger()


class SlotAlreadyBookedError(Exception):
    """Raised when the requested time slot overlaps an existing booking."""


class BookingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = BookingRepository(session)

    async def create_booking(
        self, resource_id: uuid.UUID, user_id: uuid.UUID, start_time: datetime, end_time: datetime
    ) -> Booking:
        """Create a booking, guarding against concurrent double-booking of
        the same slot (lock + overlap re-check + DB exclude constraint)."""
        try:
            async with resource_lock(str(resource_id)):
                if await self.repo.has_overlapping_booking(resource_id, start_time, end_time):
                    raise SlotAlreadyBookedError(
                        f"Resource {resource_id} is already booked for the requested slot"
                    )

                try:
                    booking = await self.repo.create(resource_id, user_id, start_time, end_time)
                    await self.session.commit()
                    logger.info("booking_created", booking_id=str(booking.id), resource_id=str(resource_id))
                    return booking
                except IntegrityError:
                    await self.session.rollback()
                    raise SlotAlreadyBookedError(
                        f"Resource {resource_id} is already booked for the requested slot"
                    )
        except LockAcquisitionError as exc:
            raise SlotAlreadyBookedError(str(exc)) from exc
