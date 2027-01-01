import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.models import Resource
from app.repositories.resource_repository import ResourceRepository


class ResourceService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ResourceRepository(session)

    async def create(self, name: str, description: str | None, capacity: int) -> Resource:
        resource = Resource(name=name, description=description, capacity=capacity)
        self.repo.add(resource)
        await self.session.commit()
        return resource

    async def get(self, resource_id: uuid.UUID) -> Resource:
        resource = await self.repo.get(resource_id)
        if resource is None:
            raise NotFoundError(f"Resource {resource_id} not found")
        return resource

    async def list_active(self, page: int, page_size: int) -> tuple[list[Resource], int]:
        return await self.repo.list_active(limit=page_size, offset=(page - 1) * page_size)

    async def update(self, resource_id: uuid.UUID, changes: dict[str, Any]) -> Resource:
        resource = await self.get(resource_id)
        for field, value in changes.items():
            setattr(resource, field, value)
        await self.session.commit()
        return resource

    async def deactivate(self, resource_id: uuid.UUID) -> None:
        """Soft delete: booking history stays intact."""
        await self.update(resource_id, {"is_active": False})
