import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import AdminUser, DbSession
from app.core.config import settings
from app.models.models import Resource
from app.schemas.resource import Page, ResourceCreate, ResourceRead, ResourceUpdate
from app.services.resource_service import ResourceService

router = APIRouter(prefix="/resources", tags=["resources"])


@router.post("", response_model=ResourceRead, status_code=status.HTTP_201_CREATED)
async def create_resource(payload: ResourceCreate, db: DbSession, _: AdminUser) -> Resource:
    return await ResourceService(db).create(**payload.model_dump())


@router.get("", response_model=Page)
async def list_resources(
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=settings.MAX_PAGE_SIZE)] = settings.DEFAULT_PAGE_SIZE,
) -> Page:
    items, total = await ResourceService(db).list_active(page, page_size)
    return Page(
        items=[ResourceRead.model_validate(r) for r in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{resource_id}", response_model=ResourceRead)
async def get_resource(resource_id: uuid.UUID, db: DbSession) -> Resource:
    return await ResourceService(db).get(resource_id)


@router.patch("/{resource_id}", response_model=ResourceRead)
async def update_resource(
    resource_id: uuid.UUID, payload: ResourceUpdate, db: DbSession, _: AdminUser
) -> Resource:
    return await ResourceService(db).update(resource_id, payload.model_dump(exclude_unset=True))


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(resource_id: uuid.UUID, db: DbSession, _: AdminUser) -> None:
    await ResourceService(db).deactivate(resource_id)
