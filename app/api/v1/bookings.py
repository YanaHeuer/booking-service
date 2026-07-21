import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.booking import BookingCreate, BookingRead
from app.services.booking_service import BookingService, SlotAlreadyBookedError

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
async def create_booking(
    payload: BookingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BookingRead:
    service = BookingService(db)
    try:
        booking = await service.create_booking(
            resource_id=payload.resource_id,
            user_id=current_user.id,
            start_time=payload.start_time,
            end_time=payload.end_time,
        )
    except SlotAlreadyBookedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return BookingRead.model_validate(booking)


@router.get("/resource/{resource_id}", response_model=list[BookingRead])
async def list_bookings_for_resource(
    resource_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[BookingRead]:
    service = BookingService(db)
    bookings = await service.repo.list_for_resource(resource_id)
    return [BookingRead.model_validate(b) for b in bookings]
