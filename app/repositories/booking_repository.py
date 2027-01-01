import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Booking, BookingStatus


class BookingRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def add(self, booking: Booking) -> None:
        self.session.add(booking)

    async def get_for_update(self, booking_id: uuid.UUID) -> Booking | None:
        return await self.session.get(Booking, booking_id, with_for_update=True)

    async def list_active_for_resource(
        self, resource_id: uuid.UUID, limit: int, offset: int
    ) -> list[Booking]:
        stmt = (
            select(Booking)
            .where(Booking.resource_id == resource_id, Booking.status != BookingStatus.CANCELLED)
            .order_by(Booking.start_time)
            .limit(limit)
            .offset(offset)
        )
        return list(await self.session.scalars(stmt))
