import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError, RuleViolationError
from app.models.models import Booking, BookingStatus, User, UserRole
from app.repositories.booking_repository import BookingRepository
from app.repositories.resource_repository import ResourceRepository

logger = structlog.get_logger()

EXCLUSION_VIOLATION = "23P01"


class BookingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.bookings = BookingRepository(session)
        self.resources = ResourceRepository(session)

    async def create(
        self, resource_id: uuid.UUID, user_id: uuid.UUID, start_time: datetime, end_time: datetime
    ) -> Booking:
        """Overlaps are rejected by the ex_booking_no_overlap constraint, not by
        a check-then-insert in Python. The resource row lock keeps concurrent
        inserts orderly and makes the is_active check race-free.
        """
        if end_time <= start_time:
            raise RuleViolationError("end_time must be after start_time")
        if start_time <= datetime.now(UTC):
            raise RuleViolationError("start_time must be in the future")
        if end_time - start_time > timedelta(hours=settings.MAX_BOOKING_HOURS):
            raise RuleViolationError(f"Booking cannot exceed {settings.MAX_BOOKING_HOURS} hours")

        resource = await self.resources.get_for_booking(resource_id)
        if resource is None or not resource.is_active:
            raise NotFoundError(f"Resource {resource_id} not found")

        booking = Booking(
            resource_id=resource_id, user_id=user_id, start_time=start_time, end_time=end_time
        )
        self.bookings.add(booking)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            # Only an overlap is a "slot taken"; other violations are real bugs.
            if getattr(exc.orig, "sqlstate", None) != EXCLUSION_VIOLATION:
                raise
            raise ConflictError("The requested slot is already booked") from exc

        logger.info("booking_created", booking_id=str(booking.id), resource_id=str(resource_id))
        return booking

    async def cancel(self, booking_id: uuid.UUID, actor: User) -> None:
        booking = await self.bookings.get_for_update(booking_id)
        # Someone else's booking looks exactly like a missing one.
        if booking is None or (booking.user_id != actor.id and actor.role is not UserRole.ADMIN):
            raise NotFoundError(f"Booking {booking_id} not found")
        if booking.status is BookingStatus.CANCELLED:
            return
        if booking.start_time <= datetime.now(UTC):
            raise ConflictError("A booking that has already started cannot be cancelled")
        booking.status = BookingStatus.CANCELLED
        await self.session.commit()
        logger.info("booking_cancelled", booking_id=str(booking_id), by=str(actor.id))

    async def list_for_resource(
        self, resource_id: uuid.UUID, limit: int, offset: int
    ) -> list[Booking]:
        if await self.resources.get(resource_id) is None:
            raise NotFoundError(f"Resource {resource_id} not found")
        return await self.bookings.list_active_for_resource(resource_id, limit, offset)
