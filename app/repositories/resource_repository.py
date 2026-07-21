import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Resource


class ResourceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, name: str, description: str | None, capacity: int) -> Resource:
        resource = Resource(name=name, description=description, capacity=capacity)
        self.session.add(resource)
        await self.session.flush()
        return resource

    async def get_by_id(self, resource_id: uuid.UUID) -> Resource | None:
        return await self.session.get(Resource, resource_id)

    async def list_paginated(
        self, page: int, page_size: int, only_active: bool = True
    ) -> tuple[list[Resource], int]:
        base_stmt = select(Resource)
        count_stmt = select(func.count()).select_from(Resource)

        if only_active:
            base_stmt = base_stmt.where(Resource.is_active.is_(True))
            count_stmt = count_stmt.where(Resource.is_active.is_(True))

        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = base_stmt.order_by(Resource.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await self.session.execute(stmt)
        return list(result.scalars().all()), total

    async def update(self, resource: Resource, **fields) -> Resource:
        for key, value in fields.items():
            if value is not None:
                setattr(resource, key, value)
        await self.session.flush()
        return resource

    async def delete(self, resource: Resource) -> None:
        """Soft delete: keep historical bookings intact, just deactivate."""
        resource.is_active = False
        await self.session.flush()
