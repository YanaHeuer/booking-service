import uuid
from datetime import datetime

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Booking, BookingStatus


class BookingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def has_overlapping_booking(
        self, resource_id: uuid.UUID, start_time: datetime, end_time: datetime
    ) -> bool:
        """
        Check whether an active booking already overlaps the requested slot.

        Two intervals [a_start, a_end) and [b_start, b_end) overlap iff:
            a_start < b_end AND b_start < a_end
        """
        stmt = select(Booking.id).where(
            and_(
                Booking.resource_id == resource_id,
                Booking.status != BookingStatus.CANCELLED,
                Booking.start_time < end_time,
                Booking.end_time > start_time,
            )
        )
        result = await self.session.execute(stmt)
        return result.first() is not None

    async def create(
        self, resource_id: uuid.UUID, user_id: uuid.UUID, start_time: datetime, end_time: datetime
    ) -> Booking:
        booking = Booking(
            resource_id=resource_id,
            user_id=user_id,
            start_time=start_time,
            end_time=end_time,
            status=BookingStatus.CONFIRMED,
        )
        self.session.add(booking)
        await self.session.flush()
        return booking

    async def get_by_id(self, booking_id: uuid.UUID) -> Booking | None:
        return await self.session.get(Booking, booking_id)

    async def list_for_resource(self, resource_id: uuid.UUID) -> list[Booking]:
        stmt = select(Booking).where(
            Booking.resource_id == resource_id, Booking.status != BookingStatus.CANCELLED
        ).order_by(Booking.start_time)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
