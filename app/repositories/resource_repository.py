import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Resource


class ResourceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def add(self, resource: Resource) -> None:
        self.session.add(resource)

    async def get(self, resource_id: uuid.UUID) -> Resource | None:
        return await self.session.get(Resource, resource_id)

    async def get_for_booking(self, resource_id: uuid.UUID) -> Resource | None:
        """Lock the row (FOR NO KEY UPDATE) until the transaction ends.

        Serializes bookings of one resource, and also serializes them against
        deactivation, which updates the same row.
        """
        stmt = (
            select(Resource)
            .where(Resource.id == resource_id)
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(stmt)

    async def list_active(self, limit: int, offset: int) -> tuple[list[Resource], int]:
        active = Resource.is_active.is_(True)
        total = await self.session.scalar(select(func.count()).select_from(Resource).where(active))
        stmt = (
            select(Resource)
            .where(active)
            .order_by(Resource.created_at.desc(), Resource.id)  # id: stable paging on ties
            .limit(limit)
            .offset(offset)
        )
        return list(await self.session.scalars(stmt)), total or 0
