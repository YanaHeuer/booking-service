import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import require_admin
from app.db.session import get_db
from app.models.models import User
from app.schemas.resource import Page, ResourceCreate, ResourceRead, ResourceUpdate
from app.services.resource_service import ResourceNotFoundError, ResourceService

router = APIRouter(prefix="/resources", tags=["resources"])


@router.post("", response_model=ResourceRead, status_code=status.HTTP_201_CREATED)
async def create_resource(
    payload: ResourceCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ResourceRead:
    service = ResourceService(db)
    resource = await service.create_resource(
        name=payload.name, description=payload.description, capacity=payload.capacity
    )
    return ResourceRead.model_validate(resource)


@router.get("", response_model=Page)
async def list_resources(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=settings.DEFAULT_PAGE_SIZE, ge=1, le=settings.MAX_PAGE_SIZE),
    db: AsyncSession = Depends(get_db),
) -> Page:
    service = ResourceService(db)
    items, total = await service.list_resources(page=page, page_size=page_size)
    return Page(
        items=[ResourceRead.model_validate(r) for r in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{resource_id}", response_model=ResourceRead)
async def get_resource(resource_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> ResourceRead:
    service = ResourceService(db)
    try:
        resource = await service.get_resource_or_raise(resource_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ResourceRead.model_validate(resource)


@router.patch("/{resource_id}", response_model=ResourceRead)
async def update_resource(
    resource_id: uuid.UUID,
    payload: ResourceUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ResourceRead:
    service = ResourceService(db)
    try:
        resource = await service.update_resource(resource_id, **payload.model_dump())
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ResourceRead.model_validate(resource)


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(
    resource_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    service = ResourceService(db)
    try:
        await service.deactivate_resource(resource_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
