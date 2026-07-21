import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.resource_repository import ResourceRepository


class ResourceNotFoundError(Exception):
    """Raised when a resource_id doesn't match any existing resource."""


class ResourceService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ResourceRepository(session)

    async def create_resource(self, name: str, description: str | None, capacity: int):
        resource = await self.repo.create(name, description, capacity)
        await self.session.commit()
        return resource

    async def get_resource_or_raise(self, resource_id: uuid.UUID):
        resource = await self.repo.get_by_id(resource_id)
        if resource is None:
            raise ResourceNotFoundError(f"Resource {resource_id} not found")
        return resource

    async def list_resources(self, page: int, page_size: int):
        return await self.repo.list_paginated(page=page, page_size=page_size)

    async def update_resource(self, resource_id: uuid.UUID, **fields):
        resource = await self.get_resource_or_raise(resource_id)
        resource = await self.repo.update(resource, **fields)
        await self.session.commit()
        return resource

    async def deactivate_resource(self, resource_id: uuid.UUID) -> None:
        resource = await self.get_resource_or_raise(resource_id)
        await self.repo.delete(resource)
        await self.session.commit()
